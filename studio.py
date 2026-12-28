from workflow import *
import webbrowser, sys, secrets, threading, hashlib, shutil
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
HOST='127.0.0.1:8765'
URL='http://'+HOST
class Handler(BaseHTTPRequestHandler):
    remote=False
    def sanitize(self,d):
        if self.remote:d.update(vision=False,consent=False,model='gemma')
        return d
    timeout=90
    def log_message(self,*args):pass
    def log_error(self,*args):pass
    def valid(self):
        return self.headers.get('Host')==HOST and self.headers.get('Sec-Fetch-Site','none') in ('same-origin','none') and self.headers.get('Origin',URL)==URL
    def reply(self,data,kind='application/json',code=200):
        if not isinstance(data,bytes): data=json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if not self.valid(): return self.send_error(403)
        if self.path=='/': return self.reply((ROOT/'studio.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/health':return self.reply(b'FrameForge/12','text/plain')
        if self.path in ('/app.js','/nodeboard.js'):return self.reply((ROOT/self.path[1:]).read_bytes(),'text/javascript; charset=utf-8')
        if self.path=='/nodeboard.css':return self.reply((ROOT/'nodeboard.css').read_bytes(),'text/css; charset=utf-8')
        if self.path=='/profiles':return self.reply(dict(profiles(),demo=not self.remote and (ROOT/'tests'/'v7'/'compare.mp4').exists()))
        if self.path=='/connections':return self.reply(status())
        if re.fullmatch(r'/[a-f0-9]{32}/story\.json',self.path):
            folder=DATA/self.path.split('/')[1]
            if (folder/'plan.json').exists() and read(folder/'state.json')['progress']==100:
                return self.reply(read(folder/'plan.json').get('auto_story',[]))
        if self.path=='/scores':
            from beat_sync import library
            return self.reply(library(DATA))
        if re.fullmatch(r'/score/[a-f0-9]{64}',self.path):
            from beat_sync import audio_path
            try:p=audio_path(DATA,self.path.rsplit('/',1)[1])
            except ValueError:return self.send_error(404)
            n=p.stat().st_size
            m=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
            a,b=(int(m[1]),min(n-1,int(m[2] or n-1))) if m else (0,n-1)
            if a>b:return self.send_error(416)
            self.send_response(206 if m else 200)
            if m:self.send_header('Content-Range',f'bytes {a}-{b}/{n}')
            self.send_header('Content-Type','audio/wav');self.send_header('Accept-Ranges','bytes');self.send_header('Content-Length',str(b-a+1));self.end_headers()
            with p.open('rb') as stream:
                stream.seek(a);left=b-a+1
                while left:
                    block=stream.read(min(left,262144))
                    if not block:break
                    self.wfile.write(block);left-=len(block)
            return
        if re.fullmatch(r'/[a-f0-9]{32}/(outline\.txt|cover\.jpg|post\.txt|package\.zip)',self.path):
            p=DATA/self.path[1:]
            if p.exists() and read(p.parent/'state.json')['progress']==100:
                return self.reply(p.read_bytes(),{'.jpg':'image/jpeg','.zip':'application/zip','.txt':'text/plain; charset=utf-8'}[p.suffix])
        if self.path=='/calendar.ics':
            from edition import calendar
            return self.reply(calendar(read(p) for p in DATA.glob('*/state.json')),'text/calendar; charset=utf-8')
        if self.path=='/history':
            return self.reply([read(p) for p in sorted(DATA.glob('*/state.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:40]])
        previews={'/effects-demo.mp4':'effects-v6/FrameForge-10.mp4',
                  '/compare-v7.mp4':'v7/compare.mp4',
                  '/real-demo.mp4':'real-effects-demo/FrameForge_Real_75s.mp4',
                  '/autopilot-demo.mp4':'v8-pilot/FrameForge-Auto.mp4',
                  '/autopilot-effects.mp4':'v8-effects-pilot/FrameForge-Effects.mp4'}
        demo=not self.remote and self.path in previews
        if demo or re.fullmatch('/[a-f0-9]{32}/clip[.]mp4',self.path):
            p=ROOT/'tests'/previews[self.path] if demo else DATA/self.path[1:]
            if p.exists() and (demo or read(p.parent/'state.json')['progress']==100):
                n=p.stat().st_size
                m=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
                start,end=(int(m[1]),min(n-1,int(m[2] or n-1))) if m else (0,n-1)
                if start>end:return self.send_error(416)
                self.send_response(206 if m else 200)
                if m:self.send_header('Content-Range',f'bytes {start}-{end}/{n}')
                self.send_header('Accept-Ranges','bytes')
                self.send_header('Content-Type','video/mp4')
                self.send_header('Content-Length',str(end-start+1))
                self.end_headers()
                with p.open('rb') as f:
                    f.seek(start)
                    left=end-start+1
                    while left:
                        chunk=f.read(min(left,262144))
                        if not chunk:break
                        self.wfile.write(chunk)
                        left-=len(chunk)
                return
        self.send_error(404)
    def do_POST(self):
        if not self.valid() or self.headers.get('X-Studio')!='1':return self.send_error(403)
        if self.path=='/generate-video' and not self.remote:
            try:
                h=int(self.headers['X-Size']);n=int(self.headers['Content-Length'])
                if not (0<h<=8192 and h<n<=h+5_000_000):raise ValueError('input size')
                d=json.loads(self.rfile.read(h))
                if d.get('consent') is not True:raise ValueError('consent')
                raw=self.rfile.read(n-h)
                if len(raw)!=n-h:raise ValueError('incomplete image')
                from wan_free import generate
                return self.reply(generate(raw,d['prompt'],d['seconds']),'video/mp4')
            except Exception:
                return self.reply('Wan: безкоштовна квота, черга або помилка генерації. Платний маршрут не використано.',code=400)
        if self.path=='/soundtrack':
            try:
                from beat_sync import upload
                n=int(self.headers['Content-Length'])
                if not 100<=n<=40000000 or shutil.disk_usage(DATA).free<300000000:raise ValueError()
                from urllib.parse import unquote
                return self.reply(upload(self.rfile.read(n),DATA,unquote(self.headers.get('X-Audio-Name',''))))
            except Exception:return self.reply('Потрібен підтримуваний аудіофайл до 40 МБ. Перевірте формат і вільне місце.',code=400)
        if self.path=='/dictate':
            try:
                from directions import dictate
                n=int(self.headers['Content-Length'])
                if not 1<=n<=2500000 or jobs.unfinished_tasks:raise ValueError()
                return self.reply(dictate(self.rfile.read(n)))
            except Exception:return self.reply('Не вдалося розпізнати. Перевірте запис і дочекайтеся завершення черги.',code=400)
        if self.path=='/screen' and not self.remote:
            try:
                import io
                from PIL import Image,ImageOps
                n=int(self.headers['Content-Length'])
                if not 1<=n<=5000000:raise ValueError()
                raw=self.rfile.read(n)
                name=hashlib.sha256(raw).hexdigest()
                with Image.open(io.BytesIO(raw),formats=['PNG','JPEG']) as im:
                    if im.width*im.height>10000000 or min(im.size)<32:raise ValueError()
                    clean=ImageOps.exif_transpose(im).convert('RGB')
                    clean.thumbnail((1920,1920))
                    clean.info.clear()
                    clean.save(DATA/(name+'.screen.png'))
                return self.reply(name)
            except Exception:return self.reply('Потрібен PNG або JPG до 5 МБ та 10 Мп',code=400)
        if self.path!='/create':
            try:
                n=int(self.headers['Content-Length'])
                if not 0<n<=(750000 if self.path=="/profile" else 16384):raise ValueError()
                d=self.sanitize(json.loads(self.rfile.read(n)))
                if self.path=='/wifi' and not self.remote:
                    from mobile import switch
                    try:return self.reply(switch(Handler,DATA,d.get('enable') is True))
                    except Exception:return self.reply('Перевірте interface.txt, сертифікат TLS і ключ. Див. MOBILE.md',code=400)
                if self.path=='/references' and not self.remote:
                    from visual import references
                    if jobs.unfinished_tasks:return self.reply('Дочекайтеся завершення монтажу',code=409)
                    if d['brand'] not in defaults:raise ValueError()
                    return self.reply(references(DATA/'references'/d['brand']))
                with mutex:
                    if self.path=='/retry':return self.reply(retry(find_job(d['id'])))
                    if self.path=='/profile':update_profile(d)
                    elif self.path=='/key':configure(d['key'])
                    elif self.path=='/test':return self.reply(status(True))
                    elif self.path=='/stop':
                        if jobs.unfinished_tasks:return self.reply('Спочатку дочекайтеся черги',code=409)
                        threading.Thread(target=self.server.shutdown).start()
                    elif self.path in ('/point','/approve','/revision','/schedule','/metrics'):
                        folder=find_job(d['id'])
                        state=read(folder/'state.json')
                        if state['progress']!=100:raise ValueError()
                        if self.path=='/point':
                            try:return self.reply(pinpoint(folder,d))
                            except (ValueError,TypeError,KeyError) as exc:
                                from directions import HINT
                                return self.reply(str(exc) if isinstance(exc,ValueError) and str(exc).startswith(('Спробуйте','Вкажіть','Розділіть','До 12')) else HINT,code=400)
                        if self.path=='/revision':
                            ids=[s['file'] for s in read(folder/'sources.json')]
                            return self.reply(enqueue(ids,d,folder))
                        if self.path=='/approve':state['approved']=True
                        elif self.path=='/schedule':
                            from datetime import datetime
                            if not state.get('approved'):raise ValueError()
                            state['date']=datetime.fromisoformat(d['date']).isoformat(timespec='minutes')
                        else:
                            views,likes=int(d['views']),int(d['likes'])
                            if not 0<=likes<=views:raise ValueError()
                            state.update(views=views,likes=likes)
                        save(folder/'state.json',state)
                    else:raise ValueError()
                return self.reply(True)
            except Exception:return self.reply('Перевірте введені дані',code=400)
        tmp=DATA/(secrets.token_hex(12)+'.part')
        try:
            n=int(self.headers['Content-Length'])
            h=int(self.headers['X-Size'])
            if not 0<h<=16384<n<=2**30 or shutil.disk_usage(DATA).free<n+2**30: raise ValueError()
            opts=self.sanitize(json.loads(self.rfile.read(h)))
            sizes=opts['sizes']
            if not (1<=len(sizes)<=6 and all(type(s)==int and s>0 for s in sizes) and sum(sizes)==n-h):raise ValueError()
            ids=[]
            for size in sizes:
                digest=hashlib.sha256()
                with tmp.open('wb') as out:
                    while size:
                        chunk=self.rfile.read(min(1048576,size))
                        if not chunk:raise ValueError()
                        digest.update(chunk)
                        out.write(chunk)
                        size-=len(chunk)
                ids.append(digest.hexdigest())
                dest=DATA/(ids[-1]+'.media')
                if dest.exists():tmp.unlink()
                else:tmp.rename(dest)
            with mutex:job=enqueue(ids,opts)
        except Exception:
            tmp.unlink(missing_ok=True)
            return self.reply('Перевірте файли, параметри та місце на диску',code=400)
        self.reply(job)
def make_server():
    ThreadingHTTPServer.allow_reuse_address=False
    return ThreadingHTTPServer(('127.0.0.1',8765),Handler)
if __name__=='__main__':
    server=make_server()
    start()
    if '--test' not in sys.argv:webbrowser.open(URL)
    server.serve_forever()
