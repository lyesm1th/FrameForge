"""Short, local, picture-only effects. Never generates a new product viewpoint."""
from pathlib import Path
from functools import lru_cache
import math,os,re,subprocess
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageOps,ImageEnhance
from engine import BIN,run,safe,save

NAMES={'key':'Хромакей','split':'Спліт-скрін','freeze':'Стоп-кадр','clones':'Близнюки',
       'wall':'Стіна кадрів','orbit':'Орбіта 2D','zoom':'Зум','phone':'Мокап смартфона',
       'behind':'Текст за спиною','saas':'SaaS · скриншот'}
EXTRA={'side':'Текст збоку','none':'Без ефекту','auto':'Автоматично'}
INK='#101628'
WHITE='#f5f8ff'

@lru_cache(maxsize=32)
def font(size):
    return ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts'/'seguisb.ttf'),max(8,size))

def fit(src,w,h):
    return ImageOps.contain(src,(max(1,int(w)),max(1,int(h))),Image.Resampling.BILINEAR)

def put(dst,im,x,y):
    dst.paste(im,(int(x-im.width/2),int(y-im.height/2)),im if im.mode=='RGBA' else None)

def rounded(im,radius):
    mask=edge(*im.size,int(radius))
    out=im.convert('RGBA')
    out.putalpha(mask)
    return out

def label(image,text,x,y,width,size,color=WHITE):
    draw=ImageDraw.Draw(image)
    size=int(size)
    while size>9 and draw.textlength(text,font=font(size))>width:size-=1
    draw.text((x,y),text,font=font(size),anchor='mm',fill=color)

def ease(t):
    t=max(0,min(t,1))
    return t*t*(3-2*t)

@lru_cache(maxsize=8)
def backdrop(w,h):
    y,x=np.mgrid[0:h,0:w].astype('float32')
    glow=np.exp(-3*((x/w-.14)**2+(y/h-.12)**2))
    return Image.fromarray(np.uint8(np.stack([12+32*glow,16+34*glow,19+37*glow],axis=2)))

@lru_cache(maxsize=32)
def edge(w,h,r):
    mask=Image.new('L',(3*w,3*h))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,3*w-1,3*h-1),3*r,fill=255)
    return mask.resize((w,h),Image.Resampling.LANCZOS)

def lift(canvas,im,x,y,r):
    tile=rounded(im,r)
    q=max(4,int(min(canvas.size)*.025))
    alpha=ImageOps.expand(tile.getchannel('A'),q*3).filter(ImageFilter.GaussianBlur(q))
    shade=Image.new('RGBA',alpha.size)
    shade.putalpha(alpha.point(lambda a:a*.65))
    put(canvas,shade,x,y+q)
    put(canvas,tile,x,y)

def handset(card,frame,z,y):
    w,h=card.size
    b=int(min(w*.76,h*.421)*z)
    a=int(b*2.04)
    rim=max(3,round(b*.024))
    device=Image.new('RGB',(b,a),'#090a0c')
    d=ImageDraw.Draw(device)
    for i,c in enumerate(('#575c60','#e1e0db','#939591','#38383a')):
        d.rounded_rectangle((i,i,b-i-1,a-i-1),b*.145-i,outline=c)
    sw,sh=b-2*rim,a-2*rim
    screen=ImageOps.fit(frame,(sw,sh)).filter(ImageFilter.GaussianBlur(b*.045))
    screen=ImageEnhance.Brightness(screen).enhance(.45)
    put(screen,fit(frame,sw,sh-b*.18),sw/2,sh/2)
    put(device,rounded(screen,b*.12),b/2,a/2)
    d.rounded_rectangle((b*.365,b*.047,b*.635,b*.119),b*.04,fill='#030406')
    d.ellipse((b*.571,b*.065,b*.604,b*.098),fill='#16212d')
    d.rounded_rectangle((b*.34,a-b*.069,b*.66,a-b*.061),2,fill=WHITE)
    lift(card,device,w*.5,y,b*.145)

@lru_cache(maxsize=64)
def glyph(i,accent):
    im=Image.new('RGBA',(192,192))
    d=ImageDraw.Draw(im)
    d.ellipse((2,2,189,189),fill=(14,21,26,218),outline=(246,247,246,158),width=3)
    def line(*points,c=WHITE):d.line(points,c,7,joint='curve')
    if i==0:
        line(41,91,96,49,151,91)
        line(57,81,57,139,135,139,135,81)
        for y in (99,118):line(75,y,117,y,c=accent)
    elif i==1:
        for k in (27,48,69):d.arc((96-k,126-k,96+k,126+k),226,314,fill=WHITE,width=7)
        d.ellipse((87,117,105,135),fill=accent)
    elif i==2:
        d.arc((71,48,121,112),180,360,fill=WHITE,width=7)
        d.rounded_rectangle((56,80,136,139),9,outline=WHITE,width=7)
        line(96,101,96,120,c=accent)
    else:
        line(96,43,142,62,137,105,122,128,96,147,70,128,55,105,50,62,96,43)
        line(74,94,90,110,119,80,c=accent)
    return im

def icon(im,x,y,r,angle,index,accent):
    n=int(2*r)
    put(im,glyph(index,accent).resize((n,n),Image.Resampling.LANCZOS),x,y)

def inspect_mask(frames):
    """Conservative green-screen gate, including border coverage and temporal stability."""
    areas=[]
    for im in frames:
        rgb=np.asarray(im.resize((72,96)),dtype=np.int16)
        r,g,b=rgb.transpose(2,0,1)
        key=(g-np.maximum(r,b)>50)&(g>95)
        border=np.concatenate([key[:4].flatten(),key[:,:4].flatten(),key[:,-4:].flatten()])
        if border.mean()<.89 or not .22<key.mean()<.94 or key[24:80,22:50].mean()>.89:return False
        areas.append(float(key.mean()))
    return bool(areas) and max(areas)-min(areas)<.25

def matte(im):
    rgb=np.asarray(im,dtype=np.int16)
    r,g,b=rgb.transpose(2,0,1)
    alpha=np.clip((55-(g-np.maximum(r,b)))*7,0,255).astype('uint8')
    out=im.convert('RGBA')
    out.putalpha(Image.fromarray(alpha).filter(ImageFilter.GaussianBlur(.65)))
    return out

def paint(kind,frame,other,photos,art,t,size,accent,title,freeze,keyed=True):
    w,h=size
    u=min(w,h)
    card=backdrop(w,h).copy()
    full=Image.new('RGB',size,INK)
    put(full,fit(frame,w,h),w/2,h/2)
    enter=1-(1-min(1,t*3.7))**4
    fade=ease(min(t,1-t)*7)
    if kind=='zoom':
        z=.90+.10*ease(t)
        put(card,fit(frame,w*z,h*z),w/2,h/2)
    elif kind=='freeze':
        if not .34<t<.66:return full
        put(card,fit(freeze,w*.91,h*.91),w/2,h/2)
    elif kind=='split':
        for i,source in enumerate([frame,other]):
            across=w>=h or frame.width<frame.height
            x=w*(.27+.46*i) if across else w/2
            y=h*.5 if across else h*(.27+.46*i)
            im=fit(source,w*(.446 if across else .92),h*(.92 if across else .446))
            lift(card,im,x,y+u*.09*(1-enter)*(1-2*i),u*.012)
    elif kind=='wall':
        for i,photo in enumerate(photos):
            z=.72+.28*ease(t*4-.18*i)
            im=fit(photo,w*.422*z,h*.271*z)
            x=w*(.27+.46*(i%2))
            y=h*(.207+.293*(i//2))+(1-z)*u*.13
            put(card,rounded(im,u*.012),x,y)
    elif kind=='phone':
        handset(card,frame,.91+.09*enter,h*(.5+.07*(1-enter)))
    elif kind=='saas':
        card=ImageEnhance.Brightness(full.filter(ImageFilter.GaussianBlur(u*.012))).enhance(.38)
        z=.87+.13*enter
        shot=art if art is not None else freeze
        im=fit(shot,w*.83*z,h*.64*z)
        lift(card,im,w*.5,h*(.47+.08*(1-enter)),u*.025)
    elif kind=='side':
        put(card,fit(frame,w*(1-.10*fade),h*(1-.31*fade)),w/2,h*(.5+.075*fade))
        if fade>.75:
            label(card,title,w/2,h*(.142+.015*(1-enter)),.77*w,u*.074)
            ImageDraw.Draw(card).line((w*.46,h*.19,w*(.46+.08*enter),h*.19),accent,3)
    elif kind in ('key','clones','behind','orbit'):
        person=matte(frame) if kind!='orbit' or keyed else None
        if kind=='key' and art is not None:put(card,fit(art,w,h),w/2,h/2)
        if kind=='behind':
            label(card,title,w/2,h*(.35-.06*enter),.94*w,u*.29,accent)
        if kind=='clones':
            cut=person.crop(person.getbbox() or (0,0,*person.size))
            for i,x in enumerate((.2,.8,.5)):
                im=fit(cut,w*(.39 if i<2 else .44),h*(.62 if i<2 else .77))
                put(card,im,w*x,h*.88-im.height/2+(1-enter)*u*.16)
        elif kind=='orbit':
            if person is None:card=full.copy()
            icons=[]
            for i in range(4):
                ang=math.tau*(t*.78+i/4)
                icons.append((math.sin(ang),w*(.5+.365*math.cos(ang)),h*(.45+.13*math.sin(ang)) if keyed else h*(.153+.056*math.sin(ang)),i))
            for front in (False,True):
                if front and person is not None:put(card,fit(person,w,h),w/2,h/2)
                for depth,x,y,i in icons:
                    if (depth>=0)==front:icon(card,x,y,u*(.044+.007*depth),depth,i,accent)
        else:put(card,fit(person,w,h),w/2,h/2)
    return Image.blend(full,card,fade) if fade<1 and not keyed and kind in ('orbit','saas') else card

def prepare(opts,sources,clips):
    kind=opts.get('fx','none')
    if kind not in NAMES and kind not in EXTRA:raise ValueError('effect')
    if kind=='auto':
        if opts.get('burned')=='present' or opts.get('broll'):kind='none'
        elif opts.get('asset'):kind='saas'
        elif len(sources)>=2 and opts.get('kind')=='Демонстрація':kind='split'
        elif opts.get('kind')=='Реклама' and not clips[0][3]:kind='zoom'
        else:kind='none'
    return dict(kind=kind,title=opts.get('fxTitle') or str(opts.get('brand',''))[:18] or 'СТУДІЯ',asset=opts.get('asset',''),
                duration=round(min(3,clips[0][2]-clips[0][1]),3))

def generate(folder,p,sources,data,w,h):
    spec=p.get('fx',{})
    kind=spec.get('kind','none')
    if kind=='none':return None
    if kind not in NAMES or not re.fullmatch(r"[\w .,'’%+!?:()–-]{1,18}",spec['title']):raise ValueError('effect')
    f,a,b,_=p['clips'][0]
    seconds=min(spec['duration'],3,b-a)
    if seconds<.75:
        save(folder/'effect.json',dict(actual='none',reason='Короткий план'))
        return None
    ratio=1
    size=(int(w*ratio)//2*2,int(h*ratio)//2*2)
    n=round(seconds*30)
    def decode(i,start,count):
        src=sources[i]
        path=data/(src['file']+'.media')
        r=src.get('geometry',{}).get('ratio',w/h)
        x=max(2,int(min(size[0],size[1]*r))//2*2)
        y=max(2,int(min(size[1],size[0]/r))//2*2)
        raw=run(folder,*safe,'-ss',str(start),'-i',path,'-an','-vf',f'fps=30,scale={x}:{y}:flags=bicubic','-frames:v',str(count),'-pix_fmt','rgb24','-f','rawvideo','-')
        buf=memoryview(raw)
        length=x*y*3
        if len(raw)<length:raise ValueError('frames')
        def get(index):
            pos=min(index,len(buf)//length-1)*length
            return Image.frombytes('RGB',(x,y),bytes(buf[pos:pos+length]))
        return get
    main=decode(f,a,n)
    sample=[main(round((n-1)*i/5)) for i in range(6)]
    keyed=inspect_mask(sample) and inspect_mask([main(i) for i in range(0,n,6)]) if kind in ('behind','clones','key','orbit') else False
    reason=''
    if kind in ('clones','key','behind') and (not keyed or (kind=='clones' and p['goal']!='Порада')):
        reason='Потрібні рівний зелений фон і відповідний профіль'
        kind='side' if kind=='behind' else 'split'
    if kind=='orbit' and not keyed:reason='Плоска орбіта без перекриття об’єктом'
    if kind=='saas' and not spec.get('asset'):reason='Замість скриншота показано кадр відео'
    other=decode((f+1)%len(sources),0,n) if kind=='split' and len(sources)>1 else None
    if kind=='wall' and len(sources)>1:
        for i in range(min(len(sources),6)):sample[i]=decode(i,0,1)(0)
    asset=None
    if spec.get('asset'):
        if not re.fullmatch('[a-f0-9]{64}',spec['asset']):raise ValueError()
        with Image.open(data/(spec['asset']+'.screen.png')) as img:asset=img.convert('RGB')
    save(folder/'effect.json',dict(actual=kind,reason=reason,keyed=keyed,duration=seconds))
    accent=p['settings']['style']['color']
    held=main(round(n*.34))
    with (folder/'media.log').open('ab') as log:
        proc=subprocess.Popen([BIN/'ffmpeg.exe','-v','error','-y','-f','rawvideo','-s',f'{size[0]}x{size[1]}','-pix_fmt','rgb24',
            '-r','30','-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','2','-preset','veryfast','-crf','0','effect.mp4'],
            stdin=subprocess.PIPE,stderr=log,cwd=folder,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            for i in range(n):
                im=paint(kind,main(i),other(i) if other else held,sample,asset,i/max(n-1,1),size,accent,spec['title'],held,keyed)
                proc.stdin.write(im.tobytes())
            proc.stdin.close()
            if proc.wait(timeout=45):raise ValueError('effect encoder')
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
    return seconds
