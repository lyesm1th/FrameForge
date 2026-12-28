"""Beat grid for user-authorized local audio; never retrieves music from the web."""
import wave, hashlib, tempfile, math, re
from pathlib import Path
import numpy as np

def audio_path(data,key):
    if not re.fullmatch('[a-f0-9]{64}',str(key)):raise ValueError('audio id')
    p=data/(key+'.score.wav')
    if not p.is_file():raise ValueError('audio missing')
    return p

def info(path):
    with wave.open(str(path),'rb') as w:
        rate=w.getframerate();n=w.getnframes();ch=w.getnchannels()
        if rate!=48000 or ch!=2 or w.getsampwidth()!=2 or not .5<=n/rate<=600.1:raise ValueError('audio format')
        # waveform peaks, streaming in small blocks rather than retaining the full song in memory
        step=max(1,(n+239)//240);peaks=[]
        for _ in range(240):
            b=w.readframes(step)
            if not b:break
            peak=int(np.max(np.abs(np.frombuffer(b,dtype='<i2').astype(np.int32)),initial=0))
            peaks.append(round(peak/32768,3))
        return dict(duration=round(n/rate,3),waveform=peaks)

def upload(raw,data,name=''):
    from engine import run,save,read
    if not isinstance(raw,bytes) or not 100<=len(raw)<=40000000:raise ValueError('audio size')
    if raw[:4]==b'RIFF' and raw[8:12]==b'WAVE':fmt='wav'
    elif raw[:3]==b'ID3' or (raw[0]==255 and raw[1]&224==224):fmt='mp3'
    elif raw[4:8]==b'ftyp':fmt='mov'
    elif raw[:4]==b'OggS':fmt='ogg'
    elif raw[:4]==b'fLaC':fmt='flac'
    else:raise ValueError('unsupported music file')
    key=hashlib.sha256(raw).hexdigest();target=data/(key+'.score.wav')
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=data) as d:
            f=Path(d);inp=f/'input';inp.write_bytes(raw)
            run(f,'-protocol_whitelist','file','-f',fmt,'-i',inp,'-vn','-sn','-dn','-t','600','-ac','2','-ar','48000','-c:a','pcm_s16le','converted.wav')
            z=f/'converted.wav';info(z);z.replace(target)
    from engine import save,read
    meta=data/(key+'.score.json')
    previous=read(meta) if meta.exists() else {}
    result=dict(id=key,name=str(name or previous.get('name') or 'Аудіотрек')[:120],**info(target),source=previous.get('source',''),platforms=previous.get('platforms',[]))
    save(meta,result)
    return result

def library(data):
    from engine import read
    result=[]
    for p in sorted(data.glob('*.score.json'),key=lambda x:x.stat().st_mtime,reverse=True)[:80]:
        try:
            m=read(p);audio_path(data,m['id']);result.append(m)
        except Exception:continue
    return result

def update_rights(data,key,source,platforms):
    from engine import save,read
    p=audio_path(data,key);meta=data/(key+'.score.json')
    m=read(meta) if meta.exists() else dict(id=key,name='Аудіотрек',**info(p))
    m.update(source=str(source)[:200],platforms=[v for v in platforms if v in ('instagram','facebook','tiktok','other')])
    save(meta,m)

def grid(path,start,stop):
    # Analyze the exact selected section, not the song from zero.
    with wave.open(str(path),'rb') as w:
        rate=w.getframerate();n=w.getnframes()
        s=min(n,round(start*rate));end=min(n,round(stop*rate));w.setpos(s)
        x=np.frombuffer(w.readframes(end-s),dtype='<i2').astype(np.float32).reshape(-1,2).mean(axis=1)[::2]/32768
    sr=24000;hop=240;window=1024
    if len(x)<window*5:return dict(bpm=None,confidence=0,beats=[],mode='no stable beat')
    # Difference of log spectra catches transients; amplitude derivative catches bass/kicks.
    frames=np.lib.stride_tricks.sliding_window_view(x,window)[::hop]
    spectrum=np.abs(np.fft.rfft(frames*np.hanning(window),axis=1))
    mag=np.log1p(spectrum*12)
    flux=np.maximum(0,np.diff(mag,axis=0,prepend=mag[:1])).mean(axis=1)
    rms=np.sqrt(np.mean(frames**2,axis=1))
    env=flux+.16*np.maximum(0,np.diff(rms,prepend=rms[:1]))
    if np.max(env)<1e-7:return dict(bpm=None,confidence=0,beats=[],mode='silence')
    env=np.convolve(env,[.25,.5,.25],mode='same')
    env=np.maximum(0,env-np.percentile(env,50))
    e=env-env.mean()
    lags=np.arange(34,87)
    corr=np.array([np.dot(e[:-lag],e[lag:])/max(np.dot(e,e),1e-8) if lag<len(e)-2 else 0 for lag in lags])
    # Low-band kick onset helps disambiguate subdivisions/syncopation (e.g. 75 vs 112).
    low=np.log1p(spectrum[:,1:9].sum(axis=1)*3)
    kick=np.maximum(0,np.diff(low,prepend=low[:1]))
    kick=np.convolve(kick,[.25,.5,.25],mode='same')
    ke=kick-kick.mean()
    kc=np.array([np.dot(ke[:-lag],ke[lag:])/max(np.dot(ke,ke),1e-8) if lag<len(ke)-2 else 0 for lag in lags])
    if np.max(kc)>.22 and np.max(kc)>np.max(corr)*.65 and np.max(kick)>.04:
        corr=kc;env=kick
    lag=int(lags[np.argmax(corr)]);conf=float(np.max(corr))
    threshold=np.percentile(env,70)
    peaks=[i for i in range(1,len(env)-1) if env[i]>=env[i-1] and env[i]>env[i+1] and env[i]>threshold]
    if conf<.14 or len(peaks)<3:return dict(bpm=None,confidence=round(conf,3),beats=[round(i*.01,3) for i in peaks[:100]],mode='onsets only')
    phase=max(range(lag),key=lambda p:sum(max(env[max(0,k-3):min(len(env),k+4)],default=0) for k in range(p,len(env),lag)))
    beats=[]
    for k in range(phase,len(env),lag):
        near=[i for i in peaks if abs(i-k)<=8]
        z=max(near,key=lambda i:env[i]) if near else k
        sec=round(z*hop/sr,3)
        if not beats or sec-beats[-1]>.25:beats.append(sec)
    return dict(bpm=round(60/(lag*hop/sr),1),confidence=round(conf,3),beats=beats,mode='estimated beat grid')

def selection(folder,opts):
    from engine import DATA,save,read
    key=opts.get('track','')
    if not key:return None
    p=audio_path(DATA,key);meta=info(p)
    start=float(opts.get('trackStart',0));stop=float(opts.get('trackEnd') or meta['duration'])
    if not 0<=start<stop<=meta['duration']+.01 or stop-start<.5:raise ValueError('audio range')
    cache=folder/'beat-analysis.json'
    if cache.exists():
        old=read(cache)
        if old.get('track')==key and old.get('start')==start and old.get('end')==stop:return old
    g=grid(p,start,min(stop,start+int(opts['seconds'])+1))
    out=dict(track=key,start=start,end=stop,**g)
    save(cache,out)
    return out

def prepare(folder,clips,sources,opts):
    key=opts.get('track','')
    if not key:return clips,None
    from engine import DATA
    p=audio_path(DATA,key);meta=info(p)
    start=float(opts.get('trackStart',0));stop=float(opts.get('trackEnd') or meta['duration'])
    if not 0<=start<stop<=meta['duration']+.01 or stop-start<.5:raise ValueError('audio range')
    total=sum(b-a for f,a,b,t in clips);maxend=min(stop,start+total+1, start+61)
    g=selection(folder,opts)
    if not g:raise ValueError('missing beat analysis')
    # Only trim non-dialogue visual montages. Do not break complete spoken phrases.
    adjusted=[];cuts=[];freezes=[];cursor=0.
    visual=opts.get('visualMontage') is True
    sync=opts.get('beatSync',True) is True
    beats=g['beats'] if sync else []
    if visual and stop-start<.25*len(clips):raise ValueError('selected track is too short for all clips')
    target_total=min(stop-start,total) if visual else total
    for i,(f,a,b,text) in enumerate(clips):
        oldd=b-a
        rest=sum(y-x for _,x,y,_ in clips[i+1:])
        left=max(0,target_total-cursor)
        # Reserve enough untrimmed footage for the selected audio end, while keeping every clip.
        if visual:
            ideal=min(oldd,left*oldd/max(oldd+rest,.001))
            minimum=max(.25,left-rest)
            maximum=max(minimum,min(oldd,left-.25*(len(clips)-i-1)))
            d=min(maximum,max(minimum,ideal))
            if i==len(clips)-1:d=min(oldd,left)
        else:d=oldd
        anchor=(opts.get('sceneMap') or [{}]*len(sources))[f].get('anchor') if opts.get('sceneMap') else None
        if anchor is not None and a<=anchor<b:
            d=min(oldd,max(d,anchor-a+.13))
        if visual and d<.25:raise ValueError('short clip after audio trim')
        end=cursor+d;target=end
        if visual and sync and i<len(clips)-1 and anchor is None:
            # One output frame of quantization tolerance; clamp to actual source bounds.
            choices=[q for q in beats if cursor+max(.40,minimum)-.033<=q<=cursor+maximum+.033 and abs(end-q)<=min(.50,oldd*.23)]
            if choices:target=min(cursor+maximum,max(cursor+minimum,min(choices,key=lambda q:abs(q-end))))
        actual=target-cursor
        if not visual:actual=oldd;target=cursor+actual
        newb=min(b,a+actual)
        adjusted.append([f,a,round(newb,3),text])
        cuts.append(dict(scene=i,seconds=round(cursor+newb-a,3),aligned=any(abs(q-(cursor+newb-a))<.04 for q in beats)))
        if visual and sync and opts.get('freezeBeat') and i>0 and len(freezes)<2 and actual>=1.25:
            match=[q for q in beats if cursor+.35<=q<=cursor+actual-.42]
            if match:
                at=min(match,key=lambda q:abs(q-(cursor+actual*.52)))
                first=round((at-cursor)*30);last=min(round(actual*30)-2,first+7)
                if last-first>=4:freezes.append(dict(scene=i,first=first,last=last,at=round(cursor+first/30,3)))
        cursor+=newb-a
    return adjusted,dict(track=key,start=start,end=stop,beats=[q for q in beats if q<=cursor+.1],bpm=g['bpm'],confidence=g['confidence'],mode=g['mode'] if sync else 'audio only',cuts=cuts,freezes=freezes,visual=visual,source=opts.get('trackSource',''),platforms=opts.get('trackPlatforms',[]))
