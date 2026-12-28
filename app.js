const $=id=>document.getElementById(id), video=document.querySelector('video')
const fields=['color','font','pace','tone','cta','effect']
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
 $('cloud').hidden=$('model').value!=='free'
 $('summary').textContent='Параметри · '+$('seconds').value+' с · '+$('shape').selectedOptions[0].text+($('subs').checked?' · субтитри':'')
 $('names').textContent=Array.from($('files').files,x=>x.name).join(' · ')||'＋ Додати відео'
}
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
 $('providers').textContent='Ollama · '+(s.online?s.local.join(', ')||'немає сумісних моделей':'офлайн')+' · текст. OpenRouter · '+(s.saved?'ключ збережено':'без ключа')+' · текст. Vision вимкнено.'
 $('connectionMsg').textContent=s.router
 $('preferred').replaceChildren(...(s.local.length?s.local:['gemma3:1b']).map(x=>new Option(x,x)))
 $('preferred').value=localStorage.preferred||'gemma3:1b'
 if(!$('preferred').value)$('preferred').selectedIndex=0
}
$('model').onchange=()=>{localStorage.route=$('model').value;$('consent').checked=false}
$('preferred').onchange=()=>localStorage.preferred=$('preferred').value
$('connect').onclick=()=>{$('settings').showModal();providers()}
$('test').onclick=()=>providers(true)
$('store').onclick=async()=>{
 const key=$('secret').value.trim();$('secret').value=''
 if(key){await api('key',{key});await providers()}
}
$('forget').onclick=async()=>{if(confirm('Видалити ключ OpenRouter?')){await api('key',{key:''});providers()}}
$('stop').onclick=async()=>{await api('stop',{});clearTimeout(timer);document.body.textContent='Студію зупинено. Відкрити знову можна ярликом.'}
function show(item){
 const changed=current!==item.id
 current=item.id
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
 $('approve').disabled=!!item.approved
 $('approve').textContent=item.approved?'Схвалено ✓':'Підходить ✓'
 $('calendar').hidden=!item.approved
 for(const k of ['date','views','likes'])if(document.activeElement!==$(k))$(k).value=item[k]??''
}
async function refresh(){
 clearTimeout(timer)
 rows=await api('history')
 $('list').replaceChildren()
 for(const item of rows){
  const btn=document.createElement('button'),note=document.createElement('small')
  btn.textContent=(item.brand||'Studio')+' · v'+(item.version||1)+' · '+item.task
  note.textContent=[item.approved?'✓':'',item.message,item.date,item.views?((100*item.likes/item.views).toFixed(1)+'% вподобань'):''].filter(Boolean).join(' · ')
  btn.append(note)
  btn.onclick=()=>{show(item);if(item.brand){$('brand').value=item.brand;profile();if(item.seconds){$('seconds').value=item.seconds;$('shape').value=item.shape;settings()}}$('msg').scrollIntoView({block:'center'})}
  $('list').append(btn)
 }
 const item=rows.find(x=>x.id===current)||rows.find(x=>x.progress>=0)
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
 if(revise)task=('Правка — '+task+' · '+rows.find(x=>x.id===current).task).slice(0,800)
 else task=($('kind').value+' · '+task).slice(0,800)
 const d={task,id:current,seconds:+$('seconds').value,subs:$('subs').checked,consent:$('consent').checked,sizes:files.map(f=>f.size)}
 for(let k of ['model','preferred','brand','shape'])d[k]=$(k).value
 $('consent').checked=false
 $('create').disabled=$('revise').disabled=true
 $('msg').textContent='Додаю до черги…'
 try{current=await api(revise?'revision':'create',d,files);await refresh()}
 finally{$('create').disabled=$('revise').disabled=false}
}
$('create').onclick=()=>submit(false)
$('revise').onclick=()=>submit(true)
async function init(){
 profiles=await api('profiles')
 for(let name in profiles.brands)$('brand').add(new Option(name,name))
 $('brand').value=profiles.active
 $('model').value=localStorage.route||'gemma'
 profile()
 await refresh()
 await providers()
}
init()