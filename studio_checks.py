"""V5 isolated acceptance. No network or private media required."""
import copy,hashlib,json,os,subprocess,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
import engine as e,workflow as wf,render,quality,profiles,connections,director

def use(root):
    wf.DATA=e.DATA=render.DATA=root
def sample(root):
    e.run(root,'-f','lavfi','-i','testsrc2=size=384x216:rate=30:duration=4',
          '-f','lavfi','-i','sine=frequency=600:duration=4','-c:v','libx264','-c:a','aac','source.mp4')
    path=root/'source.mp4'
    key=hashlib.sha256(path.read_bytes()).hexdigest()
    path.rename(root/(key+'.media'))
    e.save(root/(key+'.small.uk.words.json'),dict(segments=[[0,2,'Що?'],[2,4,'Відповідь.']],
        words=[[.05,1.9,'Що?'],[2.1,3.9,'Відповідь.']]))
    return key

def create(key,kind='Порада'):
    return wf.enqueue([key],dict(task='Монтаж',kind=kind,brand=next(iter(wf.defaults)),
                       shape='portrait',seconds=15,model='local',subs=True,consent=False))
def interrupt(root):
    use(root)
    key=next(root.glob('*.media')).stem
    original=render.run
    def stop(folder,*args,**kwargs):
        if args[-1]=='clip.mp4' and '-filter_complex' in args:
            proc=subprocess.Popen([e.BIN/'ffmpeg.exe','-v','error','-re',*args],cwd=folder,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
            for _ in range(100):
                if (folder/'clip.mp4').exists():break
                time.sleep(.02)
            assert proc.poll() is None and (folder/'clip.mp4').exists()
            proc.terminate()
            proc.wait()
            os._exit(42)
        return original(folder,*args,**kwargs)
    render.run=stop
    wf.start()
    create(key)
    wf.jobs.join()
    raise AssertionError('render was not interrupted')

def recovery(root):
    key=sample(root)
    cache=root/(key+'.small.uk.words.json')
    old=cache.stat().st_mtime_ns
    r=subprocess.run([sys.executable,__file__,'interrupt',root],timeout=45)
    assert r.returncode==42,r
    path=next(root.glob('*/state.json'))
    assert e.read(path)['progress']==72
    with patch.object(wf,'analyze',side_effect=AssertionError('ASR repeated')),patch.object(connections,'call',side_effect=AssertionError('network')):
        wf.start()
        wf.jobs.join()
    state=e.read(path)
    assert state['progress']==100 and state['resumed'] and cache.stat().st_mtime_ns==old,state
    assert state['review']['geometry'][0]['fill']<.5
    print('Interrupted FFmpeg -> restart, cached plan, no ASR, wide to portrait OK')
    with patch.object(wf,'render',side_effect=OSError('test')):
        new=create(key,'Демонстрація')
        wf.jobs.join()
    failed=root/new
    assert e.read(failed/'state.json')['retryable']
    tries=[]
    def fail_once(folder):
        tries.append(1)
        if len(tries)==1:raise subprocess.CalledProcessError(1,'ffmpeg')
        return render.render(folder)
    with patch.object(wf,'analyze',side_effect=AssertionError()),patch.object(wf,'render',side_effect=fail_once):
        wf.retry(failed)
        wf.jobs.join()
    assert e.read(failed/'state.json')['progress']==100 and e.read(failed/'plan.json')['static']
    assert e.read(failed/'state.json')['failures'] and (failed/'first_plan.json').exists()
    with patch.object(wf,'render',side_effect=OSError('test')):
        bad=create(key,'Реклама')
        wf.jobs.join()
    broken=root/bad
    (broken/'plan.json').write_text('{')
    wf.retry(broken)
    wf.jobs.join()
    assert e.read(broken/'state.json')['progress']==100 and cache.stat().st_mtime_ns==old
    assert any(broken.glob('invalid-*.json'))
    print('Invalid plan rebuilt, ASR cache unchanged')
    print('Failed job -> manual retry -> static graphics recovery OK')
    with patch.object(wf.jobs,'put'):
        request=dict(task='Тест',model='local',brand=next(iter(wf.defaults)),shape='portrait',seconds=15,subs=True)
        wf.enqueue([key],dict(request,burned='present'))
        repeated=wf.enqueue([key],dict(request,burned='unknown'))
        options=e.read(root/repeated/'request.json')['opts']
        assert options['burned']=='present' and not options['subs']
    return path.parent

def defects(folder):
    import numpy as np
    pattern=np.zeros((3,108,192),dtype=np.uint8)
    assert not quality.text_like(pattern)
    pattern[:,70:78,40:150:9]=255
    assert quality.text_like(pattern)
    p=e.read(folder/'plan.json')
    sources=e.read(folder/'sources.json')
    for mutation in ('graphic','subtitle','clip','label'):
        bad=copy.deepcopy(p)
        if mutation=='graphic':bad['graphics'][0]['x']=9
        if mutation=='subtitle':bad['cues'][0][0][1]=999
        if mutation=='clip':bad['clips'][0][1]=-1
        if mutation=='label':bad['settings']['style']['label']=r'{\pos(0,0)}'
        try:quality.validate(bad,sources)
        except ValueError:continue
        raise AssertionError(mutation)
    bad=copy.deepcopy(p)
    bad['clips'][0][3]='English sentence longer than expected 555'
    notes=quality.validate(bad,sources)
    assert any('Абетка' in x for x in notes) and any('Числа' in x for x in notes)
    for kind in profiles.TYPES:
        cp=copy.deepcopy(p)
        cp.update(goal=kind,profile=profiles.preset(kind))
        cp['settings']['style']['effect']='auto'
        marks=profiles.graphics(cp)
        assert marks and marks[0]['kind']==cp['profile']['art']
        cp['graphics']=marks
        quality.validate(cp,sources)
    original=quality.audit(folder,p,sources)
    assert not original['black'],original
    e.run(folder,'-y','-i','clip.mp4','-vf',"drawbox=color=black:t=fill:enable='eq(n,30)'",'-c:a','copy','flash.mp4')
    (folder/'flash.mp4').replace(folder/'clip.mp4')
    assert quality.audit(folder,p,sources)['black'][0][0]==1
    for pattern,sound in [('color=black','anullsrc=r=48000:cl=stereo'),('color=red','aevalsrc=1.2*sin(2*PI*500*t):s=48000')]:
        e.run(folder,'-y','-f','lavfi','-i',pattern+':size=360x640:rate=30:duration=4',
              '-f','lavfi','-i',sound,'-t','4','-c:v','libx264','-c:a','aac','clip.mp4')
        e.save(folder/'qa.json',json.loads(e.run(folder,'-show_format','-show_streams','-of','json','clip.mp4',probe=True)))
        q=quality.audit(folder,p,sources)
        assert q['still']
        if pattern=='color=black':assert q['silence'] and q['black']
        else:assert q['sample_peak']>=1 and not q['black'],q
    print('Unsafe layers, timing, bounds, script, numeric mismatch, silence, clipping, freeze and black OK')

if __name__=='__main__':
    if len(sys.argv)>1:interrupt(Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory(dir=e.DATA) as tmp:
            use(Path(tmp))
            defects(recovery(Path(tmp)))
