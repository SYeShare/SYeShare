# Lumi · ルミ / 原创角色设定

- 定位：数字工坊的代码伙伴，不对应任何现有动漫 IP。
- 外观：银紫长发、渐变紫青瞳孔、星形发饰、霓虹耳机、深色科技制服。
- 配色：暮夜紫、雾面淡紫与青色，浅色主题使用淡紫白背景。
- 动画：眨眼、呼吸浮动、流星、星光、打字与光标。SMIL，无 JavaScript。
- 头像：同一套人物矢量轮廓；avatar.svg 为源图，avatar.png 为 512px 上传素材。GitHub 账号头像由用户自行决定是否替换。
- 问候：8 条原创中英日风格短句（展示英文与日文），日期哈希选择；同一天保持一致，可能连续两天相同，不是每次访问实时随机。
- 源码：scripts/generate_lumi.py 是唯一角色矢量源。修改后运行 py -3 -B scripts/generate_lumi.py；如需 PNG，安装 PySide6 后运行 py -3 -B scripts/export_lumi_avatar.py。
- 旧版 cyber-anime-banner.svg 和 pixel-companion.svg 继续保留，便于回退。

## v0.3.0 验收
- [ ] GitHub 浅色主题显示浅色横幅和问候条
- [ ] GitHub 深色主题显示暗色横幅和问候条
- [ ] 角色眼睛、头发、耳机、制服无明显裁切
- [ ] 眨眼、角色浮动、星光、流星、打字效果可见
- [ ] v0.2.0 统计、贪吃蛇和 3D 城市仍正常
- [ ] 像素助手仍在底部显示
- [ ] Actions 手动运行后正常结束，问候文件随日期更新
- [ ] 可选：确认头像后手动上传 avatar.png
