// Classic Figma desktop plugin. Run only in a design file where you want this additive review.
(async () => {
  const spec={"title":"周会待办核对","run":"harness:10c2e26f1b4c43fbb84e472f2fdbd984","version":13,"boards":[{"id":"candidates","section":"确认范围","title":"周会候选待办","meta":"模型拆分 · 3 项候选","rows":[["01","整理招聘岗位要求","外卖商户 BD 岗位的学历与沟通要求；保留原文中的放宽条件。"],["02","核对财务往来","只核对指定科目，不推断核销或风险。"],["03","整理入职安排","只摘录指定员工的日期、岗位和特殊备注。"]],"foot":"确认前，启动请求为 0。","links":[["查看本次选择","selection"]]},{"id":"selection","section":"确认范围","title":"本次只办理招聘项","meta":"1 项纳入 · 2 项未纳入","rows":[["纳入","最终确认的指令","从《外卖商户BD岗位JD.docx》整理岗位学历和沟通要求，保留优秀者可放宽的条件，附原文，不评价候选人。"],["未选","财务往来","未发送启动请求。"],["未选","入职安排","未发送启动请求。"]],"foot":"启动请求只带最终指令，不附整份纪要。","links":[["查看运行回执","receipt"],["返回候选","candidates"]]},{"id":"receipt","section":"执行结果","title":"招聘待办已完成","meta":"1 / 1 项完成 · 单主控执行","rows":[["结果","学历要求","学历要求为大专及以上学历，优秀者可放宽。"],["结果","沟通要求","沟通要求为具备极强的沟通表达能力和谈判技巧，能说服老板，也能“接地气”地解决问题。"]],"foot":"2 条发现均有来源定位；不等于已经人工验收。","links":[["查看分工依据","route"],["核对两条原文","anchors"],["返回本次选择","selection"]]},{"id":"route","section":"执行结果","title":"为什么没有委派？","meta":"服务端路线 · 单主控","rows":[["输入","1 个工作单元，1 份来源材料","已校验 1 个工作单元，涉及 1 份来源材料。"],["准入","不满足独立分支门槛","独立分支少于 2 条，保持单 Controller 以避免伪造并行度。"],["用量","3 次调用，不是 3 个 Agent","调用预算记模型工作，不代表另有三名执行者。"]],"foot":"这是该次运行的准入理由，不是节时或净收益预测。","links":[["返回运行回执","receipt"]]},{"id":"anchors","section":"执行结果","title":"核对岗位原文","meta":"外卖商户BD岗位JD.docx","rows":[["第 10 行","学历背景","学历背景： 大专及以上学历（优秀者可放宽）。"],["第 11 行","核心素质","核心素质： 具备极强的沟通表达能力和谈判技巧，能说服老板，也能“接地气”地解决问题。"]],"foot":"行号是安全预览的位置，不是 Word 页码。","links":[["返回运行回执","receipt"]]}]},{boards}=spec;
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
      const n=frame(null,prefix+b.title,660,'VERTICAL',12,white);frames.set(b.id,n);n.x=startX+(i%3)*760;n.y=startY+Math.floor(i/3)*840;
      n.paddingLeft=n.paddingRight=36;n.paddingTop=n.paddingBottom=30;n.minHeight=600;
      addText(n,'路径',spec.title+'   /   '+b.section+'   /   只读回放',14,dim);
      addText(n,'标题',b.title,30,ink,true);addText(n,'状态',b.meta,16,blue);
      for(const lane of b.lanes||[]){
        const laneFrame=frame(n,lane.title,588,'VERTICAL',8);laneFrame.layoutSizingHorizontal='FILL';
        addText(laneFrame,'待办',lane.title,19,ink,true);
        const strip=frame(laneFrame,'流程',588,'HORIZONTAL',8);
        for(const [label,state,tone] of lane.steps){const chip=addNode(strip,stage.createInstance());chip.name=label;chip.fills=paint(palette[tone]);
          chip.findOne(c=>c.name==='阶段').characters=label;chip.findOne(c=>c.name==='进展').characters=state}
        addText(laneFrame,'详情入口',lane.cta,14,blue,true);buttons.push([laneFrame,lane.to]);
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
