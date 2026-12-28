"""Local preflight and postflight. Findings require editorial interpretation."""
import re,json,math,subprocess
from profiles import graphics,preset
from engine import run,read,save,BIN,safe

def validate(p,sources):
    clips=p['clips']
    if not 1<=len(clips)<=48:raise ValueError('clip count')
    notes=[]
    total=0
    seen=set()
    for f,a,b,t in clips:
        if type(f)!=int or not 0<=f<len(sources) or not 0<=a<b<=sources[f]['duration']+.001:raise ValueError('bounds')
        if b-a<.25:raise ValueError('too short')
        words=sources[f].get('words',[])
        if (t or not p.get('visual_montage')) and any(x+.05<a<y-.05 or x+.05<b<y-.05 for x,y,_ in words):
            notes.append('Межа всередині слова. Перевірте склейку.')
        key=tuple(re.findall(r'\w+',t.casefold())) or (f,a,b)
        if key in seen:notes.append('Повтор фрагмента. Звірте план.')
        seen.add(key)
        if t and words:
            available=' '.join(w for x,y,w in words if a<=(x+y)/2<b)
            if re.findall(r'\d+',t)!=re.findall(r'\d+',available):
                notes.append('Числа у плані відрізняються від розшифровки. Звірте оригінал.')
        total+=b-a
    if total>p['settings']['seconds']+.01:raise ValueError('duration')
    if p.get('visual_montage') and set(p.get('coverage_required',[]))-{c[0] for c in clips}:raise ValueError('visual montage lost useful source')
    end=0
    for row in p.get('overlays',[]):
        f=row['source']
        if not (type(f)==int and 0<=f<len(sources) and 0<=row['start'] and 1<=row['duration']<=3
                and row['start']+row['duration']<=sources[f]['duration']+.002 and end<=row['at']
                and row['at']+row['duration']<=total+.002 and row['edit'] in ('L/J','cutaway')):raise ValueError('overlay')
        end=row['at']+row['duration']
    if p.get('graphics',[])!=graphics(p):raise ValueError('unsafe graphic')
    last=0
    for event in p.get('graphics',[]):
        if not last<=event['start']<event['end']<=total+.002:raise ValueError('layer')
        last=event['end']
    end=0
    for group in p.get('cues',[]):
        for x,y,s in group:
            if not (end-.002<=x<y<=total+.005 and isinstance(s,str) and s.strip()):raise ValueError('captions')
            if y-x<.07 or len(s)>21:notes.append('Занадто швидкий або довгий титр. Перегляньте текст.')
            end=y
    speech=' '.join(t for _,_,_,t in clips)
    if speech:
        latin=len(re.findall('[a-zA-Z]',speech))
        cyr=len(re.findall('[А-Яа-яЇїІіЄєҐґ]',speech))
        if (p['language']=='uk' and latin>max(10,cyr*2)) or (p['language']!='uk' and cyr>max(10,latin*2)):
            notes.append('Абетка не відповідає вибраній мові. Перевірте мову розпізнавання.')
    if p['settings']['subs'] and not p.get('cues'):notes.append('Немає таймкодів слів. Перевірте субтитри.')
    return list(dict.fromkeys(notes))

def intervals(flags,rate,minimum):
    spans=[]
    start=None
    for i,flag in enumerate([*flags,False]):
        if flag and start is None:start=i
        if not flag and start is not None:
            if i-start>=minimum:spans.append([round(start/rate,2),round(i/rate,2)])
            start=None
    return spans

def text_like(images):
    """Flag high contrast short strokes. Not OCR and never a reason to invent text."""
    import numpy as np
    found=0
    for frame in images:
        band=frame[54:94,20:-20].astype(np.int16)
        # Bright strokes with dark edges on the same row.
        edges=(band[:,3:-3]>184)&(band[:,:-6]<95)&(band[:,6:]<95)
        if (edges.sum(axis=1)>=6).sum()>=3:found+=1
    return len(images)>0 and found/len(images)>=.4

def caption_hint(folder,path,duration):
    cache=path.with_suffix('.caption-hint.json')
    if cache.exists():return read(cache)
    raw=run(folder,*safe,'-i',path,'-t',str(min(24,duration)),'-an','-vf',
            'fps=1,scale=192:108,format=gray','-f','rawvideo','-')
    import numpy as np
    hint=text_like(np.frombuffer(raw,np.uint8).reshape(-1,108,192))
    save(cache,hint)
    return hint

def audit(folder,p,sources):
    import numpy as np
    notes=validate(p,sources)
    meta=read(folder/'qa.json')
    v=next(s for s in meta['streams'] if s['codec_type']=='video')
    d=float(meta['format']['duration'])
    raw=run(folder,'-i','clip.mp4','-an','-vf','fps=30,scale=96:54,format=gray','-f','rawvideo','-')
    frames=np.frombuffer(raw,np.uint8).reshape(-1,54,96).astype(np.float32)
    black=(frames<17).mean(axis=(1,2))>.965
    # V4/V5 use 100 ms fades only at start and end.
    black[:3]=False
    black[-3:]=False
    dark=intervals(black,30,6)  # Ignore isolated single-frame black transitions; report >=0.2 s.
    still=intervals(np.abs(np.diff(frames,axis=0)).mean(axis=(1,2))<.45,30,54)
    if dark:notes.append(f'Чорний екран від {dark[0][0]} с. Перевірте джерело.')
    if still:notes.append(f'Майже нерухомо від {still[0][0]} с. Перевірте, чи це задумано.')
    channels=next(s['channels'] for s in meta['streams'] if s['codec_type']=='audio')
    block=4800*channels
    audio=run(folder,'-i','clip.mp4','-vn','-ar','48000','-f','f32le','-')
    pcm=np.frombuffer(audio,dtype='<f4')
    peak=float(np.max(np.abs(pcm),initial=0))
    rms=np.sqrt(np.mean(pcm[:len(pcm)//block*block].reshape(-1,block)**2,axis=1))
    silent=intervals(rms<.001,10,10)
    if peak>=1 or (pcm.size and int((np.abs(pcm)>.9999).sum())>2):notes.append('Піки досягли 0 dBFS. Знизьте рівень і перевірте спотворення.')
    if silent or peak<.001:notes.append('Є тиша. Якщо потрібен голос, перевірте аудіодоріжку.')
    r=subprocess.run([BIN/'ffmpeg.exe','-hide_banner','-nostats','-i','clip.mp4','-vn','-af',
        'ebur128=peak=true:framelog=verbose','-f','null','-'],cwd=folder,capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,timeout=120,check=True)
    log=r.stderr.decode(errors='replace')
    def metric(pattern):
        matches=re.findall(pattern,log)
        return float(matches[-1]) if matches else None
    loud=metric(r'I:\s*(-?\d+(?:\.\d+)?) LUFS')
    tp=metric(r'Peak:\s*(-?\d+(?:\.\d+)?) dBFS')
    if loud is None or not -20<=loud<=-12:notes.append('Гучність поза діапазоном −20…−12 LUFS. Перевірте звук.')
    if tp is not None and tp>-.5:notes.append('Малий запас істинного піку. Перевірте звук.')
    geometry=[]
    for s in sources:
        g=s.get('geometry',{})
        if not g:continue
        ratio=g['ratio']
        fill=min(ratio*v['height']/v['width'],v['width']/v['height']/ratio)
        if g.get('strokes') and p.get('burned')!='present':notes.append('У нижній частині кадру є контрастні штрихи. Перевірте можливі написи й дублювання титрів.')
        geometry.append(dict(strokes=g.get('strokes'),source_ratio=ratio,fill=round(fill,3),subtitle_track=g['track']))
        if fill<.5:notes.append('Великі поля при вписуванні. Перевірте формат без обрізання.')
        if g['track']:notes.append('У джерелі є доріжка субтитрів. Це не підтверджує написи на зображенні.')
    if p.get('protected') and p['settings']['subs']:notes.append('Джерела з позначеними написами пропущено для титрів.')
    if v.get('sample_aspect_ratio','1:1')!='1:1':notes.append('Перевірте пропорції пікселів.')
    if p.get('steady'):notes.append('Стабілізація може змістити краї товару. Звірте з оригіналом.')
    if p.get('overlays'):notes.append('Вставка перекриває частину основного відео. Перевірте написи й товар.')
    report=dict(lufs=loud,true_peak=tp,sample_peak=round(peak,4),silence=silent,black=dark,still=still,
                geometry=geometry,caption_source=p.get('burned','unknown'),warnings=list(dict.fromkeys(notes)))
    save(folder/'review.json',report)
    return report
