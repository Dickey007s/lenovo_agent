// Run from the repository root with the bundled @oai/artifact-tool runtime.
import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { constants } from "node:fs";
import assert from "node:assert/strict";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

const base = path.resolve("docs/todos");
const out = path.resolve(process.argv[2] ?? "docs/设计方案/三场景会议验收台账_v1.xlsx");
const source = await fs.readFile(path.join(base,"DELEGATION-BENEFIT-DEFINITION-ACCEPTANCE-20261113.md"),"utf8");
const gates = await fs.readFile(path.join(base,"MEETING-REVIEW-GATES-20261122.md"),"utf8");
const tableRows = (s,re) => s.split(/\r?\n/).filter(l=>re.test(l)).map(l=>l.slice(1,-1).split("|").map(x=>x.trim()));
const items = tableRows(source,/^\| DB-\d{3} \|/);
assert.equal(items.length,67);
for (const [id,title,state] of [["DB-068","弱引用逐条复核","Assistant reviewed"],["DB-069","v2 离线合同","限定离线验证"]]) {
  const l = source.split(/\r?\n/).find(x=>x.startsWith("2026-11-19 / "+id+"："));
  assert.ok(l);
  items.push([id,title,"见原记录全文",l.split("：").slice(1).join("："),"原台账的 11 月 19 日补记",state]);
}
assert.deepEqual(items.map(r=>r[0]),Array.from({length:69},(_,i)=>"DB-"+String(i+1).padStart(3,"0")));
const review = tableRows(gates,/^\| (MT|CT)-/);
assert.equal(new Set(review.map(r=>r[0])).size,review.length);
const links=[];
for(const r of review){
  assert.equal(r.length,6);
  const match=r[4].match(/^\[([^\]]+)\]\(([^)]+)\)$/);
  assert.ok(match,r[4]);
  const abs=path.resolve(base,match[2]);
  await fs.access(abs);
  links.push(path.relative(path.dirname(out),abs).split(path.sep).join("/"));
  r[4]=match[1];
}
const book=Workbook.create();
const summary=book.worksheets.add("会议总览"), stages=book.worksheets.add("阶段验收"), db=book.worksheets.add("委派原台账");
const font="Microsoft YaHei";
const legend=["评审决定","登记人","评审日期","本次评审依据或纪要位置","登记检查"];
const choices=["通过","补证","不通过","暂缓"];
function build(sheet,labels,rows,widths) {
  const h=rows.length+1;
  const rg=(s)=>sheet.getRange(s);
  rg("A1:K1").values=[[...labels,...legend]];
  rg("A2:F"+h).values=rows;
  rg("A1:K"+h).format.font={name:font,size:10,color:"#173830"};
  rg("A1:K"+h).format.wrapText=true;
  rg("A1:K"+h).format.verticalAlignment="center";
  rg("A2:K"+h).format.rowHeight=88;
  rg("A1:K1").format.rowHeight=34;
  rg("A1:K1").format.fill="#145549";
  rg("A1:K1").format.font={name:font,size:11,bold:true,color:"#FFFFFF"};
  rg("G2:J"+h).format.fill="#FFF4CE";
  rg("I2:I"+h).format.numberFormat="yyyy-mm-dd";
  rg("G2:G"+h).dataValidation={rule:{type:"list",values:choices}};
  rg("I2:I"+h).dataValidation={rule:{type:"date",operator:"between",formula1:"DATE(2000,1,1)",formula2:"DATE(2100,12,31)"}};
  rg("K2:K"+h).formulas=rows.map((_,i)=>{
    const n=i+2;
    return ['=IF(COUNTA(G'+n+':J'+n+')=0,"未登记",IF(AND(OR('+choices.map(c=>'G'+n+'="'+c+'"').join(",")+'),LEN(TRIM(H'+n+'))>0,ISNUMBER(I'+n+'),I'+n+'>=DATE(2000,1,1),I'+n+'<=DATE(2100,12,31),LEN(TRIM(J'+n+'))>0),"已登记"&G'+n+',"缺有效登记项"))'];
  });
  widths.forEach((w,i)=>rg(String.fromCharCode(65+i)+"1").format.columnWidthPx=w);
  sheet.freezePanes.freezeRows(1);
}
build(stages,["编号","验收对象","已有事实及局限","下一道通过条件","证据入口","建议角色"],review,[92,180,320,350,210,128,92,90,110,240,130]);
// Relative links keep the register usable when the whole repository is moved.
for(const [i,target] of links.entries()) stages.getRange("E"+(i+2)).formulas=[['=HYPERLINK("'+target+'","'+review[i][4]+'")']];
build(db,["原编号","原待办／补记标题","原交付物","原验收条件／补记全文","原证据要求","原台账状态"],items,[85,220,310,390,390,165,92,90,110,240,130]);
db.getRange("A69:K70").format.rowHeight=170;
const blocks=[
 ["OFFICE AGENT   /   项目组评审","2026.11.22"],
 ["三场景会议验收台账","主持人用表"],
 ["先看委派是否让人拿到更多合格稿，再看是否少返工。","不以秒数放行"],
 ["阶段议题","已完整登记通过"],
 ["会议与合同分列；不把技术验证自动记为签收。",null],
 ["委派原台账","已完整登记通过"],
 ["保留原编号与历史状态；不与阶段议题相加。",null],
 ["01   首次交付","主控 5/6 · 串行 4/6 · 隔离 3/6"],
 ["同题同调用。隔离对主控救回 0 份，改坏 2 份。","三组材料，不外推"],
 ["02   人工返工","当前无真人回收"],
 ["先核对修后质量，再数实改字段与补查来源。","关键错误单列"],
 ["03   项目决定","仍需项目组填写"],
 ["确认出行范围、手册版本、原型清单及真人评审安排。","不代签"],
 ["填写浅黄色四栏：决定、登记人、日期、依据。","填全才计入登记"],
 ["请保留原始模板，按会议另存副本。数字不是整体完成率。","两张表分别计数"],
];
summary.getRange("A1:B15").values=blocks;
summary.getRange("B5").formulas=[['=COUNTIF(阶段验收!K2:K'+(1+review.length)+',"已登记通过")']];
summary.getRange("B7").formulas=[['=COUNTIF(委派原台账!K2:K70,"已登记通过")']];
summary.getRange("A1").format.columnWidthPx=550;
summary.getRange("B1").format.columnWidthPx=270;
summary.getRange("A1:B15").format.font={name:font,size:12,color:"#173830"};
summary.getRange("A1:B15").format.rowHeight=31;
for(const n of [1,4,6,8,10,12]){
 const r=summary.getRange("A"+n+":B"+n);
 r.format.fill="#145549";r.format.font={name:font,size:11,bold:true,color:"#FFFFFF"};
}
summary.getRange("A2").format.font={name:font,size:23,bold:true,color:"#145549"};
summary.getRange("A2:B2").format.rowHeight=51;
summary.getRange("A14:B14").format.fill="#FFF4CE";
// Exercise decisions in memory, then clear every synthetic input before export.
for(const [input,expected] of [
 [["通过",null,null,null],"缺有效登记项"],
 [["通过","验证",46000,"临时测试"],"已登记通过"],
 [["暂缓","验证",46000,"临时测试"],"已登记暂缓"],
 [["无效","验证",46000,"临时测试"],"缺有效登记项"],
 [[null,null,null,null],"未登记"]]){
 stages.getRange("G2:J2").values=[input];
 book.recalculate();
 assert.equal(stages.getRange("K2").values[0][0],expected);
 assert.equal(summary.getRange("B5").values[0][0],expected==="已登记通过"?1:0);
}
assert.ok(db.getRange("K2:K70").values.every(([x])=>x==="未登记"));
if(process.argv[3]){
 const preview=await book.render({sheetName:"会议总览",range:"A1:B15",format:"png",scale:1});
 await fs.writeFile(process.argv[3],new Uint8Array(await preview.arrayBuffer()));
}
const file=await SpreadsheetFile.exportXlsx(book);
// Never overwrite an accepted register or a reviewer's working copy.
const tmp=await fs.mkdtemp(path.join(os.tmpdir(),"review-xlsx-"));
const staging=path.join(tmp,"register.xlsx");
try {
 await file.save(staging);
 await fs.copyFile(staging,out,constants.COPYFILE_EXCL);
} finally {
 await fs.rm(staging,{force:true});
 await fs.rm(staging+".inspect.ndjson",{force:true});
 await fs.rmdir(tmp);
}
console.log(JSON.stringify({out,stage:review.length,delegation:items.length,links:links.length,decisionTests:5}));
