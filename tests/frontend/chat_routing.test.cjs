const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const source=fs.readFileSync('frontend/app.js','utf8');
function backendContext(fetch){
  const elements=[];
  const ctx=vm.createContext({AbortController,sessionId:'test',alive:()=>true,scrollDm(){},
    document:{createElement:()=>({removed:false,remove(){this.removed=true;}})},
    $:()=>({appendChild:e=>elements.push(e)}),fetch,
    setTimeout(callback){ctx.expire=callback;return 1},clearTimeout(){ctx.timerCleared=true;},
  });
  vm.runInContext(source.slice(source.indexOf('let pendingBackend='),source.indexOf('function toast(')),ctx);
  ctx.elements=elements;return ctx;
}
test('backend chat renders real line breaks between messages',async()=>{
  const ctx=backendContext(async()=>({ok:true,json:async()=>({messages:[{content:'Dòng 1'},{content:'Dòng 2'}]})}));
  await ctx.askBackend('Xin chào',1);
  assert.equal(ctx.elements[0].textContent,'Dòng 1\nDòng 2');
  assert.equal(ctx.timerCleared,true);
});
test('switching tasks aborts a pending chat and removes its loading indicator',async()=>{
  let signal;
  const ctx=backendContext((url,options)=>new Promise((resolve,reject)=>{
    signal=options.signal;signal.addEventListener('abort',()=>reject(new Error('aborted')));
  }));
  const pending=ctx.askBackend('Xin chào',1);ctx.cancelPendingBackend();await pending;
  assert.equal(signal.aborted,true);
  assert.equal(ctx.elements[0].removed,true);
  assert.equal(ctx.timerCleared,true);
});
test('a chat deadline produces an actionable message instead of endless dots',async()=>{
  const ctx=backendContext((url,options)=>new Promise((resolve,reject)=>{
    options.signal.addEventListener('abort',()=>reject(new Error('aborted')));
  }));
  const pending=ctx.askBackend('Xin chào',1);ctx.expire();await pending;
  assert.match(ctx.elements[0].textContent,/30 giây/);
  assert.equal(ctx.elements[0].removed,false);
});
test('the lowest-price suggestion uses the existing listings instead of searching again',()=>{
  const ctx=vm.createContext({state:{searched:true,housing:{active:true}},activeLearningSession:null,
    chatPresentation:'compact',isStudyExit:()=>false,projectFaqQuestion:()=>false,
    isLegalIntent:()=>false,isExplicitHousingSearch:()=>false,
    sCheap(){},sOther(){},sBook(){},sArea(){},
  });
  vm.runInContext(source.slice(source.indexOf('function route(q)'),source.indexOf('const recentQueries=')),ctx);
  assert.equal(ctx.route('Căn nào có giá thấp nhất?'),ctx.sCheap);
  assert.equal(ctx.route('Căn nào rẻ nhất?'),ctx.sCheap);
});
test('an explicit housing request exits quiz mode and disables obsolete answers',async()=>{
  const buttons=[{disabled:false},{disabled:false}];
  const ctx=vm.createContext({run:0,activeLearningSession:'old-session',recentQueries:[],
    lastQuestion:'',cancelPendingBackend(){},showAppPage(){},renderRecentQueries(){},
    document:{querySelectorAll:()=>buttons},isHousingStart:()=>true,
    dockOn(){assert.equal(ctx.activeLearningSession,null)},user(){},$:()=>({value:''}),
    route:()=>async()=>{},
  });
  vm.runInContext(source.slice(source.indexOf('async function ask(q)'),source.indexOf('/* ---------- giọng nói')),ctx);
  await ctx.ask('Tìm nhà ở Hà Nội');
  assert.equal(ctx.activeLearningSession,null);
  assert.equal(buttons.every(button=>button.disabled),true);
});
