"""V8 offline invariants and editor integration checks. No API calls."""
from autopilot import story,auto_broll,auto_notes,choose_plan
from directions import timeline
from director import direct
from profiles import graphics
from workflow import defaults
sources=[dict(file='a',duration=10,segments=[[0,4,'Ці ворота потребують обслуговування.']],visual=dict(shots=[dict(start=0,end=10,score=30,keyframe=2,duplicate_of=None)])),
         dict(file='b',duration=7,segments=[],visual=dict(shots=[dict(start=0,end=7,score=42,keyframe=3,duplicate_of=None)]))]
opts=dict(task='Сервіс воріт',style=defaults['Польські Брами'],model='local',fx='auto',seconds=15,burned='absent')
rows=[[0,0,4,'Ці ворота потребують обслуговування.'],[0,4,9,'Ознайомтеся з сервісом.'],[1,0,5,'']]
scores,mode,valid,fx=choose_plan(rows,opts,None)
assert len(scores)==3 and mode.startswith('Локальний шаблон')
selected=rows[:2]
overlays=auto_broll(selected,sources,opts,5,[])
assert overlays and overlays[0]['source']==1
st=story(selected,rows,scores,[0,1],{0:'zoom',1:'arrow'},sources,opts,[])
assert st[0]['effect']=='zoom' and st[1]['effect']=='arrow'
p=dict(clips=selected,auto_story=st,autonomous=True,goal='Огляд',settings=dict(style=opts['style']),fx=dict(kind='none'))
assert auto_notes(p) and timeline(p)
assert graphics(p) and graphics(p)[0]['kind']=='arrow'
p['notes']=[dict(start=.1,end=1.3,ops=['clear'],text='прибери графіку')]
assert any(span[-1] for span in timeline(p))
assert not any(s['effect']!='none' for s in story(selected,rows,scores,[0,1],{0:'zoom',1:'arrow'},sources,{**opts,'burned':'present'},[]))
print('V8 offline invariants passed')

