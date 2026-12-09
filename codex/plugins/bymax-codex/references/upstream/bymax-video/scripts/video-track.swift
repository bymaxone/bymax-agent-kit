// Layer: plugin helper of /bymax-video:generate, run by video-cutout.py `track` on macOS.
// Reads a video and prints, per sampled frame, the body joints, the face box and the index fingertips
// Apple's Vision framework finds. Coordinates are 0..1 from the top-left of the upright picture.
import AVFoundation
import Foundation
import Vision

let args = CommandLine.arguments
guard args.count >= 2 else { FileHandle.standardError.write("usage: video-track.swift <video> [fps]\n".data(using: .utf8)!); exit(2) }
let url = URL(fileURLWithPath: args[1])
let rate = args.count > 2 ? Double(args[2]) ?? 10 : 10
guard rate.isFinite, rate > 0 else { FileHandle.standardError.write("the sampling rate is a number above zero\n".data(using: .utf8)!); exit(2) }
let asset = AVURLAsset(url: url)
let sem = DispatchSemaphore(value: 0)
var track: AVAssetTrack?
var duration = 0.0
var size = CGSize.zero
var transform = CGAffineTransform.identity
Task {
    track = try? await asset.loadTracks(withMediaType: .video).first
    duration = (try? await asset.load(.duration).seconds) ?? 0
    if let t = track {
        size = (try? await t.load(.naturalSize)) ?? .zero
        transform = (try? await t.load(.preferredTransform)) ?? .identity
    }
    sem.signal()
}
sem.wait()
guard track != nil, duration > 0 else { FileHandle.standardError.write("no video track\n".data(using: .utf8)!); exit(2) }
let upright = size.applying(transform)
let generator = AVAssetImageGenerator(asset: asset)
generator.appliesPreferredTrackTransform = true
generator.requestedTimeToleranceBefore = .zero
generator.requestedTimeToleranceAfter = .zero
generator.maximumSize = CGSize(width: 720, height: 1280)

func r(_ v: CGFloat) -> Double { (Double(v) * 10000).rounded() / 10000 }
var frames: [[String: Any]] = []
var t = 0.0
while t < duration {
    let time = CMTime(seconds: t, preferredTimescale: 600)
    guard let image = try? generator.copyCGImage(at: time, actualTime: nil) else { t += 1 / rate; continue }
    let body = VNDetectHumanBodyPoseRequest()
    let face = VNDetectFaceRectanglesRequest()
    let hand = VNDetectHumanHandPoseRequest()
    hand.maximumHandCount = 2
    try? VNImageRequestHandler(cgImage: image, options: [:]).perform([body, face, hand])
    var frame: [String: Any] = ["t": (t * 1000).rounded() / 1000]
    if let person = body.results?.first, let points = try? person.recognizedPoints(.all) {
        var joints: [String: [Double]] = [:]
        for (name, point) in points where point.confidence > 0.2 {
            joints[name.rawValue.rawValue] = [r(point.location.x), r(1 - point.location.y), r(CGFloat(point.confidence))]
        }
        frame["joints"] = joints
    }
    if let box = face.results?.first?.boundingBox {
        frame["face"] = [r(box.minX), r(1 - box.maxY), r(box.width), r(box.height)]
    }
    var tips: [[Double]] = []
    for found in hand.results ?? [] {
        if let tip = try? found.recognizedPoint(.indexTip), tip.confidence > 0.3 {
            tips.append([r(tip.location.x), r(1 - tip.location.y)])
        }
    }
    if !tips.isEmpty { frame["index_tips"] = tips }
    frames.append(frame)
    t += 1 / rate
}
let out: [String: Any] = ["source": url.lastPathComponent, "fps": rate, "duration": duration,
                          "width": abs(upright.width), "height": abs(upright.height), "frames": frames]
let data = try JSONSerialization.data(withJSONObject: out, options: [.sortedKeys])
FileHandle.standardOutput.write(data)
