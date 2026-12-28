from engine import *
import threading,queue,time,zipfile,shutil
from render import render
from connections import status,configure
jobs=queue.Queue()
mutex=threading.RLock()
defaults={'Польські Брами':dict(color='#77e5c0',font='Arial',cta='Напишіть нам для консультації.',tone='Дізнайтеся більше разом із нами.',pace='normal',shape='portrait',accent=True,effect='bar',logo=''),
          'WIŚNIOWSKI':dict(color='#69a9ff',font='Calibri',cta='Зверніться за консультацією.',tone='Зверніть увагу на деталі.',pace='slow',shape='portrait',accent=True,effect='bar',logo='')}
def profiles():
    p=DATA/'profiles.json'
    return read(p) if p.exists() else dict(active=next(iter(defaults)),brands=defaults)
def update_profile(d):
    conf=profiles()
    brand=d['brand']
    s=d['style']
    import hashlib,base64
    s['logo']=conf['brands'][brand].get('logo','')
    if d.get('remove'):s['logo']=''
    if d.get('png'):
        png=base64.b64decode(d['png'],validate=True)
        if not png.startswith(b'\x89PNG\r\n\x1a\n') or not all(0<int.from_bytes(png[k:k+4],'big')<=2048 for k in (16,20)):raise ValueError()
        s['logo']=hashlib.sha256(png).hexdigest()
        (DATA/(s['logo']+'.png')).write_bytes(png)
    if s['effect'] not in ('bar','count','arrow','pop'):raise ValueError()
    assert_style(s)
    if brand not in defaults:raise ValueError()
    conf['active']=brand
    conf['brands'][brand]={k:s[k] for k in defaults[brand]}
    save(DATA/'profiles.json',conf)
def assert_style(s):
    if not (re.fullmatch('#[A-Fa-f0-9]{6}',s['color']) and s['font'] in ('Arial','Calibri','Verdana') and s['shape'] in ('portrait','square','wide') and s['pace'] in ('normal','slow','fast') and type(s['accent'])==bool and all(isinstance(s[k],str) and len(s[k])<=200 for k in ('tone','cta'))):raise ValueError()
def find_job(name):
    if not re.fullmatch('[a-f0-9]{32}',name):raise ValueError()
    return DATA/name
def enqueue(ids,d,parent=None):
    import secrets
    if not (1<=len(ids)<=6 and d['brand'] in defaults and d['seconds'] in (15,30,45,60) and d['shape'] in ('portrait','square','wide') and d['model'] in ('local','gemma','free') and type(d['subs'])==bool and 0<len(d['task'].strip())<=800):raise ValueError()
    opts={k:d[k] for k in ('brand','task','seconds','shape','model','subs')}
    opts.update(preferred=str(d.get('preferred','gemma3:1b'))[:40],consent=d.get('consent') is True and d['model']=='free',style=profiles()['brands'][d['brand']])
    opts.update(language=d.get('language','uk'),broll=d.get('broll') is True,
                steady=d.get('steady') is True,cleanup=d.get('cleanup') is True,grade=d.get('grade') is True)
    if opts['language'] not in ('uk','en','pl') or (opts['broll'] and len(ids)<2):raise ValueError()
    opts['vision']=d.get('vision') is True and opts['model']=='free'
    version=1
    if parent:
        old=read(parent/'state.json')
        if old['progress']!=100:raise ValueError()
        version=old.get('version',1)+1
    folder=find_job(secrets.token_hex(16))
    folder.mkdir()
    save(folder/'request.json',dict(ids=ids,opts=opts))
    save(folder/'state.json',dict(id=folder.name,task=opts['task'],brand=opts['brand'],parent=parent.name if parent else None,language=opts['language'],broll=opts['broll'],cleanup=opts['cleanup'],steady=opts['steady'],grade=opts['grade'],seconds=opts["seconds"],shape=opts["shape"],version=version,progress=0,message='У черзі',created=time.time()))
    jobs.put(folder)
    return folder.name
from visual import scenes,thumbnail
from edition import outline
def package(folder,opts):
    p=read(folder/'plan.json')
    samples=scenes(folder,folder/'clip.mp4',opts['seconds'])
    q=samples['quality']
    best=max(range(len(q)),key=q.__getitem__)/2 if q else 0
    run(folder,'-y','-ss',str(best),'-i','clip.mp4','-frames:v','1','-q:v','2','cover.jpg')
    (folder/'outline.txt').write_text(outline(p),encoding='utf8')
    text=next((t for _,_,_,t in p['clips'] if t),'')
    style=opts['style']
    (folder/'post.txt').write_text('\n\n'.join(filter(None,[opts['brand'],style['tone'],text,style['cta']])),encoding='utf8')
    with zipfile.ZipFile(folder/'package.zip','w') as bundle:
        if p['settings']['subs'] and (folder/'sub.srt').exists():bundle.write(folder/'sub.srt','sub.srt')
        for name in ['clip.mp4','cover.jpg','post.txt','outline.txt']:bundle.write(folder/name,name)
def worker():
    while True:
        folder=jobs.get()
        state=read(folder/'state.json')
        def step(n,msg):
            state.update(progress=n,message=msg)
            with mutex:save(folder/'state.json',state)
        try:
            req=read(folder/'request.json')
            opts=req['opts']
            step(3,'Перевірка матеріалів')
            sources=analyze(folder,req['ids'],step,opts.get('language','uk'),opts.get('broll',False))
            step(53,'Світло й зміни кадру')
            for s in sources:
                s['visual']=scenes(folder,DATA/(s['file']+'.media'),s['duration'],s['segments'])
            shots=[shot for s in sources for shot in s['visual']['shots']]
            state.update(shots=len(shots),silent=sum(x['no_speech'] for x in shots),
                         repeats=sum(x['duplicate_of'] is not None for x in shots),vision='Локально')
            if opts.get('vision'):
                from routing import describe
                source=sources[0]
                best=max(source['visual']['shots'],key=lambda x:x['score'])
                tags=describe(lambda:thumbnail(folder,DATA/(source['file']+'.media'),best['keyframe']),opts)
                if tags:
                    best['objects']=tags['objects']
                    state['vision']='AI · '+', '.join(tags['objects'])
                else:state['vision']='Vision недоступне · локально'
            save(folder/'sources.json',sources)
            step(60,'Редактор відбирає фрагменти')
            data=plan(folder,sources,opts)
            state['fragments']=len(data['clips'])
            step(72,'Монтаж · '+data['mode'])
            try:seconds=render(folder)
            except (ValueError,subprocess.CalledProcessError):
                step(76,'Повтор без графіки')
                save(folder/'first_plan.json',data)
                data.update(overlays=[],cues=[],cleanup=False,grade=False,steady=False)
                data['settings']['style']['accent']=False
                data['settings']['subs']=False
                data['mode']+=' · спрощено без ефектів, вставок і титрів'
                save(folder/'plan.json',data)
                seconds=render(folder)
            state.update(inserts=len(data.get('overlays',[])),groups=len(data.get('cues',[])),goal=data['goal'])
            state['technical']='FFprobe + декодування OK'
            step(94,'Обкладинка та допис')
            package(folder,opts)
            step(100,f'Готово · {seconds} с · '+data['mode'])
        except Exception as e:
            step(-1,'Перевірте формат MP4/MOV та тривалість 1–900 с. '+state['message']+' · '+type(e).__name__)
        finally:jobs.task_done()
def start():
    for brand in defaults:(DATA/'references'/brand).mkdir(parents=True,exist_ok=True)
    for path in sorted(DATA.glob('*/state.json'),key=lambda p:p.stat().st_mtime):
        state=read(path)
        if 0<=state['progress']<100:
            if (path.parent/'request.json').exists():
                req=read(path.parent/'request.json')
                req['opts'].update(consent=False,vision=False)
                save(path.parent/'request.json',req)
                jobs.put(path.parent)
            else:save(path,dict(state,progress=-1,message='Зупинено'))
    threading.Thread(target=worker,daemon=True).start()
