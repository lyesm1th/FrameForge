"""Anonymous ZeroGPU Wan image-to-video. No tokens, purchases, paid routes or automatic retry."""
import io,json,re,threading,urllib.request,urllib.parse,uuid,tempfile
from pathlib import Path
from PIL import Image
BASE='https://zerogpu-aoti-wan2-2-fp8da-aoti-faster.hf.space'
HOST='zerogpu-aoti-wan2-2-fp8da-aoti-faster.hf.space'
LIMIT=35_000_000
LOCK=threading.Lock()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):raise ValueError('unexpected redirect')
OPENER=urllib.request.build_opener(NoRedirect())
def request(path,data=None,headers=None,timeout=25):
    if not path.startswith('/gradio_api/'):raise ValueError('not API')
    return OPENER.open(urllib.request.Request(BASE+path,data=data,headers=headers or {}),timeout=timeout)
def json_read(r,limit=1_000_000):
    raw=r.read(limit+1)
    if len(raw)>limit:raise ValueError('response size')
    return json.loads(raw)
def generated_path(url):
    u=urllib.parse.urlparse(url)
    if u.scheme!='https' or u.netloc!=HOST or u.query or u.fragment or not re.fullmatch(r'/gradio_api/file=/tmp/gradio/[a-f0-9]{64}/[A-Za-z0-9_.-]+\.mp4',u.path):raise ValueError('video path')
    return u.path
def supported_image(raw):
    if not 1<=len(raw)<=5_000_000:raise ValueError('image size')
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ('PNG','JPEG') or im.width*im.height>10_000_000:raise ValueError('image format')
        im=im.convert('RGB');im.thumbnail((1200,1200));buf=io.BytesIO();im.save(buf,'PNG');return buf.getvalue()
def generate(raw,prompt,seconds):
    if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=500 or seconds not in (1.5,2,3):raise ValueError('generation inputs')
    if not LOCK.acquire(blocking=False):raise RuntimeError('generation busy')
    try:
        image=supported_image(raw);boundary='frameforge'+uuid.uuid4().hex
        body=(f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="reference.png"\r\nContent-Type: image/png\r\n\r\n').encode()+image+f'\r\n--{boundary}--\r\n'.encode()
        with request('/gradio_api/upload',body,{'Content-Type':'multipart/form-data; boundary='+boundary}) as r:paths=json_read(r)
        if not isinstance(paths,list) or len(paths)!=1 or not isinstance(paths[0],str) or not paths[0].startswith('/tmp/gradio/'):raise ValueError('upload response')
        payload={'data':[{'path':paths[0],'orig_name':'reference.png','meta':{'_type':'gradio.FileData'}},prompt.strip(),4,'blur, deformed objects, geometry changes, text, flicker',seconds,1,1,42,False]}
        with request('/gradio_api/call/generate_video',json.dumps(payload).encode(),{'Content-Type':'application/json'}) as r:event=json_read(r)['event_id']
        if not isinstance(event,str) or not re.fullmatch('[a-f0-9]{32}',event):raise ValueError('event id')
        kind='';result=None
        with request('/gradio_api/call/generate_video/'+event,timeout=200) as r:
            import time
            deadline=time.monotonic()+240
            for line in r:
                if time.monotonic()>deadline or len(line)>1_000_000:raise TimeoutError('generation deadline')
                line=line.decode().strip()
                if line.startswith('event:'):kind=line.split(':',1)[1].strip()
                elif line.startswith('data:') and kind=='error':raise RuntimeError('ZeroGPU quota or generation error')
                elif line.startswith('data:') and kind=='complete':
                    result=json.loads(line[5:]);break
        if not isinstance(result,list) or not result or not isinstance(result[0],dict):raise RuntimeError('no generated video')
        path=generated_path(result[0]['url'])
        with request(path,timeout=30) as r:
            video=r.read(LIMIT+1)
        if not 1000<=len(video)<=LIMIT:raise ValueError('video size')
        from engine import DATA,inspect,run
        with tempfile.TemporaryDirectory(prefix='wan-',dir=DATA) as tmp:
            folder=Path(tmp);source=folder/'source.mp4';source.write_bytes(video)
            duration,audio=inspect(folder,source)
            if not 1<=duration<=5.1:raise ValueError('generated duration')
            if audio:
                # Wan image-to-video is silent; reject unexpected soundtrack without importing it.
                raise ValueError('unexpected audio stream')
        return video
    finally:LOCK.release()
