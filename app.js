const $=id=>document.getElementById(id), video=document.querySelector('video')
const phone=location.protocol==='https:'
if(phone){
 $('connect').hidden=$('styles').hidden=true
 $('model').value='gemma'
}
for(let id of ['wifi','offline'])$(id).onclick=async()=>{
 if(id==='wifi'&&!confirm('Відкрити доступ до всієї історії на приватній мережі на 30 хвилин?'))return
 $('wifiInfo').textContent=(await api('wifi',{enable:id==='wifi'})).message
}
$('refs').onclick=async()=>{
 $('suggestion').textContent='Локальний аналіз…'
 try{
  const result=await api('references',{brand:$('brand').value})
  $('pace').value=result.pace
  $('suggestion').textContent='Медіана між змінами кадру · '+result.median+' с. Темп запропоновано.'
 }catch(e){$('suggestion').textContent='Перевірте кількість і формат файлів та стан черги.'}
}
const fields=['color','font','pace','tone','cta','effect','label','transition','zone','captions','size','voice']
let profiles,current='',timer,rows=[],sceneCards=[]
async function api(url,d,files=[]){
 const h=new Blob([JSON.stringify(d)])
 const r=await fetch('/'+url,d?{method:'POST',headers:{'X-Studio':'1','X-Size':h.size},body:new Blob([h,...files])}:{})
 const data=await r.json()
 if(!r.ok)throw Error(data)
 return data
}
window.onunhandledrejection=e=>{alert(e.reason.message);$('create').disabled=false}
function settings(){
 const fx=$('fx').value
 $('titleBox').hidden=fx!=='behind'
 $('screenBox').hidden=phone||!['saas','key'].includes(fx)
 $('referenceFile').disabled=phone
 $('fxNote').textContent=({clones:'Експертне відео на рівному зеленому фоні. Інакше спліт.',key:'Яскравий зелений фон без зелених деталей у кадрі.',behind:'За відсутності зеленого фону текст буде окремо.',orbit:'2D. На звичайному фоні без перекриття.',split:'Один файл — порівняння зі стоп-кадром. Два — різні відео.',saas:'Без скриншота використовується кадр відео.',auto:'Студія може залишити оригінальний кадр.'})[fx]||''
 $('cloud').hidden=$('model').value!=='free'
 $('frameOption').hidden=$('cloud').hidden||phone
 $('summary').textContent='Параметри · '+$('seconds').value+' с · '+$('shape').selectedOptions[0].text+((['auto','absent'].includes($('burned').value))?' · субтитри':'')
 const last=sceneCards.at(-1)?.file
 $('insertHint').textContent=($('broll').checked&&last?'Вставка · '+last.name:'Потрібно два файли або більше.')+' Вставка перекриє також вбудовані написи основного кадру.'
 $('names').textContent=sceneCards.map(x=>x.file.name).join(' · ')||'＋ Додати відео'
}
function drawMap(){if(window.drawNodeMap){window.drawNodeMap();return}
 const board=$('mapBoard');board.replaceChildren();$('montageMap').hidden=!sceneCards.length
 const make=(tag,cls,txt)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(txt)e.textContent=txt;return e}
 sceneCards.forEach((s,i)=>{
  if(i)board.append(make('span','map-wire','⟶'))
  const card=make('div','map-card');card.draggable=true
  card.addEventListener('dragstart',e=>{if(['TEXTAREA','SELECT','BUTTON','VIDEO'].includes(e.target.tagName)){e.preventDefault();return}e.dataTransfer.setData('text/plain',String(i));card.classList.add('dragging')})
  card.addEventListener('dragend',()=>card.classList.remove('dragging'))
  card.addEventListener('dragover',e=>e.preventDefault())
  card.addEventListener('drop',e=>{e.preventDefault();let a=Number(e.dataTransfer.getData('text/plain'));if(Number.isInteger(a)&&a>=0&&a<sceneCards.length&&a!==i){sceneCards.splice(i,0,sceneCards.splice(a,1)[0]);drawMap();settings()}})
  const v=make('video');v.src=s.url;v.preload='metadata';v.addEventListener('loadedmetadata',()=>{if(Number.isFinite(v.duration)&&v.duration>.15)v.currentTime=Math.min(.15,v.duration/2)},{once:true});v.muted=true;v.playsInline=true;v.controls=true
  const prompt=make('textarea');prompt.maxLength=240;prompt.placeholder='Що важливо показати саме тут?';prompt.value=s.prompt;prompt.draggable=false;prompt.oninput=()=>s.prompt=prompt.value
  const effect=make('select');for(const [k,t] of [['auto','Ефект: вирішує режисер'],['none','Без графіки'],['zoom','Плавне наближення'],['arrow','Стрілка'],['callout','Плашка «ДЕТАЛІ»'],['freeze','Стоп-кадр']])effect.add(new Option(t,k));effect.value=s.effect;effect.onchange=()=>s.effect=effect.value
  const transition=make('select');for(const [k,t] of [['auto','Перехід: автоматично'],['cut','Чиста склейка'],['fade','Поява з затемнення']])transition.add(new Option(t,k));transition.value=s.transition;transition.onchange=()=>s.transition=transition.value
  const anchor=make('input');anchor.type='number';anchor.min=0;anchor.max=900;anchor.step=.1;anchor.placeholder='Секунда у файлі';anchor.setAttribute('aria-label','Секунда у файлі');anchor.value=s.anchor??'';anchor.oninput=()=>s.anchor=anchor.value===''?null:Number(anchor.value);const anchorLabel=make('label','','Стоп-кадр на секунді файлу');anchorLabel.append(anchor);anchorLabel.hidden=s.effect!=='freeze';effect.addEventListener('change',()=>anchorLabel.hidden=s.effect!=='freeze');const controls=make('div','map-controls');for(const [step,title] of [[-1,'← Раніше'],[1,'Пізніше →']]){const b=make('button','quiet',title);b.type='button';b.disabled=i+step<0||i+step>=sceneCards.length;b.onclick=()=>{[sceneCards[i],sceneCards[i+step]]=[sceneCards[i+step],sceneCards[i]];drawMap();settings()};controls.append(b)}
  card.append(make('h3','','СЦЕНА '+String(i+1).padStart(2,'0')),v,make('p','',s.file.name),prompt,effect,anchorLabel,transition,controls);board.append(card)
 })
}
$('mapMode').onchange=()=>{if($('mapMode').value==='manual')$('broll').checked=false;settings()}
$('files').addEventListener('change',()=>{const incoming=Array.from($('files').files);const valid=incoming.filter(f=>!sceneCards.some(s=>s.file.name===f.name&&s.file.size===f.size&&s.file.lastModified===f.lastModified));if(sceneCards.length+valid.length>6){alert('До 6 файлів у монтажі.');$('files').value='';return}sceneCards.push(...valid.map(file=>({file,url:URL.createObjectURL(file),prompt:'',effect:'auto',transition:'auto',anchor:null})));$('files').value='';drawMap();$('screenFile').value='';$('burned').value='auto';$('broll').checked=false;$('consent').checked=$('vision').checked=false})
document.onchange=settings
function profile(){
 const brand=$('brand').value,s=profiles.brands[brand]
 $('logo').value='';$('remove').checked=false; $('brandTitle').textContent=brand+(s.logo?' · PNG':'')
 for(let k of fields.concat('shape'))$(k).value=s[k]??'bar'
 $('accent').checked=s.accent
 settings()
}
$('brand').onchange=profile
$('styles').onclick=()=>$('styleBox').showModal()
$('apply').onclick=async()=>{
 const brand=$('brand').value,style={accent:$('accent').checked}
 for(let k of fields.concat('shape'))style[k]=$(k).value
 let png=''
 const f=$('logo').files[0]
 if(f){
  if(f.size>500000)return alert('Логотип завеликий')
  const reader=new FileReader()
  png=await new Promise((resolve,reject)=>{reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(f)})
 }
 await api('profile',{brand,style,png,remove:$('remove').checked})
 profiles=await api('profiles');profile()
 $('styleBox').close()
}
async function providers(test=false){
 const s=await api(test?'test':'connections',test?{}:null)
 $('providers').textContent='Ollama · '+(s.online?s.local.join(', ')||'немає сумісних моделей':'офлайн')+' · текст. OpenRouter · '+(s.saved?'ключ збережено':'без ключа')+' · текст. Vision · підтверджений :free маршрут за окремою згодою.'
 $('connectionMsg').textContent=s.router
 $('preferred').replaceChildren(...(s.local.length?s.local:['gemma3:1b']).map(x=>new Option(x,x)))
 $('preferred').value=localStorage.preferred||'gemma3:1b'
 if(!$('preferred').value)$('preferred').selectedIndex=0
}
$('model').onchange=()=>{localStorage.routeV9=$('model').value;$('consent').checked=$('vision').checked=false}
$('preferred').onchange=()=>localStorage.preferred=$('preferred').value
$('connect').onclick=()=>{$('settings').showModal();providers()}
$('test').onclick=()=>providers(true)
$('store').onclick=async()=>{
 const key=$('secret').value.trim();$('secret').value=''
 if(key){await api('key',{key});await providers()}
}
$('forget').onclick=async()=>{if(confirm('Видалити ключ OpenRouter?')){await api('key',{key:''});providers()}}
$('stop').onclick=async()=>{await api('stop',{});clearTimeout(timer);document.body.textContent='Студію зупинено. Відкрити знову можна ярликом.'}
$('retry').onclick=async()=>{
 $('retry').disabled=true
 try{current=await api('retry',{id:current});await refresh()}
 finally{$('retry').disabled=false}
}
function show(item){
 const changed=current!==item.id
 if(changed&&item.kind&&!sceneCards.length&&!$('task').value.trim()){
  $('fx').value=item.fx||'auto';$('fxTitle').value=item.fxTitle||''
  $('kind').value=item.kind
  $('brand').value=item.brand
  profile()
  $('burned').value=item.burned==='unknown'?'auto':item.burned||'auto'
  $('seconds').value=item.seconds
  $('language').value=item.language
  $('shape').value=item.shape
  for(const key of ['broll','cleanup','grade','steady'])$(key).checked=!!item[key]
  settings()
 }
 current=item.id
 $('retry').hidden=!item.retryable||item.progress!==-1
 $('msg').textContent=item.message
 $('bar').hidden=item.progress<0||item.progress===100
 $('bar').value=item.progress
 const ready=item.progress===100
 video.hidden=$('review').hidden=$('save').hidden=!ready
 $('empty').hidden=ready
 if(!ready){video.pause();return}
 const root='/'+current+'/'
 if(changed||video.getAttribute('src')!==root+'clip.mp4'){
  video.src=$('save').href=root+'clip.mp4'
  $('bundle').href=root+'package.zip'
  $('edit').value=$('instruction').value=$('fromSec').value=$('toSec').value=''
  $('previous').hidden=!item.parent
  $('previous').onclick=()=>{const prev=rows.find(x=>x.id===item.parent);if(prev)show(prev)}
  $('pointMsg').textContent=item.note?item.note.start+'–'+item.note.end+' с · '+item.note.text:''
  if(item.note)video.onloadedmetadata=()=>{video.currentTime=Math.max(0,item.note.start-.3);video.onloadedmetadata=null}
  $('copy').hidden=$('bundle').hidden=!item.version
  $('post').textContent=''
  $('mapResult').textContent='';fetch(root+'story.json').then(r=>r.ok?r.json():[]).then(list=>{if(current===item.id)$('mapResult').textContent=list.map(s=>'Сцена '+(s.scene+1)+' · '+s.start+'–'+s.end+' с · файл '+(s.source+1)+' · '+s.effect+' · '+s.transition+(s.request?'\nПромт: '+s.request:'')+(s.map_warning?'\n'+s.map_warning:'')).join('\n\n')}).catch(()=>{});
  if(item.version)fetch(root+'post.txt').then(r=>r.text()).then(t=>{if(current===item.id)$('post').textContent=t})
 }
 $('report').hidden=!item.technical
 if(item.technical){
  const q=item.review
  $('findings').textContent=q?['Гучність '+(q.lufs??'—')+' LUFS · пік '+(q.true_peak??'—')+' dBTP','Акцентів '+item.layers+' · '+(item.resumed?'відновлено з плану':'монтаж завершено'),({auto:'Автотитри з мовлення',off:'Титри вимкнені',present:'Вбудовані написи позначені користувачем',absent:'Титри для всіх файлів',unknown:'Статус написів не визначено'})[q.caption_source],...q.warnings,'Перевірте товар, написи, числа й голос перед схваленням.'].join('\n'):''
  $('stats').textContent=(item.usedSources!=null?'Використано '+item.usedSources+' з '+item.inputSources+' джерел · ':'')+(item.effect?[item.effect,item.effectNote].filter(Boolean).join(' · ')+' · ':'')+(item.goal?item.goal+' · вставок '+item.inserts+' · груп титрів '+item.groups+' · ':'')+'Сцен '+item.shots+' · без розпізнаної мови '+item.silent+' · схожих '+item.repeats+' · у монтажі '+item.fragments+' фрагм. · '+item.vision+' · '+item.technical
  fetch(root+'outline.txt').then(r=>r.text()).then(t=>{if(current===item.id)$('scriptText').textContent=t})
 }
 $('approve').disabled=!!item.approved
 $('approve').textContent=item.approved?'Схвалено ✓':'Підходить ✓'
 $('calendar').hidden=!item.approved
 for(const k of ['date','views','likes'])if(document.activeElement!==$(k))$(k).value=item[k]??''
}
async function refresh(){
 clearTimeout(timer)
 rows=await api('history')
 $('agenda').textContent=rows.filter(x=>x.approved&&x.date).sort((a,b)=>a.date.localeCompare(b.date)).map(x=>x.date.replace('T',' ')+' · '+x.brand+' · '+x.task).join('\n')||'Схваліть ролик і вкажіть дату публікації.'
 $('list').replaceChildren()
 for(const item of rows){
  const btn=document.createElement('button'),note=document.createElement('small')
  btn.textContent=(item.brand||'Studio')+' · v'+(item.version||1)+' · '+item.task
  note.textContent=[item.approved?'✓':'',item.message,item.date,item.views?((100*item.likes/item.views).toFixed(1)+'% вподобань'):''].filter(Boolean).join(' · ')
  btn.append(note)
  btn.onclick=()=>{$('vision').checked=$('consent').checked=false;show(item);if(item.brand){$('brand').value=item.brand;profile();if(item.seconds){$('kind').value=item.kind||item.goal||'Огляд';$('burned').value=item.burned==='unknown'?'auto':item.burned||'auto';$('language').value=item.language||'uk';for(const key of ['broll','cleanup','grade','steady'])$(key).checked=!!item[key];$('seconds').value=item.seconds;$('shape').value=item.shape;settings()}}$('msg').scrollIntoView({block:'center'})}
  $('list').append(btn)
 }
 const item=rows.find(x=>x.id===current)||rows.find(x=>x.progress>=0||x.retryable)
 if(item)show(item)
 if(rows.some(x=>x.progress>=0&&x.progress<100))timer=setTimeout(refresh,2000)
}
for(const action of ['approve','schedule','metrics'])$(action).onclick=async()=>{
 await api(action,{id:current,date:$('date').value,views:$('views').value,likes:$('likes').value})
 refresh()
}
async function submit(revise){
 const files=revise?[]:sceneCards.map(x=>x.file)
 if(!revise&&window.nodeGraphReady&&!window.nodeGraphReady())return;
 let task=revise?$('edit').value.trim():$('task').value.trim()||'Змонтуй надані матеріали в цілісний ролик; збережи геометрію виробу і вибери найкращі сцени.'
 if(!task||(!revise&&!files.length)||files.length>6||files.reduce((a,b)=>a+b.size,0)>1073741824)return alert('Додайте відео в межах ліміту та опишіть завдання.')
 if(revise&&($('vision').checked||$('consent').checked)&&!confirm('Застосувати вибрані дозволи передачі саме до попередньої версії та її матеріалів?'))return
 if(revise)task=('Правка — '+task+' · '+rows.find(x=>x.id===current).task).slice(0,800)
 else task=($('kind').value+' · '+task).slice(0,800)
 if(!revise&&$('mapMode').value==='manual'&&$('broll').checked)return alert('Для вставок оберіть режим «Режисер обирає».');
 if(!revise&&$('broll').checked&&files.length<2)return alert('Для вставки потрібен додатковий файл.')
 const fx=$('fx').value
 if(fx==='behind'&&!$('fxTitle').value.trim())return alert('Вкажіть текст ефекту в параметрах.')
 let asset='',refAsset=''
 if(musicBusy)return alert('Дочекайтеся обробки аудіофайлу.')
 if(musicData&&(revise||!window.nodeGraphMusicEnabled||window.nodeGraphMusicEnabled())&&!$('removeTrack').checked&&(!Number.isFinite(+$('trackStart').value)||!Number.isFinite(+$('trackEnd').value)||+$('trackEnd').value-+$('trackStart').value<.5))return alert('Оберіть коректний відрізок аудіо.')
 if(!phone&&$('referenceFile').files.length){
  const image=$('referenceFile').files[0]
  if(image.size>5000000)return alert('Референс: максимум 5 МБ')
  const res=await fetch('/screen',{method:'POST',headers:{'X-Studio':'1'},body:image})
  if(!res.ok)return alert(await res.json())
  refAsset=await res.json()
 }
 if(!$('screenBox').hidden&&$('screenFile').files.length){
  const file=$('screenFile').files[0]
  if(file.size>5000000)return alert('Максимум 5 МБ')
  const res=await fetch('/screen',{method:'POST',headers:{'X-Studio':'1'},body:file})
  if(!res.ok)return alert(await res.json())
  asset=await res.json()
 }
 const d={task,fx,asset,refAsset,track:musicData&&(revise||!window.nodeGraphMusicEnabled||window.nodeGraphMusicEnabled())&&!$('removeTrack').checked?musicData.id:'',trackStart:+$('trackStart').value,trackEnd:+$('trackEnd').value,beatSync:(revise||!window.nodeGraphMusicEnabled||window.nodeGraphMusicEnabled())&&$('beatSync').checked,freezeBeat:(revise||!window.nodeGraphMusicEnabled||window.nodeGraphMusicEnabled())&&$('freezeBeat').checked,removeTrack:$('removeTrack').checked,trackSource:$('trackSource').value,trackPlatforms:[['rightsInstagram','instagram'],['rightsFacebook','facebook'],['rightsTikTok','tiktok']].filter(([id])=>$(id).checked).map(x=>x[1]),visionLocal:$('visionLocal').checked,fxTitle:fx==='behind'?$('fxTitle').value:'',kind:$('kind').value,burned:$('burned').value,steady:$('steady').checked,language:$('language').value,cleanup:$('cleanup').checked,grade:$('grade').checked,broll:$('broll').checked,vision:$('vision').checked,id:current,seconds:+$('seconds').value,subs:(['auto','absent'].includes($('burned').value)),consent:$('consent').checked,sizes:files.map(f=>f.size)}
 if(!revise){d.mapOrder=$('mapMode').value==='manual';d.sceneMap=sceneCards.map(({prompt,effect,transition,anchor})=>({prompt,effect,transition,anchor}))}
 for(let k of ['model','preferred','brand','shape'])d[k]=$(k).value
 $('consent').checked=$('vision').checked=false
 $('create').disabled=$('revise').disabled=true
 $('msg').textContent='Додаю до черги…'
 try{current=await api(revise?'revision':'create',d,files);await refresh()}
 finally{$('create').disabled=$('revise').disabled=false}
}
$('create').onclick=()=>submit(false)
$('revise').onclick=()=>submit(true)
async function init(){
 profiles=await api('profiles')
 $('effectDemo').hidden=!profiles.demo
 for(let name in profiles.brands)$('brand').add(new Option(name,name))
 $('brand').value=profiles.active
 $('model').value=phone?'gemma':localStorage.routeV9||'free'
 profile()
 await refresh()
 await providers()
 await refreshMusicLibrary()
}
init()
$('here').onclick=()=>{
 video.pause()
 $('fromSec').value=video.currentTime.toFixed(2)
 $('toSec').value=''
}
$('pointBox').ontoggle=()=>{if($('pointBox').open&&!$('fromSec').value)$('here').click()}
$('pointApply').onclick=async()=>{
 video.pause()
 $('pointApply').disabled=true
 try{
  current=await api('point',{id:current,text:$('instruction').value.trim(),start:Number($('fromSec').value||video.currentTime),end:$('toSec').value?Number($('toSec').value):null})
  await refresh()
 }catch(e){$('pointMsg').textContent=e.message}
 finally{$('pointApply').disabled=false}
}
let recording
const mic=$('mic')
if(!window.isSecureContext||!navigator.mediaDevices||!window.MediaRecorder){
 mic.hidden=true
 $('instruction').placeholder='Введіть текст або скористайтеся диктуванням клавіатури'
}
mic.onclick=async()=>{
 if(recording){if(recording.state==='recording')recording.stop();return}
 video.pause()
 const id=current, msg=$('pointMsg'), parts=[]
 let stream
 mic.disabled=true
 try{
  stream=await navigator.mediaDevices.getUserMedia({audio:true})
  const type=['audio/webm;codecs=opus','audio/mp4'].find(t=>MediaRecorder.isTypeSupported(t))
  if(!type)throw Error()
  const rec=new MediaRecorder(stream,{mimeType:type})
  rec.ondataavailable=e=>parts.push(e.data)
  rec.onstop=async()=>{
   stream.getTracks().forEach(t=>t.stop())
   recording=null
   mic.disabled=true
   mic.textContent='Надиктувати · 20 с'
   msg.textContent='Локальне розпізнавання…'
   try{
    const res=await fetch('/dictate',{method:'POST',headers:{'X-Studio':'1'},body:new Blob(parts,{type})})
    const words=await res.json()
    if(id!==current)return
    if(!res.ok)throw Error(words)
    $('instruction').value=words
    msg.textContent='Перевірте текст перед застосуванням.'
   }catch(e){msg.textContent='Введіть команду текстом. '+e.message}
   finally{mic.disabled=$('pointApply').disabled=false}
  }
  rec.start()
  recording=rec
  mic.disabled=false
  $('pointApply').disabled=true
  mic.textContent='Зупинити запис'
  setTimeout(()=>{if(rec.state==='recording')rec.stop()},20000)
 }catch(e){
  stream?.getTracks().forEach(t=>t.stop())
  mic.disabled=false
  msg.textContent='Мікрофон недоступний. Введіть текст або продиктуйте клавіатурою.'
 }
}

let musicData=null,musicBusy=false,savedMusic=[]
async function refreshMusicLibrary(select=''){
 savedMusic=await api('scores');$('musicLibrary').replaceChildren(new Option('Обрати збережений трек',''),...savedMusic.map(s=>new Option(s.name+' · '+s.duration.toFixed(1)+' с',s.id)));$('musicLibrary').value=select
}
function selectMusic(v){
 musicData=v;$('removeTrack').checked=false;player.src='/score/'+v.id;player.hidden=wave.hidden=false
 $('trackStart').value=0;$('trackEnd').value=v.duration;$('trackStart').max=$('trackEnd').max=v.duration
 $('trackSource').value=v.source||'';for(const [id,platform] of [['rightsInstagram','instagram'],['rightsFacebook','facebook'],['rightsTikTok','tiktok']])$(id).checked=(v.platforms||[]).includes(platform)
 $('audioMsg').textContent='Готово · '+v.duration.toFixed(1)+' с. Оберіть початок і кінець.';drawWave()
}
$('musicLibrary').onchange=()=>{let v=savedMusic.find(s=>s.id===$('musicLibrary').value);if(v)selectMusic(v)}
const player=$('musicPreview'),wave=$('waveform')
function drawWave(){
 if(!musicData)return
 const c=wave.getContext('2d'),w=wave.width,h=wave.height
 c.clearRect(0,0,w,h);c.fillStyle='#26332f';c.fillRect(0,0,w,h)
 let a=Math.max(0,Math.min(1,(+$('trackStart').value)/musicData.duration)),b=Math.max(a,Math.min(1,(+$('trackEnd').value)/musicData.duration))
 c.fillStyle='#41695b';c.fillRect(a*w,0,(b-a)*w,h)
 const pe=musicData.waveform,dx=w/pe.length
 for(let i=0;i<pe.length;i++){const y=Math.max(2,pe[i]*h*.43);c.fillStyle=(i*dx>=a*w&&i*dx<=b*w)?'#a7ebd2':'#60736c';c.fillRect(i*dx,h/2-y,Math.max(1,dx-1),2*y)}
 const x=player.currentTime/musicData.duration*w;c.fillStyle='#fff';c.fillRect(x,0,2,h)
}
$('musicFile').onchange=async()=>{
 const f=$('musicFile').files[0];if(!f){musicData=null;return}
 if(f.size>40000000)return alert('Аудіофайл до 40 МБ')
 musicBusy=true;$('audioMsg').textContent='Локально готую хвилю…'
 try{
  const res=await fetch('/soundtrack',{method:'POST',headers:{'X-Studio':'1','X-Audio-Name':encodeURIComponent(f.name)},body:f})
  const v=await res.json();if(!res.ok)throw Error(v)
  selectMusic(v);await refreshMusicLibrary(v.id);$('musicLibrary').dispatchEvent(new Event('change'))
 }catch(e){musicData=null;$('audioMsg').textContent=e.message}
 finally{musicBusy=false}
}
wave.onclick=e=>{if(musicData){let rect=wave.getBoundingClientRect();player.currentTime=Math.min(musicData.duration,Math.max(0,(e.clientX-rect.left)/rect.width*musicData.duration));drawWave()}}
$('audioIn').onclick=()=>{if(musicData){$('trackStart').value=player.currentTime.toFixed(2);drawWave()}}
$('audioOut').onclick=()=>{if(musicData){$('trackEnd').value=player.currentTime.toFixed(2);drawWave()}}
for(const k of ['trackStart','trackEnd'])$(k).addEventListener('input',drawWave)
player.ontimeupdate=drawWave
