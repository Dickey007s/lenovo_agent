// Classic Figma desktop plugin. Run only in a design file where you want this additive review.
(async () => {
  const spec={"title":"图11 · 交接路线依据","start":"design-0","prefix":"D2 · 查证路线 / ","boards":[{"id":"design-0","section":"逐项核对 / R19","title":"准备入职交接表","meta":"限定规则回放 · 0 / 2 栏可确定 · 已查 0 项","lanes":[{"title":"软件权限空间","steps":[["岗位原文","尚未查阅","pending"],["适用备注","待核对","wait"],["交接值","待补依据","pending"]],"cta":"软件权限空间：所缺依据","to":"basis"},{"title":"独立工位","steps":[["岗位原文","尚未查阅","pending"],["适用备注","待核对","wait"],["交接值","待补依据","pending"]],"cta":"独立工位：所缺依据","to":"basis"}],"rows":[],"foot":"只整理表格。没有开通账号、分配工位或运行子 Agent。","links":[["收起全部流程","design-0-folded"],["查岗位记录","design-1"],["对照整行读取","whole"]],"foldSummary":["完整软件清单待核对","是否独立工位待核对"]},{"id":"design-1","section":"逐项核对 / R19","title":"准备入职交接表","meta":"限定规则回放 · 0 / 2 栏可确定 · 已查 1 项","lanes":[{"title":"软件权限空间","steps":[["岗位原文","已核对","done"],["适用备注","待核对","wait"],["交接值","待补依据","pending"]],"cta":"软件权限空间：所缺依据","to":"basis"},{"title":"独立工位","steps":[["岗位原文","已核对","done"],["适用备注","待核对","wait"],["交接值","待补依据","pending"]],"cta":"独立工位：所缺依据","to":"basis"}],"rows":[["已核原文","岗位记录","入职时间表 R19：设计。"]],"foot":"只整理表格。没有开通账号、分配工位或运行子 Agent。","links":[["查是否禁用设计专属软件","design-2"],["返回起点","design-0"]]},{"id":"design-2","section":"逐项核对 / R19","title":"准备入职交接表","meta":"限定规则回放 · 1 / 2 栏可确定 · 已查 2 项","lanes":[{"title":"软件权限空间","steps":[["岗位原文","已核对","done"],["适用备注","依据足够","done"],["交接值","通用软件","done"]],"cta":"软件权限空间：评审依据","to":"sources"},{"title":"独立工位","steps":[["岗位原文","已核对","done"],["适用备注","待核对","wait"],["交接值","待补依据","pending"]],"cta":"独立工位：所缺依据","to":"basis"}],"rows":[["已核原文","是否禁用设计专属软件","入职时间表 R19：是。"]],"foot":"只整理表格。没有开通账号、分配工位或运行子 Agent。","links":[["查是否共享工位","design-3"],["返回起点","design-0"]]},{"id":"design-3","section":"逐项核对 / R19","title":"准备入职交接表","meta":"限定规则回放 · 2 / 2 栏可确定 · 已查 3 项","lanes":[{"title":"软件权限空间","steps":[["岗位原文","已核对","done"],["适用备注","依据足够","done"],["交接值","通用软件","done"]],"cta":"软件权限空间：评审依据","to":"sources"},{"title":"独立工位","steps":[["岗位原文","已核对","done"],["适用备注","依据足够","done"],["交接值","否","done"]],"cta":"独立工位：评审依据","to":"sources"}],"rows":[["已核原文","是否共享工位","入职时间表 R19：是。"]],"foot":"只整理表格。没有开通账号、分配工位或运行子 Agent。","links":[["返回起点","design-0"],["为何不增派","basis"]]},{"id":"ops-0","section":"逐项核对 / R17","title":"准备入职交接表","meta":"限定规则回放 · 0 / 2 栏可确定 · 已查 0 项","lanes":[{"title":"软件权限空间","steps":[["岗位原文","尚未查阅","pending"],["适用备注","待核对","wait"],["交接值","待补依据","pending"]],"cta":"软件权限空间：所缺依据","to":"basis"},{"title":"独立工位","steps":[["岗位原文","尚未查阅","pending"],["适用备注","待核对","wait"],["交接值","待补依据","pending"]],"cta":"独立工位：所缺依据","to":"basis"}],"rows":[],"foot":"只整理表格。没有开通账号、分配工位或运行子 Agent。","links":[["查岗位记录","ops-1"],["返回起点","design-0"]]},{"id":"ops-1","section":"逐项核对 / R17","title":"准备入职交接表","meta":"限定规则回放 · 2 / 2 栏可确定 · 已查 1 项","lanes":[{"title":"软件权限空间","steps":[["岗位原文","已核对","done"],["适用备注","依据足够","done"],["交接值","通用软件","done"]],"cta":"软件权限空间：评审依据","to":"sources"},{"title":"独立工位","steps":[["岗位原文","已核对","done"],["适用备注","依据足够","done"],["交接值","否","done"]],"cta":"独立工位：评审依据","to":"sources"}],"rows":[["已核原文","岗位记录","入职时间表 R17：运营。"]],"foot":"只整理表格。没有开通账号、分配工位或运行子 Agent。","links":[["返回起点","design-0"],["为何不增派","basis"]]},{"id":"whole","section":"整行已授权 / R19","title":"一次核对，两栏均可交","meta":"限定规则回放 · 2 / 2 栏可确定 · 已查 1 次整行","rows":[["软件范围","仅全员通用","大象 IM、学城文档、Microsoft 365"],["独立工位","否","设计行同时注明不开通设计软件权限、共享工位。"]],"foot":"已获准整行读取时，不拆成三次查询。两种读取方式都是研究对照，不是权限绕行。","links":[["返回逐项核对","design-0"],["切换运营样例","ops-0"],["为何不增派","basis"]]},{"id":"basis","section":"路线依据","title":"这里缺的是原文，不是读者","meta":"研究对照 · 不是当前任务的收益预测","rows":[["缺原文","只补能改变交接值的事实","设计岗是否禁设计软件，决定软件栏；是否共享工位，决定工位栏。"],["可判定","运营行可以提前结束","在本回放的四类备注中，运营岗的软件和工位均不受它们影响。"],["未证明","多读一遍不增加来源","同资料独立复核可能减少误读，但本例不把这种可能性算作已验证收益。"]],"foot":"自由文本或未知规则不能按四类枚举放行。只要未确认适用范围，就停在补证。","links":[["对照运营行","ops-0"],["遇到未知备注","unknown"],["返回起点","design-0"]]},{"id":"unknown","section":"规则适用范围","title":"备注不在已核实规则内","meta":"域未核实 · 暂不填交接值","rows":[["待补","补充有效的分配依据","自由备注可能规定新的软件或工位例外。不能用已知四类备注覆盖所有情形。"],["未启动","没有派读者代猜","本页不签批、不登记资产，也不把用户未回复当作默认同意。"]],"foot":"这是范围异常的设计分支，不是 R19 的实测结果。","links":[["返回路线依据","basis"],["返回起点","design-0"]]},{"id":"sources","section":"交接依据","title":"岗位规则与个人备注","meta":"档案切片 · 不显示姓名或联系人","rows":[["规则","入职物资权限软件分配.pdf，第 2 页","软件和工位先取岗位默认值，个人备注覆盖对应栏，多条例外同时生效。"],["R19","入职时间表，第 19 行","设计；不开通设计软件权限、共享工位。"],["R17","入职时间表，第 17 行","运营；特殊备注为空。"]],"foot":"此页是评审对照答案。打开不会把原文自动记入任何样例的已查进度。","links":[["返回起点","design-0"],["对照整行读取","whole"]]},{"id":"design-0-folded","section":"逐项核对 / R19","title":"准备入职交接表","meta":"限定规则回放 · 0 / 2 栏可确定 · 已查 0 项","lanes":[{"title":"软件权限空间","steps":[["岗位原文","尚未查阅","pending"],["适用备注","待核对","wait"],["交接值","待补依据","pending"]],"cta":"软件权限空间：所缺依据","to":"basis"},{"title":"独立工位","steps":[["岗位原文","尚未查阅","pending"],["适用备注","待核对","wait"],["交接值","待补依据","pending"]],"cta":"独立工位：所缺依据","to":"basis"}],"rows":[],"foot":"只整理表格。没有开通账号、分配工位或运行子 Agent。","links":[["展开全部流程","design-0"],["查岗位记录","design-1"],["对照整行读取","whole"]],"foldSummary":["完整软件清单待核对","是否独立工位待核对"],"folded":true}]},{boards}=spec;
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
