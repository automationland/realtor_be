
/* ---------- kết quả Google Search được nạp theo từng truy vấn ---------- */
let LIST=[];

/* ---------- bản đồ ---------- */
const map=L.map('map',{zoomControl:false,zoomSnap:0.1,maxZoom:21}).setView([10.772,106.610],13.4);
const streetLayer=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',{attribution:'Tiles © Esri, HERE, Garmin, (c) OpenStreetMap contributors, and the GIS user community',maxZoom:21,maxNativeZoom:19}).addTo(map);
const satelliteLayer=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{attribution:'Imagery © Esri, Maxar, Earthstar Geographics, and the GIS User Community',maxZoom:21,maxNativeZoom:19});
const satelliteLabels=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',{attribution:'',maxZoom:21,maxNativeZoom:19,pane:'overlayPane'});
L.control.zoom({position:'topright'}).addTo(map);
const ic=h=>L.divIcon({className:'',html:h,iconSize:[0,0]});
let layers=L.layerGroup().addTo(map);
const planLayer=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',{attribution:'Tiles © Esri, HERE, Garmin, (c) OpenStreetMap contributors',maxZoom:22,maxNativeZoom:17});
let basemap='street';
/* street = 2D, satellite = Vệ tinh, plan = nền 2D làm xám nhạt kiểu bản đồ địa chính (bật cùng lớp Địa chính) */
function setBasemap(type){basemap=type;const want={street:[streetLayer],satellite:[satelliteLayer,satelliteLabels],plan:[planLayer]}[type]||[streetLayer];for(const l of [streetLayer,satelliteLayer,satelliteLabels,planLayer])if(!want.includes(l)&&map.hasLayer(l))map.removeLayer(l);for(const l of want)if(!map.hasLayer(l))l.addTo(map);$('map').classList.toggle('plan-map',type==='plan');document.querySelectorAll('[data-basemap]').forEach(button=>{const active=button.dataset.basemap===type;button.classList.toggle('on',active);button.setAttribute('aria-pressed',String(active))});if(parcelOn)loadParcels().catch(()=>{});requestAnimationFrame(()=>map.invalidateSize({pan:false}))}
document.querySelectorAll('[data-basemap]').forEach(button=>button.addEventListener('click',()=>setBasemap(button.dataset.basemap)));

/* ---------- tiện ích ---------- */
const $=id=>document.getElementById(id);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let run=0; // tăng mỗi lần làm lại để huỷ kịch bản cũ
let lastQuestion="";
const alive=r=>r===run;
let state={searched:false,focus:null,tourOn:false,paused:false};
const sessionId=crypto.randomUUID?.() || `web-${Date.now()}`;
function escapeHtml(s){return String(s).replace(/[&<>"']+/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]))}
async function askBackend(q,r){const e=document.createElement("div");e.className="da";e.innerHTML="<span class=\"dots\"><i></i><i></i><i></i></span>";$("dm").appendChild(e);scrollDm();try{const res=await fetch("/api/v1/chat",{method:"POST",headers:{"Content-Type":"application/json","Accept":"application/json"},body:JSON.stringify({message:q,session_id:sessionId})});const data=await res.json();if(!res.ok)throw new Error(data.detail||`HTTP ${res.status}`);const text=(data.messages||[]).map(m=>m.content).filter(Boolean).join("\\n")||data.response||"API đã nhận câu hỏi nhưng chưa trả nội dung.";if(alive(r))e.textContent=text}catch(err){if(alive(r))e.textContent=`Không gọi được API chat: ${err.message}`}}

function toast(t){const e=$('toast');e.textContent=t;e.classList.add('on');setTimeout(()=>e.classList.remove('on'),2600)}
function scrollDm(){const d=$('dm');d.scrollTop=d.scrollHeight}
function user(t){const e=document.createElement('div');e.className='du';e.textContent=t;$('dm').appendChild(e);scrollDm()}
async function ai(html,r,speed=11){
  const e=document.createElement('div');e.className='da';e.innerHTML='<span class="dots"><i></i><i></i><i></i></span>';$('dm').appendChild(e);scrollDm();
  await sleep(650);if(!alive(r))return;
  const tmp=document.createElement('div');tmp.innerHTML=html;const plain=tmp.textContent;
  for(let i=0;i<=plain.length;i+=3){if(!alive(r))return;e.textContent=plain.slice(0,i);scrollDm();await sleep(speed)}
  e.innerHTML=html;scrollDm();
  e.querySelectorAll('.ref').forEach(x=>x.onclick=()=>flashRef(x.dataset.r));
}
function chips(arr){$('chips').innerHTML='';arr.forEach(q=>{const b=document.createElement('button');b.textContent=q;b.onclick=()=>ask(q);$('chips').appendChild(b)})}
let chatPresentation='compact';
function setChatPresentation(q){const s=q.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d').toLowerCase();const property=/\b(nha|can|can ho|bat dong san|bds)\b/.test(s);const action=/\b(tim|goi y|so sanh|tu van|mua|ban|thue|gia|re|duoi|toi da|gan|khoang cach|ma can)\b/.test(s);const housing=(property&&action)||(/\b\d+(?:[.,]\d+)?\s*(ty|ti|trieu)\b/.test(s)&&property);const study=/\b(ccmg|chung chi|on thi|de thi|trac nghiem|luat|phap luat|bo luat|nghi dinh|thong tu|dieu\s+\d+)\b/.test(s);if(housing)chatPresentation='compact';else if(study)chatPresentation='study';$('dock').classList.toggle('study-mode',chatPresentation==='study')}
function dockOn(q){if(q)setChatPresentation(q);$('hero').classList.add('hide');$('dock').classList.add('on')}
function live(t){if(t){$('dlive').style.display='';$('dliveT').textContent=t}else $('dlive').style.display='none'}

/* ---------- ghim căn ---------- */
const BLD='<svg viewBox="0 0 24 24"><path d="M4 21V6l7-3v18M11 21h9V9l-9-3M7 8h1M7 12h1M7 16h1M14 12h2M14 16h2"/></svg>';
const PINS={};
function shortName(t){t=String(t||'').replace(/_(Tt|Ct|Shop)$/i,'');return t.length>22?t.slice(0,21)+'…':t}
function pinKey(ll){return ll[0].toFixed(4)+','+ll[1].toFixed(4)}
function drawPins(){layers.clearLayers();Object.keys(PINS).forEach(k=>delete PINS[k]);
  const groups=new Map();
  LIST.filter(l=>l.ll).forEach(l=>{const k=pinKey(l.ll);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(l)});
  groups.forEach(items=>{
    const co=items.find(l=>l.kind==='company'),webs=items.filter(l=>l.kind!=='company'),lead=co||webs[0],extra=co?webs.length:webs.length-1;
    const html=co
      ?'<div class="mk co" id="pin'+co.id+'" title="'+escapeHtml(co.t)+'"><span class="mk-ic">'+BLD+'</span><span class="mk-tx"><b>'+escapeHtml(shortName(co.t))+'</b><i>'+escapeHtml(co.price)+'</i></span>'+(extra?'<span class="mk-badge" title="'+extra+' tin web ở cùng vị trí">🌐 '+extra+'</span>':'')+'</div>'
      :'<div class="mk web" id="pin'+lead.id+'" title="'+escapeHtml(lead.t)+'"><span class="mk-ic">🌐</span><span class="mk-tx"><i>'+escapeHtml(Number.isFinite(lead.priceVnd)&&lead.priceVnd>0?money(lead.priceVnd):'Tin web')+'</i></span>'+(extra?'<span class="mk-badge">+'+extra+'</span>':'')+'</div>';
    const m=L.marker(lead.ll,{icon:ic(html),zIndexOffset:co?400:0}).addTo(layers);
    m.on('click',()=>pick(lead.id));
    items.forEach(it=>{it.pinLead=lead.id;PINS[it.id]=m});
  });
}
function selPin(id){const lead=LIST.find(l=>l.id===id)?.pinLead;LIST.forEach(l=>{const e=$('pin'+l.id);if(e)e.classList.toggle('sel',l.id===lead)});Object.values(PINS).forEach(m=>m.setZIndexOffset(0));if(PINS[id])PINS[id].setZIndexOffset(2000)}
function card(l){
  if(l.kind==='company')return companyCard(l);
  const source=escapeHtml(l.d||l.w||'Google Search'),title=escapeHtml(l.t),snippet=escapeHtml(l.why||''),price=escapeHtml(l.price||'Giá chưa có trong trích đoạn');
  const url=safeListingUrl(l.url),images=(l.images||[]).map(safeImageUrl).filter(Boolean).slice(0,8);
  const photo=images.length?'<img class="detail-photo" src="'+escapeHtml(images[0])+'" alt="Ảnh tin '+title+'" loading="lazy" referrerpolicy="no-referrer"><div class="photo-missing photo-fallback"><span>⌂</span><small>Ảnh từ trang tin hiện không tải được</small></div>':'<div class="photo-missing"><span>⌂</span><small>Trang tin chưa cung cấp ảnh xem trước</small></div>';
  const gallery=images.length>1?'<div class="property-gallery">'+images.slice(1).map((image,index)=>'<a href="'+escapeHtml(image)+'" target="_blank" rel="noopener noreferrer" aria-label="Mở ảnh '+(index+2)+'"><img src="'+escapeHtml(image)+'" alt="Ảnh căn nhà '+(index+2)+'" loading="lazy" referrerpolicy="no-referrer"></a>').join('')+'</div>':'';
  const features=[l.propertyType,l.areaSqm?`${l.areaSqm} m²`:null,l.bedrooms?`${l.bedrooms} phòng ngủ`:null,l.bathrooms?`${l.bathrooms} WC`:null].filter(Boolean).map(escapeHtml);
  const address=l.address||l.coordinates?.display_name;
  const place=address?'<div class="property-address">⌖ '+escapeHtml(address)+'</div>':'';
  const location=escapeHtml(l.coordinates?.precision==='address'?'Đã định vị theo địa chỉ':l.ll?'Vị trí gần đúng':'Chưa xác định vị trí căn');
  return '<div class="ph'+(images.length?' has-photo':'')+'">'+photo+'<span class="pr">'+price+'</span><button class="cl" onclick="hideHov()" aria-label="Đóng chi tiết">✕</button></div>'+gallery+
  '<div class="pb web-pb"><div class="web-head"><span class="wav">'+escapeHtml(source.charAt(0).toUpperCase())+'</span><span>🌐 TIN TRÊN WEB · <b>'+source+'</b></span><i>'+(l.saved?'đã lưu · ':'')+'chưa xác minh</i></div><h3>'+(url?'<a class="src-title" href="'+escapeHtml(url)+'" target="_blank" rel="noopener noreferrer">'+title+' ↗</a>':title)+'</h3>'+place+
  '<div class="specs">'+features.map(item=>'<span>'+item+'</span>').join('')+'<span>'+location+'</span></div><div class="why">'+snippet+'</div>'+
  '<div class="acts">'+(url?'<a class="btn web-open" href="'+escapeHtml(url)+'" target="_blank" rel="noopener noreferrer">Mở trang '+source+' ↗</a>':'')+'<button class="btn sec" onclick="toast(\'Giá và thông tin lấy từ tin ngoài, chưa được sale xác minh\')">Chưa xác minh</button></div></div>'}
function money(v){if(!Number.isFinite(v))return '—';return v>=1e9?(v/1e9).toLocaleString('vi-VN',{maximumFractionDigits:2})+' tỷ':(v/1e6).toLocaleString('vi-VN',{maximumFractionDigits:0})+' tr'}
const DEFAULT_PROJECT_IMG='/ui/img/project-default.jpg';
function coImages(l){return (l.images||[]).filter(u=>typeof u==='string'&&u.startsWith('/api/v1/media/'))}
function companyCard(l){
  const st=l.stats,types=Object.entries(st.by_type||{}).slice(0,5).map(([k,v])=>'<span>'+escapeHtml(k)+': '+v+'</span>').join('');
  const rows=(l.units||[]).slice(0,6).map(u=>'<tr><td>'+escapeHtml(u.code)+'</td><td>'+escapeHtml(u.unit_type)+'</td><td>'+escapeHtml(String(u.area_net??u.area_gross??u.land_area??'—'))+' m²</td><td>'+escapeHtml(u.directions.join(', '))+'</td><td>'+money(u.list_price)+'</td></tr>').join('');
  const table=rows?'<table class="co-units"><tr><th>Mã căn</th><th>Loại</th><th>DT</th><th>Hướng</th><th>Giá</th></tr>'+rows+'</table>':'';
  const maps=safeListingUrl(l.url),site=safeListingUrl(l.website||'');
  const onWeb=(l.webListings||[]).slice(0,5).map(w=>{const u=safeListingUrl(w.url);return u?'<a class="co-web" href="'+escapeHtml(u)+'" target="_blank" rel="noopener noreferrer"><b>'+escapeHtml(w.price_vnd?money(w.price_vnd):'—')+'</b><span>'+escapeHtml(w.title)+'</span><small>'+escapeHtml(w.domain)+' ↗</small></a>':''}).join('');
  const nearBlock=l.pid&&l.ll?'<div class="near" id="near-'+l.pid+'"><div class="co-web-h">Tiện ích gần nhất <small>(chim bay)</small></div><div class="near-load">Đang tải…</div></div>':'';
  const webBlock=onWeb?'<div class="co-web-h">Đang rao bán trên web · '+l.webListings.length+'</div>'+onWeb:'';
  const imgs=coImages(l),cover=imgs[0]||DEFAULT_PROJECT_IMG;
  const thumbs=imgs.length>1?'<div class="property-gallery">'+imgs.slice(1,8).map(u=>'<a href="'+escapeHtml(u)+'" target="_blank" rel="noopener"><img src="'+escapeHtml(u)+'" alt="" loading="lazy"></a>').join('')+'</div>':'';
  return '<div class="ph has-photo co-ph"><img class="detail-photo" src="'+escapeHtml(cover)+'" alt="Ảnh dự án '+escapeHtml(l.t)+'" loading="lazy"><span class="co-ph-tag">'+(imgs.length?'Ảnh sale chụp · '+imgs.length:'Ảnh minh họa')+'</span><span class="pr">'+escapeHtml(l.price)+'</span><button class="cl" onclick="hideHov()" aria-label="Đóng chi tiết">✕</button></div>'+thumbs+
  '<div class="pb"><div class="meta">KHO CÔNG TY<i class="u">'+escapeHtml(l.s[1])+'</i></div><h3>'+escapeHtml(l.t)+'</h3>'+
  '<div class="specs"><span>'+st.units+' căn khớp</span><span>Trung vị '+money(st.price_median)+'</span><span>'+escapeHtml(String(st.area_min??'—'))+'–'+escapeHtml(String(st.area_max??'—'))+' m²</span>'+types+'</div>'+table+nearBlock+webBlock+
  '<div class="acts">'+(maps?'<a class="btn pri" href="'+escapeHtml(maps)+'" target="_blank" rel="noopener noreferrer">Google Maps ↗</a>':'')+(site?'<a class="btn sec" href="'+escapeHtml(site)+'" target="_blank" rel="noopener noreferrer">Website ↗</a>':'')+'</div></div>'}
function safeListingUrl(value){try{const u=new URL(value);return ['https:','http:'].includes(u.protocol)?u.href:''}catch{return ''}}
function safeImageUrl(value){try{const u=new URL(value);return u.protocol==='https:'?u.href:''}catch{return ''}}
function placeHov(ll){const p=map.latLngToContainerPoint(ll),st=$('stage'),h=$('hov');
  const W=st.clientWidth,Hh=st.clientHeight,w=h.offsetWidth||360,hh=h.offsetHeight||400;let x=p.x+24,y=p.y-150;
  if(x+w>W-10)x=p.x-w-16;x=Math.max(10,Math.min(x,W-w-10));if(y<60)y=60;if(y+hh>Hh-12)y=Math.max(60,Hh-hh-12);h.style.left=x+'px';h.style.top=y+'px'}
function showHov(l){const h=$('hov');state.hovLL=l.ll||null;h.innerHTML=card(l);h.classList.toggle('has-details',true);h.classList.remove('on');void h.offsetWidth;h.classList.add('on');h.querySelectorAll('.detail-photo').forEach(img=>img.addEventListener('error',()=>{img.style.display='none';img.nextElementSibling.style.display='grid'}));h.querySelectorAll('.property-gallery img').forEach(img=>img.addEventListener('error',()=>img.closest('a')?.remove()));if(l.kind==='company')loadNear(l);if(l.ll)placeHov(l.ll);else{h.style.left='14px';h.style.top='64px'}}
function hideHov(){$('hov').classList.remove('on')}
const nearLayer=L.layerGroup().addTo(map);
const NEAR_IC={center:'📍',townhall:'🏛',school:'🏫',kindergarten:'🧸',university:'🎓',hospital:'🏥',clinic:'⚕️',market:'🧺',supermarket:'🛒',park:'🌳'};
const NEAR_COLOR={center:'#FBBF24',townhall:'#F472B6',school:'#60A5FA',kindergarten:'#A78BFA',university:'#818CF8',hospital:'#F87171',clinic:'#FB923C',market:'#FBBF24',supermarket:'#34D399',park:'#4ADE80'};
const NEAR_CACHE={};
function dist(m){return m<1000?m+' m':(m/1000).toLocaleString('vi-VN',{maximumFractionDigits:1})+' km'}
async function nearbyData(l){if(!l?.pid)return null;return NEAR_CACHE[l.pid]||(NEAR_CACHE[l.pid]=await fetch('/api/v1/projects/'+l.pid+'/nearby?per_category=3').then(r=>{if(!r.ok)throw new Error('HTTP '+r.status);return r.json()}).catch(e=>{delete NEAR_CACHE[l.pid];throw e}))}
async function loadNear(l){const box=$('near-'+l.pid);if(!box)return;
  try{const d=await nearbyData(l);if(!$('near-'+l.pid))return;
    showAmenIcons(l,d);
    if(!d.categories.length){box.querySelector('.near-load').textContent=d.project.scan?'Chưa có dữ liệu tiện ích trong bán kính '+dist(d.radius_m)+'.':'Khu vực này chưa được quét tiện ích.';return}
    const cells=d.categories.map(c=>{const it=c.items[0];return '<button type="button" class="near-cell" data-cat="'+escapeHtml(c.category)+'" title="'+escapeHtml(it.name)+'" style="--c:'+(NEAR_COLOR[c.category]||'#93C5FD')+'"><span>'+(NEAR_IC[c.category]||'•')+'</span><b>'+dist(it.distance_m)+'</b><small>'+escapeHtml(SHORT_LABEL[c.category]||c.label)+'</small></button>'}).join('');
    box.querySelector('.near-load').outerHTML='<div class="near-grid">'+cells+'</div><div class="near-acts"><button type="button" class="near-all">Hiện tất cả tiện ích</button><button type="button" class="near-clear">Xóa đường</button></div><div class="near-tip">💬 Hỏi trợ lý: “đường tới bệnh viện”, “trường gần nhất đi bộ bao xa”…</div>';
    box.querySelectorAll('.near-cell').forEach(b=>b.onclick=()=>{state.ctx=l;ask('Chỉ đường tới '+lbl(b.dataset.cat)+' gần nhất')});
    box.querySelector('.near-all').onclick=()=>{state.ctx=l;ask('Hiện tất cả tiện ích quanh dự án')};
    box.querySelector('.near-clear').onclick=()=>{clearRoutes();nearLayer.clearLayers()};
  }catch(e){const x=box.querySelector('.near-load');if(x)x.textContent='Không tải được tiện ích: '+e.message}}
const SHORT_LABEL={townhall:'UBND',school:'Trường học',kindergarten:'Mầm non',university:'Đại học',hospital:'Bệnh viện',clinic:'Phòng khám',market:'Chợ',supermarket:'Siêu thị',park:'Công viên',center:'Trung tâm'};
const CAT_WORDS=[['kindergarten',/mầm non|nhà trẻ|mẫu giáo/],['university',/đại học|cao đẳng/],['school',/trường(?! đại học| cao đẳng| mầm non)/],['hospital',/bệnh viện/],['clinic',/trạm y tế|phòng khám|y tế/],['townhall',/ubnd|ủy ban|uỷ ban|hành chính/],['market',/chợ/],['supermarket',/siêu thị|tttm|trung tâm thương mại|aeon|lotte|mall/],['park',/công viên/],['center',/trung tâm(?! thương mại)|quận 1|bến thành|hồ gươm|hoàn kiếm/]];
const NEAR_RX=/trung tâm|quận 1|bến thành|trường|mầm non|nhà trẻ|đại học|cao đẳng|bệnh viện|trạm y tế|phòng khám|ubnd|ủy ban|uỷ ban|chợ|siêu thị|tttm|trung tâm thương mại|công viên|tiện ích|chỉ đường|đường đi|bao xa/;
function catsOf(s){return CAT_WORDS.filter(([,rx])=>rx.test(s)).map(([c])=>c)}
function catOf(s){const hit=CAT_WORDS.find(([,rx])=>rx.test(s));return hit?hit[0]:null}
function ctxProject(){const f=LIST.find(x=>x.id===state.focus&&x.kind==='company'&&x.ll&&x.pid);return state.ctx||f||LIST.find(x=>x.kind==='company'&&x.ll&&x.pid)||null}
function lbl(c){return c==='townhall'?'UBND':c==='center'?'trung tâm':(SHORT_LABEL[c]||c).toLowerCase()}
function fitPad(){const d=$('dock'),open=d.classList.contains('on')&&!d.classList.contains('min')&&innerWidth>820,h=$('hov').classList.contains('on')&&innerWidth>820;return {paddingTopLeft:[open?d.offsetWidth+50:90,100],paddingBottomRight:[h?430:80,200]}}
function mins(sec){const m=Math.round(sec/60);return m<1?'dưới 1 phút':m+' phút'}
const routeLayer=L.layerGroup().addTo(map);
function animateLine(path,opts,g){const line=L.polyline([path[0]],opts).addTo(g);const n=path.length,steps=Math.min(40,n);let i=0;
  const tick=()=>{i++;line.setLatLngs(path.slice(0,Math.max(2,Math.round(n*i/steps))));if(i<steps)requestAnimationFrame(tick)};requestAnimationFrame(tick);return line}
const ROUTES=new Map(),ROUTE_COLS=['#1A73E8','#E8710A','#9334E6','#188038','#D93025','#0E9AA7'];let routePid=null;
function clearRoutes(){ROUTES.clear();routeLayer.clearLayers();routePid=null}
function routeKey(d){return d.poi.category==='center'?'center':'p'+d.poi.id}
function drawRoute(d){drawRoutes([d])}
function drawRoutes(list){if(!list.length)return;if(routePid!==list[0].project.id){clearRoutes();routePid=list[0].project.id}
  list.forEach(d=>{const k=routeKey(d),old=ROUTES.get(k);if(old)routeLayer.removeLayer(old.g);
    const used=new Set([...ROUTES.values()].filter(e=>e!==old).map(e=>e.col));const col=old?old.col:(ROUTE_COLS.find(c=>!used.has(c))||ROUTE_COLS[ROUTES.size%ROUTE_COLS.length]);
    const g=L.layerGroup().addTo(routeLayer);ROUTES.delete(k);ROUTES.set(k,{d,col,g,pts:drawOne(d,col,g)})});
  const all=[...ROUTES.values()].flatMap(e=>e.pts);map.flyToBounds(L.latLngBounds(all),{...fitPad(),maxZoom:17,duration:.9})}
function routeSummary(){if(ROUTES.size<2)return '';return '<br><br>Đang hiện '+ROUTES.size+' tuyến trên bản đồ:<br>'+[...ROUTES.values()].map(({d,col})=>'<span style="color:'+col+'">━</span> '+(NEAR_IC[d.poi.category]||'•')+' '+escapeHtml(shortName(d.poi.name))+': <b>'+dist(d.distance_m)+'</b> · '+mins(d.typical_s??d.duration_s)+(d.mode==='walk'?' đi bộ':'')).join('<br>')}
function drawOne(d,lineCol,g){const path=d.path,col=NEAR_COLOR[d.poi.category]||'#93C5FD',walk=d.mode==='walk';
  animateLine(path,{color:'#fff',weight:10,opacity:.95,lineCap:'round',lineJoin:'round'},g);
  animateLine(path,{color:lineCol,weight:6,opacity:1,lineCap:'round',lineJoin:'round',dashArray:walk?'1 10':null,className:'route-main'},g);
  L.marker([d.poi.lat,d.poi.lng],{icon:ic('<div class="near-pt dest" style="--c:'+col+'"><span>'+(NEAR_IC[d.poi.category]||'•')+'</span><b>'+escapeHtml(shortName(d.poi.name))+'</b></div>'),zIndexOffset:600}).addTo(g);
  const mid=path[Math.floor(path.length/2)];
  L.marker(mid,{icon:ic('<div class="route-tag" style="border-color:'+lineCol+'">'+(walk?'🚶':'🛵')+' <b style="color:'+lineCol+'">'+mins(d.typical_s??d.duration_s)+'</b> · '+dist(d.distance_m)+'</div>'),zIndexOffset:700}).addTo(g);
  const ends=[[d.project.lat,d.project.lng],[d.poi.lat,d.poi.lng]];
  L.polyline([ends[0],path[0]],{color:'#9CA3AF',weight:3,dashArray:'2 6',opacity:.9}).addTo(g);
  L.polyline([path[path.length-1],ends[1]],{color:'#9CA3AF',weight:3,dashArray:'2 6',opacity:.9}).addTo(g);
  return path.concat(ends)}
function showAmenIcons(l,d){if(d&&d.categories.length)drawNear(l,d.categories,true,true,true)}
async function sNearby(r){const l=ctxProject();const s=lastQuestion.toLowerCase();
  if(!l){await ai('Anh/chị chọn một dự án trên bản đồ trước, em sẽ chỉ đường tới trường, bệnh viện, UBND… quanh đó nhé.',r);return}
  if(!l.ll||!l.pid){await ai(`Dự án <b>${escapeHtml(l.t)}</b> chưa có tọa độ nên em chưa chỉ đường được.`,r);return}
  const pend=state.pendingPoi&&state.pendingPoi.pid===l.pid?state.pendingPoi:null;state.pendingPoi=null;
  let cat=pend?pend.cat:catOf(s),mode=/đi bộ/.test(s)?'walk':(/lái xe|xe máy|ô tô|oto/.test(s)?'drive':null);
  if(!cat&&state.lastRoute&&(mode||/khác|tiếp|thứ 2|nữa/.test(s)))cat=state.lastRoute.cat;
  const many=pend?[]:catsOf(s);if(many.length>1)return sMultiRoute(r,l,many,mode||'drive');
  if(!cat)return sNearbyAll(r);
  if(!mode)mode=state.lastRoute&&state.lastRoute.cat===cat?state.lastRoute.mode:'drive';
  let d;try{d=await nearbyData(l)}catch(e){await ai('Không tải được dữ liệu tiện ích: '+escapeHtml(e.message),r);return}
  if(cat==='center')return sCenter(r,l,mode);
  const c=d.categories.find(x=>x.category===cat);
  if(!c){await ai(`Trong bán kính ${dist(d.radius_m)} quanh <b>${escapeHtml(l.t)}</b> em chưa thấy ${escapeHtml(lbl(cat))} trên dữ liệu OpenStreetMap.`,r);chips(nearChips(d,cat));return}
  let idx=0;if(pend)idx=Math.min(pend.idx,c.items.length-1);else if(state.lastRoute&&state.lastRoute.cat===cat&&state.lastRoute.pid===l.pid&&/khác|tiếp|thứ 2|nữa/.test(s))idx=(state.lastRoute.idx+1)%c.items.length;
  else if(state.lastRoute&&state.lastRoute.cat===cat&&state.lastRoute.pid===l.pid&&mode!==state.lastRoute.mode)idx=state.lastRoute.idx;
  const poi=c.items[idx];live('đang tìm đường');
  try{const res=await fetch('/api/v1/projects/'+l.pid+'/route?poi_id='+poi.id+'&mode='+mode);const rd=await res.json();if(!res.ok)throw new Error(rd.error?.message||'HTTP '+res.status);if(!alive(r))return;
    state.lastRoute={pid:l.pid,cat,idx,mode};drawRoute(rd);
    const how=mode==='walk'?'đi bộ':'xe máy/ô tô';
    await ai(`Từ <b>${escapeHtml(l.t)}</b> tới <b>${escapeHtml(poi.name)}</b>: <b>${dist(rd.distance_m)}</b> đường đi, khoảng <b>${mins(rd.typical_s??rd.duration_s)}</b> ${how} (đường chim bay ${dist(rd.straight_m)}).${routeSummary()}`,r);
    chips([mode==='walk'?'Lái xe thì sao?':'Đi bộ thì sao?',...(c.items.length>1?[(SHORT_LABEL[cat]||'Chỗ')+' khác gần đó']:[]),...nearChips(d,cat).slice(0,2),...(ROUTES.size>1?['Xóa các đường']:[]),'Hiện tất cả tiện ích'])}
  catch(e){if(alive(r))await ai('Chưa chỉ đường được: '+escapeHtml(e.message),r)}finally{live(null)}}
async function sCenter(r,l,mode){live('đang tìm đường');
  try{const res=await fetch('/api/v1/projects/'+l.pid+'/route?to=center&mode='+mode);const rd=await res.json();if(!res.ok)throw new Error(rd.error?.message||rd.detail?.message||'HTTP '+res.status);if(!alive(r))return;
    state.lastRoute={pid:l.pid,cat:'center',idx:0,mode};drawRoute(rd);const how=mode==='walk'?'đi bộ':'xe máy/ô tô';
    await ai(`Từ <b>${escapeHtml(l.t)}</b> tới <b>${escapeHtml(rd.poi.name)}</b>: <b>${dist(rd.distance_m)}</b> đường đi, khoảng <b>${mins(rd.typical_s??rd.duration_s)}</b> ${how} (đường chim bay ${dist(rd.straight_m)}).${routeSummary()}`,r);
    chips([mode==='walk'?'Lái xe thì sao?':'Đi bộ thì sao?','Đường tới trường và UBND','Đường tới bệnh viện',...(ROUTES.size>1?['Xóa các đường']:[]),'Hiện tất cả tiện ích'])}
  catch(e){if(alive(r))await ai('Chưa chỉ đường được: '+escapeHtml(e.message),r)}finally{live(null)}}
async function sMultiRoute(r,l,cats,mode){let d;try{d=await nearbyData(l)}catch(e){await ai('Không tải được dữ liệu tiện ích: '+escapeHtml(e.message),r);return}
  const have=cats.filter(c=>c==='center'||d.categories.some(x=>x.category===c)),miss=cats.filter(c=>!have.includes(c));
  if(!have.length){await ai(`Quanh <b>${escapeHtml(l.t)}</b> em chưa thấy ${cats.map(lbl).join(', ')} trên dữ liệu bản đồ.`,r);return}
  live('đang tìm đường');
  const res=await Promise.all(have.map(async c=>{const q=c==='center'?'to=center':'poi_id='+d.categories.find(x=>x.category===c).items[0].id;try{const x=await fetch('/api/v1/projects/'+l.pid+'/route?'+q+'&mode='+mode);const j=await x.json();return x.ok?j:null}catch{return null}}));
  live(null);if(!alive(r))return;const ok=res.filter(Boolean);
  if(!ok.length){await ai('Dịch vụ chỉ đường đang bận, anh/chị thử lại sau nhé.',r);return}
  state.lastRoute=null;drawRoutes(ok);const how=mode==='walk'?'đi bộ':'xe máy/ô tô';
  const lines=ok.map(x=>`${NEAR_IC[x.poi.category]||'•'} <b>${escapeHtml(x.poi.name)}</b>: ${dist(x.distance_m)}, khoảng <b>${mins(x.typical_s??x.duration_s)}</b>`).join('<br>');
  await ai(`Từ <b>${escapeHtml(l.t)}</b> (${how}):<br>${lines}${miss.length?`<br>Chưa có dữ liệu ${miss.map(lbl).join(', ')} trong khu vực.`:''}${ROUTES.size>ok.length?routeSummary():''}`,r);
  chips([mode==='walk'?'Lái xe thì sao? (cả '+have.map(lbl).join(' và ')+')':'Đi bộ tới '+have.map(lbl).join(' và '),...nearChips(d,null).slice(0,2),'Hiện tất cả tiện ích'])}
function nearChips(d,except){const order=['hospital','school','townhall','supermarket','market','kindergarten','park','clinic','university'];return order.filter(c=>c!==except&&d.categories.some(x=>x.category===c)).slice(0,3).map(c=>'Đường tới '+lbl(c))}
async function sNearbyAll(r){const l=ctxProject();if(!l||!l.pid||!l.ll){await ai('Anh/chị chọn một dự án có vị trí trên bản đồ trước nhé.',r);return}
  let d;try{d=await nearbyData(l)}catch(e){await ai('Không tải được dữ liệu tiện ích: '+escapeHtml(e.message),r);return}
  if(!alive(r))return;drawNear(l,d.categories,true,true);
  const lines=d.categories.map(c=>`${NEAR_IC[c.category]||'•'} ${escapeHtml(SHORT_LABEL[c.category]||c.label)}: <b>${escapeHtml(c.items[0].name)}</b> · ${dist(c.items[0].distance_m)}`).join('<br>');
  await ai(`Quanh <b>${escapeHtml(l.t)}</b> (chim bay, gần nhất mỗi loại):<br>${lines}<br>Anh/chị muốn em chỉ đường tới đâu? Có thể bấm icon trên bản đồ hoặc nói “đường tới bệnh viện”.`,r);
  chips(nearChips(d,null).concat(['Đi bộ tới trường gần nhất']))}
async function suggestNearby(l){const r=++run;let d;try{d=await nearbyData(l)}catch{return}if(!alive(r)||!d.categories.length)return;
  const top=['hospital','school','townhall','supermarket'].map(c=>d.categories.find(x=>x.category===c)).filter(Boolean).map(c=>`${NEAR_IC[c.category]} ${dist(c.items[0].distance_m)} tới ${escapeHtml(lbl(c.category))}`);
  await ai(`📍 <b>${escapeHtml(l.t)}</b> · ${escapeHtml(l.price)} · ${l.stats?.units??''} căn khớp.<br>Gần đây: ${top.join(' · ')}.<br>Anh/chị muốn em chỉ đường tới đâu?`,r);
  chips(nearChips(d,null).concat(['Hiện tất cả tiện ích']))}
async function routeToPoi(l,cat,it){const d=await nearbyData(l);const c=d.categories.find(x=>x.category===cat);const idx=Math.max(0,c.items.findIndex(x=>x.id===it.id));state.pendingPoi={pid:l.pid,cat,idx};ask('Chỉ đường tới '+it.name)}
function pick(id){stopTour();focus(id);const l=LIST.find(x=>x.id===id);if(l&&l.kind==='company'){state.ctx=l;if(routePid!==l.pid){state.lastRoute=null;clearRoutes();nearLayer.clearLayers()}if(!$('dock').classList.contains('on'))return;setTimeout(()=>suggestNearby(l),1150)}}
function drawNear(l,cats,all,iconsOnly,noFit){nearLayer.clearLayers();const from=l.ll,pts=[from];
  cats.forEach(c=>(all?c.items:c.items.slice(0,1)).forEach((it,i)=>{const to=[it.lat,it.lng],col=NEAR_COLOR[c.category]||'#93C5FD';pts.push(to);
    if(!iconsOnly)L.polyline([from,to],{color:col,weight:i?2:3,opacity:i?.55:.95,dashArray:'7 7',className:'near-line'}).addTo(nearLayer);
    L.marker(to,{icon:ic('<div class="near-pt'+(cats.length>1?' compact':'')+'" style="--c:'+col+'"><span>'+(NEAR_IC[c.category]||'•')+'</span><b>'+escapeHtml(shortName(it.name))+' · '+dist(it.distance_m)+'</b></div>'),zIndexOffset:300}).on('click',()=>{state.ctx=l;routeToPoi(l,c.category,it)}).addTo(nearLayer)}));
  if(pts.length>1&&!noFit)map.flyToBounds(L.latLngBounds(pts),{...fitPad(),maxZoom:16,duration:.9})}
map.on('move zoom',()=>{if($('hov').classList.contains('on')&&state.hovLL)placeHov(state.hovLL)});
function focus(id,zoom=14.8){const l=LIST.find(x=>x.id===id);if(!l)return;state.focus=id;state.hovLL=l.ll||null;selPin(id);
  document.querySelectorAll('.rc').forEach(c=>c.classList.toggle('sel',c.dataset.id==id));
  if(!l.ll){showHov(l);toast('Đang mở chi tiết tin; nguồn chưa có vị trí đủ tin cậy để ghim.');return}
  map.flyTo([l.ll[0]+0.004,l.ll[1]+0.006],zoom,{duration:1});hideHov();setTimeout(()=>showHov(l),1050)}

/* ---------- dải kết quả ---------- */
let tab='web';
function rail(){
  const nCo=LIST.filter(l=>l.kind==='company').length,nWeb=LIST.length-nCo;
  $('rtabs').innerHTML='<button class="on" type="button">Kho công ty · '+nCo+'</button><button type="button">Tin web · '+nWeb+'</button>';
  const svg='<svg viewBox="0 0 24 24"><path d="M3 11l9-7 9 7M5 10v10h14V10"/></svg>';
  $('cards').innerHTML=LIST.map(l=>l.kind==='company'?coRail(l):webRail(l)).join('');
  $('cards').querySelectorAll('.rimg img').forEach(img=>img.addEventListener('error',()=>{const fallback=document.createElement('span');fallback.className='rimg-empty';fallback.textContent='⌂';img.replaceWith(fallback)}));
  $('cards').onwheel=e=>{if(Math.abs(e.deltaY)>Math.abs(e.deltaX)){e.preventDefault();$('cards').scrollBy({left:e.deltaY*1.2,behavior:'smooth'})}};
  $('cards').querySelectorAll('.rsrc').forEach(a=>a.addEventListener('click',e=>e.stopPropagation()));
  $('cards').querySelectorAll('.rc').forEach(c=>c.onclick=()=>pick(Number(c.dataset.id)))
}

/* ---------- AI tự lướt căn ---------- */
function dockMin(on){$('dock').classList.toggle('min',on);$('dmin').textContent=on?'▴':'▾'}
function stopTour(){state.tourOn=false;$('tour').classList.remove('on');live(null);if(state.autoMin){state.autoMin=false;dockMin(false)}}
async function tour(r){const ids=LIST.filter(l=>l.ll).map(l=>l.id);if(!ids.length){stopTour();return}state.tourOn=true;state.paused=false;$('tour').classList.add('on');if(!$('dock').classList.contains('min')){state.autoMin=true;dockMin(true)}live('đang chỉ trên bản đồ');
  $('tourD').innerHTML=ids.map(()=>'<i></i>').join('');$('tourPause').textContent='❚❚ Tạm dừng';
  for(let i=0;i<ids.length;i++){if(!alive(r)||!state.tourOn)return;
    $('tourN').textContent=(i+1)+'/'+ids.length;[...$('tourD').children].forEach((e,j)=>e.classList.toggle('on',j<=i));
    focus(ids[i]);state.skip=false;
    for(let t=0;t<42;t++){await sleep(100);if(!alive(r)||!state.tourOn)return;if(state.skip)break;while(state.paused){await sleep(150);if(!alive(r)||!state.tourOn)return}}}
  if(alive(r)&&state.tourOn){stopTour();focus(ids[0])}}
$('tourPause').onclick=()=>{state.paused=!state.paused;$('tourPause').textContent=state.paused?'▶ Tiếp tục':'❚❚ Tạm dừng'};
$('tourNext').onclick=()=>{state.skip=true;state.paused=false;$('tourPause').textContent='❚❚ Tạm dừng'};

/* ---------- các kịch bản ---------- */
function clearOverlay(){map.addLayer(layers);['mode','legend'].forEach(i=>$(i).classList.remove('on'));if(!parcelOn)$('sheetTitle').classList.remove('on');$('sheet').classList.remove('on');$('pinfo').classList.remove('on')}
function webRail(l){const url=safeListingUrl(l.url),dom=String(l.d||'web'),photo=safeImageUrl(l.images?.[0]);
  return '<article class="rc web'+(state.focus==l.id?' sel':'')+'" data-id="'+l.id+'">'+(photo?'<div class="rimg"><img src="'+escapeHtml(photo)+'" alt="" loading="lazy" referrerpolicy="no-referrer"></div>':'')+
  '<div class="rb"><div class="wtop"><span class="wav">'+escapeHtml(dom.charAt(0).toUpperCase())+'</span><span class="wdom">'+escapeHtml(dom)+'</span><span class="wtag">TIN WEB</span></div>'+
  (Number.isFinite(l.priceVnd)&&l.priceVnd>0?'<span class="p">'+escapeHtml(money(l.priceVnd))+'</span>':'<span class="p nop">Xem giá trên tin</span>')+'<b>'+escapeHtml(l.t)+'</b>'+
  (url?'<a class="rsrc" href="'+escapeHtml(url)+'" target="_blank" rel="noopener noreferrer">Mở trang ↗</a>':'')+'</div></article>'}
function coRail(l){return '<article class="rc co'+(state.focus==l.id?' sel':'')+'" data-id="'+l.id+'"><div class="rimg"><img src="'+escapeHtml(coImages(l)[0]||DEFAULT_PROJECT_IMG)+'" alt="" loading="lazy"></div><div class="rb"><div class="wtop"><span class="wav co">C</span><span class="wdom">Kho công ty</span><span class="wtag co">'+l.stats.units+' căn</span></div>'+
  '<span class="p">'+escapeHtml(l.price)+'</span><b>'+escapeHtml(l.t)+'</b><small>'+escapeHtml(l.s[1])+(l.webListings?.length?' · '+l.webListings.length+' tin web':'')+'</small></div></article>'}
async function sSearch(r){
  clearOverlay();stopTour();state.searched=true;state.focus=null;state.ctx=null;state.lastRoute=null;clearRoutes();nearLayer.clearLayers();LIST=[];drawPins();$('rail').classList.remove('on');$('cards').replaceChildren();$('rtabs').replaceChildren();live('đang tìm trong kho công ty và trên Google');
  try{
    const q=encodeURIComponent(lastQuestion);
    const [coRes,webRes]=await Promise.allSettled([
      fetch('/api/v1/search?q='+q+'&limit=30&web=false&channel=map',{headers:{Accept:'application/json'}}).then(async res=>{const d=await res.json();if(!res.ok)throw new Error(d.error?.message||`HTTP ${res.status}`);return d}),
      fetch('/api/v1/listings/search?q='+q+'&limit=3',{headers:{Accept:'application/json'}}).then(async res=>{const d=await res.json();if(!res.ok)throw new Error(d.detail||`HTTP ${res.status}`);return d})
    ]);
    if(!alive(r))return;
    const co=coRes.status==='fulfilled'?coRes.value:null,web=webRes.status==='fulfilled'?webRes.value:null;
    const units=co?co.units.items:[],saved=co&&co.web_listings?co.web_listings.items:[];
    const company=(co?co.projects:[]).slice(0,8).map((p,i)=>({id:i+1,kind:'company',ll:p.location?[p.location.lat,p.location.lng]:null,coordinates:null,
      price:p.stats.price_min!=null?money(p.stats.price_min)+' – '+money(p.stats.price_max):'Chưa có giá',priceVnd:p.stats.price_min,t:p.name,title:p.name,
      d:'Kho công ty',w:'Kho công ty',url:p.links.google_maps,website:p.links.website,stats:p.stats,pid:p.id,units:units.filter(u=>u.project.id===p.id),webListings:saved.filter(w=>w.project&&w.project.id===p.id),images:p.images||[],
      why:p.stats.units+' căn khớp',s:['Kho công ty',p.location?'Vị trí dự án (chưa xác minh)':'Chưa có tọa độ dự án']}));
    const webList=(web?web.results:[]).map((item,index)=>({id:company.length+index+1,kind:'web',ll:item.coordinates?[item.coordinates.lat,item.coordinates.lon]:null,coordinates:item.coordinates||null,price:item.price_text||'Giá chưa có trong trích đoạn',priceVnd:item.price_vnd,title:item.title,t:item.title,w:item.source_domain,d:item.source_domain,url:item.url,why:item.snippet||'Không có mô tả trong kết quả tìm kiếm.',address:item.address,areaSqm:item.area_sqm,bedrooms:item.bedrooms,bathrooms:item.bathrooms,propertyType:item.property_type,images:item.images||[],s:[item.source_domain,item.coordinates?(item.coordinates.precision==='address'?'Đã định vị địa chỉ':'Vị trí gần đúng'):'Chưa định vị được tin này'],m:1,searchRank:item.search_rank}));
    const seen=new Set(webList.map(w=>w.url));
    const savedList=saved.filter(w=>!seen.has(w.url)).slice(0,12).map((w,i)=>({id:company.length+webList.length+i+1,kind:'web',saved:true,ll:w.location?[w.location.lat,w.location.lng]:null,coordinates:null,
      price:w.price_vnd?money(w.price_vnd):(w.price_text||'Giá chưa rõ'),priceVnd:w.price_vnd,title:w.title,t:w.title,w:w.domain,d:w.domain,url:w.url,why:w.snippet||'',
      address:w.address||(w.project?'Dự án '+w.project.name:null),areaSqm:w.area_m2,bedrooms:w.bedrooms,propertyType:(w.unit_types||[]).join(', ')||null,images:w.image_urls||[],
      s:[w.domain,w.location?(w.location.source==='project'?'Vị trí theo dự án':'Vị trí gần đúng'):'Chưa có vị trí']}));
    LIST=[...company,...webList,...savedList];
    drawPins();rail();
    const located=LIST.filter(item=>item.ll);
    if(LIST.length){$('rail').classList.add('on');if(located.length)map.flyToBounds(L.latLngBounds(located.map(item=>item.ll)),{padding:[80,80],maxZoom:15,duration:1.2})}
    const parts=[];
    if(co)parts.push(co.summary.units_total?`Kho công ty có <b>${co.summary.units_total.toLocaleString('vi-VN')}</b> căn ở <b>${co.summary.projects_total}</b> dự án phù hợp; ${company.filter(c=>c.ll).length}/${company.length} dự án đầu đã có vị trí trên bản đồ.`:'Kho công ty chưa có căn phù hợp.');
    else parts.push('Không đọc được kho công ty: '+escapeHtml(coRes.reason?.message||''));
    if(co)co.notes.forEach(n=>parts.push(escapeHtml(n)));
    if(savedList.length)parts.push(`Kho tin web đã lưu có <b>${co.web_listings.total}</b> tin rao bán khớp (chưa xác minh) — bấm "Mở tin ↗" để xem trang gốc.`);
    if(web)parts.push(`Google Search trả ${webList.length} tin ngoài (chưa xác minh).`);
    else parts.push('Google Search chưa dùng được: '+escapeHtml(webRes.reason?.message||''));
    await ai(parts.join('<br>'),r,0);
    chips(LIST.length?['Căn nào có giá thấp nhất?','Tìm thêm tiện ích gần căn','Quay lại tìm nhà']:['Thử khu vực khác','Sửa tiêu chí tìm nhà']);
    if(located.length)tour(r);
  }catch(error){if(alive(r)){await ai(escapeHtml(error.message),r,0);chips(['Thử lại tìm nhà','Đổi khu vực'])}}
  finally{live(null)}
}
async function sAmen(r){await ai('Bản đồ nền đang dùng bản đồ thật. Dữ liệu tiện ích và chỉ đường chưa được nối với nhà cung cấp POI/routing nên mình chưa thể xác nhận khoảng cách tới trường, chợ hoặc trung tâm thương mại.',r);chips(['Mở tin gốc','Tìm nhà ở khu vực khác'])}
async function sLegal(r){await askBackend(lastQuestion,r);if(alive(r)){await ai('Thông tin trả lời qua trợ lý chat chỉ để tham khảo. API hiện chưa tra cứu hồ sơ pháp lý, quy hoạch hoặc dữ liệu địa chính chính thức theo thửa đất.',r);chips(['Giải thích phí sang tên','Tìm căn khác','Hỏi sale kiểm tra hồ sơ'])}}
async function sArea(r){await ai('Chưa có ranh thửa và kích thước địa chính đã xác thực nên chưa thể tính diện tích xây dựng hoặc phần lộ giới.',r);chips(['Tìm căn khác','Hỏi sale kiểm tra hồ sơ'])}
async function sCheap(r){if(!state.searched||!LIST.length){await sSearch(r);return}const priced=LIST.filter(item=>Number.isFinite(item.priceVnd)).sort((a,b)=>a.priceVnd-b.priceVnd);if(!priced.length){await ai('Các trích đoạn Google Search hiện không có giá đọc được để so sánh. Hãy mở tin gốc để kiểm tra giá.',r);return}const cheapest=priced[0];if(cheapest.ll)focus(cheapest.id);await ai(`Trong các tin Google có giá đọc được, tin rẻ nhất là “${escapeHtml(cheapest.t)}” với giá ${escapeHtml(cheapest.price)}. Đây là giá trích từ tin đăng, chưa được sale xác minh.`,r);chips(['Mở tin gốc','So sánh với ngân sách của tôi'])}
async function sBook(r){await ai('Chức năng gửi yêu cầu cho sale chưa được nối với CRM. Tin đang xem có thể mở từ liên kết nguồn; không có yêu cầu nào được gửi.',r)}
async function sOther(r){await askBackend(lastQuestion,r);
  chips(['Ôn thi chứng chỉ môi giới CCMG','Tư vấn thuế phí khi mua nhà','Tìm nhà Bình Tân dưới 7 tỷ'])}
function backToList(){ask('Quay lại 3 căn')}

/* ---------- địa chính (thử nghiệm): thửa đất đọc từ ảnh sổ trong tin rao ---------- */
var parcelLayer=L.layerGroup(),parcelOn=false,parcelTimer=null;
function parcelPopup(p){const sur=p.method==='surveyed',url=safeListingUrl(p.url||''),img=safeListingUrl(p.source_image||'');
  return '<div class="parcel-pop"><b>Thửa '+escapeHtml(p.parcel_no||'?')+' · Tờ '+escapeHtml(p.sheet_no||'?')+'</b><br><span class="tag'+(sur?' sur':'')+'">'+(sur?'THEO TOẠ ĐỘ TRÊN SỔ':'ƯỚC LƯỢNG')+'</span><br>'+
  (p.area_m2?'Diện tích: <b>'+Number(p.area_m2).toLocaleString('vi-VN')+' m²</b><br>':'')+(p.price_text?'Giá rao: <b>'+escapeHtml(p.price_text)+'</b><br>':'')+(p.address?escapeHtml(p.address)+'<br>':'')+
  (url?'<a href="'+escapeHtml(url)+'" target="_blank" rel="noopener noreferrer">Mở tin trên '+escapeHtml(p.domain||'web')+' ↗</a>':'')+(img?' · <a href="'+escapeHtml(img)+'" target="_blank" rel="noopener noreferrer">Ảnh sổ ↗</a>':'')+
  '<small>'+escapeHtml(p.note||'')+'</small></div>'}
function edgeM(a,b){const k=Math.PI/180,lat=(a[0]+b[0])/2*k,s2=Math.sin(lat)**2,e2=0.00669437999014,A=6378137,m=A*(1-e2)/Math.pow(1-e2*s2,1.5),n=A/Math.sqrt(1-e2*s2)*Math.cos(lat);
  const dy=(b[0]-a[0])*k*m,dx=(b[1]-a[1])*k*n;return {len:Math.hypot(dx,dy),dx,dy}}
function parcelLabels(ring,p,sur){const c=ring.slice(0,-1).reduce((s,q)=>[s[0]+q[0]/(ring.length-1),s[1]+q[1]/(ring.length-1)],[0,0]);const d=sur?2:1,out=[],fmt=v=>v.toLocaleString('vi-VN',{minimumFractionDigits:d,maximumFractionDigits:d});
  for(let i=0;i<ring.length-1;i++){const a=ring[i],b=ring[i+1],e=edgeM(a,b);if(e.len<0.5)continue;
    let ang=-Math.atan2(e.dy,e.dx)*180/Math.PI;if(ang>90)ang-=180;if(ang<-90)ang+=180;
    const mid=[(a[0]+b[0])/2,(a[1]+b[1])/2],v=edgeM(c,mid),r=ang*Math.PI/180,out_=Math.sin(r)*v.dx+Math.cos(r)*v.dy>0;
    out.push(L.marker(mid,{interactive:false,icon:L.divIcon({className:'pl-edge',iconSize:[0,0],html:'<span style="transform:translate(-50%,-50%) rotate('+ang.toFixed(1)+'deg) translateY('+(out_?-9:9)+'px)">'+(sur?'':'≈')+fmt(e.len)+'</span>'})}));
    if(sur)out.push(L.marker(a,{interactive:false,icon:L.divIcon({className:'pl-vtx',iconSize:[0,0],html:'<span>'+(i+1)+'</span>'})}))}
  out.push(L.marker(c,{interactive:false,icon:L.divIcon({className:'pl-mid',iconSize:[0,0],html:'<span><b>'+escapeHtml(p.parcel_no||'?')+'</b><i>'+(p.area_m2?Number(p.area_m2).toLocaleString('vi-VN'):'')+'</i></span>'})}));
  return out}
const parcelLabelLayer=L.layerGroup(),parcelPinLayer=L.layerGroup();
function syncParcelLabels(){const z=map.getZoom(),show=parcelOn&&z>=17.5,pins=parcelOn&&z<16;if(show&&!map.hasLayer(parcelLabelLayer))parcelLabelLayer.addTo(map);if(!show&&map.hasLayer(parcelLabelLayer))map.removeLayer(parcelLabelLayer);if(pins&&!map.hasLayer(parcelPinLayer))parcelPinLayer.addTo(map);if(!pins&&map.hasLayer(parcelPinLayer))map.removeLayer(parcelPinLayer)}
function parcelBounds(f){return L.latLngBounds(f.geometry.coordinates[0].map(([lng,lat])=>[lat,lng]))}
function flyToParcel(f){map.flyToBounds(parcelBounds(f),{maxZoom:20.6,padding:[160,160],duration:1.2})}
map.on('zoomend',syncParcelLabels);
function drawParcels(fc){parcelLayer.clearLayers();parcelLabelLayer.clearLayers();parcelPinLayer.clearLayers();for(const f of fc.features||[]){const p=f.properties,sur=p.method==='surveyed';
  const g=L.geoJSON(f,{style:()=>({color:basemap==='satellite'?(sur?'#F87171':'#FBBF24'):(sur?'#B91C1C':'#111827'),weight:basemap==='satellite'?2.5:1.6,dashArray:sur?null:'6 4',fillColor:sur?'#FCA5A5':'#FDE68A',fillOpacity:basemap==='satellite'?.25:.45})}).bindPopup(parcelPopup(p),{maxWidth:300});
  g.bindTooltip('Thửa '+(p.parcel_no||'?')+' · '+(p.area_m2?Number(p.area_m2).toLocaleString('vi-VN')+' m²':''),{direction:'top',className:'parcel-label'});
  parcelLayer.addLayer(g);const ring=f.geometry.coordinates[0].map(([lng,lat])=>[lat,lng]);parcelLabels(ring,p,sur).forEach(m=>parcelLabelLayer.addLayer(m));
  const pin=L.marker(parcelBounds(f).getCenter(),{icon:L.divIcon({className:'parcel-pin'+(sur?' sur':''),html:'<b>Thửa '+escapeHtml(p.parcel_no||'?')+'</b><span>'+(p.area_m2?Number(p.area_m2).toLocaleString('vi-VN')+' m²':'')+'</span>',iconSize:null,iconAnchor:[0,0]})});pin.on('click',()=>flyToParcel(f));parcelPinLayer.addLayer(pin)}
  syncParcelLabels();return fc.features||[]}
async function loadParcels(all){const b=map.getBounds(),q=all?'':'?bbox='+[b.getWest(),b.getSouth(),b.getEast(),b.getNorth()].map(v=>v.toFixed(6)).join(',');
  const res=await fetch('/api/v1/map/parcels'+q,{headers:{Accept:'application/json'}});const d=await res.json();if(!res.ok)throw new Error(d.error?.message||d.detail||'HTTP '+res.status);return drawParcels(d)}
function setParcels(on){parcelOn=on;const t=$('parcelToggle');t.classList.toggle('on',on);t.setAttribute('aria-pressed',String(on));$('sheetTitle').classList.toggle('on',on);
  if(on){if(basemap==='street')setBasemap('plan');parcelLayer.addTo(map);loadParcels().catch(e=>toast('Không tải được lớp địa chính: '+e.message))}else{if(basemap==='plan')setBasemap('street');map.removeLayer(parcelLayer);parcelLayer.clearLayers();parcelLabelLayer.clearLayers();parcelPinLayer.clearLayers();syncParcelLabels()}}
$('parcelToggle').addEventListener('click',()=>setParcels(!parcelOn));
map.on('moveend',()=>{if(!parcelOn)return;clearTimeout(parcelTimer);parcelTimer=setTimeout(()=>loadParcels().catch(()=>{}),350)});
async function sParcel(r){live('đang tải lớp địa chính');let feats=[];
  try{if(!parcelOn){parcelOn=true;setParcels(true)}feats=await loadParcels(true)}catch(e){live(null);await ai('Không tải được lớp địa chính: '+escapeHtml(e.message),r);return}
  live(null);if(!alive(r))return;
  if(!feats.length){await ai('Chưa có thửa đất nào được đọc từ ảnh sổ trong tin rao. Lớp địa chính hiện chỉ có khi tin đăng kèm ảnh sổ rõ số tờ, số thửa.',r);return}
  setBasemap('plan');const q=(lastQuestion||'').toLowerCase(),num=(q.match(/thửa\s*(?:số\s*)?(\d+)/)||[])[1];
  const hit=feats.find(f=>num&&String(f.properties.parcel_no)===num)||feats.find(f=>{const a=(f.properties.address||'').toLowerCase();return a&&a.split(',').some(w=>{w=w.replace(/\(.*?\)/g,'').trim();return w.length>5&&q.includes(w)})});
  if(hit||feats.length===1){const f=hit||feats[0],p=f.properties;flyToParcel(f);
    await ai('Đây là <b>thửa '+escapeHtml(p.parcel_no||'?')+', tờ '+escapeHtml(p.sheet_no||'?')+'</b>'+(p.area_m2?' · '+Number(p.area_m2).toLocaleString('vi-VN')+' m²':'')+(p.address?' — '+escapeHtml(p.address):'')+'.<br>'+(p.method==='surveyed'?'Vẽ theo bảng toạ độ góc ranh in trên sổ (đủ các góc, nên độ dài cạnh và diện tích khớp sổ).':'Vị trí 1 góc thửa lấy từ toạ độ VN-2000 trên sổ; hình thửa ước lượng theo kích thước (nét đứt).')+'<br>Bấm vào thửa để mở tin gốc và ảnh sổ.',r);
    chips(['Xem trên ảnh vệ tinh',...feats.filter(x=>x!==f).slice(0,2).map(x=>'Xem thửa '+x.properties.parcel_no),'Tắt lớp địa chính']);return}
  map.flyToBounds(L.featureGroup(parcelLayer.getLayers()).getBounds(),{maxZoom:20.6,padding:[160,160],duration:1.2});
  const lines=feats.slice(0,5).map(f=>{const p=f.properties;return '• <b>Thửa '+escapeHtml(p.parcel_no||'?')+', tờ '+escapeHtml(p.sheet_no||'?')+'</b>'+(p.area_m2?' · '+Number(p.area_m2).toLocaleString('vi-VN')+' m²':'')+(p.price_text?' · '+escapeHtml(p.price_text):'')+(p.address?'<br>&nbsp;&nbsp;'+escapeHtml(p.address):'')+'<br>&nbsp;&nbsp;'+(p.method==='surveyed'?'Vẽ theo toạ độ góc ranh in trên sổ.':'Vị trí 1 góc thửa lấy từ toạ độ VN-2000 trên sổ; hình thửa ước lượng theo kích thước (nét đứt).')}).join('<br>');
  await ai('Em đã bật lớp <b>Địa chính (thử nghiệm)</b> và chỉ trên bản đồ '+feats.length+' thửa đất đọc được từ ảnh sổ trong tin rao (kèm độ dài từng cạnh; bấm <b>Vệ tinh</b> để đối chiếu với ảnh thật):<br>'+lines+'<br><br>Lưu ý: đây là thông tin đọc từ ảnh người bán đăng, chưa đối chiếu cơ quan đăng ký đất đai. Bấm vào thửa để mở tin gốc và ảnh sổ.',r);
  chips([...feats.slice(0,3).map(x=>'Xem thửa '+x.properties.parcel_no),'Tắt lớp địa chính'])}

function route(q){const s=q.toLowerCase();
  if(/ccmg|chứng chỉ|ôn thi|môi giới|đề thi/.test(s))return async r=>{await askBackend(q,r);chips(["Ôn tiếp phần pháp luật","Tìm nhà phù hợp","Mua nhà cần giấy tờ gì?"])};
  if(/quay lại/.test(s))return async r=>{clearOverlay();$('rail').classList.add('on');rail();drawPins();const located=LIST.filter(item=>item.ll);if(located.length)map.flyToBounds(L.latLngBounds(located.map(item=>item.ll)),{padding:[80,80],maxZoom:15,duration:1});await ai(`Dạ, đây là ${LIST.length} kết quả vừa tìm (kho công ty và Google Search).`,r);chips(['Căn nào có giá thấp nhất?','Tìm thêm tiện ích gần căn?'])};
  if(/quy hoạch sử dụng|xem quy hoạch/.test(s)&&state.legal)return sQH;
  if(/còn bao nhiêu|m²\?|lùi/.test(s))return sArea;
  if(/đặt lịch|gặp sale|gọi/.test(s))return sBook;
  if(/so sánh|căn tương tự|tìm căn giống|chi tiết căn|thông tin căn|mã căn/.test(s))return sOther;
  if(/rẻ|căn 2|căn số 2|mã lò/.test(s))return sCheap;
  if(/(xem|đối chiếu).*(ảnh )?vệ tinh/.test(s)&&parcelOn)return async r=>{setBasemap('satellite');await ai('Đã chuyển sang ảnh vệ tinh để đối chiếu hình thửa với thực địa. Bấm <b>Địa chính</b> hai lần hoặc 2D để quay lại nền bản vẽ.',r)};
  if(/tắt (lớp )?địa chính/.test(s))return async r=>{setParcels(false);await ai('Đã tắt lớp địa chính.',r)};
  if(/địa chính|thửa đất|số thửa|thửa \d+|tờ bản đồ|ranh (đất|thửa)/.test(s))return sParcel;
  if(/luật|quy hoạch|thuế|phí|pháp lý|sổ|sang tên/.test(s))return sLegal;
  if(/(xóa|xoá|bỏ|ẩn) (các |hết )?(đường|tuyến)/.test(s)&&state.searched)return async r=>{clearRoutes();await ai('Đã xóa các đường đi trên bản đồ, icon tiện ích vẫn giữ để anh/chị bấm tiếp.',r);chips(['Đường tới bệnh viện','Đường tới trường học','Đường tới trung tâm'])};
  if(/tất cả tiện ích|các tiện ích|tiện ích (quanh|xung quanh|gần)/.test(s)&&state.searched)return sNearbyAll;
  if(state.searched&&(NEAR_RX.test(s)||(state.lastRoute&&/^(🎤 )?(đi bộ|lái xe|xe máy)|thì sao\??$|khác gần đó/.test(s))))return sNearby;
  if(/trường|chợ|bệnh viện|tiện ích|gần/.test(s)&&state.searched)return sAmen;
  if(/nhà|tìm|tỷ|triệu|bình tân|phòng|hẻm|căn|mua|biệt thự|villa|chung cư|liền kề|song lập|đơn lập|đất nền|shophouse|studio|penthouse|duplex|dự án|\d\s*pn\b/.test(s))return sSearch;
  return sOther}
const recentQueries=[];
function renderRecentQueries(){const host=$('recent-list');host.replaceChildren();if(!recentQueries.length){const p=document.createElement('p');p.className='side-muted';p.textContent='Câu hỏi trong phiên sẽ hiện ở đây';host.append(p);return}for(const query of recentQueries){const b=document.createElement('button');b.className='recent-query';b.type='button';b.title=query;b.textContent=query;b.onclick=()=>ask(query);host.append(b)}}
async function ask(q){if(!q||!q.trim())return;const normalized=q.trim();const previous=recentQueries.indexOf(normalized);if(previous>=0)recentQueries.splice(previous,1);recentQueries.unshift(normalized);recentQueries.splice(8);renderRecentQueries();const r=++run;lastQuestion=q;dockOn(q);user(q);$('dIn').value='';$('heroIn').value='';
  if(/gần trường|trường cấp/.test(q.toLowerCase())&&!state.searched){await sSearch(r);if(!alive(r))return;await sleep(900);return ask('Căn này gần trường học không?')}
  await route(q)(r)}

/* ---------- giọng nói (mô phỏng) ---------- */
async function voice(text){const r=++run;dockOn(text);stopTour();$('din').style.display='none';$('rec').classList.add('on');$('recL').textContent='';
  const w=text.split(' ');for(let i=1;i<=w.length;i++){if(!alive(r))return;$('recL').textContent=w.slice(0,i).join(' ');$('recT').textContent='0:0'+Math.min(9,Math.floor(i/2));await sleep(230)}
  await sleep(600);if(!alive(r))return;$('rec').classList.remove('on');$('din').style.display='';
  run--;ask('🎤 '+text)}
$('dMic').onclick=()=>voice(state.searched?'Căn nào rẻ nhất vậy em, so với giá ngoài thị trường thì sao':'Tìm nhà Bình Tân tầm 7 tỷ hẻm xe hơi 4 phòng ngủ');
$('heroMic').onclick=()=>voice('Tìm nhà Bình Tân tầm 7 tỷ hẻm xe hơi 4 phòng ngủ');

/* ---------- sự kiện ---------- */
$('heroForm').onsubmit=e=>{e.preventDefault();ask($('heroIn').value||'Nhà Bình Tân tầm 7 tỷ, hẻm xe hơi, 4 phòng ngủ')};
$('din').onsubmit=e=>{e.preventDefault();ask($('dIn').value)};
document.querySelectorAll('.sugg button').forEach(b=>b.onclick=()=>ask(b.dataset.q));
$('dmin').onclick=()=>{state.autoMin=false;dockMin(!$('dock').classList.contains('min'))};
function reset(){if(typeof callApi==='function')callApi('POST','/api/v1/chat/reset',{headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:sessionId})});recentQueries.length=0;renderRecentQueries();run++;state={searched:false,focus:null,tourOn:false,paused:false};LIST=[];chatPresentation='compact';stopTour();hideHov();clearOverlay();layers.clearLayers();
  $('rail').classList.remove('on');$('dm').innerHTML='';$('chips').innerHTML='';$('dock').classList.remove('on','min','study-mode');$('hero').classList.remove('hide');
  $('rec').classList.remove('on');$('din').style.display='';map.setView([10.772,106.610],13.4)}
$('reset').onclick=reset;
document.addEventListener('keydown',e=>{if(e.target.tagName=='INPUT')return;
  const k=e.key.toLowerCase();
  if(k=='1')ask('Nhà Bình Tân tầm 7 tỷ, hẻm xe hơi, 4 phòng ngủ');
  if(k=='2')ask('Căn này gần trường học với bệnh viện không em?');
  if(k=='3')ask('Có vướng quy hoạch gì không? Mua thì tốn thuế phí bao nhiêu?');
  if(k=='4')$('dMic').click();
  if(k=='r')reset()});

/* API workbench: invokes only routes currently mounted by FastAPI. */
const apiMethods=['get','post','put','patch','delete','options','head'];let apiCatalog=[];const apiLog=[];let accessToken=null,refreshTokenValue=null;
function uploadHeaders(inputId='admin-key'){const key=$(inputId)?.value.trim();return key?{'X-Admin-Upload-Key':key}:{}}
function bearerHeaders(){return accessToken?{Authorization:`Bearer ${accessToken}`}:{}}
async function readJson(res){const t=await res.text();try{return t?JSON.parse(t):null}catch{return {raw:t}}}
function logApi(method,path,status,duration,body){const shown=JSON.parse(JSON.stringify(body??null));if(path.startsWith('/auth/')){if(shown?.access_token)shown.access_token='[đã ẩn]';if(shown?.refresh_token)shown.refresh_token='[đã ẩn]'}apiLog.unshift({method,path,status,duration,body:shown});$('request-log').innerHTML=apiLog.slice(0,8).map(x=>`<article class="log-entry"><div class="log-entry-head"><span class="method-pill ${x.method==='GET'?'get':''}">${x.method}</span><b>${escapeHtml(x.path)}</b><span class="route-state ${x.status>=200&&x.status<300?'ok':'error'}">${x.status}</span><small>${x.duration} ms</small></div><pre>${escapeHtml(JSON.stringify(x.body,null,2))}</pre></article>`).join('')}
async function callApi(method,path,options={}){const st=performance.now();try{const res=await fetch(path,{...options,headers:{Accept:'application/json',...(options.headers||{})}});const body=await readJson(res);logApi(method,path,res.status,Math.round(performance.now()-st),body);return {res,body}}catch(e){logApi(method,path,0,Math.round(performance.now()-st),{detail:e.message});return null}}
function apiStatus(id,result){const e=$(id);if(!e)return;e.textContent=result?`HTTP ${result.res.status}`:'Lỗi kết nối';e.className=`route-state ${result?.res.ok?'ok':'error'}`}
async function loadApiCatalog(){const status=$('api-catalog-status'),list=$('api-catalog-list');try{const res=await fetch('/openapi.json');if(!res.ok)throw new Error(`HTTP ${res.status}`);const schema=await res.json();apiCatalog=Object.entries(schema.paths||{}).flatMap(([path,methods])=>Object.entries(methods).filter(([m])=>apiMethods.includes(m)).map(([m,op])=>({method:m.toUpperCase(),path,summary:op.summary||op.operationId||'API endpoint',tags:op.tags||[]}))).sort((a,b)=>a.path.localeCompare(b.path)||a.method.localeCompare(b.method));status.textContent=`${apiCatalog.length} route đang đăng ký · đọc từ /openapi.json`;renderApiCatalog()}catch(e){status.textContent=`Không tải được API: ${e.message}`;list.replaceChildren()}}
function renderApiCatalog(){const list=$('api-catalog-list'),filter=($('api-filter-input').value||'').toLocaleLowerCase('vi');list.replaceChildren();for(const x of apiCatalog.filter(x=>`${x.method} ${x.path} ${x.summary} ${x.tags.join(' ')}`.toLocaleLowerCase('vi').includes(filter))){const row=document.createElement('article');row.className='api-catalog-row';row.textContent=`${x.method}  ${x.path} — ${x.summary} · ${x.tags.join(', ')}`;list.append(row)}}
function formObject(form){return Object.fromEntries(new FormData(form).entries())}
async function submitJsonForm(form,path,statusId){const result=await callApi('POST',path,{headers:{'Content-Type':'application/json',...bearerHeaders()},body:JSON.stringify(formObject(form))});apiStatus(statusId,result);return result}

/* Chat and conversation state */
$('api-session-id').textContent=sessionId;
$('chat-form').addEventListener('submit',async e=>{e.preventDefault();const message=$('chat-query').value.trim();if(message)apiStatus('status-chat',await callApi('POST','/api/v1/chat',{headers:{'Content-Type':'application/json'},body:JSON.stringify({message,session_id:sessionId})}))});
$('chat-quick').onclick=async()=>{const message=$('chat-query').value.trim();if(message)apiStatus('status-chat',await callApi('POST','/api/v1/chat/quick',{headers:{'Content-Type':'application/json'},body:JSON.stringify({message,session_id:sessionId})}))};
$('chat-session').onclick=async()=>apiStatus('status-chat',await callApi('GET',`/api/v1/chat/session/${encodeURIComponent(sessionId)}`));
$('chat-reset').onclick=async()=>apiStatus('status-chat',await callApi('POST','/api/v1/chat/reset',{headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:sessionId})}));

/* Account routes. Tokens stay in this page's memory and are redacted in logs. */
$('signup-form').addEventListener('submit',async e=>{e.preventDefault();const payload=formObject(e.currentTarget);if(!payload.full_name)delete payload.full_name;apiStatus('status-account',await callApi('POST','/auth/signup',{headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}))});
$('login-form').addEventListener('submit',async e=>{e.preventDefault();const values=formObject(e.currentTarget),body=new URLSearchParams({username:values.username,password:values.password});const result=await callApi('POST','/auth/login',{headers:{'Content-Type':'application/x-www-form-urlencoded'},body});if(result?.res.ok){accessToken=result.body?.access_token||null;refreshTokenValue=result.body?.refresh_token||null}apiStatus('status-account',result)});
$('account-me').onclick=async()=>apiStatus('status-account',await callApi('GET','/auth/me',{headers:bearerHeaders()}));
$('account-refresh').onclick=async()=>{if(!refreshTokenValue){apiStatus('status-account',null);toast('Đăng nhập trước để có refresh token.');return}const result=await callApi('POST','/auth/refresh',{headers:{'Content-Type':'application/json'},body:JSON.stringify({refresh_token:refreshTokenValue})});if(result?.res.ok){accessToken=result.body?.access_token||null;refreshTokenValue=result.body?.refresh_token||null}apiStatus('status-account',result)};
$('account-logout').onclick=()=>{accessToken=null;refreshTokenValue=null;$('status-account').textContent='Token đã xóa';$('status-account').className='route-state idle'};

/* Google web listing search, also available as the main chat workflow. */
$('search-form').addEventListener('submit',async e=>{e.preventDefault();const q=$('search-query').value.trim(),limit=Math.max(1,Math.min(3,Number($('search-limit').value)||3));apiStatus('status-search',await callApi('GET',`/api/v1/listings/search?q=${encodeURIComponent(q)}&limit=${limit}`))});

/* Knowledge documents: protected by the ingest key. */
$('knowledge-form').addEventListener('submit',async e=>{e.preventDefault();const fd=new FormData(e.currentTarget);const result=await callApi('POST','/api/v1/admin/knowledge/documents',{headers:uploadHeaders(),body:fd});apiStatus('status-knowledge',result);if(result?.res.ok&&result.body?.document_id)$('document-id').value=result.body.document_id});
$('document-status').onclick=async()=>{const id=Number($('document-id').value);if(!id){toast('Nhập mã tài liệu trước.');return}apiStatus('status-knowledge',await callApi('GET',`/api/v1/admin/knowledge/documents/${id}`,{headers:uploadHeaders()}))};
$('document-retry').onclick=async()=>{const id=Number($('document-id').value);if(!id){toast('Nhập mã tài liệu trước.');return}apiStatus('status-knowledge',await callApi('POST',`/api/v1/admin/knowledge/documents/${id}/retry`,{headers:uploadHeaders()}))};

/* Legacy property catalogue import operations. */
$('scan-form').addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget,fd=new FormData(),file=form.elements.file.files[0],sheet=form.elements.sheet_name.value.trim();fd.append('file',file);const path='/api/v1/data/scan'+(sheet?'?sheet_name='+encodeURIComponent(sheet):'');apiStatus('status-data',await callApi('POST',path,{headers:uploadHeaders('admin-key-data'),body:fd}))});
$('json-form').addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget,fd=new FormData();fd.append('file',form.elements.file.files[0]);const collection=form.elements.collection_name.value.trim();const path='/api/v1/data/upload-json'+(collection?'?collection_name='+encodeURIComponent(collection):'');apiStatus('status-data',await callApi('POST',path,{headers:uploadHeaders('admin-key-data'),body:fd}))});
$('collection-info').onclick=async()=>{const name=$('collection-name').value.trim(),path='/api/v1/data/collection-info'+(name?'?collection_name='+encodeURIComponent(name):'');apiStatus('status-data',await callApi('GET',path,{headers:uploadHeaders('admin-key-data')}))};
$('cleanup-files').onclick=async()=>{const days=Math.max(1,Math.min(3650,Number($('cleanup-days').value)||7));if(!confirm(`Dọn các tệp đã tải lên cũ hơn ${days} ngày? Thao tác này xóa tệp cục bộ trong thư mục upload.`))return;apiStatus('status-data',await callApi('DELETE',`/api/v1/data/cleanup?days=${days}`,{headers:uploadHeaders('admin-key-data')}))};
$('health-check').onclick=async()=>apiStatus('status-health',await callApi('GET','/health'));

$('api-filter-input').addEventListener('input',renderApiCatalog);
$('clear-log').addEventListener('click',()=>{apiLog.length=0;$('request-log').innerHTML='<div class="log-empty"><span>⌁</span><b>Chưa có request</b><small>Chọn một chức năng API để bắt đầu.</small></div>'});
/* Keep existing upload/import workflows inside the navigation sidebar. */
$('upload-faq').append($('api-knowledge'));$('upload-property').append($('api-data'));
function setUploadSidebar(open){$('upload-sidebar').classList.toggle('open',open);$('upload-sidebar').setAttribute('aria-hidden',String(!open));$('sidebar-toggle').setAttribute('aria-expanded',String(open));document.body.classList.toggle('sidebar-open',open);if(!open&&/^#api-(knowledge|data)$/.test(location.hash))history.replaceState(null,'',location.pathname+location.search);requestAnimationFrame(()=>map.invalidateSize({pan:false}))}
$('upload-sidebar').addEventListener('transitionend',e=>{if(e.propertyName==='width')map.invalidateSize({pan:false})});
$('sidebar-toggle').addEventListener('click',()=>setUploadSidebar(!$('upload-sidebar').classList.contains('open')));
$('sidebar-close').addEventListener('click',()=>setUploadSidebar(false));
$('sidebar-new-chat').addEventListener('click',reset);
$('sidebar-find').addEventListener('click',()=>{if(!$('hero').classList.contains('hide'))$('heroIn').focus();else $('dIn').focus()});
$('sidebar-ccmg').addEventListener('click',()=>ask('Ôn thi chứng chỉ môi giới bất động sản CCMG'));
$('sidebar-legal').addEventListener('click',()=>ask('Tư vấn pháp lý khi mua nhà'));
$('sidebar-data-link').addEventListener('click',()=>{const d=$('api-knowledge').closest('details');d.open=true;d.scrollIntoView({behavior:'smooth',block:'start'})});
$('api-open').addEventListener('click',()=>{$('api-tools').classList.add('open');loadApiCatalog()});
$('api-close').addEventListener('click',()=>{$('api-tools').classList.remove('open');$('admin-key').value='';$('admin-key-data').value='';accessToken=null;refreshTokenValue=null});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('upload-sidebar').classList.contains('open'))setUploadSidebar(false)});
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();$('sidebar-new-chat').click()}});
setUploadSidebar(window.matchMedia('(min-width: 821px)').matches);
if(matchMedia('(min-width:821px)').matches){$('upload-sidebar').setAttribute('aria-hidden','false');requestAnimationFrame(()=>map.invalidateSize({pan:false}))}
$('dIn').addEventListener('focus',()=>{if($('dock').classList.contains('min')){state.autoMin=false;dockMin(false)}});
