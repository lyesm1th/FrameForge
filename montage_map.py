"""Ordered, bounded montage cards. No prompt is executable code."""
import re
EFFECTS=('auto','none','zoom','arrow','callout','freeze')
TRANSITIONS=('auto','cut','fade')
def check_map(d,count):
    cards=d.get('sceneMap',[])
    order=d.get('mapOrder',False)
    if type(order) is not bool or not isinstance(cards,list) or (cards and len(cards)!=count) or (order and len(cards)!=count):raise ValueError('montage map')
    result=[]
    for x in cards:
        if not isinstance(x,dict):raise ValueError('scene')
        p=x.get('prompt','');e=x.get('effect','auto');t=x.get('transition','auto');anchor=x.get('anchor')
        if anchor is not None and (type(anchor) not in (int,float) or not 0<=anchor<=900):raise ValueError('scene anchor')
        if not isinstance(p,str) or len(p)>240 or e not in EFFECTS or t not in TRANSITIONS:raise ValueError('scene')
        result.append(dict(prompt=p.strip(),effect=e,transition=t,anchor=anchor))
    return result,order
def ordered(rows,scores,sources,opts):
    """One clip per source: preserve manual order; keep full input when it fits."""
    budget=float(opts['seconds'])
    cards=opts.get('sceneMap',[])
    total=sum(s['duration'] for s in sources)
    result=[]
    for f,s in enumerate(sources):
        dur=float(s['duration'])
        allowed=min(dur,budget*dur/total)
        if total<=budget+.001:
            a,b=0,dur
        else:
            candidates=[(score,r) for score,r in zip(scores,rows) if r[0]==f and .25<=r[2]-r[1]<=allowed+.001]
            if candidates:
                _,r=max(candidates,key=lambda x:(x[0],x[1][2]-x[1][1]));a,b=r[1:3]
            else:
                shot=max(s['visual']['shots'],key=lambda x:x['score'])
                a=max(0,min(dur-allowed,shot['keyframe']-allowed/2));b=a+allowed
                # Prefer boundaries outside spoken words rather than cutting through a word.
                for x,y,_ in s.get('words',[]):
                    if x<a<y:a=y
                    if x<b<y:b=x
                if b-a<.25:raise ValueError('scene too short')
        anchor=cards[f].get('anchor') if f<len(cards) else None
        if anchor is not None:
            if anchor>=dur:raise ValueError('scene anchor outside source')
            if not a<=anchor<b:
                length=b-a;a=max(0,min(dur-length,anchor-length/2));b=a+length
        a,b=round(a,3),round(b,3)
        b=min(b,round(dur,3))
        words=s.get('words',[])
        text='' if opts.get('visualMontage') else ' '.join(w for x,y,w in words if a<=(x+y)/2<b)
        result.append([f,a,b,text])
    return result
def annotate(data,opts,sources):
    cards=opts.get('sceneMap',[])
    if not cards:return
    data['scene_map']=cards;data['map_order']=opts.get('mapOrder',False)
    for scene in data['auto_story']:
        f=scene['source'];card=cards[f];p=card['prompt'];e=card['effect']
        scene['request']=p;scene['map_transition']=card['transition']
        if card['transition']=='fade' and scene['scene']>0:scene['transition']='поява з затемнення'
        elif card['transition']=='cut' and scene['scene']>0:scene['transition']='чиста склейка'
        if e=='auto' and p:
            lower=p.casefold()
            for pat,action in [(r'без (графіки|ефект)', 'none'),(r'стоп.?кадр|freeze','freeze'),(r'наближ|наїзд|зум|zoom','zoom'),(r'стрілк|arrow','arrow'),(r'плашк|callout','callout')]:
                if re.search(pat,lower):e=action;break
            if e=='auto':scene['map_warning']='Промт враховано у відборі; довільний ефект не підтверджено.'
        if e!='auto':
            protected=f in opts.get('protected',[]) or opts.get('burned')=='present'
            duration=scene['end']-scene['start']
            if e!='none' and (protected or duration<(.7 if e=='freeze' else .5) or (e in ('arrow','callout') and not opts['style']['accent'])):
                scene['effect']='none';scene['map_warning']='Ефект пропущено: захищені написи, короткий фрагмент або вимкнена графіка.'
            else:
                scene['effect']=e;scene['label']='ДЕТАЛІ' if e=='callout' else ''
                scene['reason']='Окреме завдання сцени'
                anchor=card.get('anchor')
                if e=='freeze' and anchor is not None:
                    if scene['source_start']<=anchor<scene['source_end']-.1:scene['freeze_at']=round(anchor-scene['source_start'],3)
                    else:scene['effect']='none';scene['map_warning']='Стоп-кадр поза вибраним фрагментом.'
    if opts.get('mapOrder') and [c[0] for c in data['clips']]!=list(range(len(sources))):raise ValueError('montage map order lost')
