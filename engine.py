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
def inspect(folder,path,geometry=None):
    data=json.loads(run(folder,*safe,'-show_format','-show_streams','-of','json',path,probe=True))
    v=next(s for s in data['streams'] if s['codec_type']=='video' and not s['disposition']['attached_pic'])
    duration=float(data['format']['duration'])
    if not 1<=duration<=900 or not 0<v['width']*v['height']<=9000000: raise ValueError()
    if geometry is not None:
        ratio=v['width']/v['height']
        sar=v.get('sample_aspect_ratio','1:1')
        if re.fullmatch(r'[1-9]\d*:[1-9]\d*',sar):
            x,y=map(int,sar.split(':'))
            ratio*=x/y
        if any(abs(s.get('rotation',0))%180==90 for s in v.get('side_data_list',[])):ratio=1/ratio
        geometry.update(short=min(v['width'],v['height']),ratio=round(ratio,6),track=any(i['codec_type']=='subtitle' for i in data['streams']))
    return duration,any(s['codec_type']=='audio' for s in data['streams'])
def analyze(folder,ids,status,language='uk',broll=False):
    if language not in ('uk','pl','en'):raise ValueError()
    import numpy as np
    model=None
    sources=[]
    for i,key in enumerate(ids):
        path=DATA/(key+'.media')
        geometry={}
        duration,audio=inspect(folder,path,geometry)
        cache=path.with_suffix('.small.'+language+'.words.json')
        words=[]
        status(8+int(i*48/len(ids)),f'Мовлення · {i+1} з {len(ids)}')
        if broll and i==len(ids)-1:segments=[]
        elif cache.exists():
            cached=read(cache)
            segments,words=cached['segments'],cached['words']
        elif audio:
            from faster_whisper import WhisperModel
            model=model or WhisperModel('small',device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
            pcm=run(folder,*safe,'-i',path,'-t',str(duration),'-ac','1','-ar','16000','-f','s16le','-')
            stream,_=model.transcribe(np.frombuffer(pcm,dtype='<i2').astype('float32')/32768,language=language,beam_size=3,vad_filter=True,word_timestamps=True,hotwords='WIŚNIOWSKI, Польські Брами, CRM-система' if language=='uk' else None)
            stream=list(stream)
            words=[[round(w.start,3),round(min(w.end,duration),3),w.word.strip()] for s in stream for w in (s.words or []) if 0<=w.start<min(duration,w.end) and w.word.strip()]
            segments=[[round(s.start,3),min(duration,round(s.end,3)),s.text.strip()] for s in stream if s.end>s.start and s.start<duration]
            save(cache,dict(segments=segments,words=words))
        else: segments=[]
        from speech import normalize
        words,changes=normalize(words,language)
        sources.append(dict(corrections=changes,file=key,geometry=geometry,duration=duration,audio=audio,segments=segments,words=words,language=language))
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
    from profiles import graphics,preset,EXTRA
    from director import purpose
    goal=opts.get('kind') or purpose(opts['task'])
    profile=preset(goal)
    unit=max(2,{'slow':7,'normal':5,'fast':3}[pace]+profile['pace'])
    from visual import inserts
    from director import phrases,direct,layers,purpose,frames_for_captions
    for i,s in enumerate(sources):
        if opts.get('broll') and i==len(sources)-1:continue
        pieces=phrases(s) or inserts(s,unit)
        rows.extend([i,a,b,t] for a,b,t in pieces if b-a>.25)
    from autopilot import choose_plan,auto_broll,story,visual_mode,short_rows,music_requested
    opts={**opts,'visualMontage':visual_mode(sources,opts)}
    from beat_sync import selection
    rhythm=selection(folder,opts)
    if rhythm:opts['beatGrid']=rhythm;opts['beatTarget']=min(opts['seconds'],rhythm['end']-rhythm['start'])
    if opts['visualMontage']:
        whole=short_rows(sources,opts)
        if whole:rows=whole
        if opts.get('burned','auto') in ('auto','unknown','off'):
            opts['subs']=False;opts['burned']='off'
    analysis=read(folder/'material-analysis.json') if (folder/'material-analysis.json').exists() else None
    scores,mode,ranked,actions=choose_plan(rows,opts,analysis)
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
    from montage_map import ordered,annotate
    selected=ordered(rows,scores,sources,opts) if opts.get('mapOrder') else rows if opts['visualMontage'] and len(rows)<=6 else direct(rows,scores,sources,opts,unit)
    from beat_sync import prepare as sync_music
    selected,beat_plan=sync_music(folder,selected,sources,opts)
    overlays=[] if opts.get('mapOrder') else auto_broll(selected,sources,opts,unit,layers(selected,sources,opts,unit))
    from speech import readable
    cues=readable(frames_for_captions(selected,sources,opts.get('protected',[]))) if opts['subs'] else []
    data=dict(clips=selected,mode=mode,goal=goal,profile=profile,beat=unit,burned=opts.get('burned','unknown'),protected=opts.get('protected',[]),schema=5,overlays=overlays,cues=cues,
              cleanup=opts.get('cleanup',False),steady=opts.get('steady',False),grade=opts.get('grade',False),
              language=opts.get('language','uk'),settings={k:opts[k] for k in ('task','seconds','shape','subs','model','style','brand')})
    from effects import prepare
    data['fx']=prepare(opts,sources,selected) if opts.get('fx')!='auto' else {'kind':'none'}
    if opts.get('sceneMap') and any(x['effect']!='auto' or x['prompt'] for x in opts['sceneMap']):data['fx']={'kind':'none'}
    data['auto_story']=story(selected,rows,scores,ranked,actions,sources,opts,overlays)
    annotate(data,opts,sources)
    data['autonomous']=opts.get('fx')=='auto' or bool(opts.get('sceneMap'))
    data['visual_montage']=opts['visualMontage']
    data['music_mode']=music_requested(opts) or bool(opts.get('track'))
    if beat_plan:data['beat_plan']=beat_plan
    data['coverage_required']=sorted(set(c[0] for c in selected)) if opts.get('mapOrder') else sorted(c[0] for c in rows) if opts['visualMontage'] else []
    data['material']=analysis or {'sources':[],'reference':None}
    data['selected_sources']=sorted({c[0] for c in selected}|{x['source'] for x in overlays})
    data['settings']['style']={**EXTRA,**opts['style']}
    data['graphics']=graphics(data)
    from quality import validate
    data['preflight']=validate(data,sources)
    save(folder/'plan.json',data)
    return data
