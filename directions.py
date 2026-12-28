"""Restricted Ukrainian edit vocabulary. Times refer to the final cut."""
import math,re,threading,tempfile
from pathlib import Path

RULES={'zoom':r'(?:зроби |додай )?(?:плавний )?(?:наїзд|зум)',
       'left':r'(?:додай |постав )?стрілк[ау] (?:ліворуч|вліво|зліва)',
       'right':r'(?:додай |постав )?стрілк[ау] (?:праворуч|вправо|справа)',
       'clear':r'(?:прибери|видали|сховай) графіку'}
HINT='Спробуйте «плавний наїзд», «стрілка ліворуч», «стрілка праворуч» або «прибери графіку».'
lock=threading.Lock()

def parse(text,start,end,total):
    if not isinstance(text,str) or not 1<=len(text)<=240:raise ValueError(HINT)
    line=text.strip(' \t.!').lower()
    m=re.match(r'^(?:на |з )?(\d+(?:[.,]\d+)?)\s*(?:[-–—]|до)\s*(\d+(?:[.,]\d+)?)\s*(?:секунд[иу]?|сек|с)?[ ,.:]+',line)
    if m:
        start,end=[float(x.replace(',','.')) for x in m.groups()]
        line=line[m.end():]
    a=round(float(start),3)
    b=round(float(end),3) if end is not None else min(round(total,3),round(a+3,3))
    if not (0<=a<b<=total+.001 and b-a>=.3):raise ValueError('Вкажіть відрізок від 0,3 с у межах ролика.')
    ops=[]
    for part in re.split(r'\s*[,;]\s*|\s+(?:і|та)\s+',line.removeprefix('тут ')):
        op=next((k for k,v in RULES.items() if re.fullmatch(v,part.strip())),None)
        if not op or op in ops:raise ValueError(HINT)
        ops.append(op)
    if len(ops)>1 and ('clear' in ops or {'left','right'}<=set(ops)):raise ValueError('Розділіть суперечливі правки.')
    return dict(start=a,end=b,ops=ops,text=text)

def timeline(plan):
    total=sum(b-a for _,a,b,_ in plan['clips'])
    from autopilot import auto_notes
    notes=auto_notes(plan)+plan.get('notes',[])
    if len(plan.get('notes',[]))>12 or len(notes)>60:raise ValueError('До 12 точкових правок на версію.')
    for row in notes:
        if row!=parse(row['text'],row['start'],row['end'],total):raise ValueError(HINT)
    # Last overlapping instruction wins only for the affected layer.
    cuts=sorted({0,total,*[n[k] for n in notes for k in ('start','end')]})
    spans=[]
    for a,b in zip(cuts,cuts[1:]):
        zoom=arrow=None
        clear=False
        for n in notes:
            if n['start']<=a<n['end']:
                for op in n['ops']:
                    if op=='clear':zoom=arrow=None;clear=True
                    elif op=='zoom':zoom=(n['start'],n['end'])
                    else:arrow=op
        spans.append((a,b,zoom,arrow,clear))
    return spans

def layers(plan,graph,events,w,h,tick):
    spans=timeline(plan)
    hidden=[]
    zooms=[]
    for a,b,z,arrow,clear in spans:
        if clear:hidden.append(f'gte(t,{a})*lt(t,{b})')
        if z:
            start,end=z
            zooms.append(f'gte(t,{a})*lt(t,{b})*sin(PI*(t-{start})/{end-start})^2')
        if arrow:
            x=int(w*(.14 if arrow=='left' else .77))
            y=int(h*.26)
            flip=1 if arrow=='left' else -1
            path='m 0 13 l 15 0 18 4 9 11 49 11 49 16 9 16 18 23 15 27'
            scale=int(min(w,h)/7.2)
            turn=0 if flip==1 else 180
            tag=rf'{{\an5\move(XX,{y},X,{y},0,200)\fad(90,100)\fscx{scale}\fscy{scale}\frz{turn}\bord1\shad1\1c&HFFFFFF&\p1}}'
            tag=tag.replace('XX',str(x+flip*12)).replace('X',str(x))
            events.append(f'Dialogue: 2,{tick(a)},{tick(b)},Tag,,0,0,0,,{tag}{path}')
    if zooms:
        # Never crop the product. Pull back slightly, then move to native size.
        amount='+'.join(zooms)
        graph.append(f"[v]split[mat][moving];[mat]drawbox=color=0x101519:t=fill[dark];[moving]scale=w='2*round(iw*(1-.075*({amount}))/2)':h=-2:eval=frame:flags=lanczos,setsar=1[push];[dark][push]overlay=(W-w)/2:(H-h)/2[directed]")
    else:graph.append('[v]null[directed]')
    return ":enable='not("+'+'.join(hidden)+")'" if hidden else ''

def dictate(raw):
    import engine as e,numpy as np
    if not lock.acquire(False):raise ValueError()
    try:
        with tempfile.TemporaryDirectory(dir=e.DATA) as tmp:
            folder=Path(tmp)
            path=folder/'note'
            path.write_bytes(raw)
            fmt='matroska' if raw.startswith(b'\x1aE\xdf\xa3') else 'mov'
            pcm=e.run(folder,'-protocol_whitelist','file','-f',fmt,'-i',path,'-vn','-t','21','-ac','1','-ar','16000','-f','s16le','-')
            if not 6400<len(pcm)<=672000:raise ValueError()
            from faster_whisper import WhisperModel
            model=WhisperModel('small',device='cpu',compute_type='int8',cpu_threads=3,local_files_only=True)
            parts,_=model.transcribe(np.frombuffer(pcm,dtype='<i2').astype('float32')/32768,language='uk',vad_filter=True,beam_size=2)
            text=' '.join(x.text.strip() for x in parts)
            if not text:raise ValueError()
            return text[:240]
    finally:lock.release()
