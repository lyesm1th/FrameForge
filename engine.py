import json, re, subprocess, http.client, os
from pathlib import Path
ROOT=Path(__file__).resolve().parent
import shutil
BIN=Path(os.getenv('FRAMEFORGE_BIN') or (Path(shutil.which('ffmpeg')).parent if shutil.which('ffmpeg') else next(ROOT.parents[1].glob('ffmpeg*/ffmpeg*/bin'),ROOT/'bin')))
DATA=ROOT/'studio_data'
DATA.mkdir(exist_ok=True)
def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(path)
def read(path):
    return json.loads(path.read_text(encoding='utf8'))
def run(folder,*args,probe=False):
    exe=BIN/('ffprobe.exe' if probe else 'ffmpeg.exe')
    with (folder/'media.log').open('ab') as log:
        return subprocess.run([exe,'-v','error',*args],cwd=folder,stderr=log,stdout=subprocess.PIPE,stdin=subprocess.DEVNULL,check=True,timeout=1800,creationflags=subprocess.CREATE_NO_WINDOW).stdout
safe=['-protocol_whitelist','file','-f','mov']
def inspect(folder,path):
    data=json.loads(run(folder,*safe,'-show_format','-show_streams','-of','json',path,probe=True))
    v=next(s for s in data['streams'] if s['codec_type']=='video' and not s['disposition']['attached_pic'])
    duration=float(data['format']['duration'])
    if not 1<=duration<=900 or not 0<v['width']*v['height']<=9000000: raise ValueError()
    return duration,any(s['codec_type']=='audio' for s in data['streams'])
def analyze(folder,ids,status):
    import numpy as np
    model=None
    sources=[]
    for i,key in enumerate(ids):
        path=DATA/(key+'.media')
        duration,audio=inspect(folder,path)
        cache=path.with_suffix('.small.uk.json')
        status(8+int(i*48/len(ids)),f'Мовлення · {i+1} з {len(ids)}')
        if cache.exists(): segments=read(cache)
        elif audio:
            from faster_whisper import WhisperModel
            model=model or WhisperModel('small',device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
            pcm=run(folder,*safe,'-i',path,'-t',str(duration),'-ac','1','-ar','16000','-f','s16le','-')
            stream,_=model.transcribe(np.frombuffer(pcm,dtype='<i2').astype('float32')/32768,language='uk',beam_size=3,vad_filter=True)
            segments=[[round(s.start,3),min(duration,round(s.end,3)),s.text.strip()] for s in stream if s.end>s.start and s.start<duration]
            save(cache,segments)
        else: segments=[]
        sources.append(dict(file=key,duration=duration,audio=audio,segments=segments))
    save(folder/'sources.json',sources)
    return sources
def rank(rows,opts):
    words=lambda s:set(w[:5] for w in re.findall(r'\w{4,}',s.lower()))
    scores=[len(words(r[3])&words(opts['task'])) for r in rows]
    from connections import choose
    prompt='Rank relevant clips for this task. Return JSON {"ids":[integer indices]} only. Task '+opts['task']+'\n'+'\n'.join(f'{i} {r[3]}' for i,r in enumerate(rows))[:4000]
    valid,mode=choose(prompt,opts,len(rows)) if any(r[3] for r in rows) else ([], 'Візуальний відбір')
    for k,i in enumerate(valid):scores[i]+=10/(1+k)
    return scores,mode
def plan(folder,sources,opts):
    rows=[]
    pace=opts['style']['pace']
    unit={'slow':7,'normal':5,'fast':3}[pace]
    for i,s in enumerate(sources):
        from visual import inserts
        pieces=inserts(s,unit)
        rows.extend([i,a,b,t] for a,b,t in pieces if b-a>.25)
    scores,mode=rank(rows,opts)
    for i,(f,a,b,t) in enumerate(rows):
        visual=sources[f]['visual']
        q=visual['quality'][int(2*a):int(2*b)]
        scores[i]+=min(1,sum(q)/max(len(q),1)/60)*.3
        if not t and sources[f]['segments']:scores[i]-=.5
        for shot in visual['shots']:
            if a<=shot['keyframe']<b and 'objects' in shot:
                scores[i]+=sum(x.casefold() in opts['task'].casefold() for x in shot['objects'])
        scores[i]+=.2*any(abs(a-c)<.5 for c in visual['cuts'])
        scores[i]-=.08*abs(unit-(b-a))
    selected=[]
    seen=set()
    remaining=opts['seconds']
    for i in sorted(range(len(rows)),key=lambda j:-scores[j]):
        f,a,b,t=rows[i]
        key=(sources[f]['file'],a,b)
        if key in seen:continue
        seen.add(key)
        if b-a<=remaining and len(selected)<48:
            selected.append(rows[i])
            remaining-=b-a
    if not selected:
        f,a,b,t=rows[0]
        selected=[[f,a,min(b,a+remaining),t]]
    data=dict(clips=sorted(selected),mode=mode,settings={k:opts[k] for k in ('task','seconds','shape','subs','model','style','brand')})
    save(folder/'plan.json',data)
    return data
