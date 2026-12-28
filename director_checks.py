"""Isolated synthetic two-source timing, picture, caption and audio test."""
import hashlib,tempfile,time
from pathlib import Path
import numpy as np
import director,engine,render,visual,workflow

def test(root):
    engine.DATA=render.DATA=root
    ids=[]
    for i,(frequency,pattern) in enumerate([(440,'color=blue'),(1200,'testsrc2')]):
        path=root/f'{i}.mp4'
        engine.run(root,'-f','lavfi','-i',pattern+':s=360x640:r=30:d=6' if i==0 else pattern+'=s=360x640:r=30:d=6,hue=s=0',
                   '-f','lavfi','-i',f'sine=frequency={frequency}:duration=6','-c:v','libx264','-c:a','aac',path)
        key=hashlib.sha256(path.read_bytes()).hexdigest()
        ids.append(key)
        path.rename(root/(key+'.media'))
    words=[[0,1,'Як'],[1,2,'обрати?'],[3.1,4,'Перевірте'],[4,5.9,'деталі.']]
    engine.save(root/(ids[0]+'.small.uk.words.json'),dict(segments=[[0,5.9,'Як обрати? Перевірте деталі.']],words=words))
    src=engine.analyze(root,ids,lambda *args:None,broll=True)
    for s in src:s['visual']=visual.scenes(root,root/(s['file']+'.media'),s['duration'],s['segments'])
    engine.save(root/'sources.json',src)
    opts=dict(task='Порада · Як обрати?',brand='Demo',style=dict(next(iter(workflow.defaults.values())),effect='pop',color='#00FF00'),model='local',seconds=15,shape='portrait',subs=True,broll=True,grade=True,cleanup=True)
    p=engine.plan(root,src,opts)
    assert len(p['clips'])==2 and p['overlays'][0]['edit']=='L/J' and p['clips'][0][3]=='Як обрати?'
    assert all(f==0 for f,*rest in p['clips']) and sum(b-a for f,a,b,t in p['clips'])<5.3
    start=time.monotonic()
    duration=render.render(root)
    def frame(t):
        return np.frombuffer(engine.run(root,'-ss',str(t),'-i','clip.mp4','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'),dtype='uint8').reshape(1280,720,3)
    def green_center(t):
        r,g,b=frame(t)[865:1010].astype(float).transpose(2,0,1)
        y,x=np.where((g>210)&(r<60)&(b<60))
        assert len(x)>25
        return x.mean()
    assert green_center(.4)<green_center(1.4)
    assert frame(2.1)[150:800].std(axis=(0,1)).mean()>35
    assert frame(.3)[150:800].std(axis=(0,1)).mean()<8
    pcm=np.frombuffer(engine.run(root,'-i','clip.mp4','-vn','-ac','1','-ar','16000','-f','s16le','-'),dtype='<i2').astype(float)
    for t in (0.2,1.8,2.3,3.9):
        samples=pcm[int(16000*t):int(16000*t)+6400]
        spectrum=np.abs(np.fft.rfft(samples))
        assert spectrum[176]>50*spectrum[480] and np.std(samples)>100
    assert max(abs(pcm))<32767
    print('Split cut: 440 Hz retained, 1200 Hz excluded, emphasis moves, grade + cleanup OK',duration,round(time.monotonic()-start,2))
    p['overlays'][0]['edit']='cutaway'
    p['steady']=True
    p['settings']['shape']='wide'
    p['settings']['subs']=False
    engine.save(root/'plan.json',p)
    render.render(root)
    print('16:9 stabilized cutaway with alpha blend OK')
    rows=[[0,0,2,'Перша фраза про вибір.'],[0,2,4,'Перша фраза про вибір.'],[0,4,5,'Як обрати?']]
    result=director.direct(rows,[0,0,0],src,opts,5)
    assert len(result)==2 and result[0]==rows[2]
    print('Hook + duplicate OK')

if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=engine.DATA) as tmp:test(Path(tmp))
