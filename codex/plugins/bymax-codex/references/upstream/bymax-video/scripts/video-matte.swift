// Layer: plugin helper of /bymax-video:generate, run by video-cutout.py `person` on macOS.
// Cuts the subject of a video out of its background and writes one straight-alpha BGRA frame per
// frame of the input to stdout, at the size of the picture. ffmpeg encodes them.
//
// Three sources are fused, because each one alone fails somewhere:
//   - the foreground-subject model of Apple's Vision draws a clean shape with no haze, but a coarse
//     one: it fills the gaps between fingers and rounds small parts off;
//   - the person model draws fine detail (fingers, a profile) but leaves half-transparent haze around
//     a moving foot and its shadow, and holes where the body is backlit;
//   - colour: near the outline the body's colour and the background's colour are both known from a
//     little further in and a little further out, and a pixel's place between the two is its alpha.
// The subject shape bounds everything (its core is never transparent, nothing far outside it is
// kept), the person shape gives the detail, and colour arbitrates only where the two disagree.
// Around a hand neither shape is believed: both fill the gaps between moving fingers, so there
// colour decides every pixel, and the hand is found by Vision's hand and body poses. A blurred
// finger is drawn as the share of body its colour holds, in the body's colour. The body's colour
// comes from right beside the pixel where the body is sure there, and from as far as the
// background's does where it is not: beside a hand held away from the body, or in a frame where
// the person shape loses the arm. Around an arm, a patch of the background's colour that the body
// closes in (the sky inside a bent elbow) is opened even when both shapes fill it.
// The pixels along the outline get the colour of the body beside them, so the old background
// leaves no fringe.
// The input is an upright, constant-rate file: the frames are matched to it by count.
import Accelerate
import AVFoundation
import CoreImage
import Foundation
import Vision

let args = CommandLine.arguments
guard args.count >= 2 else { FileHandle.standardError.write("usage: video-matte.swift <upright constant-rate video> [person|any] [fingers|whole]\n".data(using: .utf8)!); exit(2) }
let asset = AVURLAsset(url: URL(fileURLWithPath: args[1]))
let people = (args.count > 2 ? args[2] : "person") != "any"
let fingers = people && (args.count > 3 ? args[3] : "fingers") != "whole"
let sem = DispatchSemaphore(value: 0)
var track: AVAssetTrack?
var size = CGSize.zero
Task {
    track = try? await asset.loadTracks(withMediaType: .video).first
    if let t = track { size = (try? await t.load(.naturalSize)) ?? .zero }
    sem.signal()
}
sem.wait()
guard let video = track, size.width > 0 else { FileHandle.standardError.write("no video track\n".data(using: .utf8)!); exit(2) }
let width = Int(size.width), height = Int(size.height), count = width * height
let reader = try AVAssetReader(asset: asset)
let output = AVAssetReaderTrackOutput(track: video, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
reader.add(output)
reader.startReading()
let context = CIContext(options: [.workingColorSpace: NSNull(), .outputColorSpace: NSNull()])
let out = FileHandle.standardOutput

// Distances in pixels at 1080 wide; they scale with the picture.
let unit = Float(width) / 1080
func px(_ at1080: Float) -> Int { max(1, Int((at1080 * unit).rounded())) }
let CORE = px(10)      // this far inside the subject shape the body is never transparent
let REACH = px(4)      // this far outside the subject shape a pixel may still be body
let SURE_IN = px(8)    // the body's colour is sampled this far inside both shapes
let SURE_OUT = px(6)   // the background's colour is sampled this far outside both shapes
let SPREAD = px(24)    // how far a sampled colour is carried toward the outline
let FAR = px(110)      // how far the background's colour is carried into a gap the body closes
let CHOKE = 1          // pixels the finished outline is pulled in
let DISAGREE: Float = 0.25 // the two shapes differ by this much before colour is asked
let SAME: Float = 0.006    // squared colour distance under which a pixel is the background itself
let APART: Float = 0.025   // squared colour distance (0..1 per channel) under which colour cannot tell
let WEIGHT: Float = 0.02   // least blurred weight for a carried colour to be trusted

/// A mask as floats 0...1, tightened so that its ramp of several pixels becomes one line.
func plane(_ mask: CVPixelBuffer) -> [Float] {
    var bytes = [UInt8](repeating: 0, count: count)
    let image = CIImage(cvPixelBuffer: mask)
    let scaled = image.transformed(by: CGAffineTransform(scaleX: CGFloat(width) / image.extent.width,
                                                         y: CGFloat(height) / image.extent.height))
    context.render(scaled, toBitmap: &bytes, rowBytes: width,
                   bounds: CGRect(x: 0, y: 0, width: width, height: height), format: .R8, colorSpace: nil)
    return bytes.map { min(max((Float($0) - 96) / 64, 0), 1) }
}

func buffered(_ values: inout [Float], _ body: (inout vImage_Buffer) -> Void) {
    values.withUnsafeMutableBytes { raw in
        var buffer = vImage_Buffer(data: raw.baseAddress, height: vImagePixelCount(height),
                                   width: vImagePixelCount(width), rowBytes: width * MemoryLayout<Float>.stride)
        body(&buffer)
    }
}

/// The least (shrink) or greatest (grow) value in a square of the given radius around each pixel.
func morph(_ values: [Float], _ radius: Int, grow: Bool) -> [Float] {
    var source = values, result = [Float](repeating: 0, count: count)
    let side = vImagePixelCount(radius * 2 + 1)
    buffered(&source) { src in buffered(&result) { dst in
        if grow { vImageMax_PlanarF(&src, &dst, nil, 0, 0, side, side, vImage_Flags(kvImageNoFlags)) }
        else { vImageMin_PlanarF(&src, &dst, nil, 0, 0, side, side, vImage_Flags(kvImageNoFlags)) }
    } }
    return result
}

func kernel(_ radius: Int) -> [Float] {
    let raw = (0..<(radius * 2 + 1)).map { Float(radius + 1 - abs($0 - radius)) }
    let sum = raw.reduce(0, +)
    return raw.map { $0 / sum }
}
let nearTent = kernel(SPREAD), farTent = kernel(FAR), rimTent = kernel(px(5)), softTent = kernel(1), partTent = kernel(px(9))

/// A tent blur, which is what carries a colour sampled in one place toward the outline.
func blur(_ values: [Float], _ tent: [Float]) -> [Float] {
    var source = values, middle = [Float](repeating: 0, count: count), result = [Float](repeating: 0, count: count)
    let side = UInt32(tent.count)
    buffered(&source) { src in buffered(&middle) { mid in
        vImageConvolve_PlanarF(&src, &mid, nil, 0, 0, tent, 1, side, 0, vImage_Flags(kvImageEdgeExtend))
    } }
    buffered(&middle) { mid in buffered(&result) { dst in
        vImageConvolve_PlanarF(&mid, &dst, nil, 0, 0, tent, side, 1, 0, vImage_Flags(kvImageEdgeExtend))
    } }
    return result
}

/// The colour found where `weight` is set, carried outward: three colour planes and how much to trust them.
func carried(_ channels: [[Float]], _ weight: [Float], _ tent: [Float] = nearTent) -> ([[Float]], [Float]) {
    let trust = blur(weight, tent)
    let planes = channels.map { channel -> [Float] in
        var weighted = [Float](repeating: 0, count: count)
        vDSP_vmul(channel, 1, weight, 1, &weighted, 1, vDSP_Length(count))
        return blur(weighted, tent)
    }
    return (planes, trust)
}

/// The subjects whose area is mostly person, by the person shape sampled at each label.
func persons(_ labels: CVPixelBuffer, _ person: [Float]) -> IndexSet? {
    guard CVPixelBufferGetPixelFormatType(labels) == kCVPixelFormatType_OneComponent8 else { return nil }
    CVPixelBufferLockBaseAddress(labels, .readOnly)
    defer { CVPixelBufferUnlockBaseAddress(labels, .readOnly) }
    guard let l = CVPixelBufferGetBaseAddress(labels) else { return nil }
    let lw = CVPixelBufferGetWidth(labels), lh = CVPixelBufferGetHeight(labels), lr = CVPixelBufferGetBytesPerRow(labels)
    var area = [Int](repeating: 0, count: 256), inside = [Int](repeating: 0, count: 256)
    for y in 0..<lh {
        let py = min(height - 1, y * height / lh)
        for x in 0..<lw {
            let label = Int(l.load(fromByteOffset: y * lr + x, as: UInt8.self))
            if label == 0 { continue }
            area[label] += 1
            if person[py * width + min(width - 1, x * width / lw)] > 0.5 { inside[label] += 1 }
        }
    }
    var kept = IndexSet()
    for label in 1..<256 where area[label] > 0 && inside[label] * 2 >= area[label] { kept.insert(label) }
    return kept
}

/// Where the hands are: a box around each hand Vision finds, and a disc around each wrist of the body pose.
/// `limb` is those and a disc around each elbow: where a closed-in patch of background is looked for.
func handRegions(_ handler: VNImageRequestHandler) -> (hand: [Bool], limb: [Bool])? {
    let handRequest = VNDetectHumanHandPoseRequest()
    handRequest.maximumHandCount = 4
    let bodyRequest = VNDetectHumanBodyPoseRequest()
    try? handler.perform([handRequest, bodyRequest])
    var region = [Bool](repeating: false, count: count), limb = region, any = false
    func fill(_ x0: Float, _ y0: Float, _ x1: Float, _ y1: Float, round: Bool, hand: Bool = true) {
        let left = max(0, Int(x0)), right = min(width - 1, Int(x1)), top = max(0, Int(y0)), bottom = min(height - 1, Int(y1))
        guard left <= right, top <= bottom else { return }
        let cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, r = (x1 - x0) / 2
        for y in top...bottom { for x in left...right {
            if round, (Float(x) - cx) * (Float(x) - cx) + (Float(y) - cy) * (Float(y) - cy) > r * r { continue }
            if hand { region[y * width + x] = true }
            limb[y * width + x] = true
        } }
        any = true
    }
    for hand in handRequest.results ?? [] {
        guard let points = try? hand.recognizedPoints(.all) else { continue }
        let seen = points.values.filter { $0.confidence > 0.3 }
        guard seen.count >= 4 else { continue }
        let xs = seen.map { Float($0.location.x) * Float(width) }, ys = seen.map { (1 - Float($0.location.y)) * Float(height) }
        let pad = max(xs.max()! - xs.min()!, ys.max()! - ys.min()!) * 0.3 + Float(px(12))
        fill(xs.min()! - pad, ys.min()! - pad, xs.max()! + pad, ys.max()! + pad, round: false)
    }
    for body in bodyRequest.results ?? [] {
        for (wrist, elbow) in [(VNHumanBodyPoseObservation.JointName.leftWrist, VNHumanBodyPoseObservation.JointName.leftElbow),
                               (.rightWrist, .rightElbow)] {
            guard let w = try? body.recognizedPoint(wrist), let e = try? body.recognizedPoint(elbow),
                  w.confidence > 0.1, e.confidence > 0.1 else { continue }
            let wx = Float(w.location.x) * Float(width), wy = (1 - Float(w.location.y)) * Float(height)
            let ex = Float(e.location.x) * Float(width), ey = (1 - Float(e.location.y)) * Float(height)
            let forearm = min(max(((wx - ex) * (wx - ex) + (wy - ey) * (wy - ey)).squareRoot(), Float(px(110))), Float(px(260)))
            // The pose misplaces a wrist that is blurred or half hidden by about a hand's length,
            // so the hand is looked for a forearm around it.
            let cx = wx + (wx - ex) * 0.25, cy = wy + (wy - ey) * 0.25
            fill(cx - forearm, cy - forearm, cx + forearm, cy + forearm, round: true)
            let r = forearm * 0.8
            fill(ex - r, ey - r, ex + r, ey + r, round: true, hand: false)
        }
    }
    return any ? (region, limb) : nil
}

let HOLE: Float = 0.03     // squared colour distance under which a closed-in patch is the background seen through
let RING: Float = 0.05     // squared colour distance the body around such a patch keeps from it

/// Closed-in patches of background the models filled: inside the body near an arm, the colour of
/// the background, ringed by body of another colour, and not joined to the open background.
func closedIn(_ alpha: [Float], _ zone: [Bool], _ shape: [Float], _ near: [Float], _ colour: [[Float]],
              _ distant: [[Float]], _ distantTrust: [Float], _ reach: [[Float]], _ reachTrust: [Float]) -> [Int] {
    var open = [Bool](repeating: false, count: count), stack = [Int]()
    for at in 0..<count where near[at] <= 0 { open[at] = true; stack.append(at) }
    while let at = stack.popLast() {
        let x = at % width, y = at / width
        for (dx, dy) in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
            let nx = x + dx, ny = y + dy
            guard nx >= 0, nx < width, ny >= 0, ny < height else { continue }
            let next = ny * width + nx
            if !open[next], alpha[next] < 0.05, shape[next] < 0.5 { open[next] = true; stack.append(next) }
        }
    }
    var like = [Bool](repeating: false, count: count)
    for at in 0..<count where zone[at] && shape[at] >= 0.5 && alpha[at] >= 0.05 && distantTrust[at] >= WEIGHT {
        // The background's colour, or beyond it on the side away from the body: a blown-out sky
        // is whiter than the sky sampled beside the body.
        var d: Float = 0, along: Float = 0, span: Float = 0
        for channel in 0..<3 {
            let b = distant[channel][at] / distantTrust[at], v = colour[channel][at] - b
            d += v * v
            if reachTrust[at] >= WEIGHT { let fb = reach[channel][at] / reachTrust[at] - b; along += v * fb; span += fb * fb }
        }
        like[at] = d < HOLE || (span >= APART && along / span <= 0.05 && d < 6 * HOLE)
    }
    var seen = [Bool](repeating: false, count: count), found = [Int]()
    let least = px(3) * px(3), most = px(170) * px(170)
    for start in 0..<count where like[start] && !seen[start] {
        var patch = [start], joined = false, at = 0
        var inside = [Float](repeating: 0, count: 3), ring = inside, ringCount: Float = 0
        seen[start] = true
        while at < patch.count {
            let here = patch[at]; at += 1
            let x = here % width, y = here / width
            for channel in 0..<3 { inside[channel] += colour[channel][here] }
            for dy in -1...1 { for dx in -1...1 where dx != 0 || dy != 0 {
                let nx = x + dx, ny = y + dy
                guard nx >= 0, nx < width, ny >= 0, ny < height else { joined = true; continue }
                let next = ny * width + nx
                if like[next] { if !seen[next] { seen[next] = true; patch.append(next) } }
                else if open[next] { joined = true }
                else if alpha[next] >= 0.5 { for channel in 0..<3 { ring[channel] += colour[channel][next] }; ringCount += 1 }
            } }
        }
        guard !joined, patch.count >= least, patch.count <= most, ringCount > 0 else { continue }
        var apart: Float = 0
        for channel in 0..<3 { let v = inside[channel] / Float(patch.count) - ring[channel] / ringCount; apart += v * v }
        if apart >= RING { found += patch }
    }
    return found
}

var frames = 0, coarse = 0, blanks = 0, handed = 0, holes = 0
var pixels = [UInt8](repeating: 0, count: count * 4)
while let sample = output.copyNextSampleBuffer() {
    guard let picture = CMSampleBufferGetImageBuffer(sample) else { continue }
    frames += 1
    let handler = VNImageRequestHandler(cvPixelBuffer: picture, options: [:])
    let personRequest = VNGeneratePersonSegmentationRequest()
    personRequest.qualityLevel = .accurate
    personRequest.outputPixelFormat = kCVPixelFormatType_OneComponent8
    let subjectRequest = VNGenerateForegroundInstanceMaskRequest()
    try? handler.perform(people ? [personRequest, subjectRequest] : [subjectRequest])

    var person: [Float]? = people ? personRequest.results?.first.map { plane($0.pixelBuffer) } : nil
    var subject: [Float]? = nil
    if let found = subjectRequest.results?.first {
        let kept = people ? (person.flatMap { persons(found.instanceMask, $0) } ?? IndexSet()) : found.allInstances
        if !kept.isEmpty, let mask = try? found.generateScaledMaskForImage(forInstances: kept, from: handler) { subject = plane(mask) }
    }
    // One model alone is a coarser cut-out, and it is counted so the caller can say so.
    if subject == nil, let only = person { subject = only; coarse += 1 }
    if person == nil { person = subject }
    guard let shape = subject, let fine = person, shape.contains(where: { $0 > 0.5 }) else {
        out.write(Data(count: count * 4)); blanks += 1; continue
    }

    CVPixelBufferLockBaseAddress(picture, .readOnly)
    let base = CVPixelBufferGetBaseAddress(picture)!, stride = CVPixelBufferGetBytesPerRow(picture)
    var blue = [Float](repeating: 0, count: count), green = blue, red = blue
    for y in 0..<height {
        let row = base.advanced(by: y * stride).assumingMemoryBound(to: UInt8.self)
        for x in 0..<width {
            let at = y * width + x
            blue[at] = Float(row[x * 4]) / 255; green[at] = Float(row[x * 4 + 1]) / 255; red[at] = Float(row[x * 4 + 2]) / 255
        }
    }
    CVPixelBufferUnlockBaseAddress(picture, .readOnly)
    let colour = [blue, green, red]

    var either = [Float](repeating: 0, count: count), both = either
    vDSP_vmax(shape, 1, fine, 1, &either, 1, vDSP_Length(count))
    vDSP_vmin(shape, 1, fine, 1, &both, 1, vDSP_Length(count))
    let core = morph(shape, CORE, grow: false)
    let near = morph(shape, REACH, grow: true)
    let sure = morph(both, SURE_IN, grow: false)
    let (body, bodyTrust) = carried(colour, sure)
    let (part, partTrust) = carried(colour, morph(both, px(3), grow: false), partTent)
    var alpha = [Float](repeating: 0, count: count)
    let zones = fingers ? handRegions(handler) : nil
    let hands = zones?.hand
    if hands != nil { handed += 1 }
    // Where the fine shape loses the limb for a frame there is no sure body at all: the inside
    // of the subject shape alone stands in for it.
    var deep = sure
    vDSP_vmax(sure, 1, core, 1, &deep, 1, vDSP_Length(count))
    let (reach, reachTrust) = zones != nil ? carried(colour, deep, farTent) : (body, bodyTrust)
    var own = [[Float]](repeating: [Float](repeating: 0, count: count), count: 3), owned = [Bool](repeating: false, count: count)

    // Colour only arbitrates where the two shapes disagree: a gap one of them fills, a hole one of
    // them leaves, haze one of them draws. Where both say body it is body, whatever its colour:
    // a white sock against a bright road must not be carved for looking like the background.
    // Two passes: what the first one carves joins the known background, so the second reaches
    // into gaps that are too deep to see from outside.
    var outside = morph(either, SURE_OUT, grow: true).map { 1 - $0 }
    // A gap the body closes (between two fingers, inside a bent arm) has no background beside it:
    // there the background's colour comes from further away.
    let (distant, distantTrust) = carried(colour, outside, farTent)
    for _ in 0..<2 {
        let (back, backTrust) = carried(colour, outside)
        for at in 0..<count {
            if near[at] <= 0 { alpha[at] = 0; continue }
            let detail = min(fine[at], near[at])
            var value = detail
            let hand = hands?[at] ?? false
            var free = false
            if hand || abs(fine[at] - shape[at]) >= DISAGREE {
                value = max(detail, shape[at])
                let beside = backTrust[at] >= WEIGHT
                let known = bodyTrust[at] >= WEIGHT || partTrust[at] >= WEIGHT
                if known || (hand && reachTrust[at] >= WEIGHT), beside || distantTrust[at] >= WEIGHT {
                    // A body is not one colour: the pixel is compared with the body's colour over a
                    // wide area and with the part right beside it (a sock, a cuff), and the nearer
                    // of the two counts.
                    var toBack: Float = 0, toBody = Float.greatestFiniteMagnitude, apart: Float = 0
                    var b = [Float](repeating: 0, count: 3), f = b
                    for channel in 0..<3 {
                        b[channel] = beside ? back[channel][at] / backTrust[at] : distant[channel][at] / distantTrust[at]
                        let d = colour[channel][at] - b[channel]
                        toBack += d * d
                    }
                    for (planes, trust) in (known ? [(body, bodyTrust), (part, partTrust)] : [(reach, reachTrust)]) where trust[at] >= WEIGHT {
                        var distance: Float = 0, gap: Float = 0
                        for channel in 0..<3 {
                            let f = planes[channel][at] / trust[at]
                            distance += (colour[channel][at] - f) * (colour[channel][at] - f)
                            gap += (f - b[channel]) * (f - b[channel])
                        }
                        if distance < toBody {
                            toBody = distance; apart = gap
                            for channel in 0..<3 { f[channel] = planes[channel][at] / trust[at] }
                        }
                    }
                    if hand {
                        if apart >= APART {
                            // A blurred finger is part finger and part background: how far the pixel
                            // sits from the background's colour toward the body's is how much of it
                            // is body, and it is drawn in the body's colour.
                            var along: Float = 0
                            for channel in 0..<3 { along += (colour[channel][at] - b[channel]) * (f[channel] - b[channel]) }
                            let cover = min(max(along / apart, 0), 1)
                            // A colour carried from far away is a rough one: with it only what is
                            // clearly the background goes, and the pixel keeps its own colour.
                            value = min(value, known ? min(max((cover - 0.2) / 0.6, 0), 1) : min(max((cover - 0.1) / 0.25, 0), 1))
                            free = true
                            if known || value < 0.98 {
                                // The pixel without the background's share of it; too little body
                                // to divide by, and it takes the body's colour.
                                for channel in 0..<3 {
                                    let drawn = cover >= 0.3 ? (colour[channel][at] - (1 - cover) * b[channel]) / cover : f[channel]
                                    own[channel][at] = min(max(drawn, 0), 1)
                                }
                                owned[at] = true
                            }
                        }
                    } else if shape[at] >= 0.5 {
                        // Inside the subject shape the fine shape is believed only where the pixel
                        // has the background's own colour: sky between two fingers goes, a sock
                        // that merely resembles a bright road stays.
                        let kept = min(max((toBack - SAME) / SAME, 0), 1)
                        value = detail + (value - detail) * kept
                    } else if apart >= APART {
                        let byColour = toBack / max(toBack + toBody, 1e-6)
                        value = min(value, min(max((byColour - 0.35) / 0.3, 0), 1))
                    }
                }
            }
            alpha[at] = free ? value : max(value, core[at])
        }
        for at in 0..<count where alpha[at] < 0.05 && near[at] > 0 { outside[at] = 1 }
    }

    if let zone = zones?.limb {
        let patch = closedIn(alpha, zone, shape, near, colour, distant, distantTrust, reach, reachTrust)
        for at in patch { alpha[at] = 0 }
        if !patch.isEmpty { holes += 1 }
    }
    // The outline is pulled in by a pixel and softened by under one; the pixels along it take the
    // colour of the body right beside them, because each is a mix of the body and the old background.
    // A pixel a hand region already drew keeps the colour it was given there.
    alpha = morph(alpha, CHOKE, grow: false)
    alpha = blur(alpha, softTent)
    let inner = morph(alpha, 2, grow: false)
    let (beside, besideTrust) = carried(colour, inner.map { $0 >= 0.98 ? 1 : 0 }, rimTent)
    for at in 0..<count {
        let mixed = !owned[at] && inner[at] < 0.98 && besideTrust[at] >= WEIGHT
        for channel in 0..<3 {
            let value = owned[at] ? own[channel][at] : mixed ? beside[channel][at] / besideTrust[at] : colour[channel][at]
            pixels[at * 4 + channel] = UInt8(min(max(value * 255, 0), 255).rounded())
        }
        pixels[at * 4 + 3] = UInt8((alpha[at] * 255).rounded())
    }
    out.write(Data(pixels))
}
FileHandle.standardError.write("\(frames) frames \(width)x\(height), \(coarse) from one model alone, \(blanks) blank, hands found in \(handed), closed-in patches opened in \(holes)\n".data(using: .utf8)!)
