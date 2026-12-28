"""Only text leaves the laptop, on explicit per-job authorization."""
import ctypes as c
from ctypes import wintypes as w
import http.client,json,time
from pathlib import Path

class Blob(c.Structure):
    _fields_=[('size',w.DWORD),('ptr',c.c_void_p)]

def protect(data,unlock=False):
    buf=c.create_string_buffer(data)
    src=Blob(len(data),c.addressof(buf))
    out=Blob()
    api=c.windll.crypt32
    fn=api.CryptUnprotectData if unlock else api.CryptProtectData
    if not fn(c.byref(src),None,None,None,None,1,c.byref(out)):
        raise ValueError('DPAPI')
    try:return c.string_at(out.ptr,out.size)
    finally:c.windll.kernel32.LocalFree(c.c_void_p(out.ptr))

vault=Path(__file__).resolve().parent/'studio_data'/'router.dpapi'
def configure(value):
    if value=='':
        vault.unlink(missing_ok=True)
        return
    if not 12<=len(value)<=512 or not value.isascii() or not value.isalnum() and any(not (x.isalnum() or x in '_-.') for x in value):
        raise ValueError()
    tmp=vault.with_suffix('.tmp')
    tmp.write_bytes(protect(value.encode()))
    tmp.replace(vault)

def call(path,body=None,cloud=False,auth=False):
    conn=http.client.HTTPSConnection('openrouter.ai',timeout=30) if cloud else http.client.HTTPConnection('127.0.0.1',11434,timeout=75 if body else 2)
    headers={'Content-Type':'application/json'}
    if auth and cloud:headers['Authorization']='Bearer '+protect(vault.read_bytes(),True).decode()
    try:
        conn.request('POST' if body else 'GET',path,json.dumps(body) if body else None,headers)
        r=conn.getresponse()
        if r.status!=200:raise ValueError(r.status)
        return json.loads(r.read(8000000))
    finally:conn.close()

def models():
    return [m['name'] for m in call('/api/tags')['models'] if m['name'] in ('gemma3:1b','qwen2.5:0.5b','qwen2.5:1.5b','qwen3:0.6b')]

def free():
    from routing import route
    return route(False)

def director_free(exclude=()):
    from routing import director_route
    return director_route(exclude)

def quota():
    data=call('/api/v1/key',cloud=True,auth=True)['data']
    daily=data['free_model_daily_requests']
    remaining=daily['remaining']
    if type(remaining) is not int or remaining<=0:raise ValueError('Free quota unavailable')
    return remaining

def status(test=False):
    result=dict(saved=vault.exists(),local=[],router='Без запиту')
    try:result.update(local=models(),online=True)
    except Exception:result.update(online=False)
    if test:
        try:
            model,_=director_free()
            remaining=quota()
            result['router']='Ключ чинний · '+model+' · $0 · '+str(remaining)+' запитів до кінця доби UTC'
        except Exception:result['router']='Ключ, сервіс або ціна не підтверджені'
    return result

blocked=0
def choose(prompt,options,count):
    global blocked
    route=options['model']
    if route=='local':return [],'Шаблон'
    adapters=[]
    try:
        available=models()
        preferred=options.get('preferred','gemma3:1b')
        adapters=sorted(available,key=lambda m:(m!=preferred,m!='gemma3:1b'))[:2]
    except Exception:pass
    if route=='free' and options.get('consent') is True and vault.exists() and time.time()>blocked:
        adapters.insert(0,'openrouter/free')
    for model in adapters:
        cloud=model=='openrouter/free'
        try:
            body=dict(model=model,messages=[dict(role='user',content=prompt)],stream=False)
            if cloud:
                _,rule=free()
                quota()
                body.update(max_tokens=200,provider=rule)
                msg=call('/api/v1/chat/completions',body,True,True)['choices'][0]['message']
            else:
                body.update(format='json',options=dict(num_predict=160,temperature=0))
                msg=call('/api/chat',body)['message']
            ids=json.loads(msg['content'])['ids']
            if not isinstance(ids,list):raise ValueError()
            valid=list(dict.fromkeys(i for i in ids if type(i)==int and 0<=i<count))
            if valid:return valid,model
            raise ValueError()
        except Exception:
            if cloud:blocked=time.time()+3600
    return [],'Шаблон · моделі недоступні або відповідь відхилено'
