"""Two samples per second. No remote requests in this module."""
from engine import run, safe, save, read
import numpy as np

def measure(frames):
    prev=None
    samples=[]
    for n,raw in enumerate(frames):
        frame=raw.astype(np.float32)
        level=float(frame.mean())
        contrast=float(frame.std())
        clipped=float(((frame<12)|(frame>243)).mean())
        sharp=float(np.abs(4*frame[1:-1,1:-1]-frame[2:,1:-1]-frame[:-2,1:-1]
                           -frame[1:-1,2:]-frame[1:-1,:-2]).mean())
        motion=0 if prev is None else float(np.abs(frame-prev).mean())
        score=max(0,min(contrast,60)*.55+min(22,sharp)+15*(1-clipped)
                  -abs(127-level)*.14-min(motion,30)*.22)
        fingerprint=frame.reshape(6,9,8,12).mean(axis=(1,3)).round().astype(int).flatten().tolist()
        samples.append(dict(t=n/2,exposure=round(level,2),clipped=round(clipped,3),
                            sharpness=round(sharp,2),motion=round(motion,2),
                            score=round(score,2),grid=fingerprint))
        prev=frame
    return samples

def scenes(folder,path,duration,segments=()):
    cache=path.with_suffix('.frames3.json')
    if cache.exists() and path.parent!=folder:
        samples=read(cache)
    else:
        raw=run(folder,*safe,'-i',path,'-t',str(duration),'-vf',
                'fps=2,scale=96:54,format=gray','-f','rawvideo','-')
        samples=measure(np.frombuffer(raw,dtype='uint8').reshape(-1,54,96))
        save(cache,samples)
    if not samples:raise ValueError('No frames')
    bounds=[0]+[i for i,s in enumerate(samples) if s['motion']>33]+[len(samples)]
    shots=[]
    seen={}
    signatures=np.empty((len(bounds),3,48),dtype=np.float32)
    for l,r in zip(bounds,bounds[1:]):
        best=max(samples[l:r],key=lambda s:s['score'])
        a=l/2
        b=r/2 if r<len(samples) else duration
        # Similar framing is not enough to discard dialogue.
        signature=np.array([samples[j]['grid'] for j in (l,(l+r-1)//2,r-1)],dtype=np.float32)
        signatures[len(shots)]=signature
        length=r-l
        candidates=seen.setdefault(length,[])
        duplicate=None
        if candidates:
            errors=np.abs(signatures[candidates]-signature).mean(axis=2).max(axis=1)
            if errors.min()<4:duplicate=candidates[int(errors.argmin())]
        if duplicate is None:candidates.append(len(shots))
        shots.append(dict(start=a,end=b,keyframe=best['t'],score=best['score'],
                          no_speech=not any(x<b and y>a for x,y,_ in segments),
                          duplicate_of=duplicate,exposure=best['exposure'],sharpness=best['sharpness'],
                          motion=round(sum(i['motion'] for i in samples[l:r])/(r-l),2)))
    return dict(cuts=[s['start'] for s in shots[1:]],quality=[s['score'] for s in samples],shots=shots)

def inserts(source,unit):
    """Keep speech whole and use non-overlapping gaps for B-roll."""
    pieces=list(source['segments'])
    for shot in source['visual']['shots']:
        if shot['duplicate_of'] is not None or shot['score']<6:continue
        a,b=shot['start'],shot['end']
        for x,y,_ in source['segments']+[[b,b,'']]:
            if y<=a:continue
            end=min(x,b)
            while end-a>=1:
                stop=min(end,a+unit)
                pieces.append([a,stop,''])
                a=stop
            a=max(a,y)
            if a>=b:break
    return pieces or [[0,min(source['duration'],unit),'']]

def thumbnail(folder,path,t):
    return run(folder,*safe,'-ss',str(t),'-i',path,'-frames:v','1','-vf',
               'scale=384:384:force_original_aspect_ratio=decrease','-c:v','mjpeg','-f','image2pipe','-')

def references(folder):
    """Only manually placed, authorized examples. Never send to a provider."""
    import statistics
    from engine import inspect
    files=sorted(folder.glob('*.mp4'))
    if not 10<=len(files)<=15:raise ValueError('10–15 MP4')
    durations=[]
    for p in files:
        duration,_=inspect(folder,p)
        shots=scenes(folder,p,duration)['shots']
        durations.extend(s['end']-s['start'] for s in shots)
    median=statistics.median(durations)
    return dict(examples=len(files),median=round(median,2),
                pace='fast' if median<4 else 'slow' if median>6 else 'normal')
