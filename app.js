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
let profiles,current='',timer,rows=[]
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
 $('fxNote').textContent=({clones:'Експертне відео на рівному зеленому фоні. Інакше спліт.',key:'Яскравий зелений фон без зелених деталей у кадрі.',behind:'За відсутності зеленого фону текст буде окремо.',orbit:'2D. На звичайному фоні без перекриття.',split:'Один файл — порівняння зі стоп-кадром. Два — різні відео.',saas:'Без скриншота використовується кадр відео.',auto:'Студія може залишити оригінальний кадр.'})[fx]||''
 $('cloud').hidden=$('model').value!=='free'
 $('frameOption').hidden=$('cloud').hidden||phone
 $('summary').textContent='Параметри · '+$('seconds').value+' с · '+$('shape').selectedOptions[0].text+((['auto','absent'].includes($('burned').value))?' · субтитри':'')
 const last=$('files').files[$('files').files.length-1]
 $('insertHint').textContent=($('broll').checked&&last?'Вставка · '+last.name:'Потрібно два файли або більше.')+' Вставка перекриє також вбудовані написи основного кадру.'
 $('names').textContent=Array.from($('files').files,x=>x.name).join(' · ')||'＋ Додати відео'
}
$('files').addEventListener('change',()=>{$('screenFile').value='';$('burned').value='auto';$('broll').checked=false;$('consent').checked=$('vision').checked=false})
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
 $('providers').textContent='Ollama · '+(s.online?s.local.join(', ')||'немає сумісних моделей':'офлайн')+' · текст. OpenRouter · '+(s.saved?'ключ збережено':'без ключа')+' · текст. Vision · Particle AI :free за окремою згодою.'
 $('connectionMsg').textContent=s.router
 $('preferred').replaceChildren(...(s.local.length?s.local:['gemma3:1b']).map(x=>new Option(x,x)))
 $('preferred').value=localStorage.preferred||'gemma3:1b'
 if(!$('preferred').value)$('preferred').selectedIndex=0
}
$('model').onchange=()=>{localStorage.route=$('model').value;$('consent').checked=$('vision').checked=false}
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
 if(changed&&item.kind&&!$('files').files.length&&!$('task').value.trim()){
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
  $('edit').value=''
  $('copy').hidden=$('bundle').hidden=!item.version
  $('post').textContent=''
  if(item.version)fetch(root+'post.txt').then(r=>r.text()).then(t=>{if(current===item.id)$('post').textContent=t})
 }
 $('report').hidden=!item.technical
 if(item.technical){
  const q=item.review
  $('findings').textContent=q?['Гучність '+(q.lufs??'—')+' LUFS · пік '+(q.true_peak??'—')+' dBTP','Акцентів '+item.layers+' · '+(item.resumed?'відновлено з плану':'монтаж завершено'),({auto:'Автотитри з мовлення',off:'Титри вимкнені',present:'Вбудовані написи позначені користувачем',absent:'Титри для всіх файлів',unknown:'Статус написів не визначено'})[q.caption_source],...q.warnings,'Перевірте товар, написи, числа й голос перед схваленням.'].join('\n'):''
  $('stats').textContent=(item.effect?[item.effect,item.effectNote].filter(Boolean).join(' · ')+' · ':'')+(item.goal?item.goal+' · вставок '+item.inserts+' · груп титрів '+item.groups+' · ':'')+'Сцен '+item.shots+' · без розпізнаної мови '+item.silent+' · схожих '+item.repeats+' · у монтажі '+item.fragments+' фрагм. · '+item.vision+' · '+item.technical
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
 const files=revise?[]:Array.from($('files').files)
 let task=revise?$('edit').value.trim():$('task').value.trim()
 if(!task||(!revise&&!files.length)||files.length>6||files.reduce((a,b)=>a+b.size,0)>1073741824)return alert('Додайте відео в межах ліміту та опишіть завдання.')
 if(revise&&($('vision').checked||$('consent').checked)&&!confirm('Застосувати вибрані дозволи передачі саме до попередньої версії та її матеріалів?'))return
 if(revise)task=('Правка — '+task+' · '+rows.find(x=>x.id===current).task).slice(0,800)
 else task=($('kind').value+' · '+task).slice(0,800)
 if(!revise&&$('broll').checked&&files.length<2)return alert('Для вставки потрібен додатковий файл.')
 const fx=$('fx').value
 if(fx==='behind'&&!$('fxTitle').value.trim())return alert('Вкажіть текст ефекту в параметрах.')
 let asset=''
 if(!$('screenBox').hidden&&$('screenFile').files.length){
  const file=$('screenFile').files[0]
  if(file.size>5000000)return alert('Максимум 5 МБ')
  const res=await fetch('/screen',{method:'POST',headers:{'X-Studio':'1'},body:file})
  if(!res.ok)return alert(await res.json())
  asset=await res.json()
 }
 const d={task,fx,asset,fxTitle:fx==='behind'?$('fxTitle').value:'',kind:$('kind').value,burned:$('burned').value,steady:$('steady').checked,language:$('language').value,cleanup:$('cleanup').checked,grade:$('grade').checked,broll:$('broll').checked,vision:$('vision').checked,id:current,seconds:+$('seconds').value,subs:(['auto','absent'].includes($('burned').value)),consent:$('consent').checked,sizes:files.map(f=>f.size)}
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
 $('model').value=phone?'gemma':localStorage.route||'gemma'
 profile()
 await refresh()
 await providers()
}
init()