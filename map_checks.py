from montage_map import check_map,ordered,annotate
def s(d):return dict(duration=d,words=[],visual={'shots':[{'keyframe':d/2,'score':5}]})
cards,order=check_map({'sceneMap':[{'prompt':'стоп-кадр'},{'prompt':'зум','effect':'none'},{'effect':'arrow','transition':'fade'}],'mapOrder':True},3)
sources=[s(3),s(2),s(4)]
opts=dict(seconds=15,sceneMap=cards,mapOrder=order,style={'accent':True})
clips=ordered([],[],sources,opts)
assert [x[0] for x in clips]==[0,1,2] and sum(b-a for _,a,b,_ in clips)==9
data={'clips':clips,'auto_story':[dict(scene=i,source=i,start=0,end=sources[i]['duration'],effect='none') for i in range(3)]}
annotate(data,opts,sources)
assert [x['effect'] for x in data['auto_story']]==['freeze','none','arrow']
assert data['auto_story'][2]['map_transition']=='fade'
try:check_map({'sceneMap':[{'effect':'shell'}]},1)
except ValueError:pass
else:raise AssertionError('unsafe effect accepted')
print('montage map checks OK')
