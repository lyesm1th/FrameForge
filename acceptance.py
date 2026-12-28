"""No external requests. Run on Windows using the project interpreter."""
from pathlib import Path
from unittest.mock import patch
import base64,hashlib,http.client,json,os,ssl,subprocess,tempfile,threading,time,zipfile
import numpy as np
import connections as c,engine,workflow,studio,render,mobile,routing,visual

def adapters():
    model='particle-ai/particle-1:free'
    zero=dict(prompt='0',completion='0')
    catalog=dict(data=[dict(id=model,architecture=dict(input_modalities=['image'],output_modalities=['text']),pricing=zero)])
    endpoint=dict(data=dict(endpoints=[dict(tag='particle-ai/fp8',status=0,pricing=zero)]))
    good=dict(model=model,choices=[dict(message=dict(content='{"objects":["box"]}'))])
    def frame():return b'\xff\xd8fixture'
    opts=dict(model='free',vision=True)
    with patch.object(c,'vault') as vault:
        vault.exists.return_value=True
        with patch.object(c,'call') as call:
            assert routing.describe(frame,dict(opts,vision=False)) is None
            call.assert_not_called()
        for fail in (ConnectionError(),TimeoutError(),ValueError(429),dict(model=model,choices=[dict(message=dict(content='{"objects":42}'))]),dict(model=model,choices=[dict(message=dict(content='bad JSON'))]),good):
            c.blocked=0
            with patch.object(c,'call',side_effect=[catalog,endpoint,dict(data=dict(free_model_daily_requests=dict(remaining=1))),fail]) as call:
                result=routing.describe(frame,opts)
                if fail is good:
                    assert result['objects']==['box']
                    body=call.call_args.args[1]
                    assert body['provider']['allow_fallbacks'] is False
                    assert body['messages'][0]['content'][1]['image_url']['url'].startswith('data:image/jpeg;base64,')
                else:
                    assert not result and c.blocked>time.time()
                    assert not routing.describe(frame,opts) and call.call_count==4
        c.blocked=0
        with patch.object(c,'call',side_effect=[catalog,endpoint,dict(data=dict(free_model_daily_requests=dict(remaining=0)))]) as call:
            assert not routing.describe(frame,opts) and call.call_count==3
        for bad in [dict(zero,image='0.001'),dict(prompt=0),dict(zero,request='1')]:
            c.blocked=0
            with patch.object(c,'call',side_effect=[catalog,dict(data=dict(endpoints=[dict(tag='particle-ai/fp8',status=0,pricing=bad)]))]) as call:
                assert not routing.describe(frame,opts) and call.call_count==2
        c.blocked=0
        with patch.object(c,'models',return_value=['gemma3:1b']),patch.object(c,'call',return_value=dict(message=dict(content='{"ids":"wrong"}'))):
            assert not c.choose('x',dict(model='gemma'),1)[0]
        with patch.object(c,'models',side_effect=ConnectionError()):
            assert not c.choose('x',dict(model='gemma'),1)[0]
        with patch.object(c,'models',return_value=['gemma3:1b','qwen3:0.6b']),patch.object(c,'call',side_effect=[TimeoutError(),dict(message=dict(content='{"ids":[0]}'))]):
            assert c.choose('x',dict(model='gemma'),1)==([0],'qwen3:0.6b')
    print('Adapters: offline, timeout, quota, schema, consent and pricing OK')

def tls(tmp):
    binary=os.environ.get('OPENSSL','openssl')
    key=tmp/'tls.key'
    cert=tmp/'tls.pem'
    subprocess.run([binary,'req','-new','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,capture_output=True)
    srv,code=mobile.create(studio.Handler,'127.0.0.1/32',cert,key,0,testing=True)
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    def get(path,login='',post=False):
        ctx=ssl.create_default_context(cafile=str(cert))
        client=http.client.HTTPSConnection('127.0.0.1',srv.server_port,context=ctx,timeout=5)
        h={'X-Studio':'1'}
        if login:h['Authorization']='Basic '+base64.b64encode(('studio:'+login).encode()).decode()
        client.request('POST' if post else 'GET',path,b'{}' if post else None,h)
        r=client.getresponse()
        r.read()
        return r.status
    try:
        assert get('/')==get('/history','bad')==401
        assert get('/',code)==get('/history',code)==200
        for path in ('/key','/test','/stop','/wifi','/profile'):assert get(path,code,True)==403
        assert srv.RequestHandlerClass.sanitize(srv.RequestHandlerClass.__new__(srv.RequestHandlerClass),dict(model='free',vision=True,consent=True))==dict(model='gemma',vision=False,consent=False)
        print('HTTPS loopback: trust, login, denied writes, local-only OK')
    finally:srv.shutdown();srv.server_close()

def pipeline(tmp):
    for module in (studio,workflow,engine,render):module.DATA=tmp
    server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
    studio.HOST='127.0.0.1:'+str(server.server_port)
    studio.URL='http://'+studio.HOST
    workflow.start()
    threading.Thread(target=server.serve_forever,daemon=True).start()
    def api(path,d=None,m=b''):
        client=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=12)
        h=json.dumps(d).encode() if d else b''
        client.request('POST' if d else 'GET',path,h+m,{'X-Studio':'1','X-Size':str(len(h))})
        r=client.getresponse()
        body=r.read()
        assert r.status==200,(path,r.status,body[:100])
        return json.loads(body) if r.getheader('Content-Type')=='application/json' else body
    run=engine.run
    run(tmp,'-f','lavfi','-i','testsrc2=s=320x240:r=30:d=2','-f','lavfi','-i','color=white:s=320x240:r=30:d=1','-f','lavfi','-i','sine=frequency=700:duration=5','-filter_complex','[0:v]split=2[a][b];[a][1:v][b]concat=n=3[v]','-map','[v]','-map','2:a','-c:v','libx264','-c:a','aac','sample.mp4')
    media=(tmp/'sample.mp4').read_bytes()
    key=hashlib.sha256(media).hexdigest()
    # Known text fixture to exercise caption timing without synthetic speech or a model download.
    cache=tmp/(key+'.small.uk.words.json')
    engine.save(cache,dict(segments=[[0,2,'Тест кадру'],[3,5,'Фінал']],words=[]))
    initial=cache.stat().st_mtime_ns
    d=dict(task='Тест',brand=next(iter(workflow.defaults)),model='local',shape='portrait',seconds=15,sizes=[len(media)])
    def wait(k):
        workflow.jobs.join()
        row=next(r for r in api('/history') if r['id']==k)
        assert row['progress']==100,(row,(tmp/k/'media.log').read_text(errors='replace')[-300:])
        return row
    t=time.monotonic()
    k=api('/create',d,media)
    state=wait(k)
    first=time.monotonic()-t
    assert state['shots']>=3 and state['silent']==1 and state['repeats'],state
    folder=tmp/k
    plan=engine.read(folder/'plan.json')
    assert len(plan['clips'])==2 and plan['settings']['subs']
    assert '00:00:02,000 --> 00:00:04,000' in (folder/'sub.srt').read_text(encoding='utf8')
    qa=engine.read(folder/'qa.json')
    assert abs(float(qa['format']['duration'])-4)<.1
    audio=np.frombuffer(run(folder,'-i','clip.mp4','-vn','-ac','1','-ar','16000','-f','s16le','-'),dtype='<i2').astype(float)
    assert 63000<len(audio)<65000 and 100<np.std(audio)<20000 and max(abs(audio))<32767
    assert api('/approve',dict(id=k))
    assert api('/schedule',dict(id=k,date='2030-02-03T12:30'))
    assert b'DTSTART:20300203T123000' in api('/calendar.ics')
    with zipfile.ZipFile(folder/'package.zip') as z:
        assert z.testzip() is None and set(z.namelist())=={'outline.txt','clip.mp4','cover.jpg','post.txt','sub.srt'}
    t=time.monotonic()
    rev=api('/revision',dict(d,id=k,subs=False))
    second=wait(rev)
    assert second['version']==2 and second['parent']==k and initial==cache.stat().st_mtime_ns
    def pixels(p):
        return np.frombuffer(run(p,'-ss','1','-i','clip.mp4','-frames:v','1','-vf','format=gray','-f','rawvideo','-'),dtype=np.uint8).reshape(1280,720).astype(float)
    delta=np.abs(pixels(folder)-pixels(tmp/rev))
    assert (delta[900:]>40).sum()>100
    print('Pipeline OK',round(first,2),round(time.monotonic()-t,2),'seconds, shots/silent/duplicates',state['shots'],state['silent'],state['repeats'],'audio RMS',round(np.std(audio)),'caption pixels',int((delta[900:]>40).sum()))
    # Ordinary non-key material must not be treated as a reliable person mask.
    for selected,expected in [('behind','side'),('clones','split')]:
        job=api('/create',dict(d,fx=selected,kind='Порада',fxTitle='Тест'),media)
        record=wait(job)
        assert engine.read(tmp/job/'effect.json')['actual']==expected and record['groups']==0
    from PIL import Image
    from io import BytesIO
    data=BytesIO()
    Image.new('RGB',(160,128),'#823caa').save(data,'PNG')
    upload=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
    upload.request('POST','/screen',data.getvalue(),{'X-Studio':'1'})
    screen=json.loads(upload.getresponse().read())
    assert (tmp/(screen+'.screen.png')).exists()
    record=wait(api('/create',dict(d,asset=screen,fx='saas'),media))
    assert record['effect']=='SaaS · скриншот' and not record['effectNote']
    parent=(folder/'clip.mp4').read_bytes()
    child=api('/point',dict(id=k,start=0,text='на 1–3 с зроби плавний наїзд, додай стрілку ліворуч'))
    updated=wait(child)
    assert updated['parent']==k and updated['resumed'] and updated['note']['ops']==['zoom','left']
    assert engine.read(tmp/child/'plan.json')['clips']==plan['clips']
    assert api('/'+k+'/clip.mp4')==parent and cache.stat().st_mtime_ns==initial
    from directions import parse
    assert parse('тут прибери графіку',1,2,4)['ops']==['clear']
    assert parse('стрілка праворуч',1,2,4)['ops']==['right']
    for cmd in ['на 0–99 с зум','зум, вигадати цифру','зум; cmd.exe','не додавай стрілку']:
        try:parse(cmd,0,1,4)
        except ValueError:continue
        raise AssertionError(cmd)
    print('Point revision, parent, ASR and bounds OK')
    print('Safe fallbacks and uploaded screenshot OK')
    server.shutdown()
    server.server_close()

if __name__=='__main__':
    adapters()
    with tempfile.TemporaryDirectory(dir=engine.DATA) as root:
        tls(Path(root))
        pipeline(Path(root))
