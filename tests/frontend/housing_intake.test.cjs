const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('frontend/app.js', 'utf8');
function setup() {
  const context = vm.createContext({
    state: {housing: {active:false, step:null, area:null, budget:null, requirements:null}},
    LIST: [], messages: [], queries: [],
    escapeHtml: String, chips() {}, setChatPresentation() {}, drawPins() {}, rail() {}, clearRoutes() {},
    nearLayer: {clearLayers() {}},
  });
  context.ai = async message => context.messages.push(message);
  context.sSearch = async (run, query) => context.queries.push(query);
  for (const [start,end] of [
    ['function normalizeIntent(', 'function isLegalIntent('],
    ['function isHousingStart(', 'function extractHousingArea('],
    ['function extractHousingArea(', 'function setChatPresentation('],
    ['function housingBudget(', 'async function sHousingIntake('],
    ['async function sHousingIntake(', 'async function sAmen('],
  ]) vm.runInContext(source.slice(source.indexOf(start), source.indexOf(end)), context);
  return context;
}
test('initial Hanoi request keeps house intent and extracts only the area', async () => {
  const ctx=setup();
  await ctx.sHousingIntake('tôi muốn tìm 1 số căn nhà ở hà nội', 1);
  assert.equal(ctx.state.housing.area, 'hà nội');
  assert.equal(ctx.queries.length, 1);
  assert.doesNotMatch(ctx.queries[0], /nhà hoặc căn hộ/);
});
test('a request for a few listings in Da Nang enters housing search instead of general chat', async () => {
  const ctx=setup();
  const query='Tìm vài căn ở Đà Nẵng';
  assert.equal(ctx.isHousingStart(query),true);
  await ctx.sHousingIntake(query,1);
  assert.equal(ctx.state.housing.area,'Đà Nẵng');
  assert.equal(ctx.queries.length,1);
  assert.match(ctx.queries[0],/tại Đà Nẵng,/);
  assert.doesNotMatch(ctx.queries[0],/tiêu chí bổ sung vài căn/);
});
test('bedroom criteria stay out of the area and replace stale criteria when changing districts', async () => {
  const ctx=setup();
  await ctx.sHousingIntake('Tìm nhà ở Hà Nội', 1);
  await ctx.sHousingIntake('Tìm nhà tại thành phố Hồ Chí Minh, quận Gò Vấp, 5 phòng ngủ', 2);
  assert.equal(ctx.state.housing.area, 'thành phố Hồ Chí Minh, quận Gò Vấp');
  assert.equal(ctx.state.housing.requirements, '5 phòng ngủ');
  assert.match(ctx.queries[1], /quận Gò Vấp, Việt Nam, tiêu chí bổ sung 5 phòng ngủ/);
  assert.doesNotMatch(ctx.queries[1], /Hà Nội|Tìm nhà ở/);
});
test('district refinement replaces Hanoi area rather than appending a new requirement', async () => {
  const ctx=setup();
  await ctx.sHousingIntake('tôi muốn tìm 1 số căn nhà ở hà nội', 1);
  await ctx.sHousingIntake('nhà ở hoàn kiếm hà nội', 2);
  assert.equal(ctx.state.housing.area, 'hoàn kiếm hà nội');
  assert.match(ctx.queries[1], /tại hoàn kiếm hà nội,/);
});
test('city followups remove conversational suffix and keep the latest budget', async () => {
  const ctx=setup();
  await ctx.sHousingIntake('Tìm nhà ở Bình Thạnh giá 3 tỷ', 1);
  await ctx.sHousingIntake('vậy ở hà nội thì sao', 2);
  assert.equal(ctx.state.housing.area, 'hà nội');
  assert.equal(ctx.state.housing.budget, '3 ty');
  assert.doesNotMatch(ctx.queries[1], /Bình Thạnh|thì sao/);
  await ctx.sHousingIntake('hồ chí minh', 3);
  assert.equal(ctx.state.housing.area, 'hồ chí minh');
  assert.match(ctx.queries[2], /tại hồ chí minh,/);
});
test('changing area clears stale state and waits instead of searching the previous city', async () => {
  const ctx=setup();
  await ctx.sHousingIntake('Tìm nhà ở Hà Nội', 1);
  await ctx.sHousingIntake('Đổi khu vực', 2);
  assert.equal(ctx.state.housing.area, null);
  assert.equal(ctx.queries.length, 1);
  await ctx.sHousingIntake('Hồ Chí Minh', 3);
  assert.match(ctx.queries[1], /tại Hồ Chí Minh,/);
});

test('choosing another listing replaces the previous selected detail', () => {
  const nodes=[];
  const ctx=vm.createContext({
    document: {
      querySelectorAll: () => nodes.slice(),
      createElement: () => ({
        querySelector: () => null, querySelectorAll: () => [],
        remove() { nodes.splice(nodes.indexOf(this),1); },
      }),
    },
    $: () => ({append: node => nodes.push(node)}),
    card: listing => listing.title,
    requestAnimationFrame() {},
  });
  vm.runInContext(source.slice(source.indexOf('function showListingDetail('),source.indexOf('function focus(')),ctx);
  for(const title of ['A','B','C'])ctx.showListingDetail({title});
  assert.deepEqual(nodes.map(node=>node.innerHTML),['C']);
  ctx.showListingDetail({title:'D'});
  assert.deepEqual(nodes.map(node=>node.innerHTML),['D']);
});

test('photo quality accepts usable originals and rejects thumbnails, logos and broken images', () => {
  const ctx=vm.createContext({Math});
  vm.runInContext(source.slice(source.indexOf('function isUsablePhotoSize('),source.indexOf('function imageAvailable(')),ctx);
  assert.equal(ctx.isUsablePhotoSize(526,315),true);
  assert.equal(ctx.isUsablePhotoSize(960,1280),true);
  assert.equal(ctx.isUsablePhotoSize(283,141),false);
  assert.equal(ctx.isUsablePhotoSize(800,100),false);
  assert.equal(ctx.isUsablePhotoSize(0,0),false);
});

test('strict budget qualifiers survive conversational query construction',async () => {
  const ctx=setup();
  await ctx.sHousingIntake('Tìm nhà ở Hà Nội dưới 7 tỷ',1);
  assert.equal(ctx.state.housing.budget,'dưới 7 ty');
  assert.match(ctx.queries[0],/tại Hà Nội, Việt Nam, dưới 7 ty/);
  assert.doesNotMatch(ctx.queries[0],/khoảng dưới/);
  await ctx.sHousingIntake('tối đa 5 tỷ',2);
  assert.equal(ctx.state.housing.budget,'tối đa 5 ty');
  assert.match(ctx.queries[1],/Việt Nam, tối đa 5 ty/);
});

test('commune and town requests preserve their parent province',async()=>{
  const ctx=setup();
  await ctx.sHousingIntake('Tìm nhà tại xã Long Đức, tỉnh Đồng Nai dưới 3 tỷ',1);
  assert.equal(ctx.state.housing.area,'xã Long Đức, tỉnh Đồng Nai');
  assert.match(ctx.queries[0],/xã Long Đức, tỉnh Đồng Nai/);
  await ctx.sHousingIntake('thị trấn Liên Nghĩa, huyện Đức Trọng, tỉnh Lâm Đồng',2);
  assert.equal(ctx.state.housing.area,'thị trấn Liên Nghĩa, huyện Đức Trọng, tỉnh Lâm Đồng');
});
test('ward followup retains city context and changing province clears it',async()=>{
  const ctx=setup();await ctx.sHousingIntake('Tìm nhà ở Hà Nội',1);
  await ctx.sHousingIntake('phường Phương Liệt',2);
  assert.equal(ctx.state.housing.area,'phường Phương Liệt, Hà Nội');
  await ctx.sHousingIntake('Tìm nhà tại tỉnh Đồng Nai',3);
  await ctx.sHousingIntake('xã Long Đức',4);
  assert.equal(ctx.state.housing.area,'xã Long Đức, Đồng Nai');
  assert.doesNotMatch(ctx.queries.at(-1),/Hà Nội/);
});
test('ambiguous commune asks for parent province before searching and keeps budget',async()=>{
  const ctx=setup();await ctx.sHousingIntake('Tìm nhà ở xã An Bình dưới 3 tỷ',1);
  assert.equal(ctx.queries.length,0);assert.match(ctx.messages.at(-1),/tỉnh\/thành phố/);
  await ctx.sHousingIntake('tỉnh Đồng Nai',2);
  assert.equal(ctx.state.housing.area,'xã An Bình, tỉnh Đồng Nai');
  assert.match(ctx.queries[0],/dưới 3 ty/);
});
test('provinces outside previous shortlist and accentless commune requests are handled',async()=>{
  const ctx=setup();await ctx.sHousingIntake('Tìm nhà Thái Nguyên',1);
  assert.equal(ctx.state.housing.area,'Thái Nguyên');
  await ctx.sHousingIntake('tim nha o xa Long Duc, tinh Dong Nai',2);
  assert.equal(ctx.state.housing.area,'xa Long Duc, tinh Dong Nai');
});
