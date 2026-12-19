const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('frontend/app.js', 'utf8');
function extract(start, end, ctx) {
  vm.runInContext(source.slice(source.indexOf(start), source.indexOf(end)), ctx);
}
function setup() {
  const a = {id:1,ll:[21.0235,105.844]}, b = {id:2,ll:[21.03,105.85]}, c = {id:3,ll:null};
  const ctx = vm.createContext({LIST:[a,b,c],state:{focus:1,ctx:a,lastRoute:{},pendingPoi:{}},
    document:{querySelectorAll:()=>[]},selPin(){},hideHov(){},
    clearRoutes(){ctx.clears++}, nearLayer:{clearLayers(){ctx.clears++}},clears:0,
    map:{flyTo(ll){ctx.center=ll}},showListingDetail(l){ctx.detailContext=ctx.state.ctx},
  });
  extract('function mapPoint(', 'function hasPoiMarker(', ctx);
  extract('function ctxListing(', 'function routeUrl(', ctx);
  extract('function focus(', '/* ---------- dải kết quả', ctx);
  return ctx;
}
test('a named supermarket query routes to the matching place',()=>{
  const ctx=vm.createContext({});
  vm.runInContext(source.slice(source.indexOf('function normalizeIntent('),source.indexOf('function isLegalIntent(')),ctx);
  vm.runInContext(source.slice(source.indexOf('const CAT_WORDS='),source.indexOf('function catOf(')),ctx);
  vm.runInContext(source.slice(source.indexOf('function catOf('),source.indexOf('function ctxProject(')).split('function ctxProject(')[0],ctx);
  const query=ctx.normalizeIntent('Chỉ đường tới Emart Phan Huy Ích');
  assert.equal(ctx.catOf(query),'supermarket');
  assert.equal(ctx.namedPoiIndex([
    {name:'Co-opmart Liên Hiệp'},
    {name:'Emart Phan Huy Ích'},
  ],'Chỉ đường tới Emart Phan Huy Ích'),1);
});
test('non-JSON route failures show the HTTP status instead of a JSON parse error',async()=>{
  const ctx=vm.createContext({});
  extract('async function apiJson(', 'async function nearbyData(', ctx);
  await assert.rejects(ctx.apiJson({status:500,text:async()=> 'Internal Server Error'}),/HTTP 500 nhưng phản hồi không phải JSON/);
});
test('nearby amenities render as a place list with distance and photo',()=>{
  const ctx=vm.createContext({safeImageUrl:value=>value||'',escapeHtml:String,dist:value=>value+' m',
    NEAR_IC:{supermarket:'ST',park:'CV'},SHORT_LABEL:{supermarket:'Siêu thị',park:'Công viên'}});
  extract('function nearbyListMarkup(', 'async function loadNear(', ctx);
  const html=ctx.nearbyListMarkup([{category:'supermarket',item:{name:'Emart Phan Huy Ích',distance_m:448,address:'Gò Vấp',image_url:'https://example.com/emart.jpg'}},
    {category:'park',item:{name:'Công viên gần nhất',distance_m:900}}]);
  assert.match(html,/class="near-list"/);assert.equal((html.match(/class="near-row"/g)||[]).length,2);
  assert.match(html,/near-thumb" src="https:\/\/example\.com\/emart\.jpg/);
  assert.match(html,/Emart Phan Huy Ích/);assert.match(html,/448 m/);assert.match(html,/Công viên gần nhất/);
  assert.doesNotMatch(html,/near-grid|near-cell/);
});
test('selecting another house clears old overlays and sets origin before loading detail',()=>{
  const ctx=setup();ctx.focus(2);
  assert.equal(ctx.state.ctx.id,2);
  assert.equal(ctx.detailContext.id,2);
  assert.equal(ctx.ctxListing().id,2);
  assert.equal(ctx.clears,2);
  assert.equal(ctx.state.lastRoute,null);
  assert.equal(ctx.state.pendingPoi,null);
  assert.deepEqual(Array.from(ctx.center),[21.03,105.85]);
});
test('selecting a house without coordinates never uses another house for nearby distances',()=>{
  const ctx=setup();ctx.focus(3);
  assert.equal(ctx.ctxListing(),null);
  assert.equal(ctx.state.ctx.id,3);
  assert.equal(ctx.clears,2);
  assert.equal(ctx.center,undefined);
});
test('late nearby response from previous house does not redraw its amenities',async()=>{
  const ctx=setup();let complete;
  ctx.nearKey=l=>String(l?.id);
  ctx.$=()=>({});ctx.nearbyData=()=>new Promise(resolve=>{complete=resolve});
  let draws=0;ctx.showAmenIcons=()=>draws++;
  extract('async function loadNear(', 'const SHORT_LABEL=',ctx);
  const pending=ctx.loadNear(ctx.LIST[0]);
  ctx.focus(2);
  complete({categories:[{category:'school',items:[{name:'Old school',distance_m:500}]}]});
  await pending;
  assert.equal(draws,0);
});
test('all amenities response includes distance for every returned place',async()=>{
  const ctx=setup();ctx.alive=()=>true;ctx.drawNear=()=>{};ctx.escapeHtml=String;
  ctx.dist=m=>m+' m';ctx.nearChips=()=>[];ctx.chips=()=>{};
  ctx.nearbyPlaceCard=(item,category,detail)=>item.name+': '+detail;
  ctx.nearbyPlaceCards=items=>items.join('|');ctx.ai=async text=>{ctx.answer=text};
  ctx.nearbyData=async()=>({radius_m:3000,categories:[{category:'school',items:[
    {name:'School A',distance_m:200},{name:'School B',distance_m:550},
  ]}]});
  extract('async function sNearbyAll(', 'async function suggestNearby(', ctx);
  await ctx.sNearbyAll(1);
  assert.match(ctx.answer,/School A: Cách 200 m/);
  assert.match(ctx.answer,/School B: Cách 550 m/);
  assert.match(ctx.answer,/đường chim bay/);
});
test('map amenities retain POI coordinates, source house and distance labels',()=>{
  const ctx=setup();const markers=[];
  ctx.nearKey=l=>String(l.id);ctx.NEAR_COLOR={};ctx.NEAR_IC={school:'TH'};
  ctx.ROUTES=new Map();ctx.escapeHtml=String;ctx.shortName=String;ctx.dist=m=>m+' m';
  ctx.ic=html=>html;
  ctx.L={marker:(ll,options)=>{
    const marker={ll,html:options.icon,on(){return this},addTo(){markers.push(this);return this}};
    return marker;
  }};
  extract('function drawNear(', "map.on('move zoom'",ctx);
  ctx.drawNear(ctx.LIST[0],[{category:'school',items:[
    {id:10,name:'School A',lat:21.024,lng:105.845,distance_m:200},
    {id:11,name:'School B',lat:21.025,lng:105.846,distance_m:550},
  ]}],true,true,true);
  assert.equal(markers.length,2);
  assert.deepEqual(Array.from(markers[0].ll),[21.024,105.845]);
  assert.match(markers[0].html,/data-listing-key="1"/);
  assert.match(markers[0].html,/200 m · School A/);
  assert.match(markers[1].html,/550 m · School B/);
});
