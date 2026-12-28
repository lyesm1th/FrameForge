"""Editorial presets. Values are starting points, not official brand standards."""
import re

TYPES={
 'Огляд':('product',0,1.,'arrow','detail','end'),
 'Порада':('expert',1,1.4,'callout','question','end'),
 'Демонстрація':('process',-1,.8,'steps','sequence','end'),
 'Реклама':('ad',-2,.7,'pop','benefit','lead'),
 'Відгук':('testimonial',1,1.5,'bar','sequence','none')}
ZONES={'social':(.1,.16,.12,.22),'roomy':(.13,.19,.15,.26),'standard':(.08,.1,.09,.14)}
EXTRA=dict(size='normal',zone='social',captions='word',voice='neutral',label='',transition='auto')
EFFECTS=('auto','bar','count','arrow','pop','steps','callout')
def preset(goal):
    name,pace,spacing,art,hook,cta=TYPES.get(goal,TYPES['Огляд'])
    return dict(name=name,pace=pace,spacing=spacing,art=art,hook=hook,cta=cta)
def style_check(s):
    if not (s['effect'] in EFFECTS and s['font'] in ('Arial','Calibri','Verdana') and
            re.fullmatch('#[a-fA-F0-9]{6}',s['color']) and s['zone'] in ZONES and
            s['size'] in ('small','normal','large') and s['captions'] in ('word','line') and
            s['voice'] in ('neutral','direct','formal') and s['transition'] in ('auto','straight','stripe') and
            re.fullmatch(r"[\w .,'’%+!?:()–-]{0,18}",s['label'])):raise ValueError('style')
def graphics(plan):
    style={**EXTRA,**plan['settings']['style']}
    style_check(style)
    if not style['accent']:return []
    profile=preset(plan['goal'])
    effect=profile['art'] if style['effect']=='auto' else style['effect']
    left,right,top,bottom=ZONES[style['zone']]
    x,y=left+.02,top+.02
    events=[]
    if plan.get('autonomous') and plan.get('fx',{}).get('kind')=='none':
        for s in plan['auto_story']:
            kind=s['effect']
            if kind not in ('arrow','steps','callout'):continue
            a=round(s['start']+.1,3);b=round(min(s['end']-.08,a+1.5),3)
            if b<=a:continue
            label='➜' if kind=='arrow' else (s.get('label','ДЕТАЛІ') if kind=='callout' else f'{s["scene"]+1} / {len(plan["clips"])}')
            events.append(dict(kind=kind,start=a,end=b,x=x,y=y,label=label))
        return events
    cursor=0
    for i,(_,a,b,_) in enumerate(plan['clips']):
        d=b-a
        stripe=style['transition']=='stripe' or (style['transition']=='auto' and profile['name']=='ad')
        if i and stripe and d>.7 and (not events or cursor-events[-1]['end']>1):
            events.append(dict(kind='stripe',start=round(cursor,3),end=round(cursor+.32,3),x=x,y=y,label=''))
        elif d>=.8 and (not events or cursor-events[-1]['end']>=2.5*profile['spacing']):
            label={'bar':'','count':str(i+1).zfill(2),'arrow':'➜','pop':'!',
                   'steps':f'{i+1} / {len(plan["clips"])}','callout':style['label'] or '?'}[effect]
            if effect=='callout' and events:break
            events.append(dict(kind=effect,start=round(cursor+.1,3),end=round(cursor+min(d-.1,1.65),3),
                               x=x,y=y,label=label))
        cursor+=d
    return events
def artwork(events,w,h,tick,static=False):
    layers=[]
    for e in events:
        a,b=tick(e['start']),tick(e['end'])
        x,y=int(w*e['x']),int(h*e['y'])
        if not (0<x<w*.4 and 0<y<h*.4):raise ValueError('position')
        kind=e['kind']
        size=min(int(w*.044),int(h*.057),int(.46*w/max(1,len(e['label']))))
        loc=rf'\pos({x},{y})' if static else rf'\move({x},{y+12},{x},{y},0,160)\fad(80,110)'
        if kind in ('bar','stripe'):
            width=int(w*(.48 if kind=='stripe' else .18))
            motion='' if static else r'\fscx15\t(0,180,\fscx100)'
            text=r'{\an7'+loc+motion+r'\bord0\shad0\p1}'+f'm 0 0 l {width} 0 {width-8} 8 0 8'
        else:
            extra=r'\bord1.4\shad1\blur0.5\1c&HFAFAFA&'
            if kind=='pop' and not static:extra+=r'\fscx94\fscy94\t(0,260,0.55,\fscx100\fscy100)'
            if kind=='callout':
                reveal='' if static else r'\fscx1\t(0,320,0.5,\fscx100)\fad(70,110)'
                rule=r'{\an7\bord0\shad0\p1'+rf'\pos({x},{y+size+10})'+reveal+'}'+f'm 0 0 l {size*2} 0 {size*2} 3 0 3'
                layers.append(f'Dialogue: 0,{a},{b},Tag,,0,0,0,,{rule}')
            text=r'{\an7'+loc+extra+rf'\fs{size}'+'}'+e['label']
            if kind=='steps':
                line=r'{\an7\bord0\shad0\p1'+rf'\pos({x},{y+size+6})'+'}m 0 0 l 9 0 9 3 47 3 47 0 56 0 56 9 47 9 47 6 9 6 9 9 0 9'
                layers.append(f'Dialogue: 0,{a},{b},Tag,,0,0,0,,{line}')
        layers.append(f'Dialogue: 0,{a},{b},Tag,,0,0,0,,{text}')
    return layers
def post(plan,text):
    s=plan['settings']['style']
    voice=s.get('voice','neutral')
    cta=s['cta'].strip()
    position=preset(plan['goal'])['cta']
    if position=='none':cta=''
    first=[plan['settings']['brand'],s['tone'].strip()]
    if voice=='direct':first=[text,*first]
    else:first.append(text)
    if position=='lead':first.insert(0,cta)
    else:first.append(cta)
    return ('\n' if voice=='formal' else '\n\n').join(dict.fromkeys(x for x in first if x))
