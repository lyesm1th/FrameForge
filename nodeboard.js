/* FrameForge spatial workflow. Connections change the real sceneCards array, not just the drawing. */
(()=>{
const N=id=>document.getElementById(id), plane=N('nodePlane'), view=N('nodeViewport'), board=N('mapBoard'), wires=N('nodeWires');
const ns='http://www.w3.org/2000/svg', positions=new Map(), nodes=new Map(), ports=new Map();
let scale=.85,link=null,focused='',counter=0,sceneCounter=0,initialized=false;
const el=(tag,cls,txt)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(txt!==undefined)x.textContent=txt;return x};
const options=(pairs,val,fn)=>{const x=el('select');for(const [k,t] of pairs)x.add(new Option(t,k));x.value=val;x.onchange=()=>fn(x.value);return x};
const button=(txt,fn)=>{const x=el('button','',txt);x.type='button';x.onclick=fn;return x};
const note=(txt)=>el('p','',txt);
function openDock(part){
 const d=N('controlDock');if(!d.open)d.showModal();
 if(part==='music'){const field=N('musicLibrary');const parent=field.closest('details');if(parent)parent.open=true;const ancestor=parent?.parentElement.closest('details');if(ancestor)ancestor.open=true;field.scrollIntoView({block:'center'})}
 if(part==='result')N('review').scrollIntoView({block:'start'});
 if(part==='brief')N('task').focus();
}
N('dockClose').onclick=()=>N('controlDock').close();
N('nodeSettings').onclick=()=>openDock();
N('nodeOutput').onclick=()=>openDock('result');
function select(id){focused=id;for(const [key,n] of nodes)n.classList.toggle('selected',key===id)}
function geometry(id){return positions.get(id)}
function port(id,kind,side,top,key,click){
 const n=nodes.get(id),p=el('button','port '+side+' '+kind);p.type='button';p.style.top=top+'px';
 p.title=click?'Порт послідовності: натисніть для з’єднання':'Зв’язок даних';p.setAttribute('aria-label',key);
 if(click){p.onclick=e=>{e.stopPropagation();click()}}else{p.tabIndex=-1;p.style.pointerEvents='none'}
 n.append(p);ports.set(key,{id,side,top:top+7,elem:p});
}
function focusAt(id){const p=geometry(id);if(p)view.scrollTo({left:Math.max(0,(p.x-70)*scale),top:Math.max(0,(p.y-55)*scale),behavior:'smooth'});select(id)}
function node(id,type,title,tag,x,y,body){
 if(!positions.has(id))positions.set(id,{x,y});const p=geometry(id);
 const n=el('article','graph-node '+type+'-node'),h=el('header'),icon=el('span','node-icon',({media:'▣',prompt:'✎',scene:'◆',sound:'♫',result:'▸',generation:'✧'})[type]||'●');
 h.append(icon,el('strong','',title),el('span','',tag));n.dataset.node=id;
 n.style.left=p.x+'px';n.style.top=p.y+'px';const inside=el('div','node-inner');inside.append(...body);n.append(h,inside);board.append(n);nodes.set(id,n);n.addEventListener('pointerdown',()=>select(id));
 h.onpointerdown=e=>{if(e.button!==0)return;e.stopPropagation();h.setPointerCapture(e.pointerId);const sx=e.clientX,sy=e.clientY,bx=p.x,by=p.y;select(id);
 const move=ev=>{p.x=Math.max(12,Math.min(1980,bx+(ev.clientX-sx)/scale));p.y=Math.max(14,Math.min(1450,by+(ev.clientY-sy)/scale));n.style.left=p.x+'px';n.style.top=p.y+'px';draw()};
 const up=()=>{h.removeEventListener('pointermove',move);h.removeEventListener('pointerup',up);h.removeEventListener('pointercancel',up)};
 h.addEventListener('pointermove',move);h.addEventListener('pointerup',up);h.addEventListener('pointercancel',up);
 };
 return inside;
}
function pt(k){const p=ports.get(k),n=p&&nodes.get(p.id),g=p&&geometry(p.id);if(!p||!n)return null;return {x:g.x+(p.side==='out'?n.offsetWidth:0),y:g.y+p.top}}
function wire(a,b,kind){const p=pt(a),q=pt(b);if(!p||!q)return;const curve=Math.max(65,Math.abs(q.x-p.x)*.45);const path=document.createElementNS(ns,'path');path.setAttribute('d','M '+p.x+' '+p.y+' C '+(p.x+curve)+' '+p.y+', '+(q.x-curve)+' '+q.y+', '+q.x+' '+q.y);path.setAttribute('class','wire '+kind);wires.append(path)}
function draw(){
 wires.replaceChildren();wire('brief-out','director-in','prompt');wire('sound-out','director-sound','sound');wire('director-out','render-director','prompt');wire('render-out','result-in','flow');
 sceneCards.forEach((s,i)=>{if(s.generated)wire('generation-out',s.uid+'-gen','media');wire(s.uid+'-media',s.uid+'-src','media');wire(s.uid+'-prompt',s.uid+'-instruction','prompt');wire('director-out',s.uid+'-style','inactive');
 const target=sceneCards[i+1]?.uid;if(target)wire(s.uid+'-out',target+'-in','flow');else if(i===sceneCards.length-1)wire(s.uid+'-out','render-in','flow');
 });
 if(sceneCards.length)wire('director-flow',sceneCards[0].uid+'-in','flow');
}
function startLink(id){link=id;for(const p of ports.values())p.elem.classList.remove('active');const p=ports.get(id.replace(':out','-out'));p?.elem.classList.add('active');N('nodeHint').textContent='Вибрано вихід. Натисніть вхід сцени або фінального монтажу.'}
function connect(target){
 if(!link){N('nodeHint').textContent='Спочатку натисніть зелений вихід сцени.';return}
 const source=link.split(':')[0];link=null;
 if(source==='director-flow'){const to=sceneCards.findIndex(s=>s.uid===target);if(to>=0)sceneCards.unshift(sceneCards.splice(to,1)[0])}
 else{
 const from=sceneCards.findIndex(s=>s.uid===source),to=sceneCards.findIndex(s=>s.uid===target);
 if(from>=0&&target==='render-in'){sceneCards.push(sceneCards.splice(from,1)[0])}
 else if(from>=0&&to>=0&&from!==to){const [moved]=sceneCards.splice(to,1);const revised=sceneCards.findIndex(s=>s.uid===source);sceneCards.splice(revised+1,0,moved)}
 }
 N('mapMode').value='manual';N('broll').checked=false;window.drawNodeMap();settings();N('nodeHint').textContent='Порядок сцени змінено; зелені зв’язки тепер визначають послідовність.';
}
function changeOrder(s,step){const i=sceneCards.indexOf(s),j=i+step;if(j<0||j>=sceneCards.length)return;[sceneCards[i],sceneCards[j]]=[sceneCards[j],sceneCards[i]];N('mapMode').value='manual';N('broll').checked=false;window.drawNodeMap();settings()}
function updateStatus(){
 const txt=N('msg').textContent||'Готовий до завдання';N('nodeRunStatus').textContent=txt;N('nodeProgress')&&(N('nodeProgress').textContent=txt);
 N('nodeStart').disabled=N('create').disabled;
 const ready=!N('review').hidden&&current;
 const im=N('nodePoster'),out=N('nodeResultLink');if(im){im.hidden=!ready;if(ready&&im.getAttribute('src')!=='/'+current+'/cover.jpg')im.src='/'+current+'/cover.jpg'}
 if(out){out.hidden=!ready;if(ready)out.href='/'+current+'/clip.mp4'}
 const ms=N('nodeMusicStatus');if(ms)ms.textContent=N('trackSource').value||N('musicLibrary').selectedOptions[0]?.textContent||'Доріжка не вибрана';
}
function fit(){const w=Math.max(...[...positions.values()].map(p=>p.x+255),400),h=Math.max(...[...positions.values()].map(p=>p.y+280),400);scale=Math.min(1.05,Math.max(.45,Math.min((view.clientWidth-28)/w,(view.clientHeight-12)/h)));zoom(scale);view.scrollTo(0,0)}
function zoom(s){scale=Math.min(1.55,Math.max(.40,s));plane.style.transform='scale('+scale+')';plane.style.marginRight=(2200*(scale-1))+'px';plane.style.marginBottom=(1700*(scale-1))+'px';N('nodeZoom').textContent=Math.round(scale*100)+'%'}
N('nodeFit').onclick=fit;N('nodeMinus').onclick=()=>zoom(scale-.12);N('nodePlus').onclick=()=>zoom(scale+.12);
view.onwheel=e=>{if(e.ctrlKey){e.preventDefault();zoom(scale+(e.deltaY<0?.08:-.08))}};
view.addEventListener('pointerdown',e=>{if(e.target!==view&&e.target!==plane&&e.target!==board)return;if(e.button!==0)return;view.setPointerCapture(e.pointerId);const x=e.clientX,y=e.clientY,l=view.scrollLeft,t=view.scrollTop;view.classList.add('grabbing');const move=ev=>{view.scrollLeft=l-(ev.clientX-x);view.scrollTop=t-(ev.clientY-y)};const end=()=>{view.classList.remove('grabbing');view.removeEventListener('pointermove',move);view.removeEventListener('pointerup',end);view.removeEventListener('pointercancel',end)};view.addEventListener('pointermove',move);view.addEventListener('pointerup',end);view.addEventListener('pointercancel',end)});
function begin(){if(!sceneCards.length){N('files').click();return}if(!N('task').value.trim()){focusAt('brief');N('nodeBrief').focus();N('nodeHint').textContent='Спочатку опишіть загальну задачу.';return}N('create').click()}
N('nodeStart').onclick=begin;
let generated=null,generationUrl='';
N('genClose').onclick=()=>N('genDialog').close();
N('genRun').onclick=async()=>{
 const image=N('genImage').files[0],prompt=N('genPrompt').value.trim(),seconds=+N('genSeconds').value;
 if(!image||image.size>5000000||!prompt||!N('genConsent').checked){N('genStatus').textContent='Додайте фото, промт та підтвердіть передачу до ZeroGPU.';return}
 N('genRun').disabled=true;N('genConsent').checked=false;N('genAdd').hidden=true;N('genDownload').hidden=true;N('genPreview').hidden=true;N('genStatus').textContent='Безкоштовна черга ZeroGPU…';generated=null;
 try{
  const h=new Blob([JSON.stringify({prompt,seconds,consent:true})]);
  const res=await fetch('/generate-video',{method:'POST',headers:{'X-Studio':'1','X-Size':h.size},body:new Blob([h,image])});
  if(!res.ok)throw Error(await res.json());
  const blob=await res.blob();if(blob.type!=='video/mp4'||!blob.size)throw Error('Немає відео');
  if(generationUrl)URL.revokeObjectURL(generationUrl);generationUrl=URL.createObjectURL(blob);generated=new File([blob],'Wan-'+Date.now()+'.mp4',{type:'video/mp4'});
  N('genPreview').src=generationUrl;N('genPreview').hidden=false;N('genDownload').href=generationUrl;N('genDownload').hidden=false;N('genAdd').hidden=false;N('genStatus').textContent='Готово · синтетичне відео, перевірте перед використанням.';
 }catch(e){N('genStatus').textContent=e.message}
 finally{N('genRun').disabled=false}
};
N('genAdd').onclick=()=>{if(!generated)return;if(sceneCards.length>=6){N('genStatus').textContent='У карті вже 6 файлів. Приберіть зайвий або завантажте MP4.';return}sceneCards.push({file:generated,url:URL.createObjectURL(generated),prompt:'',effect:'auto',transition:'auto',anchor:null,generated:true});window.drawNodeMap();settings();N('genDialog').close();N('genAdd').hidden=true};

window.drawNodeMap=()=>{
 nodes.clear();ports.clear();board.replaceChildren();link=null;sceneCards.forEach(s=>{if(!s.uid)s.uid='s'+(++sceneCounter)});
 const liveIds=new Set(['brief','sound','director','render','result','generation',...sceneCards.flatMap(s=>[s.uid+'-media',s.uid+'-prompt',s.uid+'-scene'])]);for(const k of positions.keys())if(!liveIds.has(k))positions.delete(k);
 const global=el('textarea');global.id='nodeBrief';global.maxLength=750;global.placeholder='Опиши кінцевий ролик…';global.value=N('task').value;global.oninput=()=>N('task').value=global.value;
 node('brief','prompt','Загальний промт','01',24,48,[global,button('Бренд і призначення',()=>openDock('brief'))]);port('brief','prompt','out',51,'brief-out');
 const music=note('Доріжка не вибрана');music.id='nodeMusicStatus';
 node('sound','sound','Музика / ритм','02',24,245,[music,button('Вибрати трек та відрізок',()=>openDock('music'))]);port('sound','sound','out',52,'sound-out');
 const mode=options([['manual','Мій порядок'],['auto','Режисер обирає']],N('mapMode').value,v=>{N('mapMode').value=v;N('mapMode').dispatchEvent(new Event('change'));});
 node('director','scene','Режисер / аналіз','AI',292,48,[note('Аналіз змісту, кадрів і мовлення. Режим відбору:'),mode,button('Моделі та стиль',()=>{if(!phone)N('connect').click();else openDock()})]);
 port('director','prompt','in',45,'director-in');port('director','sound','in',75,'director-sound');port('director','prompt','out',45,'director-out');port('director','flow','out',108,'director-flow',()=>startLink('director-flow'));
 if(sceneCards.length!==counter){positions.delete('render');positions.delete('result')}
 const cols=sceneCards.length>1?2:1;
 sceneCards.forEach((s,i)=>{
 const row=Math.floor(i/cols),col=i%cols,base=548+col*470,top=32+row*405;
 const name=s.file.name,v=el('video');v.src=s.url;v.preload='metadata';v.muted=true;v.playsInline=true;v.controls=true;v.addEventListener('loadedmetadata',()=>{if(Number.isFinite(v.duration)&&v.duration>.15)v.currentTime=Math.min(.15,v.duration/2)},{once:true});
 const detail=note(name);node(s.uid+'-media','media','Відеоджерело',String(i+1).padStart(2,'0'),base,top,[v,detail,button('Прибрати з чернетки',()=>{URL.revokeObjectURL(s.url);sceneCards.splice(sceneCards.indexOf(s),1);window.drawNodeMap();settings()})]);port(s.uid+'-media','media','out',55,s.uid+'-media');if(s.generated)port(s.uid+'-media','media','in',55,s.uid+'-gen');
 const prompt=el('textarea');prompt.maxLength=240;prompt.value=s.prompt;prompt.placeholder='Що має зробити режисер саме тут?';prompt.oninput=()=>s.prompt=prompt.value;
 node(s.uid+'-prompt','prompt','Промт сцени',String(i+1).padStart(2,'0'),base,top+245,[prompt]);port(s.uid+'-prompt','prompt','out',55,s.uid+'-prompt');
 const fx=options([['auto','Ефект: автоматично'],['none','Без графіки'],['zoom','Плавний наїзд'],['arrow','Стрілка'],['callout','Плашка'],['freeze','Стоп-кадр']],s.effect,val=>{s.effect=val;anchorBox.hidden=val!=='freeze'});
 const tr=options([['auto','Перехід: автоматично'],['cut','Чиста склейка'],['fade','Поява з затемнення']],s.transition,val=>s.transition=val);
 const anchorBox=el('label','','Секунда стоп-кадру в джерелі');const anchor=el('input');anchor.type='number';anchor.min=0;anchor.max=900;anchor.step=.1;anchor.value=s.anchor??'';anchor.placeholder='Авто';anchor.oninput=()=>s.anchor=anchor.value===''?null:Number(anchor.value);anchorBox.append(anchor);anchorBox.hidden=s.effect!=='freeze';
 const rowButtons=el('div','row');const prev=button('←',()=>changeOrder(s,-1)),next=button('→',()=>changeOrder(s,1));prev.disabled=i===0;next.disabled=i===sceneCards.length-1;rowButtons.append(prev,next);
 node(s.uid+'-scene','scene','СЦЕНА '+String(i+1).padStart(2,'0'),'EDIT',base+232,top+93,[note('Монтаж, ефекти та перехід'),fx,anchorBox,tr,rowButtons]);
 port(s.uid+'-scene','media','in',55,s.uid+'-src');port(s.uid+'-scene','prompt','in',93,s.uid+'-instruction');port(s.uid+'-scene','prompt','in',126,s.uid+'-style');port(s.uid+'-scene','flow','in',174,s.uid+'-in',()=>connect(s.uid));port(s.uid+'-scene','flow','out',174,s.uid+'-out',()=>startLink(s.uid+':out'));
 });
 const status=note(N('msg').textContent||'Готовий до завдання');status.id='nodeProgress';
 node('render','scene','Монтаж / рендер','FFMPEG',sceneCards.length>1?1515:1020,92,[status,button('▶ Створити ролик',begin)]);port('render','prompt','in',48,'render-director');port('render','flow','in',92,'render-in',()=>connect('render-in'));port('render','flow','out',70,'render-out');
 const poster=el('img');poster.id='nodePoster';poster.hidden=true;const out=el('a','','Відкрити MP4');out.id='nodeResultLink';out.target='_blank';out.rel='noopener';out.hidden=true;
 node('result','result','Результат / QA','MP4',sceneCards.length>1?1515:1020,285,[poster,out,button('Перегляд та коригування',()=>openDock('result'))]);port('result','flow','in',67,'result-in');
 node('generation','generation','Генерація відео','WAN',24,430,[note('Wan 2.2 · ZeroGPU · експериментально. Фотографія + промт → відео. Без платного маршруту.'),button('＋ Генерувати з фото',()=>{if(phone)return alert('Експериментальна генерація поки доступна лише на ноутбуці.');N('genDialog').showModal()})]);port('generation','media','out',70,'generation-out');
 select(focused);draw();updateStatus();
 if(!initialized||sceneCards.length!==counter){counter=sceneCards.length;zoom(sceneCards.length?.72:.82);view.scrollTo(0,0);initialized=true}
};
const mo=new MutationObserver(updateStatus);for(const id of ['msg','create','review'])mo.observe(N(id),{subtree:true,childList:true,characterData:true,attributes:true});
N('musicLibrary').addEventListener('change',updateStatus);N('musicFile').addEventListener('change',updateStatus);
N('task').addEventListener('input',()=>{const x=N('nodeBrief');if(x)x.value=N('task').value});
N('nodeViewport').addEventListener('keydown',e=>{if(e.key==='Escape'&&link){link=null;window.drawNodeMap()}});
window.drawNodeMap();
})();
