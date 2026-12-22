
/* ---------- kết quả Tavily được nạp theo từng truy vấn ---------- */
let LIST=[];

/* ---------- bản đồ ---------- */
const map=L.map('map',{zoomControl:false,zoomSnap:0.1,maxZoom:21}).setView([10.772,106.610],13.4);
/* Esri answers a grey "Map data not yet available" tile (always 2521 bytes) where it has no detail at a zoom, e.g.
   Củ Chi at z18+. Such tiles are replaced by the nearest lower zoom that has data, scaled up, so the map never breaks. */
const ESRI_EMPTY_TILE_BYTES=2521;
const FallbackTileLayer=L.TileLayer.extend({
  createTile(coords,done){const tile=document.createElement('canvas');tile.width=tile.height=256;const ctx=tile.getContext('2d');
    const load=async(z,x,y)=>{const res=await fetch(L.Util.template(this._url,{z,x,y,s:'a'}),{mode:'cors'});if(!res.ok)throw new Error('HTTP '+res.status);
      const blob=await res.blob();return blob.size===ESRI_EMPTY_TILE_BYTES?null:createImageBitmap(blob)};
    (async()=>{for(let up=0;up<=4&&coords.z-up>=0;up++){const k=2**up,img=await load(coords.z-up,Math.floor(coords.x/k),Math.floor(coords.y/k));
        if(img){const size=256/k;ctx.drawImage(img,(coords.x%k)*size,(coords.y%k)*size,size,size,0,0,256,256);return done(null,tile)}}
      done(null,tile)})().catch(err=>done(err,tile));
    return tile}});
const streetLayer=new FallbackTileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',{attribution:'Tiles © Esri, HERE, Garmin, (c) OpenStreetMap contributors, and the GIS user community',maxZoom:21,maxNativeZoom:19}).addTo(map);
const satelliteLayer=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{attribution:'Imagery © Esri, Maxar, Earthstar Geographics, and the GIS User Community',maxZoom:21,maxNativeZoom:19});
const satelliteLabels=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',{attribution:'',maxZoom:21,maxNativeZoom:19,pane:'overlayPane'});
const ic=h=>L.divIcon({className:'',html:h,iconSize:[0,0]});
let layers=L.layerGroup().addTo(map);
const planLayer=new FallbackTileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',{attribution:'Tiles © Esri, HERE, Garmin, (c) OpenStreetMap contributors',maxZoom:22,maxNativeZoom:19});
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
let state={searched:false,focus:null,tourOn:false,paused:false,housing:{active:false,step:null,area:null,budget:null,requirements:null}};
const sessionId=crypto.randomUUID?.() || `web-${Date.now()}`;
let activeLearningSession=null;
function escapeHtml(s){return String(s).replace(/[&<>"']+/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]))}
let pendingBackend=null;
function cancelPendingBackend(){if(pendingBackend){pendingBackend.controller.abort();pendingBackend.element.remove();pendingBackend=null}}
async function askBackend(q,r){
  cancelPendingBackend();
  const e=document.createElement('div');e.className='da';e.innerHTML='<span class="dots"><i></i><i></i><i></i></span>';$('dm').appendChild(e);scrollDm();
  const controller=new AbortController(),request={controller,element:e};pendingBackend=request;
  let timedOut=false;
  const timer=setTimeout(()=>{timedOut=true;controller.abort()},30000);
  try{
    const res=await fetch('/api/v1/chat',{method:'POST',signal:controller.signal,headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({message:q,session_id:sessionId})});
    const data=await res.json();if(!res.ok)throw new Error(data.detail||`HTTP ${res.status}`);
    const text=(data.messages||[]).map(m=>m.content).filter(Boolean).join('\n')||data.response||'API đã nhận câu hỏi nhưng chưa trả nội dung.';
    if(alive(r)){e.textContent=text;scrollDm()}else e.remove();
  }catch(err){
    if(!alive(r)||(!timedOut&&controller.signal.aborted)){e.remove();return}
    e.textContent=timedOut?'Trợ lý chưa phản hồi sau 30 giây. Anh/chị có thể thử lại; phần tìm nhà và ôn thi vẫn dùng được.':`Không gọi được API chat: ${err.message}`;
  }finally{clearTimeout(timer);if(pendingBackend===request)pendingBackend=null}
}

function toast(t){const e=$('toast');e.textContent=t;e.classList.add('on');setTimeout(()=>e.classList.remove('on'),2600)}
function scrollDm(){const d=$('dm');d.scrollTop=d.scrollHeight}
function user(t){const e=document.createElement('div');e.className='du';e.textContent=t;$('dm').appendChild(e);scrollDm()}
async function ai(html,r,speed=11){
  const e=document.createElement('div');e.className='da';e.innerHTML='<span class="dots"><i></i><i></i><i></i></span>';$('dm').appendChild(e);scrollDm();
  await sleep(650);if(!alive(r)){e.remove();return}
  const tmp=document.createElement('div');tmp.innerHTML=html;const plain=tmp.textContent;
  for(let i=0;i<=plain.length;i+=3){if(!alive(r)){e.remove();return}e.textContent=plain.slice(0,i);scrollDm();await sleep(speed)}
  e.innerHTML=html;scrollDm();
  e.querySelectorAll('.ref').forEach(x=>x.onclick=()=>flashRef(x.dataset.r));
  bindPoiPhotos(e);
}
function bindPoiPhotos(root){root.querySelectorAll('.poi-photo').forEach(img=>{const reject=()=>{img.hidden=true;const fallback=img.parentElement.querySelector('.near-chat-fallback');if(fallback)fallback.hidden=false};const accept=()=>{if(img.naturalWidth>=160&&img.naturalHeight>=100){img.hidden=false;const fallback=img.parentElement.querySelector('.near-chat-fallback');if(fallback)fallback.hidden=true}else reject()};img.addEventListener('load',accept);img.addEventListener('error',reject);if(img.complete&&img.naturalWidth)accept()})}
function chips(arr){$('chips').innerHTML='';arr.forEach(q=>{const b=document.createElement('button');b.textContent=q;b.onclick=()=>ask(q);$('chips').appendChild(b)})}
let chatPresentation='compact';
function projectFaqQuestion(q){const s=q.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d').toLowerCase();const project=/\b(green paradise|hai van bay|sai gon park|qtopia|la pura|lapura)\b/.test(s);const asks=/\?|\b(tien ich|phap ly|chinh sach|thanh toan|ban giao|phi|vi tri|tien do|khi nao|bao gom|dieu kien|quy trinh|so huu|dien tich|chu dau tu|mat bang|cam ket)\b/.test(s);const listing=/\b(tim can|tim nha|danh sach can|ma can|so sanh can|dat lich|ban do|tren map|loc can)\b/.test(s);return project&&asks&&!listing}
function isStudyExit(q){const s=q.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d').toLowerCase();return /khong muon thi nua|dung thi|thoat (phan )?(on thi|thi)|ket thuc (phan )?(on thi|thi)|bo thi|tam dung on thi/.test(s)}
function normalizeIntent(q){return q.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d')}
function areaSearchRadius(area,displayName=''){
  const query=normalizeIntent(area||''),resolved=normalizeIntent(displayName||'');
  const adminRadius=s=>/\b(phuong|xa|thi tran|ward|commune)\b/.test(s)?1400
    :/\b(quan|huyen|thi xa|district|town)\b/.test(s)?3500
      :/\b(tinh|province)\b/.test(s)?18000
        :/\b(thanh pho|city)\b/.test(s)?12000:null;
  const queryRadius=adminRadius(query);if(queryRadius)return queryRadius;
  if(/\b(duong|pho|hem|ngo|street|road)\b/.test(query+' '+resolved))return 900;
  const resolvedRadius=adminRadius(resolved);if(resolvedRadius)return resolvedRadius;
  return 2500;
}
function drawAreaBoundary(boundary,count){
  if(!boundary?.geojson)return null;
  const shape=L.geoJSON(boundary.geojson,{style:{color:'#dc2626',weight:2,dashArray:'7 5',fillColor:'#dc2626',fillOpacity:.08},interactive:false}).addTo(layers);
  const b=shape.getBounds();if(!b.isValid())return null;
  L.marker(b.getCenter(),{icon:ic('<div class="search-area-pin"><span>⌖</span><b>'+escapeHtml(boundary.name||'Khu vực tìm')+(count?'<br>'+count+' tin chưa có địa chỉ cụ thể · nằm trong vùng này':'')+'</b></div>'),interactive:false,zIndexOffset:-100}).addTo(layers);
  return {circle:shape,radius:0}}
function drawSearchArea(mapCenter,area,count){
  if(!mapCenter||mapCenter.precision!=='approximate')return null;
  const center=mapPoint(mapCenter.lat,mapCenter.lon);if(!center)return null;
  const radius=areaSearchRadius(area,mapCenter.display_name);
  const circle=L.circle(center,{radius,color:'#dc2626',weight:2,dashArray:'7 5',fillColor:'#dc2626',fillOpacity:.12,interactive:false}).addTo(layers);
  L.marker(center,{icon:ic('<div class="search-area-pin"><span>⌖</span><b>Vùng tìm kiếm ước lượng<br>'+count+' tin chưa có tọa độ · không phải vị trí căn</b></div>'),interactive:false,zIndexOffset:-100}).addTo(layers);
  return {circle,radius};
}
function isLegalIntent(q){const s=normalizeIntent(q);return /\b(chinh sach|luat|phap luat|nghi dinh|thong tu|dieu\s+\d+|khoan|phap ly|hop dong|sang ten|so do|so hong|quy hoach|quy dinh|thu tuc|thue phi|quyen loi|ho tro|uu dai)\b/.test(s)}
function isExplicitHousingSearch(q){const s=normalizeIntent(q);return /\b(tim|kiem|goi y|de xuat)\s+(?:giup\s+)?(?:(?:vai|mot so|cac)\s+)?(?:nha|can|can ho|bat dong san)\b/.test(s)}
function isHousingStart(q){const s=normalizeIntent(q);return /\b(hoi tim nha|tim nha(?: phu hop)?|tim(?:\s+(?:vai|mot so|cac))?\s+(?:nha|can ho|can)|goi y nha|goi y can ho)\b/.test(s)||(/\b(nha|can ho|bat dong san)\b/.test(s)&&/\b(binh tan|quan|huyen|phuong|tinh|thanh pho|ha noi|da nang|can tho|hai phong|dong nai|binh duong|long an|hem|phong ngu|pn|ty|ti|trieu)\b/.test(s))}
function extractHousingArea(q){
  const original=q.trim().replace(/[?!.,;]+$/u,'');
  const clean=value=>value.replace(/\s+(?:thì sao|thi sao|thế nào|the nao|có không|co khong|có nhà không|co nha khong|được không|duoc khong|nhé|nhe|nhỉ|nhi|ạ)(?:\s.*)?$/iu,'').replace(/\s+(?:giá|gia|ngân sách|ngan sach|dưới|duoi|trên|tren|tầm|tam|khoảng|khoang|ưu tiên|uu tien|cần|can|có|co|gần|gan|với|voi|(?:\d{1,2}\s*)?(?:phòng\s*ngủ|pn))(?:\s.*)?$/iu,'').trim();
  const normalized=normalizeIntent(original);
  if(/^(?:doi khu vuc|thu khu vuc khac|doi ngan sach|thu lai tim nha)$/.test(normalized))return null;
  const explicit=original.match(/(?:^|\s)(khu vực|khu vuc|thị trấn|thi tran|thị xã|thi xa|quận|quan|huyện|huyen|phường|phuong|xã|xa|tỉnh|tinh|thành phố|thanh pho|tp\.?|ở|o|tại|tai)\s+(.+)/iu);
  if(explicit){
    const prefix=normalizeIntent(explicit[1]),area=clean(explicit[2]);
    if(!area)return null;
    const trimmedArea=area.replace(/[\s,;.!?]+$/g,'');
    return ['quan','huyen','phuong','xa','thi tran','thi xa','tinh','thanh pho'].includes(prefix)?explicit[1]+' '+trimmedArea:trimmedArea;
  }
  const place=original.match(/(?:^|\s)(Hồ Chí Minh|TP\.?\s*HCM|TPHCM|HCM|Sài Gòn|Hà Nội|Đà Nẵng|Cần Thơ|Hải Phòng|Đắk Lắk|Đắk Nông|Lâm Đồng|Bình Dương|Đồng Nai|Long An|Khánh Hòa|Quảng Ninh|Bình Thạnh|Bình Tân|Gò Vấp|Tân Bình|Tân Phú|Phú Nhuận|Thủ Đức)(?=$|[\s,])/iu);
  if(place){
    const tail=normalizeIntent(clean(original.slice(place.index).trim()));
    if(!isHousingStart(q)&&!state.housing?.active)return null;
    if(!isHousingStart(q)&&!/^(?:(?:vay|con|the)\s+)?(?:ho chi minh|tp\.?\s*hcm|tphcm|hcm|sai gon|ha noi|da nang|can tho|hai phong|dak lak|dak nong|lam dong|binh duong|dong nai|long an|khanh hoa|quang ninh|binh thanh|binh tan|go vap|tan binh|tan phu|phu nhuan|thu duc)$/.test(tail))return null;
    return clean(place[1]);
  }
  const named=original.replace(/^.*?(?:tìm|tim|kiếm|kiem)\s+(?:tin\s+)?(?:nhà|nha|căn hộ|can ho|căn|can)\s+/iu,'');
  if(named!==original){const area=clean(named);if(area&&!/^(?:gia|duoi|tren|tam|khoang|gan|phu hop|co|\d)/.test(normalizeIntent(area)))return area;}
  if(state.housing?.active&&['area','parent'].includes(state.housing.step)&&original.length>=2&&original.length<=120&&!/^(?:tim nha|hoi tim nha|khong|co|chua biet|doi khu vuc)$/.test(normalized)&&!housingBudget(q))return clean(original.replace(/^(?:vậy|còn|thế)\s+/iu,''));
  return null;
}
function housingRequirementsFromMessage(q,area){
  const remaining=q.replace(area||'','').replace(/^\s*(?:(?:vậy|vay|còn|con|thế|the)\s+)?(?:tìm|tim|kiếm|kiem)?\s*(?:(?:vài|vai|một\s+số|mot\s+so|các|cac)\s+)?(?:(?:tin\s+rao\s+)?(?:nhà|nha|căn\s*hộ|can\s*ho|căn|can))?\s*(?:tại|tai|ở|o)?\s*/iu,'').replace(/\s+(?:thì sao|thi sao|thế nào|the nao|có không|co khong)(?:\s.*)?$/iu,'').replace(/^[\s,;:.\-–—]+|[\s,;:.\-–—]+$/g,'').trim();
  return /^(?:thì sao|thi sao|thế nào|the nao)$/iu.test(remaining)?'':remaining;
}
function housingLocalArea(area){return /^(?:quan|huyen|phuong|xa|thi tran|thi xa|q\.|p\.)\s/.test(normalizeIntent(area||''))}
function housingParentArea(area){if(!area)return null;const labelled=[...area.matchAll(/(?:tỉnh|tinh|thành phố|thanh pho|tp\.)\s+([^,;]+)/giu)];if(labelled.length)return labelled.at(-1)[1].trim();const city=area.match(/(?:Hà Nội|Ha Noi|Hồ Chí Minh|Ho Chi Minh|TP\.?\s*HCM|TPHCM|Đà Nẵng|Da Nang|Hải Phòng|Hai Phong|Cần Thơ|Can Tho)\s*$/iu);if(city)return city[0].trim();const tail=area.split(',').at(-1).trim();return !housingLocalArea(tail)?tail:null}
function setChatPresentation(q){const s=normalizeIntent(q);const legalQuestion=isLegalIntent(q)&&!isExplicitHousingSearch(q);const housing=!legalQuestion&&isHousingStart(q);const studyPrompt=/\b(ccmg|chung chi|on thi|de thi|trac nghiem)\b/.test(s);const nearbyIntent=/\b(chi duong|duong toi|duong di|di bo|lai xe|tien ich quanh|tien ich xung quanh|tim them tien ich|gan nhat|truong hoc|truong cap|mam non|benh vien|cho gan|sieu thi|tttm)\b/.test(s);const parcelIntent=/\b(dia chinh|thua dat|so thua|thua \d+|to ban do|ranh dat|ranh thua)\b/.test(s)||(parcelOn&&/\b(ve tinh|tat lop|tat dia chinh)\b/.test(s));const legalReference=legalQuestion&&!parcelIntent;const followUp=!legalQuestion&&state.searched&&/\b(can|tien ich|truong hoc|truong cap|mam non|cho|benh vien|duong toi|duong di|gia|re|so sanh|quay lai|di bo|khoang cach|gan nhat)\b/.test(s);const nonStudyContext=housing||legalQuestion||nearbyIntent||followUp||projectFaqQuestion(q);const study=studyPrompt||isStudyExit(q)||(Boolean(activeLearningSession)&&!nonStudyContext);const awaitingArea=!legalQuestion&&((state.housing?.active&&state.housing.step==='area')||(isHousingStart(q)&&!extractHousingArea(q)));const refining=!legalQuestion&&state.housing?.active&&state.housing.step==='preferences';const mapMode=parcelIntent||(!study&&!legalReference&&!projectFaqQuestion(q)&&!awaitingArea&&(housing||followUp||refining));chatPresentation=study&&!isStudyExit(q)?'study':'compact';$('dock').classList.toggle('study-mode',chatPresentation==='study');$('stage').classList.toggle('chat-only',!mapMode);$('stage').classList.toggle('housing-mode',mapMode);if(mapMode&&innerWidth<=820&&$('upload-sidebar').classList.contains('open'))setUploadSidebar(false);requestAnimationFrame(()=>map.invalidateSize({pan:false}))}
function dockOn(q){if(q)setChatPresentation(q);$('hero').classList.add('hide');$('dock').classList.add('on')}
function live(t){if(t){$('dlive').style.display='';$('dliveT').textContent=t}else $('dlive').style.display='none'}

/* ---------- ghim căn ---------- */
const BLD='<svg viewBox="0 0 24 24"><path d="M4 21V6l7-3v18M11 21h9V9l-9-3M7 8h1M7 12h1M7 16h1M14 12h2M14 16h2"/></svg>';
const PINS={};
function shortName(t){t=String(t||'').replace(/_(Tt|Ct|Shop)$/i,'');return t.length>22?t.slice(0,21)+'…':t}
function pinKey(ll){return ll[0].toFixed(7)+','+ll[1].toFixed(7)}
function mapPoint(lat,lng){const point=[Number(lat),Number(lng)];return Number.isFinite(point[0])&&Number.isFinite(point[1])&&Math.abs(point[0])<=90&&Math.abs(point[1])<=180&&(point[0]!==0||point[1]!==0)?point:null}
function hasMapLocation(item){return Array.isArray(item?.ll)&&item.ll.length===2&&!!mapPoint(item.ll[0],item.ll[1])}
function hasPoiMarker(layer,poiId,listingKey){return layer.getLayers().some(m=>{const el=m.getElement?.()?.querySelector('.near-pt');return el?.dataset.poiId===String(poiId)&&el?.dataset.listingKey===listingKey})}
function drawPins(){layers.clearLayers();STREET_GEN++;STREET_DRAWN.clear();Object.keys(PINS).forEach(k=>delete PINS[k]);
  const groups=new Map();
  LIST.filter(hasMapLocation).forEach(l=>{const k=pinKey(l.ll);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(l)});
  groups.forEach(items=>{
    const co=items.find(l=>l.kind==='company'),webs=items.filter(l=>l.kind!=='company'),lead=co||webs[0],extra=co?webs.length:webs.length-1;
    const reference=lead.coordinates?.precision==='street',recommended=items.some(item=>LIST.indexOf(item)<3);
    const html='<div class="house-pin'+(reference?' reference-pin':'')+(recommended?' recommended-pin':'')+'" id="pin'+lead.id+'" title="'+escapeHtml(items.length>1?items.length+' căn cùng điểm tham chiếu':lead.t)+'"><svg viewBox="0 0 64 84" aria-hidden="true"><path fill="#dc2626" d="M32 0C14.3 0 0 14.3 0 32c0 23 32 52 32 52s32-29 32-52C64 14.3 49.7 0 32 0Z"/><circle cx="32" cy="31" r="14" fill="white"/></svg><span>'+(items.length>1?items.length+' căn · ':recommended?'Đề xuất · ':'')+escapeHtml(lead.price||'')+(reference?' · gần đúng':'')+'</span></div>';
    // Ring the pin: a tight circle for a house-level address, a wide dashed one for a street reference.
    if(!co){const ring=L.circle(lead.ll,{radius:reference?250:35,color:reference?'#f59e0b':'#dc2626',weight:reference?1.5:1,dashArray:reference?'5 5':null,fillColor:reference?'#f59e0b':'#dc2626',fillOpacity:reference?.08:.15,interactive:false}).addTo(layers);
      // No house number: replace the small ring with a circle around the whole road once it loads.
      if(reference)showStreetArea(lead,ring,items.length)}
    const m=L.marker(lead.ll,{icon:ic(html),zIndexOffset:co?400:0}).addTo(layers);
    if(items.length>1)m.bindPopup(()=>mapListingChoices(items,m),{maxWidth:300,maxHeight:280});
    else m.on('click',()=>pick(lead.id));
    items.forEach(it=>{it.pinLead=lead.id;PINS[it.id]=m});
  });
}
const STREET_AREAS=new Map(),STREET_DRAWN=new Set();
function streetAreaKey(l){return [l.coordinates?.display_name||'',l.address||''].join('|')+'@'+l.ll[0].toFixed(3)+','+l.ll[1].toFixed(3)}
function streetAreaUrl(l){const q=new URLSearchParams({lat:l.ll[0],lng:l.ll[1]});[l.coordinates?.display_name,l.address].filter(Boolean).forEach(t=>q.append('text',String(t).slice(0,300)));return '/api/v1/map/street-area?'+q}
function fetchStreetArea(l){const k=streetAreaKey(l);if(!STREET_AREAS.has(k))STREET_AREAS.set(k,fetch(streetAreaUrl(l),{headers:{Accept:'application/json'}}).then(r=>r.ok?r.json():null).catch(()=>null).then(d=>{if(!d)STREET_AREAS.delete(k);return d}));return STREET_AREAS.get(k)}
function showStreetArea(l,ring,count,tries=0){const gen=STREET_GEN;fetchStreetArea(l).then(d=>{if(gen!==STREET_GEN||!layers.hasLayer(ring))return;
  // Map servers were busy: keep the small ring and ask again a little later.
  if(d?.retry&&tries<2){STREET_AREAS.delete(streetAreaKey(l));setTimeout(()=>showStreetArea(l,ring,count,tries+1),15000);return}
  if(d?.area)drawStreetArea(d,ring,count)})}
var STREET_GEN=0;
function drawStreetArea(d,ring,count){const a=d.area,center=mapPoint(a.lat,a.lon);if(!center)return;layers.removeLayer(ring);
  const key=d.street+'@'+a.lat.toFixed(4)+','+a.lon.toFixed(4);if(STREET_DRAWN.has(key))return;STREET_DRAWN.add(key);
  L.circle(center,{radius:a.radius_m,color:'#f59e0b',weight:2,dashArray:'7 5',fillColor:'#f59e0b',fillOpacity:.07,interactive:false}).addTo(layers);
  (a.path||[]).forEach(line=>L.polyline(line,{color:'#f59e0b',weight:5,opacity:.55,interactive:false}).addTo(layers));
  const top=center;
  L.marker(top,{icon:ic('<div class="search-area-pin street-area-pin"><span>⌖</span><b>Đường '+escapeHtml(d.street||'')+'<br>'+(count>1?count+' tin':'Tin')+' chưa có số nhà · căn nằm đâu đó dọc tuyến đường này</b></div>'),interactive:false,zIndexOffset:-100}).addTo(layers)}
function mapListingChoices(items,marker){const panel=document.createElement('div');panel.className='map-listing-choices';const heading=document.createElement('b');heading.textContent=items.length+' căn tại điểm này';panel.append(heading);
  const choice=item=>{const button=document.createElement('button');button.type='button';button.dataset.listingId=item.id;const image=document.createElement('img');image.src=item.images[0];image.alt='';image.referrerPolicy='no-referrer';const copy=document.createElement('span');copy.textContent=(isFeatured(item)?'Đề xuất · ':'')+(item.price||'')+' · '+item.t;button.append(image,copy);button.onclick=()=>{marker.closePopup();pick(item.id)};return button};
  // Recommended units first; the rest wait behind "còn N căn khác" so the popup stays short.
  const ranked=[...items].sort((a,b)=>LIST.indexOf(a)-LIST.indexOf(b)),featured=ranked.filter(isFeatured),shown=featured.length?featured:ranked.slice(0,1),rest=ranked.slice(shown.length);
  shown.forEach(item=>panel.append(choice(item)));
  if(rest.length){const more=document.createElement('button');more.type='button';more.className='map-choices-more';more.textContent='Còn '+rest.length+' căn khác · Xem thêm';more.onclick=e=>{e?.stopPropagation?.();more.hidden=true;rest.forEach(item=>panel.append(choice(item)))};panel.append(more)}
  // Keep clicks inside the popup from reaching the map, which would close it.
  L.DomEvent?.disableClickPropagation(panel);
  return panel}
function dropListing(id){LIST=LIST.filter(item=>item.id!==id);if(state.focus===id)state.focus=null;if(state.ctx?.id===id){state.ctx=null;clearRoutes();nearLayer.clearLayers()}drawPins();rail();document.querySelectorAll('.selected-listing-detail').forEach(node=>node.remove());if(!LIST.length)toast('Ảnh căn không tải được nên đã bỏ tin và ghim khỏi bản đồ.')}
function selPin(id){const lead=LIST.find(l=>l.id===id)?.pinLead;LIST.forEach(l=>{const e=$('pin'+l.id);if(e)e.classList.toggle('sel',l.id===lead)});Object.values(PINS).forEach(m=>m.setZIndexOffset(0));if(PINS[id])PINS[id].setZIndexOffset(2000)}
function card(l){
  if(l.kind==='company')return companyCard(l);
  const source=escapeHtml(l.d||l.w||'Tavily Search'),title=escapeHtml(l.t),price=escapeHtml(l.price||'Giá chưa có trong trích đoạn');
  const url=safeListingUrl(l.url),images=propertyPhotos(l);
  if(!images.length)return '';
  const photo='<button type="button" class="photo-open" onclick="openListingPhotos('+l.id+',0)" aria-label="Xem '+images.length+' ảnh căn nhà"><img class="detail-photo" src="'+escapeHtml(images[0])+'" alt="Ảnh căn nhà '+title+'" loading="lazy" referrerpolicy="no-referrer"><span class="photo-count">Xem '+images.length+' ảnh ⤢</span></button>';
  const gallery='';
  const features=[l.propertyType,l.areaSqm?`${l.areaSqm} m²`:null,l.bedrooms?`${l.bedrooms} phòng ngủ`:null,l.bathrooms?`${l.bathrooms} WC`:null].filter(Boolean).map(escapeHtml);
  const nearBlock=l.ll?'<div class="near" id="near-'+nearKey(l)+'"><div class="co-web-h">Tiện ích quanh '+(l.coordinates?.precision==='street'?'điểm tham chiếu':'vị trí căn')+' <small>(chim bay)</small></div><div class="near-load">Đang tải dữ liệu OpenStreetMap…</div></div>':'<p class="near-tip">Chưa có tọa độ căn để xem tiện ích.</p>';
  const address=l.address||l.coordinates?.display_name;
  const place=address?'<div class="property-address">⌖ '+escapeHtml(address)+'</div>':'';
  if(l.kind==='unit')return unitCard(l,photo,price,title,features,nearBlock);
  const location=escapeHtml(l.coordinates?.precision==='address'?'Tọa độ theo địa chỉ tin':l.coordinates?.precision==='street'?'Ghim tham chiếu trên đường; chưa xác định số nhà. Khoảng cách tiện ích gần đúng.':'Chưa đủ vị trí để ghim');
  return '<div class="ph'+(images.length?' has-photo':'')+'">'+photo+'<span class="pr">'+price+'</span><button class="cl" onclick="hideHov()" aria-label="Đóng chi tiết">✕</button></div>'+gallery+
  '<div class="pb web-pb"><div class="web-head"><span class="wav">'+escapeHtml(source.charAt(0).toUpperCase())+'</span><span>TIN TRÊN WEB · <b>'+source+'</b></span><i>'+(l.saved?'đã lưu · ':'')+'chưa xác minh</i></div><h3>'+(url?'<a class="src-title" href="'+escapeHtml(url)+'" target="_blank" rel="noopener noreferrer">'+title+' ↗</a>':title)+'</h3>'+place+
  '<div class="specs">'+features.map(item=>'<span>'+item+'</span>').join('')+'<span>'+location+'</span></div>'+listingDescription(l.why)+listingEvidence(l)+
  '<div class="acts"><button class="btn sec" type="button" onclick="openListingPhotos('+l.id+',0)">Xem ảnh</button>'+(url?'<a class="btn web-open" href="'+escapeHtml(url)+'" target="_blank" rel="noopener noreferrer">Tin gốc ↗</a>':'')+'</div>'+nearBlock+'</div>'}
function unitCard(l,photo,price,title,features,nearBlock){const u=l.unit,extra=[u.directions?.length?'Hướng '+u.directions.join(', '):null,Number.isFinite(u.floor)?'Tầng '+u.floor:null,u.early_price?'TT sớm '+money(u.early_price):null,u.status].filter(Boolean).map(escapeHtml);
  return '<div class="ph has-photo">'+photo+'<span class="pr">'+price+'</span><button class="cl" onclick="hideHov()" aria-label="Đóng chi tiết">✕</button></div>'+
  '<div class="pb web-pb"><div class="web-head"><span class="wav co">K</span><span>KHO CÔNG TY · <b>'+escapeHtml(u.project.name)+'</b></span><i>phiếu thông tin căn</i></div><h3>'+title+'</h3>'+
  '<div class="specs">'+[...features,...extra].map(item=>'<span>'+item+'</span>').join('')+'<span>'+(hasMapLocation(l)?'Ghim theo vị trí dự án':'Dự án chưa có tọa độ')+'</span></div>'+
  '<div class="acts"><button class="btn sec" type="button" onclick="openListingPhotos('+l.id+',0)">Xem phiếu căn</button></div>'+nearBlock+'</div>'}
function unitItem(u,i,projects){const p=projects.get(u.project.id),area=u.area_net??u.area_gross??u.land_area;
  return {id:i+1,kind:'unit',unit:u,ll:p?.location?mapPoint(p.location.lat,p.location.lng):null,coordinates:null,price:u.list_price?money(u.list_price):'Giá liên hệ',priceVnd:u.list_price,
    title:u.code+' · '+u.project.name,t:u.code+' · '+u.project.name,d:'Kho công ty',w:'Kho công ty',url:null,why:'',areaSqm:area,bedrooms:u.bedrooms,propertyType:u.unit_type,images:[u.poster_url],matchScore:u.match_score,
    reasons:[...(u.match_reasons||[]),'Căn trong kho công ty','Có phiếu thông tin'],s:['Kho công ty',p?.location?'Vị trí dự án':'Chưa có tọa độ dự án']}}
function listingDescription(value){const text=cleanListingSnippet(value||'');if(!text)return '';const short=text.length>120?text.slice(0,117).trimEnd()+'…':text;return '<p class="listing-summary">'+escapeHtml(short)+'</p>'+(text.length>120?'<details class="listing-description"><summary>Xem mô tả</summary><p>'+escapeHtml(text)+'</p></details>':'')}
function listingEvidence(l){const e=l.locationEvidence;if(!e)return '';return '<details class="listing-description"><summary>Đối chiếu khu vực và nguồn tin</summary><p>Khu vực yêu cầu: '+escapeHtml(e.requested_area)+'.<br>'+ (e.source_field==='catalog_card'?'Danh mục nguồn và thẻ tin ghi: ':'Tin ghi: ')+escapeHtml(cleanListingSnippet(e.evidence_text,1200))+'<br>'+(l.fetchedAt?'Tra cứu lúc '+escapeHtml(new Date(l.fetchedAt).toLocaleString('vi-VN')):'')+(safeListingUrl(e.context_source_url)?'<br><a href="'+escapeHtml(safeListingUrl(e.context_source_url))+'" target="_blank" rel="noopener noreferrer">Mở danh mục nguồn ↗</a>':'')+'</p></details>'}
let photoViewer=null,photoItems=[],photoIndex=0,photoReturnFocus=null;
function openListingPhotos(id,index=0){const listing=LIST.find(item=>item.id===id);if(!listing)return;photoItems=listing.kind==='company'?coImages(listing):propertyPhotos(listing);if(!photoItems.length)return;
  if(!photoViewer){photoViewer=document.createElement('dialog');photoViewer.className='listing-photo-viewer';photoViewer.setAttribute('aria-label','Ảnh căn nhà');photoViewer.innerHTML='<div class="photo-toolbar"><span class="photo-position" aria-live="polite"></span><button type="button" class="photo-close" aria-label="Đóng ảnh">✕</button></div><div class="photo-canvas"><button type="button" class="photo-prev" aria-label="Ảnh trước">‹</button><img class="photo-full" referrerpolicy="no-referrer" alt=""><button type="button" class="photo-next" aria-label="Ảnh tiếp">›</button></div><p class="photo-status" role="status"></p>';
    $('dock').append(photoViewer);photoViewer.querySelector('.photo-close').onclick=()=>photoViewer.close();photoViewer.querySelector('.photo-prev').onclick=()=>changeListingPhoto(-1);photoViewer.querySelector('.photo-next').onclick=()=>changeListingPhoto(1);photoViewer.addEventListener('click',event=>{if(event.target===photoViewer)photoViewer.close()});photoViewer.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();photoViewer.close()}if(event.key==='ArrowLeft'){event.preventDefault();changeListingPhoto(-1)}if(event.key==='ArrowRight'){event.preventDefault();changeListingPhoto(1)}});photoViewer.addEventListener('close',()=>photoReturnFocus?.focus());photoViewer.querySelector('.photo-full').onerror=()=>{photoViewer.querySelector('.photo-status').textContent='Ảnh này không tải được. Hãy chuyển sang ảnh tiếp theo.'};
  }
  photoReturnFocus=document.activeElement;photoIndex=Math.max(0,Math.min(index,photoItems.length-1));renderListingPhoto();if(!photoViewer.open){photoViewer.show();photoViewer.querySelector('.photo-close').focus()}
}
function changeListingPhoto(step){photoIndex=(photoIndex+step+photoItems.length)%photoItems.length;renderListingPhoto()}
function renderListingPhoto(){const image=photoViewer.querySelector('.photo-full');image.src=photoItems[photoIndex];image.alt='Ảnh căn nhà '+(photoIndex+1)+' / '+photoItems.length;photoViewer.querySelector('.photo-position').textContent='Ảnh '+(photoIndex+1)+' / '+photoItems.length;photoViewer.querySelector('.photo-status').textContent='';photoViewer.querySelectorAll('.photo-prev,.photo-next').forEach(button=>button.hidden=photoItems.length<2)}
function money(v){if(!Number.isFinite(v))return '—';return v>=1e9?(v/1e9).toLocaleString('vi-VN',{maximumFractionDigits:2})+' tỷ':(v/1e6).toLocaleString('vi-VN',{maximumFractionDigits:0})+' tr'}
const DEFAULT_PROJECT_IMG='/ui/img/project-default.jpg';
function coImages(l){return (l.images||[]).filter(u=>typeof u==='string'&&u.startsWith('/api/v1/media/'))}
function companyCard(l){
  const st=l.stats,types=Object.entries(st.by_type||{}).slice(0,5).map(([k,v])=>'<span>'+escapeHtml(k)+': '+v+'</span>').join('');
  const rows=(l.units||[]).slice(0,6).map(u=>'<tr><td>'+escapeHtml(u.code)+'</td><td>'+escapeHtml(u.unit_type)+'</td><td>'+escapeHtml(String(u.area_net??u.area_gross??u.land_area??'—'))+' m²</td><td>'+escapeHtml(u.directions.join(', '))+'</td><td>'+money(u.list_price)+'</td></tr>').join('');
  const table=rows?'<table class="co-units"><tr><th>Mã căn</th><th>Loại</th><th>DT</th><th>Hướng</th><th>Giá</th></tr>'+rows+'</table>':'';
  const maps=safeListingUrl(l.url),site=safeListingUrl(l.website||'');
  const onWeb=(l.webListings||[]).slice(0,5).map(w=>{const u=safeListingUrl(w.url);return u?'<a class="co-web" href="'+escapeHtml(u)+'" target="_blank" rel="noopener noreferrer"><b>'+escapeHtml(w.price_vnd?money(w.price_vnd):'—')+'</b><span>'+escapeHtml(w.title)+'</span><small>'+escapeHtml(w.domain)+' ↗</small></a>':''}).join('');
  const nearBlock=l.ll?'<div class="near" id="near-'+nearKey(l)+'"><div class="co-web-h">Tiện ích gần nhất <small>(chim bay)</small></div><div class="near-load">Đang tải…</div></div>':'';
  const webBlock=onWeb?'<div class="co-web-h">Đang rao bán trên web · '+l.webListings.length+'</div>'+onWeb:'';
  const imgs=coImages(l);if(!imgs.length)return '';const cover=imgs[0];
  const thumbs=imgs.length>1?'<div class="property-gallery">'+imgs.slice(1,8).map(u=>'<a href="'+escapeHtml(u)+'" target="_blank" rel="noopener"><img src="'+escapeHtml(u)+'" alt="" loading="lazy"></a>').join('')+'</div>':'';
  return '<div class="ph has-photo co-ph"><img class="detail-photo" src="'+escapeHtml(cover)+'" alt="Ảnh dự án '+escapeHtml(l.t)+'" loading="lazy"><span class="co-ph-tag">'+(imgs.length?'Ảnh sale chụp · '+imgs.length:'Ảnh minh họa')+'</span><span class="pr">'+escapeHtml(l.price)+'</span><button class="cl" onclick="hideHov()" aria-label="Đóng chi tiết">✕</button></div>'+thumbs+
  '<div class="pb">'+(!hasMapLocation(l)?'<p>Chưa có tọa độ chính xác; xem địa chỉ trong tin gốc.</p>':'')+'<div class="meta">KHO CÔNG TY<i class="u">'+escapeHtml(l.s[1])+'</i></div><h3>'+escapeHtml(l.t)+'</h3>'+
  '<div class="specs"><span>'+st.units+' căn khớp</span><span>Trung vị '+money(st.price_median)+'</span><span>'+escapeHtml(String(st.area_min??'—'))+'–'+escapeHtml(String(st.area_max??'—'))+' m²</span>'+types+'</div>'+table+webBlock+
  '<div class="acts">'+(maps?'<a class="btn pri" href="'+escapeHtml(maps)+'" target="_blank" rel="noopener noreferrer">Google Maps ↗</a>':'')+(site?'<a class="btn sec" href="'+escapeHtml(site)+'" target="_blank" rel="noopener noreferrer">Website ↗</a>':'')+'</div>'+nearBlock+'</div>'}
function safeListingUrl(value){try{const u=new URL(value);return ['https:','http:'].includes(u.protocol)?u.href:''}catch{return ''}}
function isMediaPath(value){return typeof value==='string'&&/^\/api\/v1\/media\/\d+$/.test(value)}
function safeImageUrl(value){if(isMediaPath(value))return value;try{const u=new URL(value);return u.protocol==='https:'?u.href:''}catch{return ''}}
function propertyPhotos(listing){return(listing.images||[]).map(safeImageUrl).filter(url=>{if(!url)return false;if(isMediaPath(url))return true;const path=new URL(url).pathname;return /\.(?:jpe?g|png|webp|avif)(?:$|\/)/i.test(path)&&!/(?:^|\/|[-_.])(?:twitter(?:[-_]image)?|og[-_]?image|social|share|logo|banner|favicon|default|image[-_]?thumbnail|placeholder|no[-_]?image|avatar|icon|badge|watermark)(?:[._/-]|$)/i.test(path)}).slice(0,8)}
function cleanListingSnippet(value,maxLength=440){return String(value||'').replace(/\\+([_*`#|])/g,'$1').replace(/<[^>]*>/g,' ').replace(/&(?:nbsp|amp|quot|lt|gt);/gi,' ').replace(/(?:^|\s)#{1,6}\s*/g,' ').replace(/(?:^|\s)[._-]+(?=\s|$)/g,' ').replace(/\*\*|__|```?|\|{2,}|(?:[_-]\s*){4,}|\s*#{2,}\s*/g,' ').replace(/[\r\n\t]+/g,' ').replace(/\s{2,}/g,' ').trim().slice(0,maxLength)}
function hasExactAddress(item){return item?.coordinates?.precision==='address'&&typeof item.address==='string'&&/^\s*(?:số\s*)?\d+[A-Za-z]?(?:\/\d+[A-Za-z]?)?(?:\s*[-–]\s*\d+[A-Za-z]?)?\s+(?:đường\s+)?[A-ZÀ-Ỵ][^,;|]{2,60}/i.test(item.address)}
function isUsablePhotoSize(width,height){return Math.max(width,height)>=500&&Math.min(width,height)>=300&&Math.max(width,height)/Math.min(width,height)<3}
function imageAvailable(url,timeout=5000){return new Promise(resolve=>{const image=new Image(),timer=setTimeout(()=>{image.src='';resolve(false)},timeout);image.onload=()=>{clearTimeout(timer);resolve(isUsablePhotoSize(image.naturalWidth,image.naturalHeight))};image.onerror=()=>{clearTimeout(timer);resolve(false)};image.referrerPolicy='no-referrer';image.src=url})}
async function hasLoadedPropertyPhoto(item){const photos=propertyPhotos(item),checks=await Promise.all(photos.map(url=>imageAvailable(url)));item.images=photos.filter((_,index)=>checks[index]);return item.images.length>0}
function placeHov(ll){const p=map.latLngToContainerPoint(ll),st=$('stage'),h=$('hov');
  const W=st.clientWidth,Hh=st.clientHeight,w=h.offsetWidth||360,hh=h.offsetHeight||400;let x=p.x+24,y=p.y-150;
  if(x+w>W-10)x=p.x-w-16;x=Math.max(10,Math.min(x,W-w-10));if(y<60)y=60;if(y+hh>Hh-12)y=Math.max(60,Hh-hh-12);h.style.left=x+'px';h.style.top=y+'px'}
function showHov(l){const h=$('hov');state.hovLL=l.ll||null;h.innerHTML=card(l);h.classList.toggle('has-details',true);h.classList.remove('on');void h.offsetWidth;h.classList.add('on');h.querySelectorAll('.detail-photo').forEach(img=>img.addEventListener('error',()=>{dropListing(l.id);hideHov()}));h.querySelectorAll('.property-gallery img').forEach(img=>img.addEventListener('error',()=>img.closest('a')?.remove()));if(l.ll)loadNear(l);if(l.ll)placeHov(l.ll);else{h.style.left='14px';h.style.top='64px'}}
function hideHov(){$('hov').classList.remove('on')}
const nearLayer=L.layerGroup().addTo(map);
const NEAR_IC={center:'TT',townhall:'UB',school:'TH',kindergarten:'MN',university:'ĐH',hospital:'BV',clinic:'YT',market:'CH',supermarket:'ST',park:'CV'};
const NEAR_COLOR={center:'#111111',townhall:'#111111',school:'#111111',kindergarten:'#111111',university:'#111111',hospital:'#111111',clinic:'#111111',market:'#111111',supermarket:'#111111',park:'#111111'};
const NEAR_CACHE={};
function nearKey(l){return l?.pid?'project-'+l.pid:l?.ll?'point-'+l.ll.map(x=>Number(x).toFixed(5)).join(','):'none'}
function dist(m){return m<1000?m+' m':(m/1000).toLocaleString('vi-VN',{maximumFractionDigits:1})+' km'}
async function apiJson(res){const text=await res.text();if(!text)return {};try{return JSON.parse(text)}catch{throw new Error(`Máy chủ trả HTTP ${res.status} nhưng phản hồi không phải JSON${text.trim()?`: ${text.trim().slice(0,120)}`:''}`)}}
async function nearbyData(l){if(!l?.ll)return null;const key=nearKey(l);if(NEAR_CACHE[key])return NEAR_CACHE[key];const url=l.pid?'/api/v1/projects/'+l.pid+'/nearby?per_category=3':'/api/v1/nearby?lat='+encodeURIComponent(l.ll[0])+'&lng='+encodeURIComponent(l.ll[1])+'&per_category=3';const request=fetch(url).then(async r=>{const d=await apiJson(r);if(!r.ok)throw new Error(d.detail?.message||d.detail||'HTTP '+r.status);return d}).catch(e=>{delete NEAR_CACHE[key];throw e});NEAR_CACHE[key]=request;return request}
function nearbyListMarkup(places){return '<div class="near-list">'+places.map(({category,item})=>{const photo=safeImageUrl(item.image_url),icon=NEAR_IC[category]||'•';return '<button type="button" class="near-row" title="Chỉ đường tới '+escapeHtml(item.name)+'">'+(photo?'<img class="near-thumb" src="'+escapeHtml(photo)+'" alt="" loading="lazy" referrerpolicy="no-referrer">':'<span class="ni">'+icon+'</span>')+'<span class="nn"><b>'+escapeHtml(item.name)+'</b><small>'+escapeHtml(SHORT_LABEL[category]||category)+(item.address?' · '+escapeHtml(item.address):'')+'</small></span><span class="nd">'+dist(item.distance_m)+'</span></button>'}).join('')+'</div>'}
async function loadNear(l){const key=nearKey(l),box=$('near-'+key);if(!box)return;
  try{const d=await nearbyData(l);if($('near-'+key)!==box||state.focus!==l.id)return;
    if(state.focus===l.id&&nearKey(state.ctx)===key)showAmenIcons(l,d);
    if(!d.categories.length){box.querySelector('.near-load').textContent=d.note||'Chưa tìm thấy tiện ích trong bán kính '+dist(d.radius_m)+'.';return}
    const places=d.categories.flatMap(c=>c.items.slice(0,1).map(item=>({category:c.category,item})));
    box.querySelector('.near-load').outerHTML=nearbyListMarkup(places)+'<div class="near-acts"><button type="button" class="near-all">Hiện tất cả tiện ích</button><button type="button" class="near-clear">Xóa đường</button></div><div class="near-tip">Chọn một tiện ích để xem đường đi trên bản đồ.</div>';
    box.querySelectorAll('.near-row').forEach((b,index)=>b.onclick=()=>routeToPoi(l,places[index].category,places[index].item));
    box.querySelector('.near-all').onclick=()=>{state.ctx=l;ask('Hiện tất cả tiện ích quanh dự án')};
    box.querySelector('.near-clear').onclick=()=>{clearRoutes();nearLayer.clearLayers()};
  }catch(e){const x=box.querySelector('.near-load');if(x)x.textContent='Không tải được tiện ích: '+e.message}}
const SHORT_LABEL={townhall:'UBND',school:'Trường học',kindergarten:'Mầm non',university:'Đại học',hospital:'Bệnh viện',clinic:'Phòng khám',market:'Chợ',supermarket:'Siêu thị',park:'Công viên',center:'Trung tâm'};
const CAT_WORDS=[['kindergarten',/mầm non|nhà trẻ|mẫu giáo/],['university',/đại học|cao đẳng/],['school',/trường(?! đại học| cao đẳng| mầm non)/],['hospital',/bệnh viện/],['clinic',/trạm y tế|phòng khám|y tế/],['townhall',/ubnd|ủy ban|uỷ ban|hành chính/],['market',/chợ/],['supermarket',/siêu thị|tttm|trung tâm thương mại|aeon|lotte|mall|emart|coop ?mart|go!/],['park',/công viên/],['center',/trung tâm(?! thương mại)|quận 1|bến thành|hồ gươm|hoàn kiếm/]];
const NEAR_RX=/trung tâm|quận 1|bến thành|trường|mầm non|nhà trẻ|đại học|cao đẳng|bệnh viện|trạm y tế|phòng khám|ubnd|ủy ban|uỷ ban|chợ|siêu thị|tttm|trung tâm thương mại|công viên|tiện ích|chỉ đường|đường đi|bao xa/;
function catsOf(s){return CAT_WORDS.filter(([,rx])=>rx.test(s)).map(([c])=>c)}
function catOf(s){const hit=CAT_WORDS.find(([,rx])=>rx.test(s));return hit?hit[0]:null}
function namedPoiIndex(items,query){const q=normalizeIntent(query);return items.findIndex(item=>{const name=normalizeIntent(item.name||'');return name.length>=5&&q.includes(name)})}
function ctxProject(){const f=LIST.find(x=>x.id===state.focus&&x.kind==='company'&&hasMapLocation(x)&&x.pid);return state.ctx||f||LIST.find(x=>x.kind==='company'&&hasMapLocation(x)&&x.pid)||null}
function ctxListing(){const selected=LIST.find(x=>x.id===state.focus);if(selected)return hasMapLocation(selected)?selected:null;return hasMapLocation(state.ctx)?state.ctx:null}
function routeUrl(l,target,mode){const p=new URLSearchParams({mode});if(l.pid){if(target==='center')p.set('to','center');else p.set('poi_id',target);return '/api/v1/projects/'+l.pid+'/route?'+p.toString()}p.set('lat',l.ll[0]);p.set('lng',l.ll[1]);if(target==='center')p.set('to','center');else p.set('poi_id',target);return '/api/v1/nearby/route?'+p.toString()}
function lbl(c){return c==='townhall'?'UBND':c==='center'?'trung tâm':(SHORT_LABEL[c]||c).toLowerCase()}
function nearbyPlaceCard(item,category,detail=''){
  const title=escapeHtml(item?.name||'Địa điểm gần đây');
  const photo=safeImageUrl(item?.image_url);
  const image=photo?'<img class="poi-photo" src="'+escapeHtml(photo)+'" alt="'+title+'" loading="lazy" referrerpolicy="no-referrer" hidden>':'';
  return '<article class="near-chat-card" style="--near-color:#111"><div class="near-photo">'+image+'<div class="near-chat-fallback"><span>'+escapeHtml(NEAR_IC[category]||'•')+'</span><small>Chưa có ảnh</small></div></div><div class="near-chat-copy"><small>'+escapeHtml(SHORT_LABEL[category]||category||'Địa điểm')+'</small><b>'+title+'</b><span>'+escapeHtml(detail|| (item?.distance_m!=null?dist(item.distance_m):''))+'</span>'+(item?.address?'<small class="near-chat-address">'+escapeHtml(item.address)+'</small>':'')+(photo?'<a class="poi-photo-source" href="'+escapeHtml(photo)+'" target="_blank" rel="noopener noreferrer">Nguồn ảnh ↗</a>':'')+'</div></article>';
}
function nearbyPlaceCards(items){return '<div class="near-chat-grid">'+items.join('')+'</div>'}
function fitPad(){const d=$('dock'),housing=$('stage').classList.contains('housing-mode');if(housing){const rail=$('rail').classList.contains('on');return {paddingTopLeft:[28,76],paddingBottomRight:[28,rail?170:48]}}const open=d.classList.contains('on')&&!d.classList.contains('min')&&innerWidth>820,h=$('hov').classList.contains('on')&&innerWidth>820;return {paddingTopLeft:[open?Math.min(d.offsetWidth+50,map.getSize().x*.45):64,80],paddingBottomRight:[h?430:64,railPadding()]}}
function railPadding(){return $('rail').classList.contains('on')?170:48}
function mins(sec){const m=Math.round(sec/60);return m<1?'dưới 1 phút':m+' phút'}
const routeLayer=L.layerGroup().addTo(map);
function animateLine(path,opts,g){const line=L.polyline([path[0]],opts).addTo(g);const n=path.length,steps=Math.min(40,n);let i=0;
  const tick=()=>{i++;line.setLatLngs(path.slice(0,Math.max(2,Math.round(n*i/steps))));if(i<steps)requestAnimationFrame(tick)};requestAnimationFrame(tick);return line}
const ROUTES=new Map(),ROUTE_COLS=['#111111'];let routePid=null;
function clearRoutes(){ROUTES.clear();routeLayer.clearLayers();routePid=null}
function routeKey(d){return d.poi.category==='center'?'center':'p'+d.poi.id}
function drawRoute(d){clearRoutes();drawRoutes([d])}
function drawRoutes(list){if(!list.length)return;if(routePid!==list[0].project.id){clearRoutes();routePid=list[0].project.id}
  list.forEach(d=>{const k=routeKey(d),old=ROUTES.get(k);if(old)routeLayer.removeLayer(old.g);
    const used=new Set([...ROUTES.values()].filter(e=>e!==old).map(e=>e.col));const col=old?old.col:(ROUTE_COLS.find(c=>!used.has(c))||ROUTE_COLS[ROUTES.size%ROUTE_COLS.length]);
    const g=L.layerGroup().addTo(routeLayer);ROUTES.delete(k);ROUTES.set(k,{d,col,g,pts:drawOne(d,col,g)})});
  const all=[...ROUTES.values()].flatMap(e=>e.pts);map.flyToBounds(L.latLngBounds(all),{...fitPad(),maxZoom:17,duration:.9})}
function routeSummary(){if(ROUTES.size<2)return '';return '<br><br>Đang hiện '+ROUTES.size+' tuyến trên bản đồ:<br>'+[...ROUTES.values()].map(({d,col})=>'<span style="color:'+col+'">━</span> '+(NEAR_IC[d.poi.category]||'•')+' '+escapeHtml(shortName(d.poi.name))+': <b>'+dist(d.distance_m)+'</b> · '+mins(d.typical_s??d.duration_s)+(d.mode==='walk'?' đi bộ':'')).join('<br>')}
function drawOne(d,lineCol,g){const path=d.path,col='#111111',walk=d.mode==='walk';
  animateLine(path,{color:'#fff',weight:10,opacity:.95,lineCap:'round',lineJoin:'round'},g);
  animateLine(path,{color:lineCol,weight:6,opacity:1,lineCap:'round',lineJoin:'round',dashArray:walk?'1 10':null,className:'route-main'},g);
  const listingKey=nearKey(state.ctx),destVisible=hasPoiMarker(nearLayer,d.poi.id,listingKey);
  if(!destVisible)L.marker([d.poi.lat,d.poi.lng],{icon:ic('<div class="near-pt dest" title="'+escapeHtml(d.poi.name)+'" data-poi-id="'+escapeHtml(d.poi.id)+'" data-listing-key="'+escapeHtml(listingKey)+'" style="--c:'+col+'"><span>'+(NEAR_IC[d.poi.category]||'•')+'</span></div>'),zIndexOffset:600}).addTo(g);
  const mid=path[Math.floor(path.length/2)];
  L.marker(mid,{icon:ic('<div class="route-tag" style="border-color:#111">'+(walk?'ĐI BỘ':'DI CHUYỂN')+' <b>'+mins(d.typical_s??d.duration_s)+'</b> · '+dist(d.distance_m)+'</div>'),zIndexOffset:700}).addTo(g);
  const ends=[[d.project.lat,d.project.lng],[d.poi.lat,d.poi.lng]];
  L.polyline([ends[0],path[0]],{color:'#111111',weight:4,dashArray:'2 6',opacity:.95}).addTo(g);
  L.polyline([path[path.length-1],ends[1]],{color:'#111111',weight:4,dashArray:'2 6',opacity:.95}).addTo(g);
  return path.concat(ends)}
function showAmenIcons(l,d){if(d&&d.categories.length)drawNear(l,d.categories,false,true,false)}
async function sNearby(r){const l=ctxListing();const s=lastQuestion.toLowerCase();
  if(!l){await ai('Anh/chị chọn một dự án trên bản đồ trước, em sẽ chỉ đường tới trường, bệnh viện, UBND… quanh đó nhé.',r);return}
  if(!l.ll){await ai(`Tin <b>${escapeHtml(l.t)}</b> chưa có tọa độ đủ tin cậy để tìm tiện ích.`,r);return}
  const key=nearKey(l),pend=state.pendingPoi&&state.pendingPoi.key===key?state.pendingPoi:null;state.pendingPoi=null;
  let cat=pend?pend.cat:catOf(s),mode=/đi bộ/.test(s)?'walk':(/lái xe|xe máy|ô tô|oto/.test(s)?'drive':null);
  if(!cat&&state.lastRoute&&(mode||/khác|tiếp|thứ 2|nữa/.test(s)))cat=state.lastRoute.cat;
  const many=pend?[]:catsOf(s);if(many.length>1)return sMultiRoute(r,l,many,mode||'drive');
  if(!cat)return sNearbyAll(r);
  if(!mode)mode=state.lastRoute&&state.lastRoute.cat===cat?state.lastRoute.mode:'drive';
  let d;try{d=await nearbyData(l)}catch(e){await ai('Không tải được dữ liệu tiện ích: '+escapeHtml(e.message),r);return}
  if(cat==='center')return sCenter(r,l,mode);
  const c=d.categories.find(x=>x.category===cat);
  if(!c){await ai(`Trong bán kính ${dist(d.radius_m)} quanh <b>${escapeHtml(l.t)}</b> em chưa thấy ${escapeHtml(lbl(cat))} trên dữ liệu OpenStreetMap.`,r);chips(nearChips(d,cat));return}
  const named=pend?-1:namedPoiIndex(c.items,lastQuestion);
  let idx=0;if(pend)idx=Math.min(pend.idx,c.items.length-1);else if(named>=0)idx=named;else if(state.lastRoute&&state.lastRoute.cat===cat&&state.lastRoute.pid===key&&/khác|tiếp|thứ 2|nữa/.test(s))idx=(state.lastRoute.idx+1)%c.items.length;
  else if(state.lastRoute&&state.lastRoute.cat===cat&&state.lastRoute.pid===key&&mode!==state.lastRoute.mode)idx=state.lastRoute.idx;
  const poi=c.items[idx];live('đang tìm đường');
  try{const res=await fetch(routeUrl(l,poi.id,mode));const rd=await apiJson(res);if(!res.ok)throw new Error(rd.detail?.message||rd.error?.message||'HTTP '+res.status);if(!alive(r))return;
    state.lastRoute={pid:key,cat,idx,mode};drawRoute(rd);
    const how=mode==='walk'?'đi bộ':'xe máy/ô tô';
    await ai(`Từ <b>${escapeHtml(l.t)}</b> tới:<br>${nearbyPlaceCards([nearbyPlaceCard({...poi,distance_m:rd.distance_m},cat,`${dist(rd.distance_m)} đường đi · ${mins(rd.typical_s??rd.duration_s)} ${how}${l.coordinates?.precision==='street'?' · từ điểm tham chiếu gần đúng':''}`)])}${routeSummary()}`,r);
    chips([mode==='walk'?'Lái xe thì sao?':'Đi bộ thì sao?',...(c.items.length>1?[(SHORT_LABEL[cat]||'Chỗ')+' khác gần đó']:[]),...nearChips(d,cat).slice(0,2),...(ROUTES.size>1?['Xóa các đường']:[]),'Hiện tất cả tiện ích'])}
  catch(e){if(alive(r))await ai('Chưa chỉ đường được: '+escapeHtml(e.message),r)}finally{live(null)}}
async function sCenter(r,l,mode){live('đang tìm đường');
  try{const res=await fetch(routeUrl(l,'center',mode));const rd=await apiJson(res);if(!res.ok)throw new Error(rd.detail?.message||rd.error?.message||'HTTP '+res.status);if(!alive(r))return;
    state.lastRoute={pid:nearKey(l),cat:'center',idx:0,mode};drawRoute(rd);const how=mode==='walk'?'đi bộ':'xe máy/ô tô';
    await ai(`Từ <b>${escapeHtml(l.t)}</b> tới <b>${escapeHtml(rd.poi.name)}</b>: <b>${dist(rd.distance_m)}</b> đường đi, khoảng <b>${mins(rd.typical_s??rd.duration_s)}</b> ${how} (đường chim bay ${dist(rd.straight_m)}).${routeSummary()}`,r);
    chips([mode==='walk'?'Lái xe thì sao?':'Đi bộ thì sao?','Đường tới trường và UBND','Đường tới bệnh viện',...(ROUTES.size>1?['Xóa các đường']:[]),'Hiện tất cả tiện ích'])}
  catch(e){if(alive(r))await ai('Chưa chỉ đường được: '+escapeHtml(e.message),r)}finally{live(null)}}
async function sMultiRoute(r,l,cats,mode){let d;try{d=await nearbyData(l)}catch(e){await ai('Không tải được dữ liệu tiện ích: '+escapeHtml(e.message),r);return}
  const have=cats.filter(c=>c==='center'||d.categories.some(x=>x.category===c)),miss=cats.filter(c=>!have.includes(c));
  if(!have.length){await ai(`Quanh <b>${escapeHtml(l.t)}</b> em chưa thấy ${cats.map(lbl).join(', ')} trên dữ liệu bản đồ.`,r);return}
  live('đang tìm đường');
  const res=await Promise.all(have.map(async c=>{const target=c==='center'?'center':d.categories.find(x=>x.category===c).items[0].id;try{const x=await fetch(routeUrl(l,target,mode));const j=await apiJson(x);return x.ok?j:null}catch{return null}}));
  live(null);if(!alive(r))return;const ok=res.filter(Boolean);
  if(!ok.length){await ai('Dịch vụ chỉ đường đang bận, anh/chị thử lại sau nhé.',r);return}
  state.lastRoute=null;clearRoutes();drawRoutes(ok);const how=mode==='walk'?'đi bộ':'xe máy/ô tô';
  const cards=ok.map(x=>{const item=d.categories.find(c=>c.category===x.poi.category)?.items.find(p=>p.id===x.poi.id)||x.poi;return nearbyPlaceCard(item,x.poi.category,`${dist(x.distance_m)} · khoảng ${mins(x.typical_s??x.duration_s)} ${how}`)});
  await ai(`Từ <b>${escapeHtml(l.t)}</b>:${nearbyPlaceCards(cards)}${miss.length?`<br>Chưa có dữ liệu ${miss.map(lbl).join(', ')} trong khu vực.`:''}${ROUTES.size>ok.length?routeSummary():''}`,r);
  chips([mode==='walk'?'Lái xe thì sao? (cả '+have.map(lbl).join(' và ')+')':'Đi bộ tới '+have.map(lbl).join(' và '),...nearChips(d,null).slice(0,2),'Hiện tất cả tiện ích'])}
function nearChips(d,except){const order=['hospital','school','townhall','supermarket','market','kindergarten','park','clinic','university'];return order.filter(c=>c!==except&&d.categories.some(x=>x.category===c)).slice(0,3).map(c=>'Đường tới '+lbl(c))}
async function sNearbyAll(r){const l=ctxListing();if(!l||!l.ll){await ai('Anh/chị hãy tìm nhà và chọn tin có vị trí trên bản đồ trước nhé.',r);return}
  let d;try{d=await nearbyData(l)}catch(e){await ai('Không tải được dữ liệu tiện ích: '+escapeHtml(e.message),r);return}
  if(!alive(r))return;drawNear(l,d.categories,true,true);
  const cards=d.categories.flatMap(c=>c.items.map(item=>nearbyPlaceCard(item,c.category,`Cách ${dist(item.distance_m)} · đường chim bay`)));
  await ai(`Quanh <b>${escapeHtml(l.t)}</b> ${l.coordinates?.precision==='street'?' (điểm tham chiếu trên đường, khoảng cách gần đúng)':''} · tối đa 3 tiện ích mỗi loại trong bán kính ${dist(d.radius_m)}:${nearbyPlaceCards(cards)}<br>Anh/chị muốn em chỉ đường tới đâu? Có thể bấm icon trên bản đồ hoặc nói “đường tới bệnh viện”.`,r);
  chips(nearChips(d,null).concat(['Đi bộ tới trường gần nhất']))}
async function suggestNearby(l){const r=++run;let d;try{d=await nearbyData(l)}catch{return}if(!alive(r)||!d.categories.length)return;
  const top=['hospital','school','townhall','supermarket'].map(c=>d.categories.find(x=>x.category===c)).filter(Boolean);
  const cards=top.map(c=>nearbyPlaceCard(c.items[0],c.category,`Cách ${dist(c.items[0].distance_m)}`));
  await ai(`<b>${escapeHtml(l.t)}</b> · ${escapeHtml(l.price)} · ${l.stats?.units??''} căn khớp.<br>Tiện ích gần đây:${nearbyPlaceCards(cards)}<br>Anh/chị muốn em chỉ đường tới đâu?`,r);
  chips(nearChips(d,null).concat(['Hiện tất cả tiện ích']))}
async function routeToPoi(l,cat,it){const d=await nearbyData(l);const c=d.categories.find(x=>x.category===cat);const idx=Math.max(0,c.items.findIndex(x=>x.id===it.id));state.pendingPoi={key:nearKey(l),cat,idx};ask('Chỉ đường tới '+it.name)}
function pick(id){stopTour();focus(id);const l=LIST.find(x=>x.id===id);if(hasMapLocation(l)&&l.kind==='company'&&$('dock').classList.contains('on'))setTimeout(()=>{if(state.focus===id)suggestNearby(l)},1150)}
function drawNear(l,cats,all,iconsOnly,noFit){nearLayer.clearLayers();const from=l.ll,pts=[from];
  cats.forEach(c=>(all?c.items:c.items.slice(0,1)).forEach((it,i)=>{const to=[it.lat,it.lng],col=NEAR_COLOR[c.category]||'#93C5FD';pts.push(to);
    if(!iconsOnly)L.polyline([from,to],{color:col,weight:i?2:3,opacity:i?.55:.95,dashArray:'7 7',className:'near-line'}).addTo(nearLayer);
    const routeAlreadyShowsPoi=[...ROUTES.values()].some(({g})=>g.getLayers().some(m=>{const el=m.getElement?.()?.querySelector('.near-pt');return el?.dataset.poiId===String(it.id)&&el?.dataset.listingKey===nearKey(l)}));
    if(!routeAlreadyShowsPoi)L.marker(to,{icon:ic('<div class="near-pt" title="'+escapeHtml(dist(it.distance_m)+' · '+it.name)+'" data-poi-id="'+escapeHtml(it.id)+'" data-listing-key="'+escapeHtml(nearKey(l))+'" style="--c:'+col+'"><span>'+(NEAR_IC[c.category]||'•')+'</span></div>'),zIndexOffset:300}).on('click',()=>{state.ctx=l;routeToPoi(l,c.category,it)}).addTo(nearLayer)}));
  if(pts.length>1&&!noFit)map.flyToBounds(L.latLngBounds(pts),{...fitPad(),maxZoom:16,duration:.9})}
map.on('move zoom',()=>{if($('hov').classList.contains('on')&&state.hovLL)placeHov(state.hovLL)});
function showListingDetail(l,replace=true){if(replace)document.querySelectorAll('.selected-listing-detail').forEach(node=>node.remove());const detail=document.createElement('article');detail.className='da selected-listing-detail';detail.innerHTML=card(l);$('dm').append(detail);const close=detail.querySelector('.cl');if(close)close.onclick=()=>detail.remove();detail.querySelectorAll('.detail-photo').forEach(img=>img.addEventListener('error',()=>dropListing(l.id)));detail.querySelectorAll('.property-gallery img').forEach(img=>img.addEventListener('error',()=>img.closest('a')?.remove()));if(l.ll)loadNear(l);requestAnimationFrame(()=>{const dm=$('dm');dm.scrollTop+=detail.getBoundingClientRect().top-dm.getBoundingClientRect().top})}
function focus(id,zoom=14.8){const l=LIST.find(x=>x.id===id);if(!l)return;if(state.focus!==id){state.lastRoute=null;state.pendingPoi=null;clearRoutes();nearLayer.clearLayers()}state.ctx=l;state.focus=id;state.hovLL=hasMapLocation(l)?l.ll:null;selPin(id);
  document.querySelectorAll('.rc').forEach(c=>c.classList.toggle('sel',c.dataset.id==id));
  if(!hasMapLocation(l)){hideHov();showListingDetail(l);return}
  map.flyTo(l.ll,zoom,{duration:.7});hideHov();showListingDetail(l)}

/* ---------- dải kết quả ---------- */
let tab='web';
function rail(){
  const located=LIST.filter(hasMapLocation);
  $('rtabs').innerHTML='<span class="map-result-count">'+Math.min(FEATURED,LIST.length)+' đề xuất khớp nhất'+(LIST.length>FEATURED?' · '+(LIST.length-FEATURED)+' căn khác xem trên bản đồ':'')+'</span>';
  // Only the best matches get a card; the rest stay as pins (or in the "no location" list).
  $('cards').innerHTML=LIST.slice(0,FEATURED).map(l=>webRail(l,true)).join('');
  $('cards').querySelectorAll('.rimg img').forEach(img=>img.addEventListener('error',()=>{const fallback=document.createElement('span');fallback.className='rimg-empty';fallback.textContent='⌂';img.replaceWith(fallback)}));
  $('cards').onwheel=e=>{if(Math.abs(e.deltaY)>Math.abs(e.deltaX)){e.preventDefault();$('cards').scrollBy({left:e.deltaY*1.2,behavior:'smooth'})}};
  $('cards').querySelectorAll('.rc').forEach(c=>{c.onclick=()=>pick(Number(c.dataset.id));c.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();pick(Number(c.dataset.id))}}});renderUnlocated()
}
// The rail shows only the best few matches; every other located result is just a pin on the map.
const FEATURED=3;
function isFeatured(l){const i=LIST.indexOf(l);return i>-1&&i<FEATURED}
// Company units and web listings share one 0–100 fit score; on a tie the company unit (verified data) goes first.
function fitScore(l){return Number.isFinite(l.matchScore)?l.matchScore:-1}
// Among similar fits, recommend different buildings: at most one unit per project in the first places,
// as long as it scores within this many points of the best result.
const DIVERSE_WITHIN=15;
function projectKey(l){return l.kind==='unit'?'p'+l.unit?.project?.id:'w'+l.id}
function diversify(list,slots=FEATURED){const best=list.length?fitScore(list[0]):0,picked=[],seen=new Set();
  for(const l of list){if(picked.length>=slots)break;const k=projectKey(l);if(!seen.has(k)&&fitScore(l)>=best-DIVERSE_WITHIN){picked.push(l);seen.add(k)}}
  const rest=list.filter(l=>!picked.includes(l));return [...picked,...rest.slice(0,Math.max(0,slots-picked.length)),...rest.slice(Math.max(0,slots-picked.length))]}
function rankResults(units,web){return diversify([...units,...web].map((l,i)=>({l,i})).sort((a,b)=>(fitScore(b.l)-fitScore(a.l))||((a.l.kind==='unit'?0:1)-(b.l.kind==='unit'?0:1))||a.i-b.i).map(x=>x.l))}
function renderUnlocated(){document.querySelectorAll('.map-unlocated').forEach(node=>node.remove());const missing=LIST.filter(item=>!hasMapLocation(item));if(!missing.length)return;const panel=document.createElement('details');panel.className='map-unlocated';const heading=document.createElement('summary');heading.textContent=missing.length+' tin đúng khu vực · chưa có tọa độ';panel.append(heading);for(const item of missing){const button=document.createElement('button');button.type='button';button.textContent=item.t;button.onclick=()=>pick(item.id);panel.append(button)}$('stage').append(panel)}

/* ---------- AI tự lướt căn ---------- */
function dockMin(on){$('dock').classList.toggle('min',on);$('dmin').textContent=on?'▴':'▾'}
function stopTour(){state.tourOn=false;$('tour').classList.remove('on');live(null);if(state.autoMin){state.autoMin=false;dockMin(false)}}
async function tour(r){const ids=LIST.filter(hasMapLocation).map(l=>l.id);if(!ids.length){stopTour();return}state.tourOn=true;state.paused=false;$('tour').classList.add('on');if(!$('dock').classList.contains('min')){state.autoMin=true;dockMin(true)}live('đang chỉ trên bản đồ');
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
function webRail(l,best=true){const dom=String(l.d||'web'),photo=safeImageUrl(l.images?.[0]);
  return '<article class="rc web'+(best?' best':' more')+(state.focus==l.id?' sel':'')+'" role="button" tabindex="0" aria-label="Xem chi tiết '+escapeHtml(l.t)+'" data-id="'+l.id+'">'+(photo?'<div class="rimg"><img src="'+escapeHtml(photo)+'" alt="" loading="lazy" referrerpolicy="no-referrer"></div>':'')+
  '<div class="rb"><div class="wtop"><span class="wav'+(l.kind==='unit'?' co':'')+'">'+escapeHtml(dom.charAt(0).toUpperCase())+'</span><span class="wdom">'+escapeHtml(dom)+'</span>'+(l.saved?'<span class="saved-tag" title="Tin đã lưu từ lần tìm trước">Tin đã lưu</span>':'')+(l.parcel?'<span class="parcel-tag" title="Có sơ đồ thửa đọc từ ảnh sổ">Địa chính</span>':'')+'</div>'+
  (Number.isFinite(l.priceVnd)&&l.priceVnd>0?'<span class="p">'+escapeHtml(money(l.priceVnd))+'</span>':'<span class="p nop">Xem giá trên tin</span>')+'<b>'+escapeHtml(l.t)+'</b>'+
  (best&&l.reasons?.length?'<span class="rwhy">'+l.reasons.slice(0,2).map(escapeHtml).join(' · ')+'</span>':'')+
  '<span class="rsrc">'+(Number.isFinite(l.matchScore)?'<i class="rscore">Phù hợp '+l.matchScore+'%</i> · ':'')+(hasMapLocation(l)?'Xem trên bản đồ · Chi tiết':'Chưa có tọa độ · Chi tiết')+'</span></div></article>'}
function unlocatedListingCard(l){const image=safeImageUrl(l.images?.[0]),url=safeListingUrl(l.url),facts=[l.priceVnd?money(l.priceVnd):l.price,Number.isFinite(l.areaSqm)?`${l.areaSqm} m²`:null,Number.isFinite(l.bedrooms)?`${l.bedrooms} phòng ngủ`:null].filter(Boolean).join(' · '),stateLabel=l.criteriaMatch==='unverified'?'Chưa xác minh đủ tiêu chí':'Chưa xác định vị trí';return '<article class="unlocated-listing">'+(image?'<img src="'+escapeHtml(image)+'" alt="Ảnh tin '+escapeHtml(l.t)+'" loading="lazy" referrerpolicy="no-referrer">':'<div class="unlocated-placeholder">⌂</div>')+'<div class="unlocated-copy"><b>'+escapeHtml(l.t)+'</b><span>'+escapeHtml(facts||'Thông tin giá/diện tích chưa được trích xuất')+'</span><small>'+escapeHtml(l.d||'Nguồn web')+' · '+stateLabel+'</small>'+(url?'<a href="'+escapeHtml(url)+'" target="_blank" rel="noopener noreferrer">Mở tin gốc ↗</a>':'')+'</div></article>'}
function compactListingResult(l){const photos=propertyPhotos(l),facts=[l.priceVnd?money(l.priceVnd):l.price,l.areaSqm?l.areaSqm+' m²':null,l.bedrooms?l.bedrooms+' PN':null].filter(Boolean).join(' · ');return '<article class="listing-result"><button class="result-photo" type="button" onclick="openListingPhotos('+l.id+',0)" aria-label="Xem ảnh căn '+l.id+'"><img src="'+escapeHtml(photos[0])+'" alt="Ảnh căn nhà" loading="lazy" referrerpolicy="no-referrer"><span>'+photos.length+' ảnh ⤢</span></button><div class="result-copy"><b>'+escapeHtml(l.t)+'</b><strong>'+escapeHtml(facts)+'</strong><small>'+escapeHtml(l.d||'Nguồn web')+' · '+(l.coordinates?.precision==='street'?'Theo đường · gần đúng':hasMapLocation(l)?'Có vị trí':'Chưa có tọa độ căn')+'</small><button class="btn sec" type="button" onclick="pick('+l.id+')">Xem chi tiết</button></div></article>'}
function coRail(l){return '<article class="rc co'+(state.focus==l.id?' sel':'')+'" data-id="'+l.id+'"><div class="rimg"><img src="'+escapeHtml(coImages(l)[0]||'')+'" alt="" loading="lazy"></div><div class="rb"><div class="wtop"><span class="wav co">C</span><span class="wdom">Kho công ty</span><span class="wtag co">'+l.stats.units+' căn</span></div>'+
  '<span class="p">'+escapeHtml(l.price)+'</span><b>'+escapeHtml(l.t)+'</b><small>'+escapeHtml(l.s[1])+(l.webListings?.length?' · '+l.webListings.length+' tin web':'')+'</small></div></article>'}
function isResidentialListing(item){const title=normalizeIntent(item.title||'');const text=normalizeIntent([item.title,item.snippet,item.property_type].filter(Boolean).join(' '));if(/\b(bang gia xe|xe oto|o to|xe may|ford|toyota|hyundai|vinfast|dien thoai|noi that|may lanh)\b/.test(title))return false;return /\b(nha ban|ban nha|mua ban nha|nha pho|nha dat|can ho|chung cu|dat nen|biet thu|villa|apartment|condo|townhouse|real estate|bat dong san|bds|rao ban nha|rao ban can ho)\b/.test(text)}
async function sSearch(r,searchQuery=lastQuestion,afterSearchMessage=null){
  document.querySelectorAll('.selected-listing-detail,.map-unlocated').forEach(node=>node.remove());
  clearOverlay();stopTour();state.searched=true;state.focus=null;state.ctx=null;state.lastRoute=null;clearRoutes();nearLayer.clearLayers();LIST=[];drawPins();$('rail').classList.remove('on');$('cards').replaceChildren();$('rtabs').replaceChildren();live('Đang tìm nhà phù hợp…');
  try{
    const q=encodeURIComponent(searchQuery);
    const [web,inventory]=await Promise.all([
      fetch('/api/v1/listings/search?q='+q+'&limit=10',{headers:{Accept:'application/json'}}).then(async res=>{const d=await res.json();if(!res.ok)throw new Error(d.detail||`HTTP ${res.status}`);return d}),
      // Company inventory: only units whose info poster was synced from Drive, so every card has a real photo.
      fetch('/api/v1/search?q='+q+'&limit=40&web=false&channel=map&with_poster=true',{headers:{Accept:'application/json'}}).then(res=>res.ok?res.json():null).catch(()=>null)
    ]);
    if(!alive(r))return;
    const projects=new Map((inventory?.projects||[]).map(p=>[p.id,p]));
    // Score the first 40 matches, keep the 6 that fit best, spread over projects (the inventory API orders by price, not fit).
    const unitList=diversify(rankResults((inventory?.units?.items||[]).filter(u=>isMediaPath(u.poster_url)).map((u,i)=>unitItem(u,i,projects)),[]),6).slice(0,6);
    unitList.forEach((u,i)=>{u.id=i+1});  // web ids follow on from these
    const webList=(web.results||[]).filter(isResidentialListing).map((item,index)=>({id:unitList.length+index+1,kind:'web',ll:['address','street'].includes(item.coordinates?.precision)?mapPoint(item.coordinates.lat,item.coordinates.lon):null,coordinates:item.coordinates||null,price:item.price_text||'Giá chưa có trong tin',priceVnd:item.price_vnd,title:item.title,t:item.title,w:item.source_domain,d:item.source_domain,url:item.url,why:item.snippet||'',address:item.address,areaSqm:item.area_sqm,bedrooms:item.bedrooms,bathrooms:item.bathrooms,propertyType:item.property_type,images:propertyPhotos(item),criteriaMatch:item.criteria_match||'matched',locationEvidence:item.location_evidence,fetchedAt:item.saved_at||web.fetched_at,saved:String(item.id||'').startsWith('saved-'),matchScore:item.match_score,reasons:item.match_reasons||[],parcel:item.parcel||null,s:[item.source_domain,'Địa chỉ và tọa độ cấp căn'],m:1,searchRank:item.search_rank}));
    const strictCandidates=webList.filter(item=>item.criteriaMatch==='matched'&&propertyPhotos(item).length>0).slice(0,10);
    live('Đang kiểm tra ảnh căn nhà…');
    const photoChecks=await Promise.all(strictCandidates.map(hasLoadedPropertyPhoto));
    if(!alive(r))return;
    LIST=rankResults(unitList,strictCandidates.filter((item,index)=>photoChecks[index]));
    drawPins();rail();
    const located=LIST.filter(hasMapLocation);
    const unlocated=LIST.length-located.length;
    if(LIST.length)$('rail').classList.add('on');
    const areaCenter=web.retrieval?.area_center||(web.retrieval?.map_center?.precision==='approximate'?web.retrieval.map_center:null);
    const areaOverlay=unlocated?(drawAreaBoundary(web.retrieval?.area_boundary,unlocated)||drawSearchArea(areaCenter,web.retrieval?.requested_area||state.housing.area||'',unlocated)):null;
    // Frame the recommended results so all of them are visible at once; open none: the user picks.
    const featuredLocated=located.filter(isFeatured),frame=featuredLocated.length?featuredLocated:located;
    map.closePopup?.();if(typeof hideHov==='function')hideHov();
    if(frame.length){const bounds=L.latLngBounds(frame.map(item=>item.ll));if(areaOverlay&&!featuredLocated.length)bounds.extend(areaOverlay.circle.getBounds());
      const opts={paddingTopLeft:[60,70],paddingBottomRight:[60,innerWidth>820?190:240],maxZoom:featuredLocated.length>1?15:14};
      map.invalidateSize?.({pan:false});map.flyToBounds(bounds,{...opts,duration:1.2});
      // The chat dock may still be opening and narrowing the map: frame again once it has settled, unless the user already picked one.
      if(typeof setTimeout==='function')setTimeout(()=>{if(!alive(r)||state.focus!=null)return;map.invalidateSize?.({pan:false});map.flyToBounds(bounds,{...opts,duration:.6})},900)}
    else if(areaOverlay)map.fitBounds(areaOverlay.circle.getBounds(),{padding:[48,48],maxZoom:areaOverlay.radius<=1400?13:11,animate:true});
    const inventoryNote=unitList.length?'Kho công ty có <b>'+inventory.units.total.toLocaleString('vi-VN')+' căn</b> khớp kèm phiếu thông tin; đang hiện '+unitList.length+' căn khớp nhu cầu nhất (nhãn <b>Kho công ty</b>).':'';
    const parts=LIST.length
      ?['Tìm được <b>'+LIST.length+' tin có ảnh đúng khu vực '+escapeHtml(web.retrieval?.requested_area||state.housing.area||'đang tìm')+'</b>. '+Math.min(FEATURED,LIST.length)+' căn khớp nhu cầu nhất hiện ở thanh bên dưới'+(LIST.length>FEATURED?'; '+(LIST.length-FEATURED)+' căn khác chỉ ghim vị trí trên bản đồ, bấm ghim để xem':'')+'.'+(LIST.length>located.length?' Mở mục “Tin chưa có tọa độ” trên map để xem nguồn và chi tiết các tin còn lại.':'')+' Bấm ghim hoặc thẻ để xem chi tiết, ảnh và tiện ích.'+(LIST.some(item=>item.coordinates?.precision==='street')?' Ghim ghi “gần đúng” là điểm tham chiếu theo đường, khoảng cách gần đúng.':'')]
      :['Chưa truy xuất được tin có ảnh đủ chứng cứ đúng khu vực <b>'+escapeHtml(web.retrieval?.requested_area||state.housing.area||searchQuery)+'</b>. Anh/chị có thể ghi thêm tỉnh/thành phố hoặc bổ sung địa chỉ cụ thể.'];
    if(['postgres_random','web_plus_saved','saved_only'].includes(web.fallback_status)&&LIST.length)parts.push(escapeHtml(web.fallback_message||'Đang gợi ý tin đã lưu trong kho dữ liệu cùng khu vực.'));
    if(afterSearchMessage&&LIST.length)parts.push(escapeHtml(afterSearchMessage));
    const withParcel=LIST.filter(item=>item.parcel?.properties?.parcel_no);
    if(withParcel.length)parts.push('Có '+withParcel.length+' tin kèm sơ đồ thửa đọc từ ảnh sổ (nhãn <b>Địa chính</b>).');
    if(inventoryNote)parts.unshift(inventoryNote);
    await ai(parts.join('<br>'),r,0);
    chips(LIST.length?[...withParcel.slice(0,2).map(item=>'Xem thửa '+item.parcel.properties.parcel_no),'Căn nào có giá thấp nhất?','Đổi khu vực']:['Thử khu vực khác','Đổi khu vực']);
  }catch(error){if(alive(r)){const message=error instanceof TypeError&&/fetch/i.test(error.message)?'Không kết nối được máy chủ tìm nhà. Hãy thử lại sau khi dịch vụ hoạt động.':error.message;await ai(escapeHtml(message),r,0);chips(['Thử lại tìm nhà','Đổi khu vực'])}}
  finally{live(null)}
}
function housingBudget(q){const s=normalizeIntent(q);const range=s.match(/(?:tu\s*)?(\d+(?:[.,]\d+)?)\s*(ty|ti|trieu|tr)?\s*(?:-|–|—|den|toi)\s*(\d+(?:[.,]\d+)?)\s*(ty|ti|trieu|tr)\b/);if(range){const unit=range[2]||range[4];return `${range[1]} ${unit} - ${range[3]} ${range[4]}`}const match=s.match(/(\d+(?:[.,]\d+)?)\s*(ty|ti|trieu|tr)\b/);if(!match)return null;const qualifier=s.slice(0,match.index).match(/(duoi|nho hon|thap hon|toi da|khong qua)\s*$/);const prefixes={duoi:'dưới','nho hon':'nhỏ hơn','thap hon':'thấp hơn','toi da':'tối đa','khong qua':'không quá'};return (qualifier?prefixes[qualifier[1]]+' ':'')+match[0].trim()}
function housingBudgetClause(budget){return !budget?'':/^(dưới|nhỏ hơn|thấp hơn|tối đa|không quá)\s/i.test(budget)?`, ${budget}`:`, giá khoảng ${budget}`}
async function sHousingIntake(q,r){
  const h=state.housing||(state.housing={active:false,step:null,area:null,budget:null,requirements:null,seed:null});
  const normalized=normalizeIntent(q);
  let areaFromMessage=extractHousingArea(q);
  if(h.pendingLocal&&areaFromMessage&&!housingLocalArea(areaFromMessage)){areaFromMessage=h.pendingLocal+', '+areaFromMessage;h.pendingLocal=null;}
  if(areaFromMessage&&housingLocalArea(areaFromMessage)&&!housingParentArea(areaFromMessage)){
    const parent=h.parent||housingParentArea(h.area);
    if(parent)areaFromMessage+=', '+parent;
    else{h.active=true;h.step='parent';h.pendingLocal=areaFromMessage;h.budget=housingBudget(q)||h.budget;h.area=null;setChatPresentation(q);await ai('Anh/chị muốn tìm ở '+escapeHtml(areaFromMessage)+' thuộc tỉnh/thành phố nào?',r);chips(['Hà Nội','Đà Nẵng','Đồng Nai']);return;}
  }
  const areaChanged=Boolean(h.active&&h.area&&areaFromMessage&&normalizeIntent(areaFromMessage)!==normalizeIntent(h.area));
  if(/doi khu vuc|thu khu vuc khac/.test(normalized)){
    h.active=true;h.step='area';h.area=null;h.parent=null;h.pendingLocal=null;state.ctx=null;state.focus=null;LIST=[];drawPins();rail();clearRoutes();nearLayer.clearLayers();
    await ai('Anh/chị muốn chuyển sang tỉnh/thành phố, quận/huyện hoặc phường/xã nào?',r);
    chips(['Bình Tân, TP.HCM','Hà Nội','Đà Nẵng','Cần Thơ']);return;
  }
  const starting=!h.active;
  if(starting){h.active=true;h.step=null;h.area=areaFromMessage;h.budget=null;h.requirements=h.area?housingRequirementsFromMessage(q,h.area):null;h.seed=q;}
  else if(areaChanged){h.area=areaFromMessage;h.budget=housingBudget(q)||h.budget;h.requirements=housingRequirementsFromMessage(q,areaFromMessage);h.seed=null;h.step='preferences';}
  else if(areaFromMessage){h.area=areaFromMessage;}
  else if(starting){h.area=extractHousingArea(q);}
  if(h.area)h.parent=housingParentArea(h.area)||h.parent;

  if(h.step==='area'&&housingBudget(q)&&!areaFromMessage){
    h.budget=housingBudget(q);
    await ai(`Em đã ghi nhận ngân sách khoảng ${escapeHtml(h.budget)}. Anh/chị muốn tìm ở quận/huyện hoặc phường nào?`,r);
    chips(['Bình Tân, TP.HCM','Hà Nội','Đà Nẵng','Cần Thơ']);return;
  }
  if(h.step==='area'&&!areaFromMessage)h.area=null;
  if(!h.area){
    h.active=true;h.step='area';h.seed=null;
    await ai('Anh/chị muốn tìm nhà ở tỉnh/thành phố nào? Có thể ghi thêm quận/huyện, phường/xã. Em sẽ đối chiếu đúng khu vực và hiện các căn có vị trí trên bản đồ.',r);
    chips(['Bình Tân, TP.HCM','Hà Nội','Đà Nẵng','Cần Thơ']);return;
  }

  const budget=housingBudget(q)||h.budget;
  if(budget)h.budget=budget;
  const needsSearch=starting||h.step==='area'||areaChanged;
  if(!needsSearch&&!areaFromMessage){
    const previous=String(h.requirements||'').trim();
    if(!previous.split('; ').some(item=>normalizeIntent(item)===normalized))h.requirements=[previous,q].filter(Boolean).join('; ');
  }
  if(needsSearch){
    h.step='preferences';
    setChatPresentation('Tìm nhà ở '+h.area);
    const query=`Tìm tin rao bán nhà tại ${h.area}, Việt Nam${housingBudgetClause(h.budget)}${h.requirements?`, tiêu chí bổ sung ${h.requirements}`:''}`;
    const followup=h.budget?'Anh/chị còn ưu tiên loại hình nhà/căn hộ, số phòng ngủ, hẻm/đường, tiện ích hoặc thời gian mua nào không?':'Anh/chị dự trù ngân sách khoảng bao nhiêu? Có ưu tiên loại hình nhà/căn hộ, số phòng ngủ, hẻm/đường, tiện ích hoặc thời gian mua nào nữa không?';
    await sSearch(r,query,followup);return;
  }
  h.step='done';
  setChatPresentation('Tìm nhà tại '+h.area);
  const query=`Tìm tin rao bán nhà tại ${h.area}, Việt Nam${housingBudgetClause(h.budget)}${h.requirements?`, tiêu chí bổ sung ${h.requirements}`:''}`;
  await sSearch(r,query,'Em đã cập nhật tiêu chí. Anh/chị muốn xem chi tiết căn nào hoặc bổ sung yêu cầu gì?');
}async function sAmen(r){const l=ctxListing();if(l?.ll)return sNearbyAll(r);await ai('Hãy tìm nhà trước rồi chọn một tin đã ghim vị trí trên bản đồ; em cần tọa độ căn để tra trường học, chợ, bệnh viện và tiện ích lân cận.',r);chips(['Tìm nhà Bình Tân dưới 7 tỷ','Đổi khu vực'])}
async function sLegal(r){await askBackend(lastQuestion,r);if(alive(r)){await ai('Thông tin trả lời qua trợ lý chat chỉ để tham khảo. API hiện chưa tra cứu hồ sơ pháp lý, quy hoạch hoặc dữ liệu địa chính chính thức theo thửa đất.',r);chips(['Giải thích phí sang tên','Tìm căn khác','Hỏi sale kiểm tra hồ sơ'])}}
async function sArea(r){await ai('Chưa có ranh thửa và kích thước địa chính đã xác thực nên chưa thể tính diện tích xây dựng hoặc phần lộ giới.',r);chips(['Tìm căn khác','Hỏi sale kiểm tra hồ sơ'])}
async function sCheap(r){if(!state.searched||!LIST.length){await sSearch(r);return}const priced=LIST.filter(item=>Number.isFinite(item.priceVnd)).sort((a,b)=>a.priceVnd-b.priceVnd);if(!priced.length){await ai('Các trích đoạn Tavily hiện không có giá đọc được để so sánh. Hãy mở tin gốc để kiểm tra giá.',r);return}const cheapest=priced[0];if(cheapest.ll)focus(cheapest.id);await ai(`Trong các tin Tavily có giá đọc được, tin rẻ nhất là “${escapeHtml(cheapest.t)}” với giá ${escapeHtml(cheapest.price)}. Đây là giá trích từ tin đăng, chưa được sale xác minh.`,r);chips(['Mở tin gốc','So sánh với ngân sách của tôi'])}
async function sBook(r){await ai('Chức năng gửi yêu cầu cho sale chưa được nối với CRM. Tin đang xem có thể mở từ liên kết nguồn; không có yêu cầu nào được gửi.',r)}
async function sOther(r){await askBackend(lastQuestion,r);
  if(alive(r))chips(['Ôn thi chứng chỉ môi giới CCMG','Tư vấn thuế phí khi mua nhà','Tìm nhà Bình Tân dưới 7 tỷ'])}

function studyTextCard(text, className=''){
  const card=document.createElement('div');card.className=`da ${className}`.trim();
  const paragraph=document.createElement('p');paragraph.textContent=text;card.append(paragraph);$('dm').append(card);scrollDm();return card;
}
function appendStudyQuestion(question, sessionId, r){
  if(!question||!alive(r))return;
  const card=document.createElement('div');card.className='da learning-card';
  const heading=document.createElement('div');heading.className='learning-question';heading.textContent=question.question;card.append(heading);
  const meta=document.createElement('small');meta.className='learning-meta';meta.textContent=`${question.dataset_code} · Câu ${question.question_id}`;card.append(meta);
  const options=document.createElement('div');options.className='learning-options';
  for(const option of question.options){
    const button=document.createElement('button');button.type='button';button.className='learning-option';
    button.textContent=`${option.label}. ${option.text}`;
    button.addEventListener('click',async()=>{
      if(button.disabled||!alive(r))return;
      options.querySelectorAll('button').forEach(item=>item.disabled=true);
      button.classList.add('selected');
      try{
        const response=await fetch(`/api/v1/learning/sessions/${encodeURIComponent(sessionId)}/answers`,{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({question_id:question.question_id,selected_label:option.label})});
        const data=await response.json();if(!response.ok)throw new Error(data.detail||`HTTP ${response.status}`);if(!alive(r))return;
        const result=data.result,resultBox=document.createElement('div');resultBox.className=`learning-result ${result.is_correct?'correct':'incorrect'}`;
        const verdict=document.createElement('b');verdict.textContent=result.is_correct?'Chính xác':'Chưa chính xác';resultBox.append(verdict);
        const correct=document.createElement('p');correct.textContent=`Đáp án: ${result.correct_label}. ${result.correct_answer}`;resultBox.append(correct);
        if(result.explanation){const explanation=document.createElement('p');explanation.textContent=result.explanation;resultBox.append(explanation)}
        const citations=[result.legal_reference,result.source_reference].filter(Boolean);
        if(citations.length){const source=document.createElement('small');source.textContent=`Căn cứ trong bộ dữ liệu (${result.legal_snapshot}): ${citations.join(' · ')}`;resultBox.append(source)}
        card.append(resultBox);scrollDm();
        if(data.completed){
          activeLearningSession=null;
          const progress=await fetch(`/api/v1/learning/sessions/${encodeURIComponent(sessionId)}/progress`);const summary=await progress.json();
          studyTextCard(`Hoàn thành ${summary.answered_count}/${summary.total_questions} câu · đúng ${summary.correct_count} · độ chính xác ${Math.round(summary.accuracy*100)}%.`);
          chips(['Thi thử 50 câu','Ôn thêm 10 câu CCMG','Tìm nhà phù hợp']);
        }else appendStudyQuestion(data.next_question,sessionId,r);
      }catch(error){if(alive(r)){const err=document.createElement('p');err.className='learning-error';err.textContent=`Chưa ghi nhận được câu trả lời: ${error.message}`;card.append(err);options.querySelectorAll('button').forEach(item=>item.disabled=false)}}
    });
    options.append(button);
  }
  card.append(options);$('dm').append(card);scrollDm();
}
async function sStudy(q,r){
  const exam=/thi thử|làm đề|đề thi/i.test(q),count=exam?50:10;
  try{
    const response=await fetch('/api/v1/learning/sessions',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({mode:exam?'exam':'practice',question_count:count})});
    const data=await response.json();if(!response.ok)throw new Error(data.detail||`HTTP ${response.status}`);if(!alive(r))return;
    activeLearningSession=data.session_id;
    await ai(`Bắt đầu ${exam?'thi thử':'ôn tập'} ${data.total_questions} câu. Em sẽ hiện từng câu, chỉ chấm sau khi anh/chị chọn đáp án.`,r,4);
    if(!alive(r))return;
    appendStudyQuestion(data.question,data.session_id,r);
    chips(['Thi thử 50 câu','Ôn thêm 10 câu CCMG','Hỏi tìm nhà']);
  }catch(error){if(alive(r)){await ai(`Chưa mở được ngân hàng câu hỏi: ${escapeHtml(error.message)}. Kiểm tra dữ liệu đã được nạp vào Postgres và migration đã chạy.`,r,2);chips(['Thử lại ôn thi CCMG','Tìm nhà phù hợp'])}}
}
async function sLearningLaw(q,r){
  try{
    const response=await fetch('/api/v1/learning/law-search',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({query:q,limit:3})});
    const data=await response.json();if(!response.ok)throw new Error(data.detail||`HTTP ${response.status}`);if(!alive(r))return;
    if(!data.sources?.length){await ai('Chưa tìm thấy điều khoản phù hợp trong bộ nguồn luật đã nạp.',r);return}
    const excerpts=data.sources.map((source,index)=>`<strong>[${index+1}] ${escapeHtml(source.exact_citation||'Nguồn luật')} · ${escapeHtml(source.law_title||'')} (${escapeHtml(source.law_no||'')})</strong><br>${escapeHtml(source.content||'')}<br><small>Hiệu lực dữ liệu: ${escapeHtml(source.effective_date||'chưa rõ')} · snapshot ${escapeHtml(source.source_snapshot||'')}</small>`).join('<br><br>');
    await ai(`Các trích đoạn gần với câu hỏi của anh/chị:<br><br>${excerpts}<br><br><small>${escapeHtml(data.disclaimer||'')}</small>`,r,2);
    chips(['Ôn thi CCMG 10 câu','Thi thử 50 câu','Giải thích Điều 9 Luật Kinh doanh bất động sản']);
  }catch(error){if(alive(r)){await ai(`Chưa tra được nguồn luật: ${escapeHtml(error.message)}`,r,2);chips(['Ôn thi CCMG','Thử hỏi lại'])}}
}
function backToList(){ask('Quay lại 3 căn')}

async function sLearningAnswer(q,r){
  try{
    const response=await fetch('/api/v1/learning/questions/answer',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({query:q})});
    const data=await response.json();if(!response.ok)throw new Error(data.detail||`HTTP ${response.status}`);if(!alive(r))return;
    if(data.matched){
      const choiceCount=(q.match(/(?:^|\s)[A-H][).:]\s+\S+/g)||[]).length;
      const hasChoices=choiceCount>=2;
      const answer=hasChoices
        ?`<strong>Đáp án đúng: ${escapeHtml(data.correct_label)}. ${escapeHtml(data.correct_answer)}</strong>`
        :`<strong>${escapeHtml(data.correct_answer)}</strong>`;
      const references=hasChoices?[data.legal_reference,data.source_reference].filter(Boolean).map(escapeHtml).join(' · '):'';
      const source=references?`<br><br><small>${escapeHtml(data.dataset_code||'CCMG')} · ${references} · snapshot ${escapeHtml(data.source_snapshot||'')}</small>`:'';
      const explanation=hasChoices&&data.explanation?`<br><br>${escapeHtml(data.explanation)}`:'';
      await ai(`${answer}${explanation}${source}`,r,2);
      chips(['Hỏi tiếp câu CCMG','Ôn thi CCMG 10 câu','Thi thử 50 câu']);
      return;
    }
    if(/luật|pháp luật|điều\s*\d+|nghị định|thông tư|khoản|điểm/i.test(q)){
      await sLearningLaw(q,r);
      return;
    }
    await ai('Chưa tìm thấy câu hỏi tương ứng có đáp án đã duyệt trong ngân hàng CCMG nên em chưa thể chốt đáp án. Anh/chị thử nhập gần nguyên văn câu hỏi hoặc nêu mã bộ câu hỏi.',r,2);
    chips(['Ôn thi CCMG 10 câu','Thử hỏi lại']);
  }catch(error){if(alive(r)){await ai(`Chưa tra được đáp án trong ngân hàng CCMG: ${escapeHtml(error.message)}`,r,2);chips(['Ôn thi CCMG 10 câu','Thử hỏi lại'])}}
}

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
  // Leave any selected listing: its nearby-amenity request would otherwise fly the map back when it returns.
  state.focus=null;state.ctx=null;nearLayer.clearLayers();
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
  if(isStudyExit(q)){activeLearningSession=null;return async r=>{await ai('Đã dừng phần ôn thi. Anh/chị có thể tiếp tục hỏi đáp trong khung chat hoặc chuyển sang tìm nhà bất cứ lúc nào.',r);if(alive(r))chips(['Ôn thi CCMG 10 câu','Hỏi pháp lý nhà ở','Tìm nhà phù hợp'])}}
  const startsQuiz=/ôn thi|thi thử|đề thi|trắc nghiệm|bắt đầu|10 câu|50 câu/.test(s);
  if(projectFaqQuestion(q))return async r=>{await askBackend(q,r);if(alive(r))chips(['Hỏi thêm về dự án','Tìm căn trong dự án','Ôn thi CCMG'])};
  if(/ccmg|chứng chỉ|ôn thi|môi giới|đề thi|thi thử/.test(s))return async r=>sStudy(q,r);
  if(/(xem|đối chiếu).*(ảnh )?vệ tinh/.test(s)&&parcelOn)return async r=>{setBasemap('satellite');await ai('Đã chuyển sang ảnh vệ tinh để đối chiếu hình thửa với thực địa. Bấm <b>Địa chính</b> hai lần hoặc 2D để quay lại nền bản vẽ.',r)};
  if(/tắt (lớp )?địa chính/.test(s))return async r=>{setParcels(false);await ai('Đã tắt lớp địa chính.',r)};
  if(/địa chính|thửa đất|số thửa|thửa \d+|tờ bản đồ|ranh (đất|thửa)/.test(s))return sParcel;
  if(isLegalIntent(q)&&!isExplicitHousingSearch(q))return sLegal;
  if(state.searched&&(/tất cả tiện ích|các tiện ích|tìm thêm tiện ích|tiện ích (quanh|xung quanh|gần)/.test(s)))return sNearbyAll;
  if(state.searched&&/\b(chỉ đường|đường tới|đường đi|đi bộ|lái xe|gần nhất|bệnh viện|trường học|trường cấp|mầm non|chợ|siêu thị)\b/.test(s))return sNearby;
  if(chatPresentation==='study'&&!startsQuiz)return async r=>sLearningAnswer(q,r);
  if(/quay lại/.test(s))return async r=>{clearOverlay();$('rail').classList.add('on');rail();drawPins();const located=LIST.filter(hasMapLocation);if(located.length)map.flyToBounds(L.latLngBounds(located.map(item=>item.ll)),{padding:[80,80],maxZoom:15,duration:1});await ai(`Dạ, đây là ${LIST.length} tin Tavily vừa tìm được. Kho dữ liệu công ty vẫn pending.`,r);chips(['Căn nào có giá thấp nhất?','Tìm thêm tiện ích gần căn?'])};
  if(/quy hoạch sử dụng|xem quy hoạch/.test(s)&&state.legal)return sQH;
  if(/còn bao nhiêu|m²\?|lùi/.test(s))return sArea;
  if(/đặt lịch|gặp sale|gọi/.test(s))return sBook;
  if(/so sánh|căn tương tự|tìm căn giống|chi tiết căn|thông tin căn|mã căn/.test(s))return sOther;
  if(/rẻ|giá thấp nhất|giá rẻ nhất|căn 2|căn số 2|mã lò/.test(s))return sCheap;
  if(/luật|quy hoạch|thuế|phí|pháp lý|sổ|sang tên/.test(s))return sLegal;
  if(/(xóa|xoá|bỏ|ẩn) (các |hết )?(đường|tuyến)/.test(s)&&state.searched)return async r=>{clearRoutes();await ai('Đã xóa các đường đi trên bản đồ, icon tiện ích vẫn giữ để anh/chị bấm tiếp.',r);chips(['Đường tới bệnh viện','Đường tới trường học','Đường tới trung tâm'])};
  if(/tất cả tiện ích|các tiện ích|tiện ích (quanh|xung quanh|gần)/.test(s)&&state.searched)return sNearbyAll;
  if(state.housing?.active&&extractHousingArea(q))return async r=>sHousingIntake(q,r);
  if(state.searched&&(NEAR_RX.test(s)||(state.lastRoute&&/^(🎤 )?(đi bộ|lái xe|xe máy)|thì sao\??$|khác gần đó/.test(s))))return sNearby;
  if(/trường|chợ|bệnh viện|tiện ích|gần/.test(s)&&state.searched)return sAmen;
  if(isHousingStart(q)||state.housing?.active)return async r=>sHousingIntake(q,r);
  return sOther}
const recentQueries=[];
function renderRecentQueries(){const host=$('recent-list');host.replaceChildren();if(!recentQueries.length){const p=document.createElement('p');p.className='side-muted';p.textContent='Câu hỏi trong phiên sẽ hiện ở đây';host.append(p);return}for(const query of recentQueries){const b=document.createElement('button');b.className='recent-query';b.type='button';b.title=query;b.textContent=query;b.onclick=()=>ask(query);host.append(b)}}
async function ask(q){if(!q||!q.trim())return;cancelPendingBackend();document.querySelectorAll('.learning-option').forEach(button=>button.disabled=true);showAppPage('chat');const normalized=q.trim();const previous=recentQueries.indexOf(normalized);if(previous>=0)recentQueries.splice(previous,1);recentQueries.unshift(normalized);recentQueries.splice(8);renderRecentQueries();const r=++run;lastQuestion=q;if(isHousingStart(q))activeLearningSession=null;dockOn(q);user(q);$('dIn').value='';$('heroIn').value='';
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
function reset(){cancelPendingBackend();showAppPage('chat');if(typeof callApi==='function')callApi('POST','/api/v1/chat/reset',{headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:sessionId})});recentQueries.length=0;renderRecentQueries();run++;state={searched:false,focus:null,tourOn:false,paused:false,housing:{active:false,step:null,area:null,budget:null,requirements:null,seed:null}};LIST=[];activeLearningSession=null;chatPresentation='compact';stopTour();hideHov();clearOverlay();layers.clearLayers();$('stage').classList.remove('chat-only','housing-mode');
  $('rail').classList.remove('on');$('dm').innerHTML='';$('chips').innerHTML='';$('dock').classList.remove('on','min','study-mode');$('hero').classList.remove('hide');
  $('rec').classList.remove('on');$('din').style.display='';map.setView([10.772,106.610],13.4);requestAnimationFrame(()=>map.invalidateSize({pan:false}))}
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
function logApi(method,path,status,duration,body){const resultTarget=path.startsWith('/api/v1/admin/knowledge/')?$('knowledge-result'):path.startsWith('/api/v1/data/')?$('property-result'):null;if(resultTarget)resultTarget.textContent=JSON.stringify(body??null,null,2);const shown=JSON.parse(JSON.stringify(body??null));if(path.startsWith('/auth/')){if(shown?.access_token)shown.access_token='[đã ẩn]';if(shown?.refresh_token)shown.refresh_token='[đã ẩn]'}apiLog.unshift({method,path,status,duration,body:shown});$('request-log').innerHTML=apiLog.slice(0,8).map(x=>`<article class="log-entry"><div class="log-entry-head"><span class="method-pill ${x.method==='GET'?'get':''}">${x.method}</span><b>${escapeHtml(x.path)}</b><span class="route-state ${x.status>=200&&x.status<300?'ok':'error'}">${x.status}</span><small>${x.duration} ms</small></div><pre>${escapeHtml(JSON.stringify(x.body,null,2))}</pre></article>`).join('')}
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

/* Tavily web listing search, also available as the main chat workflow. */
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
/* Data screens share the main workspace with chat; the sidebar only navigates. */
function showAppPage(page,updateUrl=true){
  const current=['knowledge','property'].includes(page)?page:'chat';
  $('stage').hidden=current!=='chat';
  $('knowledge-page').hidden=current!=='knowledge';
  $('property-page').hidden=current!=='property';
  $('api-tools').classList.remove('open');
  for(const [id,name] of [['sidebar-find','chat'],['sidebar-knowledge','knowledge'],['sidebar-property','property']]){
    const button=$(id);button.classList.toggle('active',current===name);
    if(current===name)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');
  }
  if(updateUrl&&location.hash!=='#'+current)history.pushState(null,'','#'+current);
  document.title=(current==='knowledge'?'Tài liệu FAQ / kiến thức':current==='property'?'Nhập và quản lý kho căn':'Tìm nhà cùng AI')+' · Realtor AI';
  requestAnimationFrame(()=>map.invalidateSize({pan:false}));
}
function pageFromHash(){const hash=location.hash.slice(1);return ['knowledge','api-knowledge'].includes(hash)?'knowledge':['property','api-data'].includes(hash)?'property':'chat'}
window.addEventListener('hashchange',()=>showAppPage(pageFromHash(),false));
$('sidebar-knowledge').addEventListener('click',()=>showAppPage('knowledge'));
$('sidebar-property').addEventListener('click',()=>showAppPage('property'));
showAppPage(pageFromHash(),false);
function setUploadSidebar(open){$('upload-sidebar').classList.toggle('open',open);$('upload-sidebar').setAttribute('aria-hidden',String(!open));$('sidebar-toggle').setAttribute('aria-expanded',String(open));$('sidebar-toggle').setAttribute('aria-label',open?'Thu gọn thanh bên':'Mở thanh bên');$('sidebar-toggle').textContent=open?'‹':'☰';document.body.classList.toggle('sidebar-open',open);requestAnimationFrame(()=>map.invalidateSize({pan:false}))}
$('upload-sidebar').addEventListener('transitionend',e=>{if(e.propertyName==='width')map.invalidateSize({pan:false})});
$('sidebar-toggle').addEventListener('click',()=>setUploadSidebar(!$('upload-sidebar').classList.contains('open')));
$('sidebar-close').addEventListener('click',()=>setUploadSidebar(false));
$('sidebar-new-chat').addEventListener('click',reset);
$('sidebar-find').addEventListener('click',()=>{showAppPage('chat');if(innerWidth<=820)setUploadSidebar(false);if(!$('hero').classList.contains('hide'))$('heroIn').focus();else $('dIn').focus()});
$('sidebar-ccmg').addEventListener('click',()=>ask('Ôn thi chứng chỉ môi giới bất động sản CCMG'));
$('sidebar-legal').addEventListener('click',()=>ask('Tư vấn pháp lý khi mua nhà'));
$('sidebar-data-link').addEventListener('click',()=>showAppPage('knowledge'));
$('api-open').addEventListener('click',()=>{$('api-tools').classList.add('open');loadApiCatalog()});
$('api-close').addEventListener('click',()=>{$('api-tools').classList.remove('open');$('admin-key').value='';$('admin-key-data').value='';accessToken=null;refreshTokenValue=null});

document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();$('sidebar-new-chat').click()}});
setUploadSidebar(innerWidth>820);
$('dIn').addEventListener('focus',()=>{if($('dock').classList.contains('min')){state.autoMin=false;dockMin(false)}});

