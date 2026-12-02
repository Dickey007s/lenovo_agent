# Demo2 · 周会待办核对

直接打开 **review.html**。这是一次已有运行的可点击回放，不调用 API、不收费、不改变任务。输入是公开示例纪要；第 1 页的三条描述为摘要，不冒充模型逐字引文。五个视图共八条导航，结果页可分别进入分工依据与原文核对。

## Figma 交接

原免费团队的[可编辑设计文件](https://www.figma.com/design/GSqQAzBxOkh9uq0Xncg9jk?node-id=1-87)仍可评审。本增补**未写入云文件**，也不是已导出的 .fig 文件。新增画板的源数据是 boards.json，原生插件正文是 code.js。正文不发送网络请求、不访问其他文件，也不修改原画板。未在真实桌面编辑器试装。

有桌面 Figma 和已注册的开发插件 ID 时，可在本目录用 Node 生成待导入目录：

```powershell
node build.cjs "C:/路径/由Figma生成的manifest.json" "C:/路径/demo2-review-local"
```

第二个路径必须尚不存在。脚本只读已有 manifest 的 ID，在新目录生成 code.js 和 manifest.json；不用其他项目的公开插件 ID，不覆盖旧插件。没有专用 ID 时，可在 Figma 桌面端先为本项目创建一个本地开发插件。参考 Figma 官方[开发插件指南](https://help.figma.com/hc/en-us/articles/360042786733-Create-a-classic-plugin-for-development)和[manifest 说明](https://developers.figma.com/docs/plugins/manifest/)。

在需要修改的设计文件内，选择 Plugins → Development → Import plugin from manifest，指定新目录的 manifest.json，再运行开发插件。它在当前页既有内容下方新增五个画板和一个资料行组件；同页已有同名前缀时退出，不叠加或覆盖。在 Figma Present 中从“周会候选待办”开始，走到“核对岗位原文”，再返回回执，才算通过原生交互验收。

## 再生成与验证

- 在本目录执行 `node build.cjs`，从 boards.json 和两个模板生成 HTML、code.js。包内成品可以直接使用，无需先构建。
- 在项目根目录执行 `node scripts/experiments/demo2-review-artifacts.cjs`，核对本地收据、模拟插件幂等与回滚，再检查两种宽度下的所有导航。加 `--snapshot` 时，还会从运行过的本地 API 回读该 Run 的版本、准入理由、正文和证据位置；该内存服务重启后不保证仍可回读。
- 正式签收仍需要 Figma 原生播放确认和目标用户测试。回放通过不计作真实任务运行、人测结果或委派收益。
