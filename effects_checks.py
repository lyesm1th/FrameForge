"""Render ten original synthetic fixtures. No external files or requests."""
import hashlib,subprocess,sys,tempfile,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageOps
import engine as e,render,workflow as wf,effects as fx,visual,quality
from effects import label,font

def presenter(i):
    im=Image.new('RGB',(360,640),'#00ef00')
    d=ImageDraw.Draw(im)
    x=180+round(10*math.sin(i/18))
    d.ellipse((x-58,110,x+58,246),fill='#1b193c')
    d.rounded_rectangle((x-23,200,x+23,288),18,fill='#cc785f')
    d.rounded_rectangle((x-85,260,x+85,530),52,fill='#6765ee')
    d.ellipse((x-44,130,x+44,234),fill='#ffb688')
    d.pieslice((x-52,108,x+48,183),180,355,fill='#1b193c')
    for j in (-1,1):
        d.ellipse((x+17*j-4,175,x+17*j+4,184),fill='#1b193c')
    d.arc((x-15,185,x+15,209),18,162,fill='#912345',width=4)
    for j in (-1,1):
        d.line((x+32*j,519,x+32*j,633),fill='#23274c',width=46)
        d.rounded_rectangle((x+32*j-24,619,x+32*j+24,639),6,fill='#e4e9fa')
    d.polygon([(x-35,260),(x,302),(x+35,260)],fill='#efeafc')
    a=round(17*math.sin(i/6))
    d.line([(x-68,308),(x-107,389),(x-124,270+a)],fill='#4e51bf',width=34,joint='curve')
    d.ellipse((x-142,241+a,x-106,280+a),fill='#ffb688')
    d.line([(x+66,313),(x+75,417),(x+10,391)],fill='#4e51bf',width=33,joint='curve')
    d.ellipse((x-5,372,x+26,403),fill='#ffb688')
    return im

def screen(i):
    im=Image.new('RGB',(360,640),'#e6edff')
    d=ImageDraw.Draw(im)
    label(im,'FORMA',87,55,125,31,'#111a3a')
    label(im,'DEMO',303,55,72,15,'#3c4e7b')
    d.rounded_rectangle((18,111,342,405),24,fill='#18264a')
    d.polygon([(52,212),(180,150),(308,212),(308,358),(52,358)],fill='#edf0fa')
    d.rectangle((85,230,275,358),fill='#151c36')
    k=round(34*(1-math.cos(i/15)))
    for y in range(230,351-k,14):d.rectangle((88,y,272,y+11),fill='#757ce3')
    label(im,'01   /   03',78,452,100,18,'#192546')
    for j,c in enumerate(('#6e73e6','#2a425d','#d6905f','#fff')):
        x=45+j*47
        d.ellipse((x-14,481,x+14,509),fill=c)
    d.rounded_rectangle((24,550,336,612),24,fill='#18264a')
    label(im,'ОБРАТИ',180,581,200,19)
    return im

def movie(root,name,make):
    path=root/(name+'.mp4')
    p=subprocess.Popen([e.BIN/'ffmpeg.exe','-v','error','-y','-f','rawvideo','-r','30','-s','360x640','-pix_fmt','rgb24','-i','-','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-crf','16',path],stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
    for i in range(90):p.stdin.write(make(i).tobytes())
    p.stdin.close()
    assert p.wait()==0
    key=hashlib.sha256(path.read_bytes()).hexdigest()
    path.replace(root/(key+'.media'))
    return dict(file=key,geometry=dict(ratio=360/640,track=False),duration=3,segments=[],words=[],audio=False,visual=dict(shots=[dict(start=0,end=3,exposure=120,duplicate_of=None,score=50,keyframe=1.5)],quality=[50]*6,cuts=[]))

def test(root):
    root.mkdir(parents=True,exist_ok=True)
    render.DATA=e.DATA=wf.DATA=root
    person=movie(root,'person',presenter)
    ui=movie(root,'ui',screen)
    def clean(i):
        base=fx.backdrop(360,640).copy()
        fx.put(base,fx.matte(presenter(i)),180,320)
        return base
    studio=movie(root,'studio',clean)
    art=screen(40).crop((10,90,350,530))
    asset=hashlib.sha256(art.tobytes()).hexdigest()
    art.save(root/(asset+'.screen.png'))
    assert not fx.inspect_mask([screen(1)]) and fx.inspect_mask([presenter(1)])
    assert fx.prepare(dict(fx='auto',kind='Демонстрація'),[person,ui],[[0,0,3,'']])['kind']=='split'
    sheet=Image.new('RGB',(5*216,2*384))
    inputs=[]
    for i,kind in enumerate(fx.NAMES):
        folder=root/kind
        folder.mkdir(exist_ok=True)
        sources=[ui,person] if kind in ('wall','phone','zoom','freeze') else [person,ui]
        if kind in ('saas','split','freeze'):
            sources=[ui,ui] if kind!='split' else [ui,person]
        if kind=='split':sources=[ui,studio]
        if kind=='wall':sources=[ui,studio,studio,ui,ui,studio]
        if kind=='saas':sources=[studio,ui]
        e.save(folder/'sources.json',sources)
        o=dict(task='Демо',kind='Порада',brand=next(iter(wf.defaults)),style=dict(next(iter(wf.defaults.values())),accent=False),
               shape='portrait',seconds=15,subs=False,model='local',fx=kind,fxTitle='ПРИВІТ',asset=asset if kind=='saas' else '')
        p=e.plan(folder,sources,o)
        # One shot per template, with the other original available as a secondary input.
        p['clips']=[[0,0,3,'']]
        p['fx']=fx.prepare(o,sources,p['clips'])
        e.save(folder/'plan.json',p)
        if '--refresh' not in sys.argv or kind in ('wall','split','saas','orbit','behind','key','clones'):assert render.render(folder)==3
        detail=e.read(folder/'effect.json')
        assert detail['actual']==kind,detail
        frame=e.run(folder,'-ss','1.45','-i','clip.mp4','-frames:v','1','-vf','scale=216:384','-pix_fmt','rgb24','-f','rawvideo','-')
        sheet.paste(Image.frombytes('RGB',(216,384),frame),((i%5)*216,(i//5)*384))
        sheet.save(root/'preview.jpg',quality=90)
        inputs.extend(['-i',folder/'clip.mp4'])
        print(i+1,kind,flush=True)
    lines=[]
    for i,kind in enumerate(fx.NAMES):
        lines.append(f"[{i}:v]scale=648:1152,pad=720:1280:36:112:color=0x101628,drawtext=font=Arial:text='{i+1:02}   /   {fx.NAMES[kind]}':fontcolor=white:fontsize=34:x=40:y=35[v{i}]")
    lines.append(''.join(f'[v{i}]' for i in range(10))+'concat=n=10:v=1:a=0[out]')
    e.run(root,'-y',*inputs,'-filter_complex_threads','2','-filter_complex',';'.join(lines),'-map','[out]','-an','-c:v','libx264','-preset','veryfast','-crf','18','-threads','3','-movflags','+faststart','FrameForge-10.mp4')
    e.run(root,'-xerror','-i','FrameForge-10.mp4','-f','null','-')
    meta=e.json.loads(e.run(root,'-show_streams','-show_format','-of','json','FrameForge-10.mp4',probe=True))
    assert len(meta['streams'])==1 and abs(float(meta['format']['duration'])-30)<.01
    print('30 s / 10 effects / no audio OK')

if __name__=='__main__':test(e.ROOT/'tests'/'effects-v6')
