"""Local editorial decisions in source seconds. All overlays are picture-only."""
import re

def phrases(src):
    words=src.get('words',[])
    if not words:return src['segments']
    groups=[]
    group=[]
    for w in words:
        if group:
            gap=w[0]-group[-1][1]
            punct=group[-1][2].endswith(('.','!','?','…'))
            breath=group[-1][2].endswith((',',':',';')) and w[0]-group[0][0]>5
            if gap>=.72 or punct or breath or (gap>=.28 and w[0]-group[0][0]>7):
                groups.append(group)
                group=[]
        group.append(w)
    if group:groups.append(group)
    pieces=[]
    for i,g in enumerate(groups):
        a,b=g[0][0],g[-1][1]
        prev=groups[i-1][-1][1] if i else 0
        nxt=groups[i+1][0][0] if i+1<len(groups) else src['duration']
        left=max(0,a-min(.09,max(0,a-prev)/2))
        right=min(src['duration'],b+min(.14,max(0,nxt-b)/2))
        pieces.append([round(left,3),round(right,3),' '.join(w[2] for w in g)])
    return pieces

def purpose(task):
    for name in ('Демонстрація','Порада','Відгук','Реклама'):
        if name.casefold() in task.casefold():return name
    return 'Огляд'

def direct(rows,scores,sources,opts,unit):
    goal=opts.get('kind') or purpose(opts['task'])
    maximum=opts['seconds']
    overlay=opts.get('broll') and len(sources)>1
    pool=[i for i,r in enumerate(rows) if not overlay or r[0]!=len(sources)-1]
    speech=[i for i in pool if rows[i][3]]
    if speech:pool=speech
    def appeal(i):
        f,a,b,t=rows[i]
        words=t.casefold()
        hook=bool(re.search(r'\b(як|чому|коли|how|why|jak|dlaczego)\b|\?',words))
        bonus=1.2*hook if goal=='Порада' else .45*hook
        if goal=='Реклама':
            bonus+=1.2*bool(re.search(r'допом|вигод|економ|захист|зруч|час|термін|benefit|save',words))+.6*(b-a<=3)
        if goal=='Відгук':bonus+=.9*bool(re.search(r'\b(я|ми|нам|мені)\b',words))
        if goal=='Демонстрація':bonus+=.9*bool(re.search(r'покаж|працю|дивіть',words))
        if re.match(r'^(і |а |але |тому |тоді |це |вони |and |but )',words):bonus-=1
        return scores[i]+bonus+.4*(1<=b-a<=6)
    eligible=[i for i in pool if .25<rows[i][2]-rows[i][1]<=maximum]
    if not eligible:
        if not pool:raise ValueError('No primary video')
        f,a,b,t=rows[pool[0]]
        fits=[w for w in sources[f].get('words',[]) if a<=w[0]<w[1]<=a+maximum]
        if t and not fits:raise ValueError('Phrase too long')
        return [[f,a,fits[-1][1] if fits else min(b,a+maximum),' '.join(w[2] for w in fits)]]
    first=max(eligible,key=appeal)
    if goal in ('Відгук','Демонстрація'):first=eligible[0]
    remaining=maximum
    chosen=[]
    seen=set()
    for i in [first]+sorted(eligible,key=lambda j:-scores[j]):
        f,a,b,t=rows[i]
        tokens=re.findall(r'\w+',t.casefold())
        key=tuple(tokens) if len(tokens)>=4 else (sources[f]['file'],a,b)
        if key in seen or b-a>remaining+.0001 or len(chosen)>=40:continue
        if any(f==m and a<y and b>x for m,x,y,_ in chosen):continue
        chosen.append(rows[i])
        seen.add(key)
        remaining-=b-a
    if goal=='Демонстрація':return sorted(chosen)
    # Preserve the order of adjacent speech within each source: an answer never precedes its own question.
    source_order=list(dict.fromkeys(row[0] for row in chosen))
    return [row for f in source_order for row in sorted((r for r in chosen if r[0]==f),key=lambda r:r[1])]

def layers(clips,sources,opts,unit):
    total=sum(b-a for _,a,b,_ in clips)
    boundaries=[]
    elapsed=0
    for i,(f,a,b,t) in enumerate(clips):
        if i:
            prev,x,y,_=clips[i-1]
            if f!=prev or abs(a-y)>.15:boundaries.append(round(elapsed,3))
        elapsed+=b-a
    layers=[]
    if opts.get('broll') and len(sources)>1 and total>=3:
        f=len(sources)-1
        shots=sorted(sources[f]['visual']['shots'],key=lambda s:-s['score'])
        from profiles import preset
        profile=preset(opts.get('kind') or purpose(opts['task']))
        gap=profile['spacing']*{'fast':3.5,'normal':5,'slow':7}[opts['style']['pace']]
        targets=[x for x in boundaries if 1.3<=x<=total-1.3]
        if not targets:targets=[total*(.35 if profile['name']=='ad' else .5)]
        if profile['name']=='process':shots.sort(key=lambda s:s['start'])
        for shot in shots:
            if shot['duplicate_of'] is not None or shot['score']<6:continue
            center=next((x for x in targets if not layers or x-layers[-1]['center']>=gap),None)
            if center is None or len(layers)>=5:break
            length=min(shot['end']-shot['start'],unit*.55,2.8,2*(center-.25),2*(total-center-.25))
            if length<1:continue
            start=max(shot['start'],min(shot['end']-length,shot['keyframe']-length/2))
            layers.append(dict(source=f,start=round(start,3),at=round(center-length/2,3),
                               duration=round(length,3),center=round(center,3),
                               edit='L/J' if center in boundaries else 'cutaway'))
    return layers

def frames_for_captions(clips,sources,protected=()):
    """Short caption groups and exact per-word emphasis intervals."""
    cues=[]
    cursor=0
    for f,a,b,t in clips:
        if f in protected:
            cursor+=b-a
            continue
        words=[(max(a,x),min(b,y),s) for x,y,s in sources[f].get('words',[]) if a<=(x+y)/2<b and x<y]
        if t and not words:return []
        line=[]
        def emit():
            if line:cues.append([(round(cursor+x-a,3),round(cursor+y-a,3),s) for x,y,s in line])
        for x,y,s in words:
            if line and (len(line)>=4 or sum(len(w[2])+1 for w in line)+len(s)>21 or x-line[-1][1]>.45 or y-line[0][0]>2.4):
                emit()
                line=[]
            line.append((x,y,s))
        emit()
        cursor+=b-a
    return cues

def highlight(cues,font,bgr,w,h,tick,settings=None):
    from profiles import ZONES,EXTRA
    cfg={**EXTRA,**(settings or {})}
    left,right,_,bottom=ZONES[cfg['zone']]
    size=int(min(w*.056,h*.06)*{'normal':1,'small':.85,'large':1.15}[cfg['size']])
    style=f'Style: Words,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00101115,&H80101115,-1,0,0,0,100,100,0,0,1,3,1,2,{int(left*w)},{int(right*w)},{int(bottom*h)},1'
    events=[]
    for group in cues:
        if cfg['captions']=='line':
            clean=' '.join(re.sub(r'[{}\\\r\n]','',s) for _,_,s in group)
            events.append(f'Dialogue: 1,{tick(group[0][0])},{tick(group[-1][1])},Words,,0,0,0,,{clean}')
            continue
        for i,(a,b,_) in enumerate(group):
            if tick(a)==tick(b):continue
            parts=[]
            for j,(_,_,s) in enumerate(group):
                clean=re.sub(r'[{}\\\r\n]','',s)
                parts.append(('{\\1c&H'+bgr+'&}'+clean+r'{\rWords}') if i==j else clean)
            events.append(f"Dialogue: 1,{tick(a)},{tick(b)},Words,,0,0,0,,{' '.join(parts)}")
    return style,events
