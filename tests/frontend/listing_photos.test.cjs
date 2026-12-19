const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('frontend/app.js','utf8');
test('long description is collapsed and source text is escaped',()=>{
  const ctx=vm.createContext({escapeHtml:s=>String(s).replaceAll('<','&lt;').replaceAll('>','&gt;')});
  vm.runInContext(source.slice(source.indexOf('function cleanListingSnippet('),source.indexOf('function hasExactAddress(')),ctx);
  vm.runInContext(source.slice(source.indexOf('function listingDescription('),source.indexOf('let photoViewer=')),ctx);
  assert.equal(ctx.listingDescription(''),'');
  assert.doesNotMatch(ctx.listingDescription('Nhà 3 phòng ngủ'),/<details/);
  const html=ctx.listingDescription('Mô tả căn nhà '.repeat(30));
  const preview=html.match(/<p class="listing-summary">(.*?)<\/p>/)[1];
  assert.ok(preview.length<=120);
  assert.match(html,/<details class="listing-description"><summary>Xem mô tả/);
  assert.doesNotMatch(html,/<details[^>]*\bopen\b/);
  const noisy='Nhà đẹp \\_\\_\\_\\_\\_\\_ Đường Bùi Quang Là';
  assert.doesNotMatch(ctx.cleanListingSnippet(noisy),/\\\\_|_{4,}/);
  assert.match(ctx.cleanListingSnippet(noisy),/Nhà đẹp.*Đường Bùi Quang Là/);
  const singleSeparators='Đường Bùi Quang Là - P.AHT \\_ (P.12 Gò Vấp cũ) - HCM. \\_ . Giá 6 tỷ';
  assert.doesNotMatch(ctx.cleanListingSnippet(singleSeparators),/\\_|(?:^|\s)_(?:\s|$)/);
  assert.match(ctx.cleanListingSnippet(singleSeparators),/Đường Bùi Quang Là.*P.12 Gò Vấp cũ.*Giá 6 tỷ/);
  assert.doesNotMatch(ctx.cleanListingSnippet(singleSeparators),/(?:^|\s)\.(?:\s|$)/);
});
test('photo viewer stays inside chat, cycles images, and restores focus after close',()=>{
  const controls=new Map();
  const el=selector=>{if(!controls.has(selector))controls.set(selector,{focus(){}});return controls.get(selector)};
  let focused=0,showCount=0,appendedToChat=false;const events={};
  const dialog={setAttribute(){},querySelector:el,querySelectorAll:()=>[el('.photo-prev'),el('.photo-next')],
    addEventListener:(name,cb)=>events[name]=cb,show(){this.open=true;showCount++},
    close(){this.open=false;events.close()},open:false};
  const dock={append(node){appendedToChat=node===dialog}};
  const ctx=vm.createContext({$:()=>dock,LIST:[{id:1,images:['https://example.com/1.jpg','https://example.com/2.jpg']}],
    propertyPhotos:l=>l.images,document:{activeElement:{focus(){focused++}},
      createElement:()=>dialog,getElementById:()=>dock}});
  vm.runInContext(source.slice(source.indexOf('let photoViewer='),source.indexOf('function money(')),ctx);
  ctx.openListingPhotos(1);
  assert.equal(showCount,1);assert.equal(appendedToChat,true);assert.equal(el('.photo-full').src,'https://example.com/1.jpg');
  el('.photo-next').onclick();assert.equal(el('.photo-full').src,'https://example.com/2.jpg');
  assert.equal(el('.photo-position').textContent,'Ảnh 2 / 2');
  el('.photo-next').onclick();assert.equal(el('.photo-full').src,'https://example.com/1.jpg');
  el('.photo-close').onclick();assert.equal(focused,1);assert.equal(dialog.open,false);
});

test('nearby place card renders its own photo and shows a fallback when absent',()=>{
  const ctx=vm.createContext({escapeHtml:String,safeImageUrl:value=>value||'',NEAR_IC:{park:'CV'},
    SHORT_LABEL:{park:'Công viên'},dist:value=>value+' m'});
  vm.runInContext(source.slice(source.indexOf('function nearbyPlaceCard('),source.indexOf('function fitPad(')),ctx);
  const withPhoto=ctx.nearbyPlaceCard({name:'Vườn Nhật',image_url:'https://commons.wikimedia.org/wiki/Special:FilePath/Garden.jpg'},'park','1 km');
  assert.match(withPhoto,/class="poi-photo" src="https:\/\/commons\.wikimedia\.org/);
  assert.match(withPhoto,/Nguồn ảnh ↗/);
  const withoutPhoto=ctx.nearbyPlaceCard({name:'Công viên gần đây'},'park','500 m');
  assert.match(withoutPhoto,/class="near-chat-fallback"/);
  assert.match(withoutPhoto,/Chưa có ảnh/);
});
