const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('frontend/app.js','utf8');
function evaluate(start,end,ctx){vm.runInContext(source.slice(source.indexOf(start),source.indexOf(end)),ctx)}
test('unlocated listings get an approximate search area, not a house pin',async()=>{
  const results=[{title:'Nhà phố Tân Kỳ Tân Quý',url:'https://example.com/house',criteria_match:'matched',
    images:['https://example.com/house.jpg']}];
  const cards={querySelectorAll:()=>[],replaceChildren(){}};
  const elements={cards,rtabs:{replaceChildren(){}},rail:{classList:{add(){},remove(){}}}};
  const circles=[],markers=[];let fitted;
  const ctx=vm.createContext({LIST:[],state:{housing:{area:'Quận Gò Vấp'}},lastQuestion:'Tìm nhà Quận Gò Vấp',
    document:{querySelectorAll:()=>[],createElement:()=>({append(){}})},$:id=>id==='stage'?{append(){}}:elements[id]||{},
    clearOverlay(){},stopTour(){},clearRoutes(){},nearLayer:{clearLayers(){}},layers:{},drawPins(){},webRail:l=>l.id+'|',
    live(){},alive:()=>true,fetch:async()=>({ok:true,json:async()=>({results,retrieval:{requested_area:'Quận Gò Vấp',map_center:{lat:10.84,lon:106.64,precision:'approximate',display_name:'Quận Gò Vấp, Thành phố Hồ Chí Minh'}}})}),
    isResidentialListing:()=>true,propertyPhotos:l=>l.images,mapPoint:(lat,lng)=>[lat,lng],hasLoadedPropertyPhoto:async()=>true,
    hasMapLocation:l=>!!l.ll,escapeHtml:String,ic:html=>html,innerWidth:1200,ai:async()=>{},chips(){},renderUnlocated(){},
    map:{fitBounds:(bounds,options)=>{fitted={bounds,options}},flyToBounds(){}},
    L:{circle:(center,options)=>{const circle={center,options,getBounds:()=>({center}),addTo(){circles.push(this);return this}};return circle},
      marker:(center,options)=>({center,options,addTo(){markers.push(this);return this}}),latLngBounds:points=>({points,extend(){return this}})},
  });
  evaluate('function normalizeIntent(', 'function isLegalIntent(',ctx);
  evaluate('function areaSearchRadius(', 'function isLegalIntent(',ctx);
  evaluate('function rail(', '/* ---------- AI tự lướt căn',ctx);
  evaluate('async function sSearch(', 'function housingBudget(',ctx);
  await ctx.sSearch(1);
  assert.equal(ctx.LIST.length,1);assert.equal(ctx.LIST[0].ll,null);
  assert.equal(circles.length,1);assert.equal(circles[0].options.radius,3500);
  assert.match(markers[0].options.icon,/không phải vị trí căn/);
  assert.ok(fitted);
});
test('approximate area radius follows the search granularity',()=>{
  const ctx=vm.createContext({});
  evaluate('function normalizeIntent(', 'function isLegalIntent(',ctx);
  evaluate('function areaSearchRadius(', 'function isLegalIntent(',ctx);
  assert.equal(ctx.areaSearchRadius('Phường 12'),1400);
  assert.equal(ctx.areaSearchRadius('Quận Gò Vấp'),3500);
  assert.equal(ctx.areaSearchRadius('Tỉnh Đồng Nai'),18000);
  assert.equal(ctx.areaSearchRadius('Tân Kỳ Tân Quý','Đường Tân Kỳ Tân Quý, Quận Bình Tân'),900);
});
test('ten results stay on map, three best first then the rest, no duplicate chat cards or automatic detail',async()=>{
  const results=Array.from({length:10},(_,i)=>({
    title:'Bán nhà '+(i+1),url:'https://example.com/house/'+i,criteria_match:'matched',
    coordinates:{precision:'address',lat:21+i*.001,lon:105.8},images:['https://example.com/'+i+'.jpg'],
  }));
  const cards={querySelectorAll:()=>[],replaceChildren(){}};
  const railClasses=new Set();
  const elements={cards,rtabs:{replaceChildren(){}},rail:{classList:{add(x){railClasses.add(x)},remove(x){railClasses.delete(x)}}}};
  let request,pins,appends=0,selected=0;
  const ctx=vm.createContext({LIST:[],state:{housing:{area:'Hà Nội'}},lastQuestion:'Tìm nhà Hà Nội',
    document:{querySelectorAll:()=>[],createElement(){appends++;return{}}},
    $:id=>elements[id]||{},clearOverlay(){},stopTour(){},clearRoutes(){},nearLayer:{clearLayers(){}},
    drawPins(){pins=ctx.LIST.length},webRail:l=>l.id+'|',live(){},alive:()=>true,
    fetch:async url=>{(request||=[]).push(url);return{ok:true,json:async()=>({results})}},
    isResidentialListing:()=>true,propertyPhotos:l=>l.images,mapPoint:(lat,lng)=>[lat,lng],
    hasLoadedPropertyPhoto:async()=>true,hasMapLocation:l=>!!l.ll,escapeHtml:String,
    map:{flyToBounds(){}},L:{latLngBounds:ll=>ll},innerWidth:1200,ai:async()=>{},chips(){},
    showListingDetail(){selected++},pick(){selected++},renderUnlocated(){},
  });
  evaluate('function rail(', '/* ---------- AI tự lướt căn',ctx);
  evaluate('async function sSearch(', 'function housingBudget(',ctx);
  await ctx.sSearch(1);
  assert.ok(request.some(url=>/^\/api\/v1\/listings\/search\?.*limit=10/.test(url)));
  assert.ok(request.some(url=>/^\/api\/v1\/search\?.*with_poster=true/.test(url)));
  assert.equal(ctx.LIST.length,10);assert.equal(pins,10);assert.equal(cards.innerHTML,'<div class="rgroup-label">Phù hợp nhất</div>1|2|3|<div class="rgroup-label more">Các căn khác · 7</div>4|5|6|7|8|9|10|');
  assert.equal(selected,0);assert.equal(appends,0);assert.equal(ctx.state.focus,null);
  assert.ok(railClasses.has('on'));
});
test('suggestion rail stays visible and includes photo listings without house coordinates',async()=>{
  const results=[{title:'Bán nhà Hoàn Kiếm',url:'https://example.com/house',criteria_match:'matched',
    images:['https://example.com/house.jpg'],location_evidence:{requested_area:'Hoàn Kiếm'}}];
  const cards={querySelectorAll:()=>[],replaceChildren(){}};
  const railClasses=new Set();let messages=[];
  const elements={cards,rtabs:{replaceChildren(){}},rail:{classList:{add(x){railClasses.add(x)},remove(x){railClasses.delete(x)}}}};
  const ctx=vm.createContext({LIST:[],state:{housing:{area:'Hoàn Kiếm'}},lastQuestion:'Tìm nhà tại Hoàn Kiếm',
    document:{querySelectorAll:()=>[],createElement:()=>({append(){}})},$:id=>id==='stage'?{append(){}}:elements[id]||{},clearOverlay(){},stopTour(){},clearRoutes(){},nearLayer:{clearLayers(){}},
    drawPins(){},webRail:l=>l.id+'|',live(){},alive:()=>true,
    fetch:async()=>({ok:true,json:async()=>({results})}),isResidentialListing:()=>true,propertyPhotos:l=>l.images,
    mapPoint:()=>null,hasLoadedPropertyPhoto:async()=>true,hasMapLocation:l=>!!l.ll,escapeHtml:String,
    map:{},L:{},innerWidth:600,ai:async text=>messages.push(text),chips(){},renderUnlocated(){},
  });
  evaluate('function rail(', '/* ---------- AI tự lướt căn',ctx);
  evaluate('async function sSearch(', 'function housingBudget(',ctx);
  await ctx.sSearch(1);
  assert.ok(railClasses.has('on'),JSON.stringify({count:ctx.LIST.length,message:messages}));
  assert.equal(cards.innerHTML,'1|');
  assert.match(elements.rtabs.innerHTML,/1 tin phù hợp · 0 căn có vị trí · 1 gợi ý nổi bật/);
});
test('every listing sharing one map point remains individually selectable, including number ten',()=>{
  const items=Array.from({length:10},(_,i)=>({id:i+1,t:'House '+(i+1),price:'3 tỷ',images:['https://example.com/'+i+'.jpg'],ll:[21,105.8]}));
  const panels=[];let chosen;
  const node=()=>({children:[],dataset:{},append(...children){this.children.push(...children)}});
  const ctx=vm.createContext({LIST:items,PINS:{},layers:{clearLayers(){}},
    hasMapLocation:()=>true,pinKey:()=> 'one-point',escapeHtml:String,ic:html=>html,
    document:{createElement:node},pick:id=>chosen=id,
    L:{circle:()=>({addTo(){return this}}),marker:()=>({addTo(){return this},bindPopup(factory){panels.push(factory);return this},
      closePopup(){},on(){return this}})},
  });
  evaluate('function drawPins(', 'function dropListing(',ctx);
  ctx.drawPins();assert.equal(Object.keys(ctx.PINS).length,10);assert.equal(panels.length,1);
  const panel=panels[0]();assert.equal(panel.children.length,11);
  panel.children[10].onclick();assert.equal(chosen,10);
});

test('company units with a synced poster come first, pinned at their project',async()=>{
  const web=[{title:'Bán nhà Cầu Giấy',url:'https://example.com/house',criteria_match:'matched',
    coordinates:{precision:'address',lat:21.03,lon:105.79},images:['https://example.com/house.jpg']}];
  const inventory={projects:[{id:7,location:{lat:21.01,lng:105.75}}],units:{total:42,items:[
    {id:1,code:'A1-05.07',project:{id:7,name:'Alluvia City'},unit_type:'3PN',bedrooms:3,area_net:114.9,list_price:8172327510,poster_url:'/api/v1/media/12',directions:[]},
    {id:2,code:'A1-06.01',project:{id:7,name:'Alluvia City'},unit_type:'2PN',list_price:5e9,poster_url:null,directions:[]}]}};
  const cards={querySelectorAll:()=>[],replaceChildren(){}};
  const elements={cards,rtabs:{replaceChildren(){}},rail:{classList:{add(){},remove(){}}}};
  let messages=[];
  const ctx=vm.createContext({LIST:[],state:{housing:{area:'Hà Nội'}},lastQuestion:'Tìm căn 3PN Hà Nội',
    document:{querySelectorAll:()=>[],createElement:()=>({append(){}})},$:id=>elements[id]||{},clearOverlay(){},stopTour(){},clearRoutes(){},nearLayer:{clearLayers(){}},
    drawPins(){},webRail:l=>l.id+'|',live(){},alive:()=>true,
    fetch:async url=>({ok:true,json:async()=>(url.startsWith('/api/v1/search')?inventory:{results:web})}),
    isResidentialListing:()=>true,propertyPhotos:l=>l.images,mapPoint:(lat,lng)=>[lat,lng],hasLoadedPropertyPhoto:async()=>true,
    hasMapLocation:l=>!!l.ll,escapeHtml:String,money:v=>(v/1e9).toFixed(2)+' tỷ',map:{flyToBounds(){}},L:{latLngBounds:ll=>({extend(){return this}})},
    innerWidth:1200,ai:async text=>messages.push(text),chips(){},renderUnlocated(){},
  });
  evaluate('function isMediaPath(', 'function safeImageUrl(',ctx);
  evaluate('function unitItem(', 'function listingDescription(',ctx);
  evaluate('function rail(', '/* ---------- AI tự lướt căn',ctx);
  evaluate('async function sSearch(', 'function housingBudget(',ctx);
  await ctx.sSearch(1);
  assert.equal(JSON.stringify(ctx.LIST.map(l=>l.kind)),'["unit","web"]');
  const unit=ctx.LIST[0];
  assert.equal(unit.t,'A1-05.07 · Alluvia City');
  assert.equal(JSON.stringify(unit.images),'["/api/v1/media/12"]');
  assert.equal(JSON.stringify(unit.ll),'[21.01,105.75]');
  assert.equal(ctx.LIST[1].id,2);
  assert.match(messages[0],/42 căn/);
});
