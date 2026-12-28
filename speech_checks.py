"""Guard auto captions, mixed uploads and conservative normalization."""
import tempfile
from pathlib import Path
from unittest.mock import patch
import workflow as w
import engine as e
from speech import normalize,readable
from director import frames_for_captions

words=[[0,.1,'польські'],[.1,.4,'брами,'],[.5,.7,'Wisniowski!'],[.75,.95,'польський'],
       [1,1.2,'браме'],[1.3,1.7,'42'],[1.7,1.9,'%'],[2,2.2,'CRM'],[2.2,2.8,'-системою.']]
fixed,log=normalize(words)
assert [x[2] for x in fixed]==['Польські','Брами,','WIŚNIOWSKI!','польський','браме','42%','CRM-системою.']
assert words[0][2]=='польські' and normalize(words,'en')[0]==words
assert normalize([[0,.15,'за'],[.5,.9,'бчастин']])[0][0][2]=='за'
assert readable([[(0,.06,'І'),(.06,.5,'ви')]])==[[(0,.5,'І ви')]]
assert readable([[(0,.2,'І'),(.22,.5,'ви')]])[0][0][1]==.22
with tempfile.TemporaryDirectory(dir=e.DATA) as temp,patch.object(w,'DATA',Path(temp)),patch.object(w.jobs,'put'):
    def make(ids,**options):
        k=w.enqueue(ids,dict(brand=next(iter(w.defaults)),task='Тест',shape='portrait',model='local',seconds=15,**options))
        return e.read(Path(temp)/k/'request.json')['opts']
    assert make(['a'])['subs']
    assert not make(['a'],burned='off')['subs']
    assert not make(['b'],burned='present')['subs']
    assert not make(['b'])['subs']
    assert make(['b'],burned='absent')['subs']
    assert make(['a','b'],broll=True)['subs']
    mixed=make(['b','a'])
    assert mixed['subs'] and mixed['protected']==[0]
    cues=frames_for_captions([[0,0,1,'A'],[1,0,1,'B']],[dict(words=[[0,.9,'A']]),dict(words=[[0,.9,'B']])],mixed['protected'])
    assert cues==[[(1,1.9,'B')]]
print('Automatic, opt out, remembered captions, mixed sources, spelling, timing OK')
