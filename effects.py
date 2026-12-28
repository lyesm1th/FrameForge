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
    return ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts'/'arialbd.ttf'),max(8,size))

def fit(src,w,h):
    return ImageOps.contain(src,(max(1,int(w)),max(1,int(h))),Image.Resampling.BILINEAR)

def put(dst,im,x,y):
    dst.paste(im,(int(x-im.width/2),int(y-im.height/2)),im if im.mode=='RGBA' else None)

def rounded(im,radius):
    mask=Image.new('L',im.size)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,im.width-1,im.height-1),radius,fill=255)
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

@lru_cache(maxsize=6)
def backdrop(w,h):
    im=Image.new('RGB',(w,h))
    d=ImageDraw.Draw(im)
    for i in range(h):
        z=i/h
        d.line((0,i,w,i),fill=(int(16+25*z),int(23+23*z),int(42+34*z)))
    for i in range(-2,3):
        d.ellipse((w*.5-h*.38+i*6,h*.46-h*.38+i*6,w*.5+h*.38-i*6,h*.46+h*.38-i*6),outline='#394668',width=1)
    return im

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

def icon(im,x,y,r,angle,index,accent):
    d=ImageDraw.Draw(im)
    x,y,r=int(x),int(y),int(r)
    d.ellipse((x-r,y-r,x+r,y+r),fill=accent if index%2==0 else WHITE,outline=INK,width=2)
    z=.47*r
    if index==0:
        d.rectangle((x-z,y-z*.35,x+z,y+z),outline=INK,width=3)
        d.arc((x-z*.65,y-z*1.3,x+z*.65,y+z*.45),180,360,fill=INK,width=3)
    elif index==1:
        d.line([(x-z,y),(x-z*.25,y+z*.7),(x+z,y-z*.7)],fill=INK,width=4)
    elif index==2:
        for i in (-1,0,1):d.line((x-z,y+i*z*.7,x+z,y+i*z*.7),fill=INK,width=3)
    else:
        d.line([(x-z,y+z),(x,y-z),(x+z,y+z)],fill=INK,width=4)

def paint(kind,frame,other,photos,art,t,size,accent,title,freeze,keyed=True):
    w,h=size
    u=min(w,h)
    card=backdrop(w,h).copy()
    full=Image.new('RGB',size,INK)
    put(full,fit(frame,w,h),w/2,h/2)
    enter=ease(t*5)
    if kind=='zoom':
        z=.80+.2*ease(t)
        put(card,fit(frame,w*z,h*z),w/2,h/2)
    elif kind=='freeze':
        if not .34<t<.66:return full
        put(card,fit(freeze,w*.91,h*.91),w/2,h/2)
        draw=ImageDraw.Draw(card)
        for i in (0,1):
            x=w*.12+i*u*.036
            draw.rectangle((x,h*.15,x+u*.021,h*.15+u*.085),fill=accent)
    elif kind=='split':
        for i,source in enumerate([frame,other]):
            wide=w>h
            x=w*(.25+.5*i) if wide else w/2
            y=h/2 if wide else h*(.25+.5*i)
            im=fit(source,w*(.465 if wide else .92),h*(.92 if wide else .465))
            put(card,rounded(im,u*.025),x,y)
        line=(w*.5,h*.15,w*.5,h*.85) if w>h else (w*.12,h*.5,w*.88,h*.5)
        ImageDraw.Draw(card).line(line,fill=accent,width=max(2,int(.006*u)))
    elif kind=='wall':
        for i,photo in enumerate(photos):
            z=.72+.28*ease(t*4-.18*i)
            im=fit(photo,w*.422*z,h*.271*z)
            x=w*(.27+.46*(i%2))
            y=h*(.207+.293*(i//2))+(1-z)*u*.13
            put(card,rounded(ImageOps.expand(im,2,accent if i==2 else WHITE),u*.016),x,y)
    elif kind=='phone':
        ph=min(.81*h,1.65*w)*(.67+.33*enter)
        pw=ph*.51
        phone=Image.new('RGB',(int(pw),int(ph)),INK)
        put(phone,fit(frame,pw*.93,ph*.88),pw/2,ph/2)
        d=ImageDraw.Draw(phone)
        d.rounded_rectangle((1,1,pw-2,ph-2),pw*.13,outline='#e3e9ff',width=max(2,int(pw*.012)))
        d.rounded_rectangle((pw*.34,ph*.03,pw*.66,ph*.052),pw*.03,fill='#424963')
        d.line((pw*.34,ph*.963,pw*.66,ph*.963),fill=WHITE,width=2)
        put(card,rounded(phone,pw*.125),w/2,h*(.5+.32*(1-enter)))
    elif kind=='saas':
        card=ImageEnhance.Brightness(full).enhance(.34)
        shot=art if art is not None else freeze
        z=.62+.38*enter
        im=fit(shot,w*.87*z,h*.63*z)
        plate=ImageOps.expand(im,border=(6,int(.07*u),6,6),fill=WHITE)
        d=ImageDraw.Draw(plate)
        for i,c in enumerate(('#ff755e','#f6bf54','#58be9b')):
            x=u*(.042+.035*i)
            d.ellipse((x,u*.025,x+u*.018,u*.043),fill=c)
        put(card,rounded(plate,u*.032),w/2,h*(.49+.15*(1-enter)))
    elif kind=='side':
        put(card,fit(frame,w*.87,h*.65),w/2,h*.57)
        label(card,title,w/2,h*.16,.86*w,u*.13,accent)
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
                icons.append((math.sin(ang),w*(.5+.365*math.cos(ang)),h*(.45+.13*math.sin(ang)),i))
            for front in (False,True):
                if front and person is not None:put(card,fit(person,w,h),w/2,h/2)
                for depth,x,y,i in icons:
                    if (depth>=0)==front:icon(card,x,y,u*(.063+.014*depth),depth,i,accent)
        else:put(card,fit(person,w,h),w/2,h/2)
    return card

def prepare(opts,sources,clips):
    kind=opts.get('fx','none')
    if kind not in NAMES and kind not in EXTRA:raise ValueError('effect')
    if kind=='auto':
        if opts.get('burned')=='present' or opts.get('broll'):kind='none'
        elif opts.get('asset'):kind='saas'
        elif len(sources)>=2 and opts.get('kind')=='Демонстрація':kind='split'
        elif opts.get('kind')=='Реклама' and not clips[0][3]:kind='zoom'
        else:kind='none'
    return dict(kind=kind,title=opts.get('fxTitle') or 'СТУДІЯ',asset=opts.get('asset',''),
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
    ratio=min(1,540/min(w,h))
    size=(int(w*ratio)//2*2,int(h*ratio)//2*2)
    n=round(seconds*30)
    def decode(i,start,count):
        src=sources[i]
        path=data/(src['file']+'.media')
        r=src.get('geometry',{}).get('ratio',w/h)
        x=max(2,int(min(size[0],size[1]*r))//2*2)
        y=max(2,int(min(size[1],size[0]/r))//2*2)
        raw=run(folder,*safe,'-ss',str(start),'-i',path,'-an','-vf',f'fps=30,scale={x}:{y}:flags=bilinear','-frames:v',str(count),'-pix_fmt','rgb24','-f','rawvideo','-')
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
            '-r','30','-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','2','-preset','veryfast','-crf','16','effect.mp4'],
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
