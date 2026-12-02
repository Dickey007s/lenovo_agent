// Classic Figma desktop plugin. Run only in a design file where you want this additive review.
(async () => {
  const spec=BOARD_DATA,{boards}=spec;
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
