// Classic Figma desktop plugin. Run only in a design file where you want this additive review.
(async () => {
  const spec={"title":"待办流程核对","start":"live","prefix":"D2 · 两种停点 v2 / ","boards":[{"id":"live","section":"真实模型","title":"多任务待办","meta":"真实模型记录 · 1 / 2 项已完成 · 两项各由一个主控执行","foldSummary":["只读授权不足，未启动分析","已完成，学历要求可定位到原文"],"lanes":[{"title":"01  核对入职权限例外","steps":[["制定计划","已完成","done"],["核对权限","超出只读范围","blocked"],["交付结论","本轮未启动","pending"]],"cta":"查看为何未启动","to":"blocked"},{"title":"02  摘录岗位学历要求","steps":[["制定计划","已完成","done"],["核对岗位原文","已完成","done"],["交付摘录","可定位原文","done"]],"cta":"核对学历与放宽条件","to":"source"}],"rows":[],"foot":"两项来自同一份纪要。没有子 Agent，也没有创建审批事项。","links":[["收起全部流程","live-folded"],["对照模拟记录","sim"]]},{"id":"sim","section":"演示模拟","title":"多任务待办","meta":"模拟记录 · 1 / 2 项已完成","foldSummary":["待你判断，尚未交付","流程已结束，但未答到学历要求"],"lanes":[{"title":"01  核对入职权限例外","steps":[["核对材料","已分析","done"],["判断权限例外","待你判断","wait"],["交付结论","等待判断","pending"]],"cta":"查看待判断的问题","to":"judgment"},{"title":"02  摘录岗位学历要求","steps":[["制定计划","已完成","done"],["核对岗位原文","已分析","done"],["交付摘录","流程已结束","done"]],"cta":"检查实际交付内容","to":"mismatch"}],"rows":[],"foot":"本次模拟没有调用模型。流程已结束，不代表答对了学历。","links":[["收起全部流程","sim-folded"],["对照真实记录","live"]]},{"id":"blocked","section":"真实模型 / 权限项","title":"超出只读范围","meta":"规划已采用 · 分析未启动","rows":[["原因","计划要求人工判断","自动只读运行不能接下这一步，所以停在分析之前。"],["回执","没有待审批的事项","仅发生一次规划调用。没有分析结果，也没有可提交的决断请求。"]],"foot":"未开通权限，未向负责人提交申请。","links":[["返回真实记录","live"],["比较模拟停点","judgment"]]},{"id":"judgment","section":"演示模拟 / 权限项","title":"待你判断","meta":"已形成一个需要负责人判断的问题","rows":[["冲突","现有备注与未批准申请不一致","是维持现规则，还是准备变更申请？本次回放没有代人选择。"],["影响","仅这一项等待判断","另一条岗位摘录可独立结束。打开这里不会批准权限。"]],"foot":"这是模拟中的待判断节点，不是实际审批或发送申请。","links":[["返回模拟记录","sim"],["比较真实停点","blocked"]]},{"id":"source","section":"真实模型 / 岗位项","title":"学历要求与依据","meta":"岗位项已交付 · 单主控 · 无子 Agent","rows":[["结论","大专及以上学历","保留例外：优秀者可放宽。"],["第 10 行","外卖商户BD岗位JD.docx","学历背景： 大专及以上学历（优秀者可放宽）。"]],"foot":"已核对行号和摘录，不是为候选人作录用判断。","links":[["返回真实记录","live"],["比较模拟交付","mismatch"]]},{"id":"mismatch","section":"演示模拟 / 岗位项","title":"流程结束，内容未交对","meta":"请求学历 · 实际只摘出职位名称","rows":[["已结束","岗位项不再有待处理节点","这是系统进度，不是内容验收结论。"],["未答到","缺少学历及放宽条件","只看完成标记，会漏掉这份摘录没有回答原问题。"]],"foot":"此处是设计评审核对，不代表系统运行时自动发现了这个错误。","links":[["返回模拟记录","sim"],["比较真实交付","source"]]},{"id":"live-folded","section":"真实模型","title":"多任务待办","meta":"真实模型记录 · 1 / 2 项已完成 · 两项各由一个主控执行","foldSummary":["只读授权不足，未启动分析","已完成，学历要求可定位到原文"],"lanes":[{"title":"01  核对入职权限例外","steps":[["制定计划","已完成","done"],["核对权限","超出只读范围","blocked"],["交付结论","本轮未启动","pending"]],"cta":"查看为何未启动","to":"blocked"},{"title":"02  摘录岗位学历要求","steps":[["制定计划","已完成","done"],["核对岗位原文","已完成","done"],["交付摘录","可定位原文","done"]],"cta":"核对学历与放宽条件","to":"source"}],"rows":[],"foot":"两项来自同一份纪要。没有子 Agent，也没有创建审批事项。","links":[["展开全部流程","live"],["对照模拟记录","sim"]],"folded":true},{"id":"sim-folded","section":"演示模拟","title":"多任务待办","meta":"模拟记录 · 1 / 2 项已完成","foldSummary":["待你判断，尚未交付","流程已结束，但未答到学历要求"],"lanes":[{"title":"01  核对入职权限例外","steps":[["核对材料","已分析","done"],["判断权限例外","待你判断","wait"],["交付结论","等待判断","pending"]],"cta":"查看待判断的问题","to":"judgment"},{"title":"02  摘录岗位学历要求","steps":[["制定计划","已完成","done"],["核对岗位原文","已分析","done"],["交付摘录","流程已结束","done"]],"cta":"检查实际交付内容","to":"mismatch"}],"rows":[],"foot":"本次模拟没有调用模型。流程已结束，不代表答对了学历。","links":[["展开全部流程","sim"],["对照真实记录","live"]],"folded":true}]},{boards}=spec;
  const page=figma.currentPage, prefix=spec.prefix||'D2 · 范围与分工 / ';
  if(page.children.some(n=>n.name.startsWith(prefix))){figma.closePlugin('当前页已经有本组评审图，未覆盖。');return}
  const created=[], frames=new Map(), buttons=[];
  const ink='#20262D', dim='#485967', blue='#1C53A0', line='#D6DFE5', white='#FFFFFF';
  function paint(hex){return [{type:'SOLID',color:{r:parseInt(hex.slice(1,3),16)/255,g:parseInt(hex.slice(3,5),16)/255,b:parseInt(hex.slice(5,7),16)/255}}]}
  try {
    const available=await figma.listAvailableFontsAsync();
    const family=['Noto Sans SC','Microsoft YaHei','Source Han Sans CN','Inter'].find(f=>available.some(x=>x.fontName.family===f&&x.fontName.style==='Regular'));
    if(!family)throw Error('缺少可用正文字体');
    const regular={family,style:'Regular'}, bold=(available.find(x=>x.fontName.family===family&&['Bold','SemiBold','Semi Bold'].includes(x.fontName.style))||{fontName:regular}).fontName;
    await figma.loadFontAsync(regular);await figma.loadFontAsync(bold);
    const startX=0, startY=Math.max(0,...page.children.map(n=>n.y+n.height))+160;
    const layout=(node,direction,spacing)=>{node.layoutMode=direction;node.primaryAxisSizingMode='AUTO';node.counterAxisSizingMode='FIXED';node.itemSpacing=spacing;node.clipsContent=false};
    function addNode(parent,node){if(parent)parent.appendChild(node);else created.push(node);return node}
    function addText(parent,name,value,size,color,strong=false){
      const n=addNode(parent,figma.createText());n.name=name;n.fontName=strong?bold:regular;n.fontSize=size;n.characters=value;n.fills=paint(color);
      n.textAutoResize='HEIGHT';n.layoutSizingHorizontal='FILL';return n;
    }
    function frame(parent,name,w,direction,space,bg){
      const n=addNode(parent,figma.createFrame());n.name=name;n.resize(w,50);layout(n,direction,space);n.fills=bg?paint(bg):[];return n;
    }
    const comp=addNode(null,figma.createComponent());comp.name=prefix+'资料行组件';comp.x=startX-660;comp.y=startY;
    comp.resize(580,92);layout(comp,'VERTICAL',4);comp.fills=[];comp.paddingTop=12;comp.paddingBottom=12;
    comp.strokes=paint(line);comp.strokeTopWeight=0;comp.strokeLeftWeight=0;comp.strokeRightWeight=0;comp.strokeBottomWeight=1;
    for(const [i,n] of ['状态','标题','正文'].entries())addText(comp,n,n,[13,18,15][i],[dim,ink,dim][i],i===1);
    let stage;
    const palette={done:'#DCF2E2',wait:'#FFF0BD',blocked:'#FADFD9',pending:'#E9EEF2',bad:'#FADFD9'};
    if(boards.some(b=>b.lanes)){
      stage=addNode(null,figma.createComponent());stage.name=prefix+'流程节点组件';stage.x=startX-660;stage.y=startY+170;
      stage.resize(174,60);layout(stage,'VERTICAL',2);stage.paddingLeft=stage.paddingRight=10;stage.paddingTop=stage.paddingBottom=8;
      stage.cornerRadius=4;addText(stage,'阶段','阶段',14,ink,true);addText(stage,'进展','状态',13,dim);
    }
    for(const [i,b] of boards.entries()){
      const n=frame(null,prefix+b.title+(b.foldSummary?' / '+b.section+(b.folded?' / 收起':' / 展开'):''),660,'VERTICAL',12,white);frames.set(b.id,n);n.x=startX+(i%3)*760;n.y=startY+Math.floor(i/3)*840;
      n.paddingLeft=n.paddingRight=36;n.paddingTop=n.paddingBottom=30;n.minHeight=600;
      addText(n,'路径',spec.title+'   /   '+b.section+'   /   只读回放',14,dim);
      addText(n,'标题',b.title,30,ink,true);addText(n,'状态',b.meta,16,blue);
      for(const [li,lane] of (b.lanes||[]).entries()){
        const laneFrame=frame(n,lane.title,588,'VERTICAL',8);laneFrame.layoutSizingHorizontal='FILL';
        addText(laneFrame,'待办',lane.title,19,ink,true);
        if(b.foldSummary)addText(laneFrame,'本项状态',b.foldSummary[li],15,dim);
        if(!b.folded){
        const strip=frame(laneFrame,'流程',588,'HORIZONTAL',8);
        for(const [label,state,tone] of lane.steps){const chip=addNode(strip,stage.createInstance());chip.name=label;chip.fills=paint(palette[tone]);
          chip.findOne(c=>c.name==='阶段').characters=label;chip.findOne(c=>c.name==='进展').characters=state}
        }addText(laneFrame,'详情入口',lane.cta,14,blue,true);buttons.push([laneFrame,lane.to]);
      }
      for(const [status,title,body] of b.rows){const row=addNode(n,comp.createInstance());row.name=title;row.layoutSizingHorizontal='FILL';
        for(const [k,v] of Object.entries({状态:status,标题:title,正文:body})){const t=row.findOne(c=>c.type==='TEXT'&&c.name===k);t.characters=v}}
      addText(n,'证据边界',b.foot,14,dim);
      const nav=frame(n,'页面导航',588,'HORIZONTAL',8);nav.layoutSizingHorizontal='FILL';
      for(const [j,[label,dest]] of b.links.entries()){
        const btn=frame(nav,label,148,'VERTICAL',0,j===0?blue:'#EEF3F7');btn.cornerRadius=4;btn.paddingLeft=btn.paddingRight=9;btn.paddingTop=btn.paddingBottom=8;
        const t=addText(btn,'按钮文字',label,14,j===0?white:blue,true);t.textAlignHorizontal='CENTER';buttons.push([btn,dest]);
      }
    }
    for(const [btn,dest] of buttons)await btn.setReactionsAsync([{trigger:{type:'ON_CLICK'},actions:[{type:'NODE',destinationId:frames.get(dest).id,navigation:'NAVIGATE',transition:null,preserveScrollPosition:false}]}]);
    page.selection=[frames.get(spec.start||'candidates')];figma.viewport.scrollAndZoomIntoView(page.selection);
    figma.closePlugin('已新增 '+boards.length+' 个可编辑画板，不会启动任务。');
  }catch(error){for(const n of created.reverse())if(!n.removed)n.remove();figma.closePlugin('生成中止：'+String(error))}
})();
