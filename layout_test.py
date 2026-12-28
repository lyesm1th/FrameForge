import studio as s
import subprocess,tempfile,threading,os
from pathlib import Path
class Test(s.Handler):
    def do_GET(self):
        if self.path=='/wrapper':
            self.send_response(200)
            self.send_header('Content-Type','text/html')
            self.end_headers()
            self.wfile.write(f'<title>waiting</title><iframe width="{width}" height="844" src="/"></iframe>'.encode())
            return
        if self.path!='/':return super().do_GET()
        html=(s.ROOT/'studio.html').read_text(encoding='utf8')
        js=(s.ROOT/'app.js').read_text(encoding='utf8')
        js+=r"""
setTimeout(()=>{
 const measurements=[]
 function check(){
  const d=document.documentElement
  const box=document.querySelector('dialog[open]')
  measurements.push([d.clientWidth,d.scrollWidth,box?box.scrollWidth-box.clientWidth:0])
 }
 check()
 $('styles').click()
 check()
 $('styleBox').close()
 $('connect').click()
 check()
 $('settings').close()
 parent.document.title='TEST'+JSON.stringify(measurements)+'BRANDS'+$('brand').options.length
},2000)
"""
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(html.replace('</style>','::-webkit-scrollbar{display:none}</style>').replace('<script src="/app.js"></script>','<script>'+js+'</script>').encode())
server=s.ThreadingHTTPServer(('127.0.0.1',0),Test)
s.HOST=f'127.0.0.1:{server.server_port}'
s.URL='http://'+s.HOST
threading.Thread(target=server.serve_forever,daemon=True).start()
for width in (375,430,1366):
    root=tempfile.mkdtemp(dir=s.DATA)
    r=subprocess.run([os.environ['CHROME'],'--headless','--disable-background-networking','--disable-gpu','--no-first-run','--user-data-dir='+root,f'--window-size={width},844','--virtual-time-budget=5000','--dump-dom',s.URL+'/wrapper'],capture_output=True,timeout=30)
    title=s.re.search(r'<title>(.*?)</title>',r.stdout.decode('utf8'))[1]
    print(width,title)
    assert title.endswith('BRANDS2')
    assert all(x==width and x==y and z==0 for x,y,z in s.json.loads(title[4:-7]))
server.shutdown()
