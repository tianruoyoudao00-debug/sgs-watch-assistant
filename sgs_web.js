const $=id=>document.getElementById(id), video=$('video'), still=$('still');
let stream=null,objectURL=null,busy=false,timer=null,automatic=false,version=0,boxes=[],imageMode=false;
let probeTimer=null,lastPixels=null,lastChange=0;
function stopProbe(){clearInterval(probeTimer);probeTimer=null;lastPixels=null;$('stream-warning').hidden=true;}
function startProbe(){stopProbe();lastChange=performance.now();const probe=document.createElement('canvas');probe.width=64;probe.height=36;const ctx=probe.getContext('2d',{willReadFrequently:true});probeTimer=setInterval(()=>{if(!stream||!video.videoWidth)return;let message='';const track=stream.getVideoTracks()[0];ctx.drawImage(video,0,0,64,36);const pixels=ctx.getImageData(0,0,64,36).data;let changed=!lastPixels;if(lastPixels){let delta=0;for(let i=0;i<pixels.length;i+=4)delta+=Math.abs(pixels[i]-lastPixels[i])+Math.abs(pixels[i+1]-lastPixels[i+1])+Math.abs(pixels[i+2]-lastPixels[i+2]);changed=delta/(64*36*3)>.6;}if(changed)lastChange=performance.now();lastPixels=pixels;if(track.muted)message='直播窗口暂时没有提供新画面。若已最小化，请恢复窗口显示。';else if(video.paused)message='画面预览已暂停，请点击视频播放按钮继续。';else if(performance.now()-lastChange>12000)message='画面已超过 12 秒没有变化。若已最小化直播窗口，请恢复显示；可以用“独立助手”并排观看。';$('stream-warning').textContent=message;$('stream-warning').hidden=!message;},1000);}
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function status(s){$('status').textContent=s;}
function stopAuto(){automatic=false;clearTimeout(timer);timer=null;$('auto').textContent='开启连续识别';$('auto').classList.remove('active');}
function release(){version++;stopAuto();stopProbe();if(stream)stream.getTracks().forEach(t=>t.stop());stream=null;video.pause();video.srcObject=null;video.removeAttribute('src');video.load();if(objectURL)URL.revokeObjectURL(objectURL);objectURL=null;boxes=[];paint();}
function showSource(image,label){imageMode=image;video.style.display=image?'none':'block';still.style.display=image?'block':'none';$('placeholder').hidden=true;$('source').textContent=label;$('stop').hidden=false;}
$('screen').onclick=async()=>{try{const next=await navigator.mediaDevices.getDisplayMedia({video:{frameRate:{ideal:15,max:30}},audio:false,selfBrowserSurface:'exclude'});release();stream=next;video.srcObject=stream;const surface=stream.getVideoTracks()[0].getSettings().displaySurface;showSource(false,({'window':'窗口分享','browser':'标签页分享','monitor':'屏幕分享'}[surface]||'直播')+'已连接');video.muted=true;await video.play();startProbe();status('已连接 · 保持直播窗口显示，请勿最小化');stream.getVideoTracks()[0].onended=()=>{release();resetSource();};}catch(e){status('未能连接窗口：'+e.message);}};
function resetSource(){video.style.display='none';still.style.display='none';$('placeholder').hidden=false;$('source').textContent='尚未连接';$('stop').hidden=true;status('画面已断开');}
$('stop').onclick=()=>{release();resetSource();};
$('file').onchange=e=>{const f=e.target.files[0];if(!f)return;release();objectURL=URL.createObjectURL(f);const isImage=f.type.startsWith('image/');showSource(isImage,f.name);if(isImage)still.src=objectURL;else{video.src=objectURL;video.muted=false;}status('已载入 · 点击识别武将');};
function paint(){const c=$('overlay'),source=imageMode?still:video,w=imageMode?still.naturalWidth:video.videoWidth,h=imageMode?still.naturalHeight:video.videoHeight;c.width=w||1;c.height=h||1;const ctx=c.getContext('2d');if(!$('boxes').checked)return;ctx.strokeStyle='#8fe3ba';ctx.lineWidth=Math.max(2,w/650);for(const b of boxes)ctx.strokeRect(b[0],b[1],b[2]-b[0],b[3]-b[1]);c.style.objectFit='contain';}
async function recognize(){if(busy)return;const source=imageMode?still:video,w=imageMode?still.naturalWidth:video.videoWidth,h=imageMode?still.naturalHeight:video.videoHeight;if(!w||!h){status('请先连接直播窗口，或打开视频 / 截图');return;}busy=true;$('ocr').disabled=true;const stamp=version;try{const c=$('capture');c.width=w;c.height=h;c.getContext('2d').drawImage(source,0,0,w,h);const blob=await new Promise(resolve=>c.toBlob(resolve,'image/png'));const r=await fetch('/api/recognize?mode='+encodeURIComponent($('mode').value)+'&continuous='+(automatic?'1':'0'),{method:'POST',headers:{'Content-Type':'image/png'},body:blob});const d=await r.json();if(stamp!==version)return;if(!r.ok)throw Error(d.error||'识别失败');applyModeDetection(d.mode_detection);renderBackendNames(d.generals);paint();renderSkills(d.skills||[]);const names=[...new Set(d.generals.map(g=>g.name))];status(`识别到 ${names.length} 名武将 · ${d.elapsed.toFixed(2)} 秒${d.reused?' · 已复用结果':''}`);}catch(e){if(stamp===version)status(e.message);}finally{busy=false;$('ocr').disabled=false;}}
async function tick(){if(!automatic)return;await recognize();if(automatic)timer=setTimeout(tick,1000);}
$('ocr').onclick=recognize;$('auto').onclick=()=>{if(automatic){stopAuto();status('已停止连续识别');}else{automatic=true;$('auto').textContent='停止连续识别';$('auto').classList.add('active');tick();}};$('boxes').onchange=paint;
let searchVersion=0,pageVersion=0;
async function search(refresh=false){const q=$('query').value.trim();if(!q)return;const stamp=++searchVersion;++pageVersion;$('matched-search').open=true;$('matched-summary').textContent='正在查询…';$('results').textContent='正在查询…';try{const r=await fetch('/api/search?q='+encodeURIComponent(q)+'&kind='+$('search-kind').value+(refresh===true?'&refresh=1':'')),d=await r.json();if(stamp!==searchVersion)return;$('matched-summary').textContent='查询结果 · '+d.results.length+' 项（点击展开 / 收起）';$('results').innerHTML=(d.notice?`<p class="muted">${esc(d.notice)}</p>`:'')+d.results.map(x=>`<button class="result" data-title="${esc(x.key||x.title)}" data-name="${esc(x.title)}"><b>${esc(x.title)}</b><p>${esc(x.snippet)}</p></button>`).join('')+`<p class="muted">资料库${d.source==='cache'?' · 本地缓存':''} · <a href="${esc(d.search_url)}" target="_blank" rel="noopener">官网图鉴 ↗</a></p>`;$('results').querySelectorAll('[data-title]').forEach(b=>b.onclick=()=>show(b.dataset.title,b.dataset.name));if(d.results.length===1)show(d.results[0].key||d.results[0].title,d.results[0].title);}catch(e){if(stamp===searchVersion)$('results').textContent='查询失败：'+e.message;}}
let currentPage=null,pageHistory=[];
async function show(title,label,fromHistory=false){
 const stamp=++pageVersion;
 if(!fromHistory && currentPage && currentPage.key!==title){pageHistory.push(currentPage);pageHistory=pageHistory.slice(-20);}
 currentPage={key:title,title:label||title};
 $('back-entry').hidden=!pageHistory.length;
 $('detail').classList.remove('empty');$('detail-title').textContent=label||title;$('detail-link').hidden=true;$('detail').textContent='正在加载说明…';$('open-reader').disabled=true;
 try{
  const r=await fetch('/api/page?title='+encodeURIComponent(title)),d=await r.json();
  if(stamp!==pageVersion)return;if(!r.ok)throw Error(d.error||'加载失败');
  $('detail-title').textContent=label||d.title;
  const source=d.source?'\n\n资料来源：'+d.source:'';
  const date=d.fetched_at?'\n获取时间：'+d.fetched_at.replace('T',' ').replace('+08:00','')+'（北京时间）':'';
  const revision=d.source_revision?'\n来源页面修订日期：'+d.source_revision:'';
  $('detail').textContent=d.text+source+date+revision;$('detail').scrollTop=0;
  $('detail-link').href=d.url;$('detail-link').textContent='查看来源 ↗';$('detail-link').hidden=false;
  renderRelated(d.related||[]);$('matched-search').open=false;$('open-reader').disabled=false;
 }catch(e){if(stamp===pageVersion)$('detail').textContent='加载失败，请稍后重试。';}
}
function renderRelated(entries){
 $('related').hidden=!entries.length;
 $('related-items').innerHTML=entries.map(e=>`<button data-key="${esc(e.key||'')}" data-query="${esc(e.query||'')}" data-title="${esc(e.title)}">${esc(e.title)}<span>${esc(e.kind)}</span></button>`).join('');
 $('related-items').querySelectorAll('button').forEach(b=>b.onclick=()=>{
  if(b.dataset.key)show(b.dataset.key,b.dataset.title);
  else{$('search-kind').value='skill';$('query').value=b.dataset.query;updateModeUI();search();}
 });
}
$('back-entry').onclick=()=>{const previous=pageHistory.pop();if(previous)show(previous.key,previous.title,true);};
$('find').onclick=search;$('query').onkeydown=e=>{if(e.key==='Enter')search();};
window.addEventListener('pagehide',()=>{stopAuto();if(stream)stream.getTracks().forEach(t=>t.stop());});
$('refresh').onclick=()=>search(true);
$('popout').onclick=()=>{const popup=window.open(location.origin+'/?compact=1','sgs-assistant',`popup=yes,width=520,height=850,left=${Math.max(0,screen.availWidth-540)},top=40`);if(popup)status('独立助手已打开；在新窗口重新连接直播，并保持直播窗口显示。');else status('浏览器拦截了新窗口，请允许本站弹出窗口后重试。');};
if(new URLSearchParams(location.search).has('compact'))document.body.classList.add('compact');

// Live-source detection is owned by the Python service, not by this page's timers.
let backendActive=false,backendSequence=-1,backendPolling=false,backendTimer=null,roomEdited=false;
function renderBackendNames(generals){
  // Keep the query list across missed frames; draw only boxes observed this frame.
  boxes=generals.filter(g=>!g.remembered).map(g=>g.box);
  const previousOrder=new Map([...$('generals').querySelectorAll('[data-name]')].map((b,i)=>[b.dataset.name,i]));
  generals=[...generals].sort((a,b)=>Number(!!a.remembered)-Number(!!b.remembered)||(previousOrder.get(a.name)??999)-(previousOrder.get(b.name)??999));
  const names=[...new Set(generals.map(g=>g.name))],key=JSON.stringify(names);
  const metadata=new Map(generals.map(g=>[g.name,g]));
  $('count').textContent=names.length+' 名';
  if($('generals').dataset.key!==key){
    const list=$('generals'),scroll=list.scrollTop,focused=document.activeElement?.dataset?.name;
    const existing=new Map([...list.querySelectorAll('[data-name]')].map(b=>[b.dataset.name,b]));
    list.dataset.key=key;
    for(const child of [...list.children])if(!child.dataset.name || !names.includes(child.dataset.name))child.remove();
    for(const name of names){
      let button=existing.get(name);
      if(!button){
        button=document.createElement('button');button.className='general';button.dataset.name=name;
        button.innerHTML=`<span class="avatar">${esc(name[0])}</span><span class="general-name">${esc(name)}</span><small class="seen-status"></small>`;
        button.onclick=()=>{$('search-kind').value='general';$('query').value=name;search();};
      }
      list.append(button);
    }
    if(!names.length)list.innerHTML='<span class="muted">正在确认武将，已确认的名字会保留 60 秒。</span>';
    if(focused){const button=[...list.querySelectorAll('[data-name]')].find(b=>b.dataset.name===focused);if(button)button.focus({preventScroll:true});}
    list.scrollTop=scroll;
  }
  $('generals').querySelectorAll('[data-name]').forEach(b=>{
    const info=metadata.get(b.dataset.name)||{},remembered=!!info.remembered;
    b.classList.toggle('remembered',remembered);
    b.querySelector('.seen-status').textContent=remembered?'暂留':'已确认';
    b.title=remembered?'暂时没有读到这个名字，保留上次确认结果':'当前画面已确认';
  });
}
function setBackendControls(active){
  backendActive=active;$('screen').disabled=active;$('file').disabled=active;$('ocr').disabled=active;
  $('auto').textContent=active?'停止后台检测':'开启连续识别';$('auto').classList.toggle('active',active);
  $('live-start').textContent=active?'重新连接':'开始后台检测';
}
async function pollBackend(){
  if(backendPolling)return;backendPolling=true;clearTimeout(backendTimer);
  try{
    const r=await fetch('/api/live/status',{cache:'no-store'}),d=await r.json();
    if(d.state!=='stopped'){
      if(!backendActive){release();setBackendControls(true);backendSequence=-1;}
      if(!modeUpdating && d.mode){$('mode').value=d.mode;applyModeDetection(d.mode_detection);updateModeUI();} if(!roomEdited && document.activeElement!==$('room'))$('room').value=d.room;showSource(true,`房间 ${d.room} · 后台取帧`);
      if(d.sequence!==backendSequence && d.sequence>0){
        backendSequence=d.sequence;renderBackendNames(d.generals);renderSkills(d.skills||[]);
        still.onload=paint;still.src='/api/live/frame?sequence='+d.sequence;
      }
      const time=d.updated_at?new Date(d.updated_at*1000).toLocaleTimeString('zh-CN',{hour12:false}):'等待首帧';
      status(`本机后台：${d.frames||0} 帧 · 最近 ${time}${d.frame_age!==null?' · '+d.frame_age+' 秒前':''}`);
      $('stream-warning').hidden=d.state==='running' && d.frame_age<8;
      $('stream-warning').textContent=d.state==='running'?'直播源暂未更新，正在等待下一帧。':d.message;
      $('background-info').textContent='检测运行在本机服务中；可以切换标签页、最小化直播客户端或浏览器。不要退出本机服务或让电脑休眠。';
    }else if(backendActive){
      setBackendControls(false);$('stream-warning').hidden=true;status('后台检测已停止');
    }
  }catch(e){if(backendActive)status('暂时无法连接本机检测服务，正在重试…');}
  finally{backendPolling=false;backendTimer=setTimeout(pollBackend,1000);}
}
async function startBackground(){
  const room=$('room').value.trim();if(!room){status('请输入 B 站直播间链接或房间号');return;}
  $('live-start').disabled=true;
  try{
    const r=await fetch('/api/live/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({room,mode:$('mode').value})}),d=await r.json();
    if(!r.ok)throw Error(d.error||'无法启动后台检测');
    release();backendSequence=-1;setBackendControls(true);await pollBackend();
  }catch(e){status(e.message);}
  finally{$('live-start').disabled=false;}
}
async function stopBackground(){
  try{const r=await fetch('/api/live/stop',{method:'POST'});if(!r.ok)throw Error();setBackendControls(false);status('后台检测已停止');}
  catch(e){status('未能停止服务，请重试');}
}
$('live-start').onclick=startBackground;
const localAuto=$('auto').onclick;
$('auto').onclick=()=>backendActive?stopBackground():localAuto();
const localStop=$('stop').onclick;
$('stop').onclick=async()=>{if(backendActive)await stopBackground();localStop();};
document.addEventListener('visibilitychange',()=>{if(!document.hidden)pollBackend();});
pollBackend();

let modeUpdating=false,modeDetection={mode:'unknown',label:'待识别',evidence:'等待画面中的模式提示'};
function renderSkills(skills){
 const names=[...new Set(skills.map(s=>s.name))],key=JSON.stringify(names);
 $('skill-count').textContent=names.length+' 项';
 if($('skills').dataset.key===key)return;
 $('skills').dataset.key=key;
 $('skills').innerHTML=names.length?names.map(name=>`<button class="general" data-skill="${esc(name)}">${esc(name)} ↗</button>`).join(''):'<span class="muted">未读到技能名；可在旁边切换“技能”手动查询。</span>';
 $('skills').querySelectorAll('[data-skill]').forEach(b=>b.onclick=()=>{$('search-kind').value='skill';$('query').value=b.dataset.skill;search();});
}
function updateModeUI(){
 const selected=$('mode').value;const qiji=selected==='qiji'||(selected==='auto'&&!['landlord','identity'].includes(modeDetection.mode));$('skill-panel').hidden=!qiji;$('mode-status').hidden=selected!=='auto';$('mode-status').textContent='自动：'+(modeDetection.label||'待识别');$('mode-status').title=modeDetection.evidence||'等待画面中的模式提示';$('mode-status').classList.toggle('waiting',!modeDetection.confirmed);
 
 
 const kind=$('search-kind').value; $('query').placeholder=kind==='skill'?'输入技能名，如极略、刚烈':kind==='card'?'输入牌名，如玄剑、霹雳车':'输入武将名';$('lookup-title').textContent=kind==='skill'?'技能查询':kind==='card'?'卡牌查询':'武将查询';
}
$('search-kind').onchange=updateModeUI;
$('mode').onchange=async()=>{
 updateModeUI();modeUpdating=true;
 try{
  const r=await fetch('/api/live/mode',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode:$('mode').value})});
  if(!r.ok)throw Error('切换模式失败');
  status($('mode').value==='auto'?'自动判断模式，证据不足时同时兼容武将和技能':$('mode').value==='qiji'?'奇技斗地主：同时检测武将和独立技能':'仅检测武将');
  renderSkills([]);
 }catch(e){status(e.message);}finally{modeUpdating=false;}
};
updateModeUI();

$('room').addEventListener('input',()=>{roomEdited=true;});

$('clear-roster').onclick=async()=>{
 try{
  const r=await fetch('/api/roster/clear',{method:'POST'});if(!r.ok)throw Error();
  renderBackendNames([]);paint();status('已清空记住的武将，当前画面会重新确认。');
 }catch(e){status('清空失败，请重试。');}
};

// Board layout editing only changes DOM geometry; it never rebuilds the content.
(()=>{
 const board=$('layout-board'),toggle=$('layout-toggle'),reset=$('layout-reset'),note=$('layout-note');
 const KEY='sgs.workspace.layout.v1';
 const labels={viewer:'观战画面',roster:'武将列表',skills:'技能列表',lookup:'查询说明'};
 const minimums={viewer:[320,390],roster:[180,180],skills:[180,160],lookup:[340,680]};
 const panels=new Map([...board.querySelectorAll('[data-layout-panel]')].map(el=>[el.dataset.layoutPanel,el]));
 let state={version:1,locked:true,customized:false,panels:{}},gesture=null,desktop=false,z=4,lastWidth=0;
 try{
  const stored=JSON.parse(localStorage.getItem(KEY)||'null');
  if(stored && stored.version===1 && typeof stored.locked==='boolean' && stored.panels && typeof stored.panels==='object')state={...state,...stored};
 }catch(e){}
 const clamp=(v,a,b)=>Math.max(a,Math.min(Math.max(a,b),v));
 function save(){
  try{localStorage.setItem(KEY,JSON.stringify(state));}
  catch(e){note.textContent='当前浏览器未允许保存布局，本次仍可调整。';note.hidden=false;}
 }
 function defaults(){
  const w=board.clientWidth,h=Math.max(570,window.innerHeight-(board.getBoundingClientRect().top+window.scrollY)-28);
  const upper=Math.round((h-16)*.53);
  return {
   viewer:{x:0,y:0,w:.46,h:Math.max(430,Math.min(h,w*.46*9/16+235)),pinned:false},
   roster:{x:.47,y:0,w:.20,h:upper,pinned:false},
   skills:{x:.47,y:upper+16,w:.20,h:h-upper-16,pinned:false},
   lookup:{x:.68,y:0,w:.32,h:Math.max(740,h),pinned:false}
  };
 }
 function model(id){
  const base=defaults()[id],stored=state.panels[id];
  if(!stored || !['x','y','w','h'].every(k=>typeof stored[k]==='number' && Number.isFinite(stored[k])))return base;
  return {...base,...stored,pinned:stored.pinned===true};
 }
 function geometry(id){
  const m=model(id),w=board.clientWidth,[minW,minH]=minimums[id];
  const width=clamp(m.w*w,minW,w),x=clamp(m.x*w,0,w-width);
  return {x,y:clamp(m.y,0,5000),w:width,h:clamp(m.h,minH,3000),pinned:m.pinned};
 }
 function setGeometry(id,g){
  const w=board.clientWidth;
  state.panels[id]={x:g.x/w,y:g.y,w:g.w/w,h:g.h,pinned:!!g.pinned};
 }
 function fitBoard(){
  if(!desktop)return;
  let bottom=0;
  for(const [id,el] of panels){if(!el.hidden){const g=geometry(id);bottom=Math.max(bottom,g.y+g.h);}}
  board.style.height=Math.ceil(bottom+24)+'px';
 }
 function apply(){
  board.classList.toggle('layout-editing',desktop && !state.locked);
  toggle.textContent=state.locked?'调整布局':'锁定布局';
  toggle.classList.toggle('active',!state.locked);
  toggle.setAttribute('aria-pressed',String(!state.locked));
  toggle.disabled=!desktop;
  toggle.title=desktop?'拖动、缩放、固定板块':'请在宽屏窗口中调整布局';
  note.hidden=!desktop || state.locked;
  for(const [id,el] of panels){
   if(!desktop){for(const key of ['left','top','width','height','zIndex'])el.style[key]='';continue;}
   const g=geometry(id);
   Object.assign(el.style,{left:Math.round(g.x)+'px',top:Math.round(g.y)+'px',width:Math.round(g.w)+'px',height:Math.round(g.h)+'px'});
   el.classList.toggle('layout-pinned',g.pinned);
   const pin=el.querySelector('.panel-pin');pin.textContent=g.pinned?'已固定':'固定';pin.setAttribute('aria-pressed',String(g.pinned));
   pin.title=g.pinned?'解除此板块固定':'固定此板块的位置和大小';
  }
  fitBoard();
 }
 function responsive(){
  if(gesture)return;
  desktop=window.innerWidth>=1000 && !document.body.classList.contains('compact');
  board.classList.toggle('layout-board',desktop);
  if(!desktop)board.style.height='';
  apply();lastWidth=board.clientWidth;
 }
 function raise(el){el.style.zIndex=String(++z);}
 function endGesture(event){
  if(!gesture || (event && event.pointerId!==gesture.pointerId))return;
  const g=gesture;gesture=null;
  try{g.target.releasePointerCapture(g.pointerId);}catch(e){}
  g.el.classList.remove('is-moving');document.body.classList.remove('layout-changing');
  state.customized=true;save();fitBoard();
 }
 function begin(event,id,type,target){
  if(!desktop || state.locked || model(id).pinned || event.button!==0)return;
  event.preventDefault();
  const el=panels.get(id);raise(el);
  gesture={id,type,el,target,pointerId:event.pointerId,startX:event.clientX,startY:event.clientY,scroll:window.scrollY,start:geometry(id)};
  target.setPointerCapture(event.pointerId);el.classList.add('is-moving');document.body.classList.add('layout-changing');
 }
 function move(event){
  if(!gesture || gesture.pointerId!==event.pointerId)return;
  event.preventDefault();
  const {id,start,startX,startY,scroll,type}=gesture,w=board.clientWidth,[minW,minH]=minimums[id];
  const dx=Math.round((event.clientX-startX)/8)*8,dy=Math.round((event.clientY-startY+window.scrollY-scroll)/8)*8;
  const g={...start};
  if(type==='move'){g.x=clamp(start.x+dx,0,w-g.w);g.y=clamp(start.y+dy,0,5000);}
  else{g.w=clamp(start.w+dx,minW,w-g.x);g.h=clamp(start.h+dy,minH,3000);}
  setGeometry(id,g);apply();
 }
 for(const [id,el] of panels){
  el.classList.add('layout-panel');
  const head=el.querySelector('.panel-head');
  const handle=document.createElement('button');handle.type='button';handle.className='panel-move';handle.textContent='⠿';handle.setAttribute('aria-label','拖动'+labels[id]);handle.title='拖动标题移动；也可用方向键微调';head.prepend(handle);
  const pin=document.createElement('button');pin.type='button';pin.className='panel-pin';pin.setAttribute('aria-label','固定'+labels[id]);head.append(pin);
  const resize=document.createElement('button');resize.type='button';resize.className='panel-resize';resize.setAttribute('aria-label','调整'+labels[id]+'大小');resize.title='拖动调整大小；也可用方向键微调';el.append(resize);
  head.addEventListener('pointerdown',event=>{if(event.target.closest('button,input,select,a') && event.target!==handle)return;begin(event,id,'move',head);});
  resize.addEventListener('pointerdown',event=>begin(event,id,'resize',resize));
  for(const target of [head,resize]){target.addEventListener('pointermove',move);target.addEventListener('pointerup',endGesture);target.addEventListener('pointercancel',endGesture);target.addEventListener('lostpointercapture',endGesture);}
  pin.onclick=()=>{const g=geometry(id);g.pinned=!g.pinned;setGeometry(id,g);state.customized=true;save();apply();};
  function nudge(event,kind){
   if(state.locked || !desktop || model(id).pinned)return;
   const direction={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[event.key];if(!direction)return;
   event.preventDefault();const step=event.shiftKey?32:8,g=geometry(id),w=board.clientWidth,[minW,minH]=minimums[id];
   if(kind==='move'){g.x=clamp(g.x+direction[0]*step,0,w-g.w);g.y=clamp(g.y+direction[1]*step,0,5000);}
   else{g.w=clamp(g.w+direction[0]*step,minW,w-g.x);g.h=clamp(g.h+direction[1]*step,minH,3000);}
   setGeometry(id,g);state.customized=true;raise(el);apply();save();
  }
  handle.addEventListener('keydown',event=>nudge(event,'move'));resize.addEventListener('keydown',event=>nudge(event,'resize'));
 }
 toggle.onclick=()=>{state.locked=!state.locked;save();apply();};
 reset.onclick=()=>{endGesture();state={version:1,locked:true,customized:false,panels:{}};save();apply();};
 let resizeTimer=null;window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(responsive,120);});
 new MutationObserver(fitBoard).observe($('skill-panel'),{attributes:true,attributeFilter:['hidden']});
 if(window.ResizeObserver)new ResizeObserver(()=>{if(!gesture && Math.abs(board.clientWidth-lastWidth)>1)responsive();}).observe(board);
 responsive();
})();

function applyModeDetection(value){if(value)modeDetection=value;updateModeUI();}
$('open-reader').onclick=()=>{$('reading-title').textContent=$('detail-title').textContent;$('reading-content').textContent=$('detail').textContent;$('reading-modal').showModal();};
$('close-reader').onclick=()=>$('reading-modal').close();
$('reading-modal').addEventListener('click',event=>{if(event.target===$('reading-modal')){const r=event.target.getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)event.target.close();}});
