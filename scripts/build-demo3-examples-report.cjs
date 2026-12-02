const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const examples = JSON.parse(fs.readFileSync(path.join(root, 'apps/web/app/office-action-examples.json'), 'utf8'));
const dest = path.join(root, 'docs/reports/demo3-examples-20261026');
fs.mkdirSync(dest, { recursive: true });
const state = { executed: '整理结果已记录', draft_ready: '内部草稿', needs_input: '待补信息', awaiting_confirmation: '待确认', denied: '受限未执行', awaiting_decision: '待人工判断' };
const groups = [...new Set(examples.map(item => item.group))];
const content = [
  '---', 'title: Demo3 十二个边界演示案例', 'subtitle: 选一个案例，展示系统能做什么、何时需要人', 'template: doc', 'theme: paper', 'lang: zh', '---',
  '## 入口与推荐顺序',
  '[打开 Demo3 演示工作台](http://localhost:3028/)：选择「Demo 3 · 人机共驾」，展开「演示案例 · 12 个」。选择只填入材料，再点击「开始办理」。',
  '建议先讲五例：整理会议备忘 → 把接口说明交给王工 → 修改客户评审安排 → 核对评审截止日期 → 处理最低折扣请求。分别讲自动、澄清、重核、判断和拒绝。',
  '全部为预设演示材料，不是企业真实资料。日期可修改；联系人使用测试地址。Demo3 由固定服务端规则运行，不调用模型，也不发送邮件或通知。',
  '本预览使用内存记录，重启不保留历史；仅用于 Demo3，模型调用已关闭。原系统入口和 Demo1/2 服务未停止。',
  '![案例入口](../../../outputs/demo3-examples-20261026/desktop.png)',
];
for (const group of groups) {
  content.push(`## ${group}`);
  for (const item of examples.filter(c => c.group === group)) {
    content.push(`### ${item.input.title}`, `**边界：${item.boundary}。** ${item.division}`, `初始状态：${state[item.expected_status]}。对应手册原则：${item.principles.join('、')}。`,
      ...item.steps.map((step, i) => `${i+1}. ${step}`), '**预设输入**', '```text', item.input.content, '```');
    if (item.input.alternative_content) content.push('**材料 B**', '```text', item.input.alternative_content, '```');
  }
}
content.push('## 验证和范围',
  '每个预设均经真实固定规则 API 启动，并检查对应状态。浏览器用例覆盖补齐、确认、修改失效、草稿取回、撤销、判断和暂缓找回。',
  '“资料不是指令”只验证当前固定摘录路径，不等于通用模型提示注入防御。“越权请求”是指定词与操作规则拦截，不是通用语义风控。',
  '[验证记录](../../evidence/DR-0098-DEMO3-EXAMPLES-20261026.md) · [开发手册](../../design/DEMO3-DEVELOPMENT-HANDBOOK-20260918.md)');
fs.writeFileSync(path.join(dest, 'index.md'), content.join('\n\n')+'\n', 'utf8');
console.log(dest);
