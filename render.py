from engine import *
def stamp(t):
    n=round(t*1000)
    return f'00:{n//60000:02}:{n//1000%60:02},{n%1000:03}'
def render(folder):
    data=read(folder/'plan.json')
    sources=read(folder/'sources.json')
    w,h={'portrait':(720,1280),'square':(720,720),'wide':(1280,720)}[data['settings']['shape']]
    style=data['settings']['style']
    color=style['color'][1:]
    font=style['font']
    if not 1<=len(data['clips'])<=48:raise ValueError()
    if sum(b-a for f,a,b,t in data['clips'])>data['settings']['seconds']+.01:raise ValueError()
    inputs=[]
    graph=[]
    pairs=''
    elapsed=0
    captions=[]
    events=[]
    bgr=color[4:]+color[2:4]+color[:2]
    def tick(t):return stamp(t).replace(',','.')[:-1]
    effect=style.get('effect','bar')
    for i,(f,a,b,text) in enumerate(data['clips']):
        if not (0<=f<len(sources) and 0<=a<b<=sources[f]['duration']+.01):raise ValueError()
        src=sources[f]
        d=round(b-a,3)
        inputs.extend([*safe,'-ss',str(a),'-t',str(d),'-i',DATA/(src['file']+'.media')])
        accent=f",drawbox=x=0:y=0:w=iw/4:h=5:c=0x{color}:t=fill:enable=lt(t\\,0.6)" if style['accent'] else ''
        graph.append(f'[{i}:V:0]setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x10131c,fps=30,format=yuv420p,tpad=stop_mode=clone:stop_duration=1,trim=duration={d},fade=in:d=0.08,fade=out:st={d-.08}:d=0.08{accent}[v{i}]')
        sound=f'[{i}:a:0]asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,apad' if src['audio'] else 'anullsrc=r=48000:cl=stereo'
        graph.append(f'{sound},atrim=duration={d},afade=in:d=0.01,afade=out:st={d-.01}:d=0.01[a{i}]')
        pairs+=f'[v{i}][a{i}]'
        if text:
            captions.append(f'{i+1}\n{stamp(elapsed)} --> {stamp(elapsed+d)}\n{text}\n\n')
        if style['accent'] and effect!='bar':
            end=elapsed+min(1.2,d)
            label={'arrow':'➜','count':str(i+1).zfill(2),'pop':'!' }[effect]
            motion=r'{\an7\move(-70,40,36,40,0,200)\fad(70,150)\fscx85\fscy85\t(0,220,\fscx115\fscy115)}'
            events.append(f'Dialogue: 0,{tick(elapsed)},{tick(end)},Tag,,0,0,0,,{motion}{label}')
        elapsed+=d
    graph.append(pairs+f'concat=n={len(data["clips"])}:v=1:a=1[v][mix];[mix]loudnorm=I=-16:TP=-1.5:LRA=11[a]')
    if events:
        header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Tag,Segoe UI Symbol,48,&H00{bgr},&H00FFFFFF,&H00141414,&H60141414,-1,0,0,0,100,100,0,0,1,3,2,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        (folder/'motion.ass').write_text(header+'\n'.join(events)+'\n',encoding='utf8')
        graph.append('[v]ass=motion.ass[motion]')
    else:graph.append('[v]null[motion]')
    logo=style.get('logo','')
    if logo and style['accent'] and re.fullmatch('[a-f0-9]{64}',logo):
        inputs.extend(['-f','image2','-pattern_type','none','-i',DATA/(logo+'.png')])
        graph.append(f'[{len(data["clips"])}:v]scale=110:60:force_original_aspect_ratio=decrease[logo];[motion][logo]overlay=W-w-24:24[styled]')
    else:graph.append('[motion]null[styled]')
    if captions and data['settings']['subs']:
        (folder/'sub.srt').write_text(''.join(captions),encoding='utf8')
        graph.append(f"[styled]subtitles=sub.srt:force_style='FontName={font},FontSize=14,MarginV=36,Outline=2'[out]")
    else: graph.append('[styled]null[out]')
    run(folder,'-y',*inputs,'-filter_complex_threads','2','-filter_complex',';'.join(graph),'-map','[out]','-map','[a]','-c:v','libx264','-threads','4','-preset','veryfast','-crf','20','-ar','48000','-c:a','aac','-movflags','+faststart','clip.mp4')
    info=json.loads(run(folder,'-show_streams','-show_format','-of','json','clip.mp4',probe=True))
    save(folder/'qa.json',info)
    v,a=info['streams'][:2]
    if (v['width'],v['height'],v['codec_name'],a['codec_name'])!=(w,h,'h264','aac') or abs(float(info['format']['duration'])-elapsed)>.6: raise ValueError()
    run(folder,'-xerror','-i','clip.mp4','-f','null','-')
    return round(elapsed,1)
