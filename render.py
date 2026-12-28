from engine import *
def stamp(t):
    n=round(t*1000)
    return f'00:{n//60000:02}:{n//1000%60:02},{n%1000:03}'
def render(folder):
    data=read(folder/'plan.json')
    sources=read(folder/'sources.json')
    from quality import validate
    from profiles import artwork,ZONES
    validate(data,sources)
    w,h={'portrait':(720,1280),'square':(720,720),'wide':(1280,720)}[data['settings']['shape']]
    if all(s.get('geometry',{}).get('short',0)>=1080 for s in sources):
        w,h=w*3//2,h*3//2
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
    from director import highlight
    wordstyle,emphasis=highlight(data.get('cues',[]),font,bgr,w,h,tick,style)
    if data['settings']['subs']:events.extend(emphasis)
    from effects import generate
    try:fx=generate(folder,data,sources,DATA,w,h)
    except (ValueError,subprocess.SubprocessError,OSError):
        save(folder/'effect.json',dict(actual='none',reason='Ефект пропущено після помилки'))
        fx=None
    marks=[m for m in data.get('graphics',[]) if not fx or m['start']>=fx]
    from directions import timeline,layers
    spans=timeline(data)
    if data.get('notes'):
        marks=[dict(m,start=max(a,m['start']),end=min(b,m['end'])) for m in marks for a,b,_,_,hidden in spans
               if not hidden and min(b,m['end'])-max(a,m['start'])>.06]
    events.extend(artwork(marks,w,h,tick,data.get('static',False)))
    geometry=f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x10131c'
    if data.get('steady'):
        geometry=f'scale={w-64}:{h-64}:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,deshake=rx=16:ry=16:edge=blank'
    for i,(f,a,b,text) in enumerate(data['clips']):
        if not (0<=f<len(sources) and 0<=a<b<=sources[f]['duration']+.01):raise ValueError()
        src=sources[f]
        d=round(b-a,3)
        inputs.extend([*safe,'-ss',str(a),'-t',str(d),'-i',DATA/(src['file']+'.media')])
        transition=''
        scene=next((x for x in data.get('auto_story',[]) if x['scene']==i),{})
        if i==0 or scene.get('map_transition')=='fade':transition+=',fade=in:d=0.10'
        if i==len(data['clips'])-1:transition+=f',fade=out:st={d-.1}:d=0.10'
        if data.get('grade'):
            level=next((s['exposure'] for s in src['visual']['shots'] if s['start']<=a<s['end']),128)
            transition+=f",eq=brightness={max(-.035,min(.035,(120-level)/1400)):.4f}"
        freeze=next((x for x in (data.get('beat_plan') or {}).get('freezes',[]) if x['scene']==i),None)
        if scene.get('effect')=='freeze' and d>=.7:
            first=min(round(d*30)-3,max(0,round(scene.get('freeze_at',d/2)*30)));freeze={'first':first,'last':min(round(d*30)-2,first+7)}
        tag=f'hold{i}' if freeze else f'v{i}'
        graph.append(f'[{i}:V:0]setpts=PTS-STARTPTS,{geometry},fps=30,format=yuv420p,tpad=stop_mode=clone:stop_duration=1,trim=duration={d}{transition}[{tag}]')
        if freeze:
            first,last=freeze['first'],freeze['last']
            if not (type(first)==int and type(last)==int and 0<=first<last<round(d*30) and last-first<=10):raise ValueError('freeze')
            graph.append(f'[{tag}]split[fbase{i}][fref{i}];[fbase{i}][fref{i}]freezeframes=first={first}:last={last}:replace={first}[v{i}]')
        sound=f'[{i}:a:0]asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,apad' if src['audio'] else 'anullsrc=r=48000:cl=stereo'
        graph.append(f'{sound},atrim=duration={d},afade=in:d=0.01,afade=out:st={d-.01}:d=0.01[a{i}]')
        pairs+=f'[v{i}][a{i}]'
        if text and f not in data.get('protected',[]):
            captions.append(f'{i+1}\n{stamp(elapsed)} --> {stamp(elapsed+d)}\n{text}\n\n')
        elapsed+=d
    clean='highpass=f=70,afftdn=nr=6:nf=-45,' if data.get('cleanup') else ''
    normalize='loudnorm=I=-16:TP=-1.5:LRA=11' if elapsed>=3 and any(s['audio'] for s in sources) else 'alimiter=limit=0.84:level=false'
    graph.append(pairs+f'concat=n={len(data["clips"])}:v=1:a=1[base0][mix];[mix]{clean}{normalize}[amb]' if data.get('music_mode') else pairs+f'concat=n={len(data["clips"])}:v=1:a=1[base0][mix];[mix]{clean}{normalize}[a]')
    overlays=data.get('overlays',[])
    if len(overlays)>5:raise ValueError()
    for j,item in enumerate(overlays):
        source=item['source']
        offset,d,at=item['start'],item['duration'],item['at']
        if not (0<=source<len(sources) and 0<=offset and 1<=d<=3 and offset+d<=sources[source]['duration']+.002 and 0<=at<=elapsed-d+.002):raise ValueError()
        inputs.extend([*safe,'-ss',str(offset),'-t',str(d),'-i',DATA/(sources[source]['file']+'.media')])
        index=len(data['clips'])+j
        blend='' if item['edit']=='L/J' else f',fade=t=in:d=0.15:alpha=1,fade=t=out:st={d-.15}:d=0.15:alpha=1'
        graph.append(f'[{index}:V:0]setpts=PTS-STARTPTS,{geometry},fps=30,format=yuva420p{blend},setpts=PTS+{at}/TB[cut{j}]')
        graph.append(f"[base{j}][cut{j}]overlay=eof_action=pass:repeatlast=0:enable='between(t,{at},{at+d})'[base{j+1}]")
    extra=len(data['clips'])+len(overlays)
    graph_copy=[]
    switch=layers(data,graph_copy,events,w,h,tick)
    if fx:
        inputs.extend([*safe,'-i','effect.mp4'])
        graph.append(f'[{extra}:v]scale={w}:{h},setsar=1[art];[base{len(overlays)}][art]overlay=eof_action=pass:repeatlast=0{switch}[v]')
        extra+=1
    else:graph.append(f'[base{len(overlays)}]null[v]')
    graph.extend(graph_copy)
    if events:
        header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Tag,Segoe UI Semibold,48,&H00{bgr},&H00FFFFFF,&H00141414,&H60141414,-1,0,0,0,100,100,0,0,1,3,2,7,0,0,0,1
{wordstyle}
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        (folder/'motion.ass').write_text(header+'\n'.join(events)+'\n',encoding='utf8')
        graph.append('[directed]ass=motion.ass[motion]')
    else:graph.append('[directed]null[motion]')
    logo=style.get('logo','')
    if logo and style['accent'] and re.fullmatch('[a-f0-9]{64}',logo):
        inputs.extend(['-f','image2','-pattern_type','none','-i',DATA/(logo+'.png')])
        graph.append(f'[{extra}:v]scale=110:60:force_original_aspect_ratio=decrease[logo];[motion][logo]overlay=W-w-{int(.20*w)}:{int(.16*h)}{switch}[styled]')
        extra+=1
    else:graph.append('[motion]null[styled]')
    if emphasis:
        captions=[f"{i}\n{stamp(g[0][0])} --> {stamp(g[-1][1])}\n{' '.join(s for _,_,s in g)}\n\n" for i,g in enumerate(data['cues'],1)]
    if captions and data['settings']['subs']:
        (folder/'sub.srt').write_text(''.join(captions),encoding='utf8')
        if emphasis:graph.append('[styled]null[out]')
        else:graph.append(f"[styled]subtitles=sub.srt:force_style='FontName={font},FontSize=14,MarginV=36,Outline=2'[out]")
    else: graph.append('[styled]null[out]')
    if data.get('music_mode'):
        beat_plan=data.get('beat_plan')
        if beat_plan:
            from beat_sync import audio_path
            start,stop=float(beat_plan['start']),float(beat_plan['end'])
            inputs.extend(['-ss',str(start),'-t',str(min(elapsed,stop-start)),'-i',audio_path(DATA,beat_plan['track'])])
            bedlen=min(elapsed,stop-start)
        else:
            from soundbed import make
            make(folder/'original-music.wav',elapsed)
            inputs.extend(['-i','original-music.wav'])
            bedlen=elapsed
        level=.12 if data.get('visual_montage') else .65
        music=.8 if data.get('visual_montage') else .12
        graph.append(f'[amb]volume={level}[orig];[{extra}:a]aresample=48000,volume={music},atrim=duration={bedlen},afade=t=in:d=0.03,afade=t=out:st={max(0,bedlen-.25)}:d=0.25,apad,atrim=duration={elapsed}[bed];[orig][bed]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[a]')
    run(folder,'-y',*inputs,'-filter_complex_threads','2','-filter_complex',';'.join(graph),'-map','[out]','-map','[a]','-c:v','libx264','-threads','4','-preset','veryfast','-crf','17','-ar','48000','-c:a','aac','-movflags','+faststart','clip.mp4')
    info=json.loads(run(folder,'-show_streams','-show_format','-of','json','clip.mp4',probe=True))
    save(folder/'qa.json',info)
    v,a=info['streams'][:2]
    if (v['width'],v['height'],v['codec_name'],a['codec_name'])!=(w,h,'h264','aac') or abs(float(info['format']['duration'])-elapsed)>.6: raise ValueError()
    run(folder,'-xerror','-i','clip.mp4','-f','null','-')
    return round(elapsed,1)
