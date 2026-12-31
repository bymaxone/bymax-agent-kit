#!/usr/bin/env python3
"""Narrate reviewed sections with ElevenLabs, keeping a paid response before processing it.

Layer: plugin helper script of /bymax-video:voice. plan is offline. status reads
only the selected voice. render buys only under a matching approval in video-ledger.
Input JSON: voice_id, model_id, sections (display strings), and optionally voice_settings,
pronunciation (display -> speech), dictionaries (pronunciation_dictionary_id, version_id and
the terms that call for it), dictionary_language and take. The reply cache is created private.

Usage: video-eleven.py plan <job.json> --work <folder>
       video-eleven.py status <job.json> --work <folder>
       video-eleven.py render <job.json> --work <folder> --approval <ledger line> --out <new folder>
                               [--checked <section key>]
Exit status: 0 on success, 1 on a failure or a voice not ready, 2 on wrong arguments.
"""
import argparse
import base64
import getpass
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request


def sibling(name):
    """Load a helper of this folder whose file name has a hyphen."""
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name+'.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ledger = sibling('video-ledger')
timing = sibling('video-words')
MODELS = ('eleven_v4', 'eleven_multilingual_v2')
# A category outside this list may need a training check this script does not know.
VOICES = ('generated', 'cloned', 'premade', 'professional', 'famous', 'high_quality')
LINE = 38  # characters a subtitle line holds
# Portuguese words a line should not end on; it weighs a break and never forbids one.
WEAK = set('o a e as os pra um uma de da do das dos que com em pro no na ao se'.split())
SERVICE = 'one.bymax.video.elevenlabs'


def write(path, data):
    """Replace a JSON file whole, so an interruption never leaves half a paid reply."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False).encode())
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)


def digest(data):
    """One fixed-width name for a job or a request, with every field kept apart."""
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def secret():
    """The API key from the macOS Keychain, else from the environment; never printed."""
    value = ''
    if sys.platform == 'darwin':
        found = subprocess.run(['/usr/bin/security','find-generic-password','-s',SERVICE,
                                '-a',getpass.getuser(),'-w'], capture_output=True, text=True)
        value = found.stdout.strip() if found.returncode == 0 else ''
    value = value or os.getenv('ELEVENLABS_API_KEY','').strip()
    if not value:
        raise ValueError('ElevenLabs credential unavailable')
    if not re.fullmatch('[!-~]+',value):
        # http.client quotes a header it refuses, which would print the key.
        raise ValueError('The ElevenLabs credential holds a character no key has')
    return value


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects, so the key never travels to another address."""

    def redirect_request(self, *args, **kwargs):
        """Stop instead of following."""
        raise ValueError('API redirect refused')


def api(path, data=None):
    """One request: the parsed reply, its character cost and its request id."""
    req = urllib.request.Request('https://api.elevenlabs.io/v1/'+path,
        data=None if data is None else json.dumps(data, ensure_ascii=False).encode(),
        headers={'xi-api-key':secret(),'Content-Type':'application/json'})
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=120) as r:
            return json.load(r), r.headers.get('character-cost'), r.headers.get('request-id')
    except urllib.error.HTTPError as exc:
        raise ValueError(f'ElevenLabs HTTP {exc.code}. Check permissions, model and usage.') from None


def status(job):
    """Whether the voice can read on the job's model; only a professional clone is trained per model."""
    voice, _, _ = api('voices/'+job['voice_id'])
    if voice.get('voice_id') != job['voice_id'] or voice.get('category') not in VOICES:
        raise ValueError('Unexpected voice or category')
    model = job['model_id']
    state = ((voice.get('fine_tuning') or {}).get('state') or {}).get(model)
    ready = voice['category']!='professional' or state=='fine_tuned'
    print(json.dumps(dict(name=voice['name'], model=model, state=state, ready=ready),ensure_ascii=False))
    return ready


def speak(text, mapping):
    """The text as it is said: whole words of the mapping replaced by their spoken form."""
    if not mapping:
        return text
    if not all(k.strip() and v.strip() for k,v in mapping.items()):
        raise ValueError('Empty pronunciation')
    pattern = '|'.join(re.escape(k) for k in sorted(mapping,key=len,reverse=True))
    return re.sub(r'(?<!\w)(?:'+pattern+r')(?!\w)',lambda m:mapping[m[0]],text)


def prepare(job):
    """Validate a job and return its requests by cache key, with the order of the sections."""
    if not re.fullmatch('[a-zA-Z0-9]{20}',job['voice_id']) or job['model_id'] not in MODELS:
        raise ValueError('Unsupported voice ID or model')
    sections = job['sections']
    if not isinstance(sections,list) or not sections:
        raise ValueError('Missing sections')
    settings = job.get('voice_settings',{})
    if job['model_id']=='eleven_v4' and 'speed' in settings:
        raise ValueError('speed is not supported here with eleven_v4: change the pace in the mix')
    rules=job.get('dictionaries',[])
    if not isinstance(rules,list) or len(rules)>3:
        raise ValueError('Use up to three versioned pronunciation dictionaries')
    for rule in rules:
        if (not isinstance(rule,dict) or not all(isinstance(rule.get(k),str) and
                re.fullmatch('[A-Za-z0-9_-]{1,128}',rule[k]) for k in ('pronunciation_dictionary_id','version_id'))
                or not isinstance(rule.get('terms'),list) or not rule['terms']
                or not all(isinstance(t,str) and t.strip() for t in rule['terms'])):
            raise ValueError('A dictionary needs an ID, a version and exact terms')
    calls = {}
    sequence = []
    for original in sections:
        text = speak(original.strip(),job.get('pronunciation',{}))
        if not 1 <= len(text) <= 5000:
            raise ValueError('Use 1 to 5000 characters per section')
        body = dict(text=text, model_id=job['model_id'])
        if settings:
            body['voice_settings'] = settings
        locators=[]
        for rule in rules:
            if any(re.search(r'(?<!\w)'+re.escape(t)+r'(?!\w)',text) for t in rule['terms']):
                locators.append({k:rule[k] for k in ('pronunciation_dictionary_id','version_id')})
        if locators:
            if job['model_id']!='eleven_v4':
                raise ValueError('Pronunciation dictionaries are supported here with eleven_v4 only')
            body['pronunciation_dictionary_locators']=locators
            if job.get('dictionary_language'):
                if not re.fullmatch('[a-z]{2}',job['dictionary_language']):
                    raise ValueError('Expected an ISO 639-1 language')
                body['language_code']=job['dictionary_language']
        key = digest([job['voice_id'],body,'mp3_44100_128',job.get('take',1)])
        calls[key] = body
        sequence.append(key)
    return calls, sequence


def unsettled(lines, pending):
    """Missing sections with an earlier charge on any approval: paid or not."""
    return sorted({item['task'] for line in lines for item in line['spends']} & set(pending))


def fetch(job, folder, line_id, book, checked=()):
    """Print the plan; with an approval line, buy the missing sections."""
    calls, seq = prepare(job)
    pending = {k:b for k,b in calls.items() if not (folder/(k+'.json')).exists()}
    estimate = sum(len(b['text']) for b in pending.values())
    purpose = 'tts:'+digest(job)
    lines = ledger.load(book)
    doubtful = [k for k in unsettled(lines,pending) if k not in checked]
    print(json.dumps(dict(purpose=purpose,estimated_credits=estimate,new_calls=len(pending),
                          reused=sum(k not in pending for k in seq),unsettled=doubtful)))
    if line_id is None:
        return
    if not pending:
        return seq
    line = next((l for l in lines if l['id']==line_id),None)
    if not line or (line['tool'],line['purpose'],line['unit']) != ('elevenlabs',purpose,'credits'):
        raise ValueError('Missing approval for this voice, script and settings')
    if doubtful:
        raise ValueError('Uncertain earlier charge. Read the account history, then pass --checked '
                         +' --checked '.join(doubtful))
    if not line['answer'].strip() or not math.isfinite(line['estimate']) or ledger.spent(line)+estimate>line['estimate']:
        raise ValueError('Insufficient approved credits')
    if not status(job):
        raise ValueError('Voice still unavailable on the requested model')
    for k,body in pending.items():
        buy(job,k,body,folder,lines,line,book)
    return seq


def buy(job, key, body, folder, lines, line, book):
    """Reserve the spend, make one call, and cache its reply before anything else can fail."""
    cap = len(body['text'])
    ledger.spend(lines,line['id'],cap,key,True)
    spend = line['spends'][-1]
    spend['billing']='reserved'
    write(book,lines)
    data,cost,rid = api('text-to-speech/'+job['voice_id']+
                        '/with-timestamps?output_format=mp3_44100_128', body)
    write(folder/(key+'.json'),dict(request_id=rid, cost=cost, response=data))
    spend.update(failed=False,request_id=rid,billing='estimated')
    if cost is not None:
        actual=float(cost)
        if not math.isfinite(actual) or actual<0:
            raise ValueError('Invalid cost, check history')
        spend.update(actual=actual,billing='reported')
    write(book,lines)
    if spend['actual']>cap:
        raise ValueError('Provider charged above estimate. Stopping.')


def stamp(t):
    """Seconds as an SRT time."""
    s,ms = divmod(round(t*1000),1000)
    m,s = divmod(s,60)
    h,m = divmod(m,60)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'


def balanced(tokens):
    """The tokens on one line or on two even ones, or None when they do not fit; a lone token always does."""
    full=' '.join(tokens)
    if len(full)<=LINE or len(tokens)==1:
        return full
    options=[]
    for cut in range(1,len(tokens)):
        a,b=' '.join(tokens[:cut]),' '.join(tokens[cut:])
        if max(len(a),len(b))<=LINE:
            options.append((abs(len(a)-len(b))+(20 if tokens[cut-1].lower() in WEAK else 0),a+'\n'+b))
    return min(options)[1] if options else None


def subtitles(words):
    """Balance two-line captions across each continuous phrase, preserving word times."""
    n=len(words)
    best=[float('inf')]*n+[0]
    choices={}
    for i in reversed(range(n)):
        tokens=[]
        for j in range(i,n):
            if j>i and words[j]['start']-words[j-1]['end']>.55:
                break
            tokens.append(words[j]['said'])
            duration=words[j]['end']-words[i]['start']
            if j>i and (duration>5.5 or len(' '.join(tokens))>68):
                break
            lines=balanced(tokens)
            if lines is None:
                continue
            score=best[j+1]+3+abs(2.7-duration)
            if duration<.82:
                score+=70
            if j+1<n and words[j+1]['start']-words[j]['end']<.55:
                if tokens[-1].lower() in WEAK:
                    score+=12
                if not words[j].get('stop'):
                    score+=1 if tokens[-1].endswith(',') else 4
            score+=sum(4 for w in words[i:j] if w.get('stop'))
            if score<best[i]:
                best[i]=score
                choices[i]=(j,lines)
    blocks=[]
    i=0
    while i<n:
        j,lines=choices[i]
        blocks.append(f"{len(blocks)+1}\n{stamp(words[i]['start'])} --> {stamp(words[j]['end'])}\n"+lines)
        i=j+1
    return '\n\n'.join(blocks)+'\n'


def aligned(original, substitutions, a, duration, offset):
    """Map replacement phrases back to their original spelling and exact time interval."""
    speech = ''.join(a['characters'])
    starts, ends = a['character_start_times_seconds'],a['character_end_times_seconds']
    if (len(speech)!=len(starts) or len(starts)!=len(ends) or
            speech.strip()!=speak(original.strip(),substitutions)):
        raise ValueError('Alignment does not match the requested text')
    raw=[]
    pos=len(speech)-len(speech.lstrip())
    pattern='|'.join(re.escape(k) for k in sorted(substitutions,key=len,reverse=True))
    parser=r'(?<!\w)('+pattern+r')(?!\w)|\s+|.' if pattern else r'\s+|.'
    times=[]
    for match in re.finditer(parser,original.strip()):
        text=match[0]
        span=len(substitutions.get(text,text)) if match.lastindex else len(text)
        lo,hi=starts[pos],ends[pos+span-1]
        if not (0<=lo<=hi<=duration+.35):
            raise ValueError('Alignment outside audio')
        times.extend([(lo+(hi-lo)*i/len(text),lo+(hi-lo)*(i+1)/len(text)) for i in range(len(text))])
        pos+=span
    for match in re.finditer(r'\S+',original.strip()):
        start,end=times[match.start()][0],min(duration,times[match.end()-1][1])
        if end<=start and not re.search(r'\w',match[0]):
            continue  # a dash standing alone is not spoken and has no time of its own
        if end<=start or (raw and start<raw[-1]['end']-.01):
            raise ValueError('Misordered word timing')
        raw.append(dict(raw=match[0],start=start,end=end))
    return timing.finish(raw,{},offset)


def ff(*args,source=None):
    """Run ffmpeg, raising on failure."""
    return subprocess.run(['ffmpeg','-hide_banner','-nostdin','-nostats',*args],input=source,
                          capture_output=True,check=True)


def export(job,seq,folder,out):
    """Export only to a fresh version. Keep the cached response on every processing failure."""
    rate=48000
    wavfmt=['-f','s16le','-ar',str(rate),'-ac','1']
    out.parent.mkdir(parents=True,exist_ok=True)
    words,track,report=[],bytearray(),[]
    for i,k in enumerate(seq):
        rec=json.loads((folder/(k+'.json')).read_text())
        data=rec['response']
        audio=base64.b64decode(data['audio_base64'],validate=True)
        pcm=ff('-f','mp3','-i','pipe:0',*wavfmt,'pipe:1',source=audio).stdout
        start=len(track)/(2*rate)
        duration=len(pcm)/(2*rate)
        section=aligned(job['sections'][i],job.get('pronunciation',{}),data['alignment'],duration,start)
        if not section or abs(section[-1]['end']-start-duration)>1.5:
            raise ValueError('Check final word and duration')
        words.extend(section)
        track.extend(pcm)
        if i+1<len(seq):
            track.extend(bytes(round(rate*.35)*2))
        report.append(dict(index=i+1,key=k,start=start,seconds=duration,request=rec['request_id']))
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        target=Path(tmp)/'version'
        target.mkdir()
        wav=target/'voz.wav'
        ff(*wavfmt,'-i','pipe:0','-c:a','pcm_s24le',str(wav),source=track)
        log=ff('-i',str(wav),'-af','silencedetect=n=-45dB:d=1.2,ebur128=peak=true','-f','null','-').stderr.decode()
        lufs=float(re.findall(r'I:\s+(-?[\d.]+) LUFS',log)[-1])
        peak=float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS',log)[-1])
        pauses=[float(v) for v in re.findall(r'silence_duration: ([\d.]+)',log)]
        warnings=[]
        if peak>=-.1 or not -30<=lufs<=-12:
            warnings.append('Review loudness or peak')
        if pauses:
            warnings.append('Review pauses above 1.2 s')
        if max((b['start']-a['end'] for a,b in zip(words,words[1:])),default=0)>1.5:
            warnings.append('Check word gaps')
        if any(len(w['said'])>LINE for w in words):
            warnings.append('Check long subtitle tokens')
        report_data=dict(job=digest(job),voice_id=job['voice_id'],model=job['model_id'],
                         seconds=len(track)/(2*rate), lufs=lufs,peak_dbtp=peak,
                         pauses=pauses,warnings=warnings,sections=report)
        write(target/'words.json',words)
        write(target/'qa.json',report_data)
        (target/'aula.srt').write_text(subtitles(words),encoding='utf-8')
        target.rename(out)
        print(json.dumps(dict(seconds=report_data['seconds'],lufs=lufs,peak=peak,warnings=warnings)))


def main():
    """Parse the action and hold the work folder's lock while money can be spent."""
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['plan','status','render'])
    p.add_argument('job',type=Path)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--approval',type=int)
    p.add_argument('--out',type=Path)
    p.add_argument('--checked',action='append',default=[],help='section whose earlier charge was looked up')
    args=p.parse_args()
    job=json.loads(args.job.read_text(encoding='utf-8'))
    prepare(job)
    cache=args.work/'cache'
    book=args.work/'ledger.json'
    if args.action=='status':
        return 0 if status(job) else 1
    if args.action=='plan':
        fetch(job,cache,None,book)
        return 0
    if not args.out or args.out.exists() or args.approval is None:
        p.error('Use --out with a new version and --approval ID')
    cache.mkdir(mode=0o700,parents=True,exist_ok=True)
    lock=args.work/'.eleven.lock'
    lock.mkdir()
    try:
        seq=fetch(job,cache,args.approval,book,args.checked)
        export(job,seq,cache,args.out)
    finally:
        lock.rmdir()
    return 0


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, IndexError, TypeError, subprocess.SubprocessError) as error:
        sys.exit('Check ledger and cache before retrying. '+str(error))

