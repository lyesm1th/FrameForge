from unittest.mock import patch,Mock
from autopilot import visual_mode,short_rows,choose_plan
sources=[dict(file=str(i),duration=d,segments=([[0,2,'stray audio']] if i==1 else []),visual=dict(quality=[62],shots=[dict(start=0,end=d,score=60,keyframe=d/2)])) for i,d in enumerate([2.633,2.117,2.767,3.402])]
o=dict(seconds=15,task='Динамічний ролик з акцентами на деталях та музичним супроводом',model='free',consent=True)
assert visual_mode(sources,o)
rows=short_rows(sources,o)
assert len(rows)==4 and 10.8<sum(b-a for f,a,b,t in rows)<11.1 and not any(t for f,a,b,t in rows)
with patch('connections.vault',Mock(exists=lambda:True)),patch('connections.director_free',return_value=('example/free',{'max_price':{'prompt':0,'completion':0},'allow_fallbacks':False})),patch('connections.quota',return_value=20),patch('connections.blocked',0),patch('connections.call',return_value={'model':'example/free','choices':[{'message':{'content':'{"ids":[0,2,3],"effects":[{"id":2,"effect":"callout"}]}'}}]}) as call,patch('connections.models',side_effect=AssertionError('must not call local')):
    result=choose_plan(rows,o,None)
    assert result[2]==[0,2,3] and 'OpenRouter $0' in result[1] and call.call_args.args[2:]==(True,True)
print('Coverage and zero-cost cloud priority passed (mocked cloud)')

