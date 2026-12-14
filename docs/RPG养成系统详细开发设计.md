# RPG 养成系统详细开发设计

> 2026-12-12：阶段 B 本地回归已推进，真实初始化与日更修复待线上验收。设计起点为 main / 59bdd23，当前 VERSION=0.9.0。各阶段实际完成情况以验收清单为准。
>
> 配套文档：[RPG养成系统开发任务与验收清单](RPG养成系统开发任务与验收清单.md)、[v1.0.0 发布验收清单](v1.0.0发布验收清单.md)、[发布与回滚](发布与回滚.md)。

## 1. 目标、范围及版本

把 SYeShare / Digital Atelier 的真实公开开发活动映射为可持续成长的游戏化个人空间。统一引擎计算经验、等级、称号、成就和家具解锁；README 展示精简双主题 SVG，Pages 展示完整交互。保留 Lumi 经典/虚拟歌姬皮肤、作品集、贪吃蛇、贡献城市、聊天及现有布局风格。

| 版本 | 交付范围 | 进入下一阶段的条件 |
| --- | --- | --- |
| v1.0.0 | 现有站点正式验收、线上部署、标签 | 实际验收通过并由用户确认 |
| v1.1.0 | 日期数据源、事件账本、经验/等级/称号/技能树、RPG 面板 | 重跑不重复、历史不倒退、双端展示一致 |
| v1.1.1 | 24 个成就、进度、徽章与奖励 | 解锁与奖励去重、规则边界通过 |
| v1.2.0 | 原创像素小屋、家具解锁、昼夜和本地布置 | 家具资源、响应式、持久化与发布通过 |
| v1.2.1 | 角色联动、性能与全链路验收 | 线上工作流、两种皮肤、回归与人工验收通过 |

本轮不实现 AI 接口、账户体系、在线多人同步、付费服务、复杂虚拟货币或服务端数据库。各版本号为规划目标；不自动发布、不将计划当成已实现。v1.0.0 验收与功能开发可以分别准备，但正式版本按顺序签收。

## 2. 现有工程核对

| 实际文件 | 已有能力及复用边界 |
| --- | --- |
| scripts/generate_profile.py | fetch_public 获取公开仓库与语言；contribution_cells 解析 snk 坐标和 0–4 等级，不含真实日期，不作 RPG 事件 ID |
| scripts/sync_projects.py | 精选项目白名单，仅取每项目最近 5 个 Release；不能作为所有公开项目及历史 Release 的完整数据源 |
| scripts/generate_growing_snake.py | 增长、动态寻路、连续返航；保持独立，不用 SVG 动画行为发放经验 |
| scripts/build_site.py | 静态模板与严格 FILES 发布白名单、路径校验；新增资源须明确登记 |
| site/index.html / styles.css / app.js | 现有页面、主题、全局动画偏好和响应式布局 |
| scripts/lumi_rig.py / site/lumi.js / site/chat.js | 当前经典与歌姬皮肤、状态/表情及本地聊天；养成联动通过事件适配，禁止直接修改聊天历史 |
| .github/workflows/snake.yml | 每日 01:23 UTC/手动更新，contribution-snake 串行组，main 非强推、output 原始两份 SVG |
| .github/workflows/pages.yml | main 路径触发与成功的 profile workflow_run，部署前 unittest，构建后上传白名单产物 |

基线工作区干净、main 与 origin/main 同步（本次观察）；线上站点运行状态及 v1.0.0 人工验收不在本次文档检查范围。开发前再次检查 Git 状态及上述实际接口；文件名仅为设计建议，不预设已有 RPG 代码。

## 3. 架构与目录

```mermaid
flowchart TD
    API[日期贡献日历与公开仓库 REST] --> FETCH[rpg_sources 规范化与校验]
    FETCH --> ENG[rpg_engine 纯函数]
    CFG[版本化规则] --> ENG
    LEDGER[上一次持久化账本] --> ENG
    ENG --> STATE[新账本与公开展示快照]
    STATE --> SVG[双主题 SVG 渲染]
    STATE --> BUILD[Pages 构建与静态 JSON]
    SVG --> README[GitHub README]
    BUILD --> UI[RPG / 成就 / 小屋]
    UI --> PREF[仅浏览器本地偏好]
    UI --> LUMI[角色状态事件]
```

建议增量目录（按阶段建立，不一次性创建空壳）：

```text
config/rpg/
  rules.json               # XP、等级、称号、版本
  skills.json              # 手工确认技能及公开依据
  achievements.json        # v1.1.1
  furniture.json           # v1.2.0
scripts/
  rpg_sources.py           # 外部 I/O、分页、规范化
  rpg_engine.py            # 纯计算、账本、解锁与迁移
  generate_rpg.py          # 统一 CLI，调度与生成
  generate_achievements.py # 只读渲染
  generate_pixel_room.py   # 只读渲染
assets/rpg/
  ledger.json              # 公开仓库中仅存最小必要事实；不发布到 Pages
assets/generated/
  rpg-state.json           # 公开展示快照（schema）
  rpg-status-dark.svg / rpg-status-light.svg
  achievements-dark.svg / achievements-light.svg
  pixel-room-dark.svg / pixel-room-light.svg
assets/achievements/       # 原创徽章
assets/room/               # 原创家具分层
site/
  rpg.js / achievements.js / room.js
tests/
  test_rpg_sources.py / test_rpg_engine.py / test_rpg_render.py
  test_achievements.py / test_pixel_room.py / edge_rpg_smoke.py
```

Python 标准库 + 原生 CSS/JS/SVG。引擎不做网络、文件写入和 DOM 操作；渲染器不计算奖励；浏览器不修改真实等级和解锁状态。一个入口统一更新，禁止三个渲染器分别写账本。

## 4. 数据来源与事实口径

### 4.1 日期日历

候选来源：GitHub GraphQL User.contributionsCollection.contributionCalendar.weeks.contributionDays，字段 date 与 contributionCount（仅用 count>0 判定活跃，非提交总数）。官方参考：[GitHub GraphQL Users](https://docs.github.com/en/graphql/reference/users)。

**2026-12-11 数据适配实施记录：** 本地没有 GITHUB_TOKEN / GH_TOKEN，GraphQL 和 Actions 身份权限尚未验证。新增匿名公开日历适配器作为替代来源：GET https://github.com/users/SYeShare/contributions?from=YYYY-01-01&to=YYYY-12-31，HTMLParser 读取 ContributionCalendar-day 的 data-date 和 data-level（非零表示活跃）。真实请求跨年直接查询只返回目标年份，因此按年请求、校验全年日期集合后截取 UTC 365 日窗口。实测 2025-12-11 至 2026-12-10 共 365 日、10 个公开可见活跃日；不将等级当作提交量。该 HTML 接口不是稳定的 REST 合约，结构变化时失败，不猜日期。默认关闭日历采集并返回 unknown；明确启用前仍须确认公开聚合口径与账本暴露范围。REST 采用匿名请求、稳定 ID 与 Link 分页，实网目前 HTTP 403 rate limit exceeded，离线夹具已验证筛选与分页；实际仓库/Release 数据与 Actions 自动更新待后续验证。未初始化账本。

- 使用最小权限的 Actions 服务身份试验公开可见口径；当前 GITHUB_TOKEN 是否能返回完整日历须在 A 阶段验证，不能假定可用。若失败，评估由用户明确授权的最小权限凭据或其他可核验公开日期来源；不得要求 repo 私有读取权限，不将凭据写入源码或前端。
- GitHub 日历可能包含用户已公开展示的匿名私有活动数量，不能声称它严格等于公开仓库贡献。默认仅采集对外可见的活动日聚合，明确标注“GitHub 可见活跃日”；验证接口可见性、restrictedContributionsCount 等边界。禁止收集私有仓库名称、提交内容或未公开日历；如无法确认可见性，关闭活跃日采集并标记不可用，等待用户确认，不猜日期，不用 SVG 坐标或抓取时间替代。
- 使用来源给出的 ISO 日期 YYYY-MM-DD 作为唯一键，不换算成浏览器本地日。同步窗口以 UTC 日期为锚，首次计划回填最近 365 个已结束的 UTC 日期；以后每次重读该窗口，以补迟到数据。当日尚未结束不用于连续天数结算。来源日期口径与 UTC 截止需用真实响应及边界夹具验证。
- 校验日期范围、唯一性、连续覆盖、非负计数及来源身份。缺日、GraphQL errors、限流、权限异常均不等于 0。若超出窗口的漏采无法可靠回填，记录覆盖缺口，不宣称全生命周期完整。回填下限由首次有效同步确定，后续不得隐式扩大。
- 不读取贡献原始提交、issue 内容。自动化提交可能影响 GitHub 活跃日，日历聚合不能可靠区分人工/机器人；说明 RPG 只是活动游戏化指标。

### 4.2 仓库、Release、Star

复用 fetch_public 的筛选思路，扩展独立规范化适配器：REST 分页取得 owner 匹配、公开、自有非 Fork 仓库，排除主页仓库 SYeShare/SYeShare，归档的公开自有项目仍计入曾有项目/经验，但技能展示不统计其语言字节。所有页完整后才更新。Release 对合格仓库单独分页，取非 draft、非 prerelease、已 published_at 的正式版本。使用 GitHub repo.id / release.id 稳定标识；仓库改名、标签变更、重复分页不得重复奖励。Star 用项目 stargazers_count>0 首次观察；不读取点赞者名单。REST 官方参考：[Repositories](https://docs.github.com/en/rest/repos/repos)、[Releases](https://docs.github.com/en/rest/releases/releases)、[REST 分页](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api)。

首次完整同步把符合条件的现存项目、正式版本及已有 Star 作为历史可观测事件导入，非精确历史全量；事件发生日未知时仅记录首次观察日，不能伪造创建/解锁时间。展示实时 Star 总量可下降；首次观察奖励保留。仓库转私有或删除后，当前展示快照移除相关明细，不对未公开数据请求补全；历史奖励只保留最小必要的不含名称/URL 的标识与经验。Git 公开历史不能通过移除当前字段撤回，公开账本需用户确认口径后才提交。

## 5. 经验、等级、称号及技能

### 5.1 经验账本（规则 v1）

| 事件 | XP | 唯一键 | 限制 |
| --- | ---: | --- | --- |
| 有效活跃日 | 10 | day:YYYY-MM-DD | 每日一次 |
| 自有合格公开项目 | 50 | repo:repo_id | 每项目一次 |
| 正式 Release | 30 | release:repo_id:release_id | 每版本一次 |
| 项目首次观察到 Star | 20 | star:first:repo_id | 每项目一次 |
| 首次连续 7 日 | 50 | streak:7 | 仅首次 |
| 首次连续 30 日 | 200 | streak:30 | 仅首次 |
| v1.1.1 特殊成就 | 30–100 | achievement:stable_id | 每成就一次，见第 7 节 |

经验计算采用已验证事件追加集合，累计 XP 为事件已记账 xp 的和，不每日重算滚动日历。固定奖励数值随事件保存，后续规则修改只影响新事件，历史改账需显式迁移与审计。无 XP 购买、消费或排名竞争。连续 7/30 日的成就展示复用已有 streak 奖励，不重复发放；等级类成就不给 XP，防止等级→成就→等级递归。其他成就按表一次性奖励。

等级 Lv = floor(total_xp / 100) + 1；不设等级上限，100 以上保留最终称号。当前级 XP = total_xp % 100，下一级剩余 = 100 - 当前级 XP。所有数值使用非负整数，禁止前端修改账本。称号使用最接近且不高于当前等级的档位。

| Lv | 累计 XP | 称号 |
| ---: | ---: | --- |
| 1 | 0 | 初入工坊 |
| 5 | 400 | 代码学徒 |
| 10 | 900 | 赛博开发者 |
| 20 | 1900 | 数字工匠 |
| 30 | 2900 | 技术探索者 |
| 50 | 4900 | 架构大师 |
| 75 | 7400 | 星际创造者 |
| 100 | 9900 | 赛博世界构建者 |

称号是游戏化称号，不是职业资质认证。技能树 C++ / Qt / Python / Vision / AI / Web 六分支；技能标签和关联公开作品由手工配置确认。公开语言仅作为项目证据，不用字节数或 EXP 评估真实熟练度，不自动公开工业项目资料。

### 5.2 账本与展示快照

建议 schema=1，规则版本与 schema 分离。以下为最小结构示例（虚构数据，仅作格式说明）：

```json
{
  "schema": 1,
  "owner": "SYeShare",
  "rules_version": 1,
  "tracking_start": "2026-01-01",
  "events": {
    "day:2026-01-01": {"kind": "day", "xp": 10, "observed_on": "2026-01-02"}
  },
  "achievements": {},
  "furniture": {},
  "longest_streak": 1
}
```

账本仅存必要事件 ID、类型、奖励、观察日、解锁 ID/日期与最长连续记录；不含令牌、原始 API 响应、私有数据、聊天、访问者资料。schema、owner、事件 ID/类型、整数范围、日期、规则版本均校验；不支持的 schema 停止写入，显式迁移及回滚。已解锁家具/成就永久保留；若授权撤回导致需清理公开历史，按发布回滚流程人工处置。累计活跃日为唯一 day 事件数；最长连续为已验证日期序列最大长度，当前连续仅按最近完整日期快照计算（截至最后一个已结束日），过期或失败时不显示伪造的 0。未知日期不桥接连续段。

rpg-state.json 仅公开展示必要汇总：schema、rules_version、owner、as_of（数据截止日）、tracking_start、coverage/状态、total_xp、level、level_xp、next_level_xp、title、active_days、current_streak、longest_streak、公开项目/Star/Release 汇总、skills、achievements、unlocked_furniture。数据日期不是用户真实上线时间；不发布逐日账本。展示快照可以重建，但不得从展示快照反向推断已发奖励。

### 5.3 更新事务

1. 加载并校验规则及上次账本；缺失仅在显式初始化时允许创建，损坏/意外删除不得自动归零。
2. 获取并校验全部所需来源及日期覆盖；无可验证日期能力时按明确的降级模式初始化其他奖励，活跃/连续指标显示未知，后续日期接入需显式回填下限。已启用的来源发生异常则整批失败，保留上一轮账本和快照。
3. 合并唯一事件，按稳定顺序发放基础和连续奖励，计算基础汇总；v1.1.1 先处理非等级成就并追加奖励，再计算最终等级并处理无 XP 的等级成就；最后判定家具。禁止递归依赖、循环奖励和同一事件的重复收益。
4. 在临时目录生成全部账本、快照、双主题资源；校验 JSON/SVG、快照与账本一致性、资源体积、HTML 转义及发布白名单。全部成功后替换目标文件；单文件 replace 不等于跨文件事务，异常时恢复旧文件/退出不提交，Actions 仅提交完整通过验证的同一批产物。
5. 相同输入同一规则重复执行应无新增 XP，除必要数据截止日/实际指标变化外输出确定性；事件排序、序列化、资源均稳定。网络超时、429/403、分页中断、错误响应和写入失败不得发布半成品。

### 5.4 B2 实施记录（2026-12-11）

- rpg_engine.py 实现显式初始化、校验、规则迁移、经验及等级计算、连续日统计和过期视图。实际 schema=1 增加 calendar_end、coverage_gaps、observed_on；首次可信日期同步固定 tracking_start。原事件 XP 不因日历滚动、仓库改名或 Star 下降而撤销。
- 当前连续依据最新完整窗口；累计活跃和最长连续依据历史已观察活跃日。曾启用的日期源变为 unknown 时拒绝更新，首次 unknown 可独立计算公开项目奖励。过期视图根据 UTC 日期标记 stale，当前连续为 null。
- 规则 schema=1 支持正整数版本显式向前迁移，固定 100 XP/级，旧事件 XP 不变；实际迁移 CLI 尚未提供。成就、家具由后续阶段扩展。技能证据仅保留已确认且仍合格、未归档的公开项目。
- generate_rpg.py 当前仅接受 synthetic=true 的离线夹具，输出限定 .build/rpg-preview。双文件暂存再替换，普通写入异常恢复旧文件；突然断电/终止可能产生不一致，读取时验证账本摘要及 XP 并拒绝继续。单写入者预览不是跨文件原子事务。真实联网及 SVG 同批发布待 B3。
- 合成示例 7 个连续活跃日、1 个项目、1 个 Release 和首次 Star，220 XP / Lv.3，非真实 SYeShare 数据。CLI 重放账本 SHA256 不变，专项 31/31，全量 58/59（1 Windows 权限跳过），构建 12 文件。未修改现有页面、工作流或真实账本。

离线预览（首次选择未用目录）：

```powershell
py -3 -B scripts/generate_rpg.py --offline-fixture tests/fixtures/rpg_synthetic.json --out .build/rpg-preview/demo --initialize --dry-run
py -3 -B scripts/generate_rpg.py --offline-fixture tests/fixtures/rpg_synthetic.json --out .build/rpg-preview/demo --initialize
py -3 -B scripts/generate_rpg.py --offline-fixture tests/fixtures/rpg_synthetic.json --out .build/rpg-preview/demo
```

真实初始化仍需来源与公开范围确认，合成夹具和预览账本不得发布。

## 6. v1.1.0 RPG 面板

README 在 Activity 区附近新增一组 picture 深浅色 SVG（不删除当前数据卡、蛇和城市）。英文短标签避免字体渲染差异，标题/alt 包含数据含义；900px 级 viewBox 延续现有画幅，静态即可读，禁止依赖 JS 或外部字体。显示等级、称号、进度条、累计 XP、升级剩余、活跃日与公开项目汇总、数据截止日。Pages 新增 RPG 区及导航锚点，CSS 复用主题 token；构建期渲染基础摘要，JS 渐进增强技能分支和规则说明，JSON 请求失败仍展示最后有效静态摘要。技能链接仅来自已审核公开链接。

### 6.1 B21–B24 实施记录（2026-12-11）

- `scripts/render_rpg.py` 提供双主题 SVG 与静态 HTML 渲染，校验公开快照字段、等级公式、日期、技能证据；未初始化显示占位，损坏快照显示不可用，过期快照标注历史状态。README 使用双主题 picture；Pages 新增成长档案、六技能分支与经验规则。采用原生 details/progress，避免新增 JS 与运行时 JSON 请求；无脚本仍可浏览和展开详情。
- 公开构建仅使用有效公开快照或未初始化状态，不读取合成夹具；预览需显式 `--rpg-preview` 且输出必须在 `.build/rpg-preview/site` 内。默认公开 SVG 由 `py -3 -B scripts/render_rpg.py --write-placeholder` 生成；真实快照存在时拒绝覆盖。真实账本未初始化，不发布示例数值。
- 本地预览命令：`py -3 -B scripts/build_site.py --rpg-preview --out .build/rpg-preview/site --serve --open-browser`，导航进入成长档案；正常预览仍用原脚本。
- 全量单测 64/65（1 Windows 符号链接权限跳过），新增渲染 6/6，公开与合成站点均构建 12 文件。Edge RPG、chat、snake 专项通过，四档布局验证通过；人工视觉、实际键盘及禁用 JS 浏览器验证留待综合验收。合成数据 Lv.3 / 220 EXP 非真实等级。Pages 路径触发已补充，真实同步及 SVG/账本同批发布待 B25–B29。

## 7. v1.1.1 成就收藏墙

配置每条稳定 ID、类别、名称、说明、阈值、指标、奖励、稀有度、图标 ID；解锁只追加，已解锁日期为系统首次确认日期。首批 24 项：

| ID | 类别 | 名称 | 解锁条件 | XP 奖励 |
| --- | --- | --- | --- | ---: |
| A01 | 活跃 | 初次探索 | 累计活跃 1 日 | 30 |
| A02 | 活跃 | 持续探索 | 累计活跃 7 日 | 30 |
| A03 | 活跃 | 坚持不懈 | 累计活跃 30 日 | 50 |
| A04 | 活跃 | 百日旅程 | 累计活跃 100 日 | 100 |
| A05 | 活跃 | 持续燃烧 | 最长连续 7 日 | 0（已含 streak:7） |
| A06 | 活跃 | 不熄之火 | 最长连续 30 日 | 0（已含 streak:30） |
| A07 | 项目 | 项目旅人 | 累计合格项目 1 个 | 30 |
| A08 | 项目 | 工坊扩张 | 累计合格项目 3 个 | 30 |
| A09 | 项目 | 工具收藏家 | 累计合格项目 5 个 | 50 |
| A10 | 项目 | 工具大师 | 累计合格项目 10 个 | 100 |
| A11 | 项目 | 星光初现 | 曾观察到任一合格项目 Star>0 | 30 |
| A12 | 项目 | 星辰旅人 | 当前合格项目 Star 总和达到 10 | 50 |
| A13 | 项目 | 星辰收藏家 | 当前合格项目 Star 总和达到 100 | 100 |
| A14 | 开发 | 正式启航 | 累计正式 Release 1 个 | 30 |
| A15 | 开发 | 版本迭代 | 累计正式 Release 5 个 | 50 |
| A16 | 开发 | 发布专家 | 累计正式 Release 10 个 | 100 |
| A17 | 开发 | 跨域探索 | 手工确认且有公开证据的技能分支 2 个 | 30 |
| A18 | 开发 | 多领域工坊 | 手工确认且有公开证据的技能分支 4 个 | 50 |
| A19 | 成长 | 代码学徒 | Lv.5 | 0 |
| A20 | 成长 | 赛博开发者 | Lv.10 | 0 |
| A21 | 成长 | 数字工匠 | Lv.20 | 0 |
| A22 | 成长 | 技术探索者 | Lv.30 | 0 |
| A23 | 成长 | 架构大师 | Lv.50 | 0 |
| A24 | 成长 | 世界构建者 | Lv.100 | 0 |

成就奖励是额外的里程碑奖励（与首次项目/Release/Star 基础事件不同，只有 streak 特例复用奖励）。未解锁进度 = min(当前可信指标/阈值,1)，未知指标显示未知，不强行计算；已解锁显示完成并保留历史。稀有度按阈值配置普通/稀有/史诗/传说，不代表真实排行榜。

README 仅显示代表性已解锁/待解锁徽章与总进度，避免 24 项占据整页；Pages 完整展示，支持全部/已解锁/未解锁及类别筛选、名称、规则、进度、奖励、解锁日期。首批徽章采用原创像素/线性 SVG 统一尺寸，不用第三方 IP。新增成就先版本化规则，不自动修改已发奖励。

### 7.1 离线实施记录（2026-12-13）

配置 achievements.json 固定 A01–A24；rpg_achievements.py 复用基础引擎计算，单独校验历史成就与奖励，先发非等级奖励，再计算最终等级及零 XP 等级成就。当前只允许合成预览，尚未接入正式同步。render_achievements.py 定义 24 个独立原创 SVG 线性图案、64×64 徽章、锁定/解锁状态与双主题精简卡片；隔离 Pages 预览含完整收藏墙、类别/状态筛选、进度、奖励与解锁日期，禁用脚本仍能阅读全部卡片。通过 `--achievement-preview` 显式选择，输出限制于 `.build/rpg-preview/site`，正常构建不使用合成数据。全量 93/94、计算及渲染 8/8、Edge 四档布局和交互通过。正式成就账本迁移、生成批次、README 引用与线上验证归后续 C08–C14；原真实账本及每日同步行为不变。

### 7.2 正式接入实施记录（2026-12-14）

同步入口新增显式启用及只读试算；旧 schema=1 账本仍可正常更新，启用后以已验证的完整成就摘要识别启用状态。成就历史校验和基础事件校验独立执行，校验奖励、解锁日期及汇总进度，旧事件和已解锁日期不得改变，同源重放必须一致。现有深浅 RPG SVG 追加精简成就卡片，不新增生成文件或发布路径；五文件清单仍覆盖账本、快照及双主题 SVG。正式 Pages 仅根据已校验快照渲染收藏墙，前端筛选不发奖，合成数据仍只用于隔离预览。配置内容变化可能要求显式迁移已有快照，不可直接覆盖后自动重发历史奖励。工作流复用每日串行组，手动选项 enable_achievements 首次启用；只读工作流新增 preview_achievements。隔离迁移及回滚通过，真实成就尚未启用，实际 Actions 和线上展示留待 C13–C14。

## 8. v1.2.0 像素开发者小屋

### 8.1 默认成长与成就奖励

| 等级 | 家具 / 场景（拟 ID） |
| --- | --- |
| 1 | base-room、desk、chair、pc |
| 3 | lamp、plant |
| 5 | dual-monitor、keyboard |
| 8 | bookshelf、controller |
| 10 | lumi-companion |
| 15 | server-rack、workbench |
| 20 | pixel-pet、window |
| 30 | neon-lights、hologram |
| 50 | studio-upgrade |
| 100 | lab-upgrade |

追加少量成就家具：A05 火焰徽章摆件、A14 发布纪念奖杯、A13 星光灯（家具 ID 固定）。解锁采用等级/成就任一符合配置条件，永久追加；不消耗 XP。默认房间由引擎生成的解锁集合按固定规则自动布置，同层互斥家具选最高已解锁变体，例如单屏升级为双屏，不重叠占同一槽位。

### 8.2 资源及布局

原创等距像素房间，统一网格、透视、阴影、紫青色调；基础墙/地板、家具、角色、前景依深度排序，每件家具配置 anchor、footprint、z_index、slot、主题色和静态图标。光效不遮住家具、双马尾角色或文字；两主题可读，窄屏保持房间比例。初版用固定可选槽位而非自由像素碰撞编辑，降低实现成本。场景支持日间/夜间/自动（Pages 本地时间，README 使用确定性默认场景），关闭动画和减少动态效果保留静态场景。README 生成双主题 SVG，不运行 JavaScript。

Pages 支持查看已解锁与未解锁家具、选择/隐藏可选家具、恢复默认、主题与昼夜模式；键盘可用，不强制拖拽。未解锁无法放置；游客设置仅在自己的浏览器有效，不修改真实成长状态。使用独立 localStorage key sye-room-layout-v1，存 schema、slot→furniture_id、wallpaper、day_mode；校验白名单、冲突槽、失效 ID，未知 schema 或坏 JSON 回默认；存储被禁用时仍可临时使用。选择“恢复默认”只清除小屋设置，不碰聊天/角色设置。跨设备无同步。

### 8.3 离线实现记录（2026-12-14）

furniture.json 定义 22 项配置（等级 19 项含基础及场景升级、成就 3 项），固定槽位、锚点、占地、层级和资源 ID。rpg_room.py 校验配置、成就引用、资源白名单与槽位变体；unlock() 基于等级和成就追加历史集合，不修改 XP；default_layout() 选择最高已解锁变体。当前只在预览内调用，不写真实家具账本。render_pixel_room.py 使用统一等距投影及两套配色绘制墙地板、桌椅、电脑、家具与原创像素助手；资源标识为 pixel-room:<id>，由内部绘制器实现，不依赖外部 SVG/图片。成就奖杯使用独立底座，避免尚未解锁书架时悬空。采用 --room-preview 隔离输出，含 Lv.1/5/15/30/50/100，最后一级含三项示例成就；不把示例当作真实解锁。正式构建白名单和五文件成长批次不变。

40 组 SVG（10 级×两种成就条件×两主题）通过 XML、资源覆盖、确定性和大小测试；满配单张最大 40719 B，六级双主题 HTML 预览区 349644 B。Edge 测试实际 SVG 边界、320/390/768/1440px、深浅主题切换及禁用脚本静态回退通过。全量 100/101，1 项 Windows 权限跳过。视觉风格、遮挡、真实账本解锁、README 正式生成、固定槽位交互、昼夜/localStorage 与发布仍待后续验收。真实成就已经在 8d103d8 启用（390 XP、4 项），本阶段未改真实批次。

### 8.4 正式接入与布置交互（2026-12-14）

同步入口增加显式 `--enable-room`（需已有成就账本）和只读 `--dry-run --preview-room`。使用现有 schema=1 的 furniture 字典记录 ID→首次解锁日期，快照只公开排序后的 ID 列表；基础及成就引擎计算前拆出家具历史，计算最终等级后追加解锁，校验旧日期、旧事件、旧成就、同源重放和五文件批次一致性。保持原有双主题 RPG SVG 路径并追加房间，正式 Pages 只读取已校验快照，旧账本保持兼容；仍不发布账本或配置。每日任务新增手动 enable_room 选项，首次启用后自动延续。配置变更需同步检查既有历史及生成批次，不得重置账本。

交互版 SVG 仅嵌入已解锁资源，按固定槽位选择自动最高变体或指定已解锁家具，非基础槽位可隐藏，基础场景、桌、椅、显示器不可隐藏。家具收藏列出全部 22 项及条件。主题沿用页面现有设置，昼夜为 SVG 亮度和饱和度调整，自动在加载、切换、回到可见或获得焦点时按本地 06:00–18:00 判为日间；不启动持续计时器。布局保存在 schema=1 的 sye-room-layout-v1，仅含 slots 和 day_mode（场景变体复用 scene 槽位，不另设 wallpaper 字段）；预览用 sye-room-preview-layout-v1。无效字段忽略，坏 JSON/未知 schema 回默认，禁用存储时仍可临时编辑。恢复默认只清对应小屋键。无脚本展示默认布局及收藏；目前小屋本身无动画，Lumi 联动归 E。

隔离迁移、重放、失败回滚通过；实际 390 XP/Lv.4 快照只读内存计算 6 项家具、XP 及历史不变。实际快照生成的组合卡片各 19384 B，面板 29611 B，满配面板 108536 B；全量 103/104，Edge 小屋、RPG、成就专项通过。实际远端启用和人工视觉、键盘及暂停/后台联动验收待补充。

## 9. v1.2.1 角色联动及性能

页面增加轻量 CustomEvent（建议 atelier:rpg-update / atelier:achievement-unlocked / atelier:room-interact），detail 只含公开等级、成就 ID、交互类型等白名单字段。通过单一适配器调用现有 mood 接口，核实 lumi.js 中实际实现；两种皮肤均支持，不新增重复事件监听。浏览器记录最近已展示的快照/解锁集合，仅用于避免刷新重复播放升级动效，不影响真实 XP。首次访问仅展示静态状态，不弹出全部历史成就；检测新快照后合并提示，尊重休眠、全局暂停、减少动画及页面不可见状态；不记录访客聊天，不改变角色皮肤或历史设置。

性能验收建议预算：单个 RPG/成就 SVG ≤150 KiB、房间 SVG ≤300 KiB（首版基准），新增 Pages 资源合计 ≤600 KiB（不计现有角色资源），超预算给出实际数据与优化说明再评审，不以示例数字冒充实测。动画使用 transform/opacity，离屏/后台暂停；不引入大型 SDK。320/390/768/1440px 无横向滚动，键盘可访问，主题切换正常。

## 10. 自动更新、部署及安全

- 扩展 snake.yml 的现有串行更新：生成原有资料 → RPG 来源/事务生成 → 全量一致性校验 → output 原 SVG 发布 → main 仅显式 git add 已批准的 RPG 账本与展示产物 → 非强推提交。RPG 启用前由用户确认公开账本内容与日期来源。网络失败保留旧 RPG 产物，工作流明确失败/提示，不触发伪成功部署；避免新旧 RPG 文件混合。
- 增加新脚本/规则/资源和测试的 Pages paths；build_site.py 明确映射每个允许的公开文件（或基于校验的家具配置受限路径映射）。保留 symlink、路径越界、未知输出拒绝校验。ledger、config 中内部事实、测试、文档、.git、令牌、临时文件不得进入部署目录。
- 重跑 Actions 使用最新 main；若自动任务与人工提交冲突，非强推失败，重新运行以最新账本合并，禁止盲目覆盖。只允许同仓库 main 成功工作流触发 Pages。真实发布/推送、标签需用户确认。
- 所有外部字符串转义；不使用 innerHTML 插入未清洗数据、不加载未审核外链或执行远程脚本。输入校验和错误日志不得包含 token/header 或原始隐私响应。新图形需有来源/授权记录；原则上原创。
- RPG 专项 CLI 建议支持 --dry-run、--offline-fixture（测试专用，绝不向真实账本写入）、--out 指定测试目录；默认联网同步不得静默初始化/覆盖损坏账本。手工预览继续使用 preview-site.cmd。
- 回滚遵循现有 [发布与回滚](发布与回滚.md)。代码回滚不直接丢弃成长账本：保留最后有效账本与备份，旧 schema 不兼容时停更、恢复兼容引擎后重建展示。撤销数据/规则需明确迁移审计和用户确认，禁止强推。

### 10.1 B25–B29 实施记录（2026-12-11）

- 新增 scripts/sync_rpg.py，统一读取真实来源、更新账本及快照、生成双主题 SVG，校验等级/活动统计/日期一致性及 SVG 体积；使用 assets/rpg/batch.json 保存四个产物的 SHA256。五文件暂存后替换，普通写入异常回滚，清单最后替换；进程突然终止可能留下不一致，由下次校验拒绝继续，需恢复上一有效 Git 批次。非跨文件原子事务。
- snake.yml 复用每日串行任务，--auto 在无真实账本时不访问网络也不写入；有账本才更新、校验并显式暂存 RPG 资源。Pages CI 和本地正式 build_site.py 入口均校验批次，继续仅将公开汇总渲染成 HTML，不复制账本、清单、JSON、测试或配置。损坏批次拒绝构建，保留已部署的上次有效站点。
- 新增只读 workflow_dispatch 工作流 rpg-preview.yml（contents: read），运行 --dry-run --calendar；不提交或部署。Actions token 只用于指定 REST GET，拒绝授权重定向，日历仍匿名。当前 GitHub 可见活动日期可能包含用户公开展示的匿名私有贡献，公开仓库 Git 历史中的日期和事件 ID 不等于 Pages 隐私隔离。
- 本批实网复测 REST 与匿名日历均因 TLS SSLEOFError 中断；未取得真实经验汇总，未初始化。需要先推送代码并手动运行只读工作流，确认真实数据和公开范围，再决定是否初始化。尚未在线运行 Actions。
- 全量单测 74/75（Windows 符号链接权限跳过 1），同步专项 10/10；重复模拟同步新增事件 0、五文件字节一致，初次及已有批次故障回滚通过；Edge RPG/chat/snake 及 12 文件构建通过。

本地只读命令：

```powershell
py -3 -B scripts/sync_rpg.py --check
py -3 -B scripts/sync_rpg.py --dry-run --calendar
```

确认公开范围且真实 dry-run 成功后，才可显式执行 `--initialize --approve-public-ledger`（如同时同意公开可见日期则另加 `--calendar`）；已初始化不得重置。已有账本自动刷新使用 `--auto`，日历启用状态随账本保留。真实数据仍待用户批准初始化及实际线上验收。

### 10.2 真实数据试运行与初始化（2026-12-11）

用户提供的 GitHub Actions 只读运行日志确认：as_of=2026-12-11，tracking_start=2025-12-11，calendar_end=2026-12-10，calendar_status=complete，active_days=10，public_projects=3，public_stars=0，formal_releases=0，new_events=13，total_xp=250，level=3。该结果为真实只读计算，不是已写入账本的经验。非空 Release 和分页仍由离线夹具验证。用户已明确同意将公开可见活跃日期及项目/Release 事件 ID 保存到公开 Git 历史。

新增 rpg-initialize.yml：仅手动运行 main，勾选 approve_public_ledger 后执行；与每日同步共用 contribution-snake 串行组，读取最新 main，使用 Actions token 获取受限 REST 数据，匿名读取日历。先校验现有批次，再初始化、校验、重放真实同步、校验并构建站点，最后显式提交五份生成文件并非强推；已初始化时拒绝重复初始化。Pages 增加初始化工作流成功触发入口。若重放期间实际数据变化，新增真实事件允许增加 XP；不应重发旧事件。首次真实写入与远端部署待实际运行，不将用户提供的汇总伪造为事件账本。

本批全量测试 75/76 通过（Windows 符号链接权限跳过 1），同步专项 11/11；本地批次校验及 12 文件构建通过。未实际执行远端初始化。操作见维护说明。

### 10.3 日更故障与初始化前检查（2026-12-12）

- 目标为恢复真实日更并在 B19/B25/B29 写入前识别异常。按固定版本 snk 的 36 进制类名读取日历，仍只接受明确的 1–4 级映射。统计、城市和增长蛇共用解析结果，RPG 日期仍来自独立匿名日历。
- 精选作品集在本地沿用匿名请求，在本仓库 Actions 内使用现有临时身份，仅 GET 精选仓库元数据、语言及近期 Release。拒绝授权跳转，验证公开、自有、非 Fork 后读取明细。限流、异常响应中止当批，禁止用空数据覆盖。
- 每次 RPG 同步在写入前校验旧事件、新事件奖励及同一输入重放结果。保留初始化后的第二轮独立采集，真实新增事件可计入。校验失败停止发布，普通替换失败逆序恢复。恢复失败须保留可人工恢复的副本。Pages 标明日历未知或有历史缺口。
- 保持 schema、XP 规则、五文件路径、站点白名单和版本不变。回退时恢复对应脚本及工作流，保留最后有效账本整批。用离线夹具验证跨进制边界、限流、历史不变、重复同步与恢复失败，构建后做 Edge 专项。实际日更、初始化、Pages 联动另按验收清单记录。

## 11. 测试、发布门槛

按 [开发任务与验收清单](RPG养成系统开发任务与验收清单.md) 记录实际结果。主要自动化：日期与分页夹具、重复同步、窗口滚出、迟到日期、规则升级、成就奖励与家具解锁边界、损坏账本、临时输出失败、离线确定性、XML 与资源链接、真实 Edge 页面交互与现有回归。禁止测试数据写入线上账本。

本地执行（未来新增专项脚本存在后执行）：

```powershell
git status --short --branch
py -3 -B -m unittest discover -s tests -v
py -3 -B tests/edge_chat_smoke.py
py -3 -B tests/edge_snake_smoke.py
py -3 -B tests/edge_rpg_smoke.py
py -3 -B scripts/build_site.py
git diff --check
```

正式发布逐阶段完成开发、单元测试、浏览器、真实数据试跑、人工验收与线上验证，保留提交号、实际 URL、Actions 运行链接、截图及缺陷记录。已有 v1.0.0 检查项不被新计划替代。

## 12. 待确认及设计决策

本设计将上一轮讨论的奖励、称号和房间等级表落实为建议初版规则，补充了 24 项具体成就、无循环奖励、365 日首次回填、主页仓库排除、未知数据降级、固定家具槽位及公开账本最小化等决策，均可在 A 阶段评审后调整。必须优先确认真实日期接口权限/公开口径、初始回填范围、公开账本暴露范围及现有 v1.0.0 正式发布状态。未验证前不写入真实经验、不声称等级或已解锁家具，不新增私有访问权限。
