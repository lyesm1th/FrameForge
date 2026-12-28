"""Local integration test. Uses only a generated synthetic silent test pattern."""
import studio as s,threading,json,http.client,time,tempfile
from connections import protect
def test(media=None):
    server=s.make_server()
    s.start()
    threading.Thread(target=server.serve_forever,daemon=True).start()
    def request(path,d=None,m=b''):
        c=http.client.HTTPConnection('127.0.0.1',8765,timeout=15)
        h=json.dumps(d).encode() if d else b''
        c.request('POST' if d else 'GET',path,h+m,{'X-Studio':'1','X-Size':str(len(h))})
        r=c.getresponse()
        data=r.read()
        assert r.status==200,(path,r.status,data[:100])
        return json.loads(data) if r.getheader('Content-Type')=='application/json' else data
    assert protect(protect(b'test'),True)==b'test'
    assert request('/health')==b'FrameForge/6'
    assert b'FrameForge' in request('/')
    if not media:
        with tempfile.TemporaryDirectory(dir=s.DATA) as tmp:
            s.run(s.Path(tmp),'-f','lavfi','-i','testsrc2=s=320x240:r=24:d=4','-c:v','libx264','sample.mp4')
            media=(s.Path(tmp)/'sample.mp4').read_bytes()
    d=dict(task='Сервіс після продажу',brand=next(iter(s.defaults)),shape='portrait',seconds=15,model='gemma',subs=False,sizes=[len(media)])
    a=request('/create',d,media)
    b=request('/create',dict(d,sizes=[20000]),b'x'*20000)
    def wait(k):
        for _ in range(300):
            item=next(x for x in request('/history') if x['id']==k)
            if item['progress'] in (-1,100):return item
            time.sleep(1)
        raise TimeoutError()
    first=wait(a)
    print(first,flush=True)
    assert first['progress']==100 and wait(b)['progress']==-1
    assert request('/'+a+'/package.zip').startswith(b'PK')
    assert request('/'+a+'/cover.jpg').startswith(b'\xff\xd8')
    assert request('/'+a+'/clip.mp4')[4:8]==b'ftyp'
    assert request('/approve',dict(id=a))
    rev=request('/revision',dict(d,id=a,task='Гарантія',model='local',shape='square'))
    row=wait(rev)
    assert row['progress']==100 and row['version']==2 and row['parent']==a,row
    print('QA OK',a,b,rev)
    server.shutdown()
if __name__=='__main__':test()
