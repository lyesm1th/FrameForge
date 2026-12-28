from engine import *
import threading,queue,time,zipfile,shutil
from render import render
from connections import status,configure
from profiles import EXTRA,style_check,TYPES,post,graphics
from quality import audit,validate,caption_hint
jobs=queue.Queue()
mutex=threading.RLock()
defaults={'Польські Брами':dict(color='#77e5c0',font='Arial',cta='Напишіть нам для консультації.',tone='Дізнайтеся більше разом із нами.',pace='normal',shape='portrait',accent=True,effect='bar',logo=''),
          'WIŚNIOWSKI':dict(color='#69a9ff',font='Calibri',cta='Зверніться за консультацією.',tone='Зверніть увагу на деталі.',pace='slow',shape='portrait',accent=True,effect='bar',logo='')}
for template in defaults.values():template.update(EXTRA,effect='auto')
def profiles():
    p=DATA/'profiles.json'
    conf=read(p) if p.exists() else dict(active=next(iter(defaults)),brands=defaults)
    return dict(active=conf['active'],brands={k:{**defaults[k],**v} for k,v in conf['brands'].items()})
def update_profile(d):
    conf=profiles()
    brand=d['brand']
    s={**EXTRA,**d['style']}
    import hashlib,base64
    s['logo']=conf['brands'][brand].get('logo','')
    if d.get('remove'):s['logo']=''
    if d.get('png'):
        png=base64.b64decode(d['png'],validate=True)
        if not png.startswith(b'\x89PNG\r\n\x1a\n') or not all(0<int.from_bytes(png[k:k+4],'big')<=2048 for k in (16,20)):raise ValueError()
        s['logo']=hashlib.sha256(png).hexdigest()
        (DATA/(s['logo']+'.png')).write_bytes(png)
    style_check(s)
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
def pinpoint(parent,d):
    import secrets
    from directions import parse,timeline
    plan=read(parent/'plan.json')
    sources=read(parent/'sources.json')
    total=sum(b-a for _,a,b,_ in plan['clips'])
    note=parse(d['text'],d['start'],d.get('end'),total)
    plan.setdefault('notes',[]).append(note)
    timeline(plan)
    validate(plan,sources)
    req=read(parent/'request.json')
    req['opts'].update(model='local',consent=False,vision=False)
    state=read(parent/'state.json')
    folder=find_job(secrets.token_hex(16))
    folder.mkdir()
    for k in ('approved','date','metrics','review','retryable'):state.pop(k,None)
    state.update(id=folder.name,parent=parent.name,version=state.get('version',1)+1,
                 progress=0,created=time.time(),message='Точкова правка',note=note)
    for name,obj in [('request',req),('sources',sources),('plan',plan),('state',state)]:
        save(folder/(name+'.json'),obj)
    jobs.put(folder)
    return folder.name

def enqueue(ids,d,parent=None):
    import secrets
    d={**d,'subs':d.get('subs',True)}
    if not (1<=len(ids)<=6 and d['brand'] in defaults and d['seconds'] in (15,30,45,60) and d['shape'] in ('portrait','square','wide') and d['model'] in ('local','gemma','free') and type(d['subs'])==bool and 0<len(d['task'].strip())<=800):raise ValueError()
    opts={k:d[k] for k in ('brand','task','seconds','shape','model','subs')}
    opts.update(preferred=str(d.get('preferred','gemma3:1b'))[:40],consent=d.get('consent') is True and d['model']=='free',style=profiles()['brands'][d['brand']])
    opts.update(language=d.get('language','uk'),broll=d.get('broll') is True,
                steady=d.get('steady') is True,cleanup=d.get('cleanup') is True,grade=d.get('grade') is True)
    if opts['language'] not in ('uk','en','pl') or (opts['broll'] and len(ids)<2):raise ValueError()
    from montage_map import check_map
    if parent and 'sceneMap' not in d:
        previous=read(parent/'request.json')['opts'];d={**d,'sceneMap':previous.get('sceneMap',[]),'mapOrder':previous.get('mapOrder',False)}
    opts['sceneMap'],opts['mapOrder']=check_map(d,len(ids))
    if opts['mapOrder'] and opts['broll']:raise ValueError('map order conflicts with b-roll')
    opts['vision']=d.get('vision') is True and opts['model']=='free'
    opts['visionLocal']=d.get('visionLocal',False) is True
    opts['track']=str(d.get('track',''))
    opts['trackStart']=float(d.get('trackStart',0))
    opts['trackEnd']=float(d.get('trackEnd',0))
    opts['trackSource']=str(d.get('trackSource',''))[:200]
    opts['trackPlatforms']=[v for v in d.get('trackPlatforms',[]) if v in ('instagram','facebook','tiktok','other')][:4]
    opts['beatSync']=d.get('beatSync',True) is True
    opts['freezeBeat']=d.get('freezeBeat',False) is True
    if parent and not opts['track'] and not d.get('removeTrack'):
        prior=read(parent/'request.json')['opts']
        for k in ('track','trackStart','trackEnd','beatSync','freezeBeat','trackSource','trackPlatforms'):
            if k in prior:opts[k]=prior[k]
    if opts['track']:
        from beat_sync import audio_path,info
        length=info(audio_path(DATA,opts['track']))['duration']
        if not opts['trackEnd']:opts['trackEnd']=length
        if not 0<=opts['trackStart']<opts['trackEnd']<=length+.001 or opts['trackEnd']-opts['trackStart']<.5:raise ValueError('audio range')
        from beat_sync import update_rights
        update_rights(DATA,opts['track'],opts['trackSource'],opts['trackPlatforms'])
    opts['refAsset']=str(d.get('refAsset',''))
    if opts['refAsset'] and (not re.fullmatch('[a-f0-9]{64}',opts['refAsset']) or not (DATA/(opts['refAsset']+'.screen.png')).is_file()):raise ValueError()
    if parent and not opts['refAsset']:
        opts['refAsset']=read(parent/'request.json')['opts'].get('refAsset','')
    from director import purpose
    from effects import NAMES
    opts.update(fx=d.get('fx','auto'),fxTitle=d.get('fxTitle','').strip(),asset=d.get('asset',''))
    if opts['fx'] not in (*NAMES,'auto','none') or not re.fullmatch(r"[\w .,'’%+!?:()–-]{0,18}",opts['fxTitle']):raise ValueError()
    if opts['asset'] and (not re.fullmatch('[a-f0-9]{64}',opts['asset']) or not (DATA/(opts['asset']+'.screen.png')).is_file()):raise ValueError()
    if parent and not opts['asset'] and opts['fx'] in ('saas','key'):
        original=parent/'request.json'
        if original.exists():opts['asset']=read(original)['opts'].get('asset','')
    opts['kind']=d.get('kind') or purpose(opts['task'])
    if opts['kind'] not in TYPES:raise ValueError()
    opts['burned']=d.get('burned','auto' if opts['subs'] else 'off')
    if opts['burned'] not in ('auto','off','present','absent','unknown'):raise ValueError()
    # Remember only positive, explicit single-file declarations, not visual guesses.
    primary=ids[:-1] if opts['broll'] else ids
    opts['protected']=[i for i,k in enumerate(primary) if (DATA/(k+'.burned.json')).is_file()] if opts['burned'] in ('auto','unknown') else []
    if len(opts['protected'])==len(primary):opts['burned']='present'
    opts['subs']=opts['burned'] in ('auto','absent','unknown')
    version=1
    if parent:
        old=read(parent/'state.json')
        if old['progress']!=100:raise ValueError()
        version=old.get('version',1)+1
    if len(ids)==1 and d.get('burned')=='present':
        save(DATA/(ids[0]+'.burned.json'),dict(declared=True))
    folder=find_job(secrets.token_hex(16))
    folder.mkdir()
    save(folder/'request.json',dict(ids=ids,opts=opts))
    save(folder/'state.json',dict(id=folder.name,task=opts['task'],brand=opts['brand'],fx=opts['fx'],fxTitle=opts['fxTitle'],kind=opts['kind'],burned=opts['burned'],parent=parent.name if parent else None,language=opts['language'],broll=opts['broll'],cleanup=opts['cleanup'],steady=opts['steady'],grade=opts['grade'],seconds=opts["seconds"],shape=opts["shape"],version=version,progress=0,message='У черзі',created=time.time()))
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
    (folder/'post.txt').write_text(post(p,text),encoding='utf8')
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
            if opts.get('track'):
                step(5,'Аналіз обраної аудіодоріжки та ритму')
                from beat_sync import selection
                selection(folder,opts)
            if (folder/'plan.json').exists() and (folder/'sources.json').exists() and read(folder/'plan.json').get('schema')==5:
                data=read(folder/'plan.json')
                sources=read(folder/'sources.json')
                step(64,'Відновлено з плану')
                state['resumed']=True
            else:
                sources=analyze(folder,req['ids'],step,opts.get('language','uk'),opts.get('broll',False))
                step(53,'Світло й зміни кадру')
                for s in sources:
                    s['geometry']['strokes']=caption_hint(folder,DATA/(s['file']+'.media'),s['duration'])
                    s['visual']=scenes(folder,DATA/(s['file']+'.media'),s['duration'],s['segments'])
                shots=[shot for s in sources for shot in s['visual']['shots']]
                state.update(shots=len(shots),silent=sum(x['no_speech'] for x in shots),
                             repeats=sum(x['duplicate_of'] is not None for x in shots),vision='Локально')
                save(folder/'sources.json',sources)
                from autopilot import analyze as analyze_material
                assess=analyze_material(folder,sources,opts,step)
                ref=assess.get('reference')
                if ref:
                    # Use a readable reference accent only for this job, never alter the saved brand profile.
                    for c in ref['palette']:
                        rgb=[int(c[k:k+2],16) for k in (1,3,5)]
                        if max(rgb)-min(rgb)>=35 and sum(rgb)/3>=135:
                            opts['style']={**opts['style'],'color':c};ref['accent_applied']=c;break
                    save(folder/'material-analysis.json',assess)
                state['vision']=' · '.join(sorted(set(x['vision'] for x in assess['sources'])))
                step(60,'Режисер створює сценарій')
                data=plan(folder,sources,opts)
            validate(data,sources)
            state['fragments']=len(data['clips'])
            state['usedSources']=len(data.get('selected_sources',[]))
            state['inputSources']=len(sources)
            step(72,'Монтаж · '+data['mode'])
            for attempt in range(3):
                try:
                    seconds=render(folder)
                    break
                except (ValueError,subprocess.CalledProcessError):
                    if attempt==2 or data.get('notes'):raise
                    if not (folder/'first_plan.json').exists():save(folder/'first_plan.json',data)
                    if attempt==0:
                        step(76,'Повтор зі статичним акцентом')
                        data['fx']={'kind':'none'}
                        for scene in data.get('auto_story',[]):scene['effect']='none'
                        if data.get('beat_plan'):data['beat_plan']['freezes']=[]
                        data.update(static=True,cleanup=False,grade=False,steady=False)
                        data['settings']['style'].update(effect='count',transition='straight',logo='')
                        data['mode']+=' · статичний акцент'
                    else:
                        step(79,'Повтор без додаткових шарів')
                        data.update(overlays=[],cues=[])
                        data['settings']['style']['accent']=False
                        data['settings']['subs']=False
                        data['mode']+=' · без вставок і титрів'
                    data['graphics']=graphics(data)
                    save(folder/'plan.json',data)
            step(87,'Перевірка звуку, кадрів і титрів')
            report=audit(folder,data,sources)
            if report.get('black') and not data.get('notes') and any(x.get('effect')!='none' for x in data.get('auto_story',[])):
                # One technical retry only; preserve the first render and do not drop subtitles/voice.
                first=folder/'clip-initial.mp4'
                shutil.copy2(folder/'clip.mp4',first)
                old_plan=read(folder/'plan.json');old_qa=read(folder/'qa.json');old_report=report
                try:
                    step(88,'Повтор без графічних акцентів')
                    for scene in data['auto_story']:scene['effect']='none'
                    data['graphics']=graphics(data)
                    save(folder/'plan.json',data)
                    seconds=render(folder);report=audit(folder,data,sources)
                    if len(report.get('black',[]))>=len(old_report.get('black',[])):raise ValueError('no QA improvement')
                except Exception:
                    shutil.copy2(first,folder/'clip.mp4');data=old_plan;report=old_report
                    save(folder/'plan.json',data);save(folder/'qa.json',old_qa);save(folder/'review.json',report)
            state.update(review=report,layers=len(data['graphics']))
            state.update(inserts=len(data.get('overlays',[])),groups=len(data.get('cues',[])),goal=data['goal'])
            if (folder/'effect.json').exists():
                from effects import NAMES,EXTRA
                detail=read(folder/'effect.json')
                if data.get('fx',{}).get('kind')=='none':detail=dict(actual='none',reason='Спрощений повтор')
                state['effect']=({**NAMES,**EXTRA})[detail['actual']]
                state['effectNote']=detail.get('reason','')
                state['layers']=sum(x['start']>=detail.get('duration',0) for x in data['graphics'])
            state['technical']='FFprobe + декодування OK'
            step(94,'Обкладинка та допис')
            package(folder,opts)
            step(100,f'Готово · {seconds} с · '+data['mode']+f' · зауважень {len(report["warnings"])}')
        except Exception as e:
            state['retryable']=True
            step(-1,'Зупинка · '+state['message']+' · '+type(e).__name__+' · можна повторити локально')
        finally:jobs.task_done()
def retry(folder):
    with mutex:
        state=read(folder/'state.json')
        if state['progress']!=-1:raise ValueError()
        req=read(folder/'request.json')
        req['opts'].update(consent=False,vision=False)
        plan_path=folder/'plan.json'
        if plan_path.exists():
            try:validate(read(plan_path),read(folder/'sources.json'))
            except (ValueError,KeyError,TypeError,IndexError,OSError):
                plan_path.rename(folder/f'invalid-{time.time_ns()}.json')
        save(folder/'request.json',req)
        state.setdefault('failures',[]).append(state['message'])
        state.update(progress=0,message='Повтор у черзі',retryable=False)
        save(folder/'state.json',state)
        jobs.put(folder)
        return folder.name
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
