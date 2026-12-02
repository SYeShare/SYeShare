# GitHub Pages 独立站 · v0.4.0

## 设计范围
- 保留 README 个人主页，另建静态站点（原生 HTML/CSS/JS，无 npm 依赖）。
- 首页：开发者介绍、Lumi 角色互动、动态星空及流星、项目与数据面板。
- 主题：跟随系统，可手动切换并保存在本机；支持减少动画偏好、暂停动画按钮。
- v0.4.0 的基础点击问候在 v0.5.0 升级为 SVG 分层互动，详见 [Lumi 交互设计](Lumi交互设计与验收.md)。不使用在线 AI 或 Live2D 骨骼模型。
- 统计与贡献城市使用既有真实 SVG；贪吃蛇通过 GitHub 主页入口访问。不额外访问第三方服务、无跟踪脚本。
- 构建只发布明确列出的静态文件和白名单素材，并在构建时将原创角色 SVG 分层嵌入 HTML。不会发布仓库源码、配置、测试或文档目录。

## 本地预览
在 D:\Code\SYeShare 下打开 PowerShell：
```powershell
py -3 -B scripts/build_site.py --serve
```
浏览器打开 http://127.0.0.1:8765/ ，Ctrl+C 停止。无需安装 Node.js。只构建时去掉 --serve，输出 .build/site（Git 忽略）。重复构建会更新白名单文件；发现其他文件则拒绝，保护已有资料。

自动化检查：`py -3 -B -m unittest discover -s tests -v`。可选真实浏览器冒烟测试（需 PySide6 含 QtWebEngine）：`py -3 -B tests/browser_smoke.py`，使用临时本地 HTTP 服务器模拟项目子路径，不修改个人浏览器设置。

## 首次启用 GitHub Pages
1. 推送 main。进入 https://github.com/SYeShare/SYeShare/settings/pages 。
2. Build and deployment → Source → GitHub Actions（不要选择 output 或 docs 分支）。
3. Actions → Deploy Digital Atelier to Pages → Run workflow → main。
4. 等待部署成功后，在部署任务中打开实际 Pages URL。预计为 https://syeshare.github.io/SYeShare/（项目站点，而非用户名.github.io 仓库的根站点）。
5. 若设置页不可用，检查仓库可见性、GitHub 权限、Pages 环境审批。本文不代为变更远端设置。
6. 后续 main 的网页、素材或工作流改动自动部署；原每日数据工作流成功完成后也触发重新部署（GITHUB_TOKEN 创建的提交通常不会触发普通 push 工作流）。失败不会覆盖现有已部署版本。

## 人工验收
- [ ] 桌面 1440px 宽：顶部导航、双栏主视觉、卡片无明显裁切
- [ ] 手机 390px 宽：导航可用、内容单列、无横向滚动
- [ ] 点击主题按钮可在深浅模式间切换，刷新保留设置
- [ ] 点击暂停按钮后星空、流星及人物浮动停止
- [ ] 点击 Lumi 或下一句按钮，气泡内容变化
- [ ] 键盘 Tab 可以访问导航、主题、角色、项目链接
- [ ] 三个公开项目链接可打开，真实数据面板可见
- [ ] GitHub README 主页仍正常，原自动更新工作流无回归
- [ ] Pages Actions 部署成功，项目子路径上的 CSS、JS、图片均正常加载
- [ ] 每日数据工作流成功后 Pages 重新部署

## 后续规划
v0.5.0：已实现 SVG 角色交互增强、鼠标跟随、表情状态及控制面板。v0.6.0：项目详情与筛选。暂不接入后端或 API 密钥。
