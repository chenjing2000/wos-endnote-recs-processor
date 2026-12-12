# 开发交接说明

## 当前 V2 状态（2026-12-12）

- 项目名称 Literature Records Manager；GitHub 仓库：[chenjing2000/literature-records-manager](https://github.com/chenjing2000/literature-records-manager)，SSH：`git@github.com:chenjing2000/literature-records-manager.git`。
- 安装包 `literature-records`，版本 0.2.0；Python 源码包 `src/literature_records/`、导入路径 `literature_records`，CLI `records`（入口 `literature_records.cli:main`）。旧 Python 导入路径不再兼容，公共函数、数据格式及业务逻辑保持不变。当前项目环境统一由 uv 管理：`uv sync --locked --python 3.13`，执行命令使用 `uv run --locked records ...`，测试使用 `uv run --locked python -m unittest discover -s tests -v`。提交 uv.lock，不提交 .venv；pyproject.toml 保留 setuptools 与现有元数据，无运行时第三方依赖。详见 README。
- GitHub 已完成仓库重命名，沿用原提交历史及 PR，历史链接统一指向新仓库。[更名后 CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48906286057) 四种环境均通过；[uv 迁移 CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48907068820) 四种环境均通过；本机目录重命名及 origin 同步已由用户终端日志确认；uv 环境重建及复验尚未收到新日志，详见 README。

- 版本 0.2.0，唯一 CLI records；E0–E8 合并前验收全部通过，PR #2 已 Squash Merge 至 main。
- E7 最终业务代码提交：`52a03a9c1facb838e00fe68e4f9a52f9c89b99e6`；用户本机验收基线 `a4d47cb6e7d3699f7dac0be14fb91be76f9be082`；本次仅更新文档，不改变业务代码。
- [CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48331502575) Windows 两版本各 168/168，Linux 两版本各 167 通过、1 Windows junction 专项跳过；本机 166 通过、2 符号链接权限跳过、0 失败，junction 通过。
- 当前本机目录：`E:\pywork\literature-records-manager`（用户最新终端日志确认）；此前 V2 验收使用 Python 3.13.13。
- `data/JCRZKY.txt` 已由用户提交到 main（`a9aed68`），87 种期刊、三列 Tab 分隔，格式及期刊名称唯一性核验通过；示例文件已删除，.gitignore 不再忽略该数据。三个配置文件均纳入 Git 管理。
- 真实 4000 WOS + 新版 1000 EndNote、PDF 关联、EndNote 导入导出与双附件打开、shorts 展示软件全部通过。详见 [ACCEPTANCE.md](ACCEPTANCE.md) 第 6 节及 [ENDNOTE-DEPLOYMENT.md](ENDNOTE-DEPLOYMENT.md) v1.3。
- 合并提交 `ebf375301559d4584e6b54127bcd0579e2799665`；合并前验收文档提交 `5e6c50e117471b9b2154f2765fb0611370685dab`，完整文件树均为 `ef7ea7f5652cf29801c8fed833ea3b4b0214e1c1`。
- [合并前 CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48588430192) 与 [合并后 main CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48588617520) 均通过：Windows 各 168、Linux 各 167 通过及 1 平台限定跳过，无失败。合并后本机同步及复验已通过（166 通过、2 符号链接权限跳过、0 失败，1.886 s）；源码、测试、受 Git 管理的配置文件树一致，JCRZKY.txt 存在，工作区干净。V2 正式验收结束。已核实 GitHub 远端仅保留 main，feature/endnote-records-v2 已删除。本地分支删除及最新文档同步尚无新终端日志，不作已完成断言。后续开发从最新 main 开始，先讨论再建立新开发分支。

以下 V1 内容及各阶段记录为历史基线，最新状态以上方为准。

# V1 历史交接说明

## 1. V1 当时的正式状态

- 仓库：[原仓库（现 Literature Records Manager）](https://github.com/chenjing2000/literature-records-manager)
- 本地目录：V1 时期的旧工作副本（历史路径，不再作为现行约定）
- 版本：0.1.0；Python 3.11+；标准库运行时依赖。
- 正式业务代码基线：`c452d89e81818446214e51078b2df1454be1b3a8`。
- PR [#1](https://github.com/chenjing2000/literature-records-manager/pull/1) 已 Squash Merge；合并前验收提交 `24bc93eb8e1f4a4406170134ea802b3de0b273cc`。
- 合并前后文件树一致：`4bb36fa13357cfb649daae0b536490c2d1e92471`（文档后续更新不改变业务源码）。
- 本地与远端开发分支 feature/wos-records-v1 已删除，远端核实仅 main；用户报告清理后本地 main 与 origin/main 同步、工作区干净。
- V1 正式结束，后续文档提交不属于业务代码变更。下一阶段从 main 开始，先讨论再开发。

## 2. 已交付能力

WOS plain-text records 读取、输出、合并、DOI/UT 去重、期刊/关键词/年份/引用/文献类型筛选、字段精简、独立 shorts 生成、Python API 和 CLI。默认输出位置跟随输入目录，-o/--output 保留 Path 类型并支持显式覆盖。WOS 不增加 IF 和 JCR 字段。模块设计见 [DESIGN.md](DESIGN.md)。

V1 当时仅跟踪 group_refs.txt、properwords.txt 和 JCR 格式示例；实际期刊指标及真实 WOS 数据在本地使用。此历史策略已被第 23 节更新的 JCR 数据管理约定取代。

## 3. 验收记录

| 阶段 | 结果 |
|---|---|
| a89fc06 Windows 本机 | 32/32，0.419 s |
| 24bc93e Windows/Linux CI，Python 3.11/3.13 | 43/43 × 4 = 172/172，[CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48290251412) |
| 24bc93e Windows 本机 | 43/43，0.561 s |
| c452d89 main CI | [通过](https://github.com/chenjing2000/literature-records-manager/actions/runs/48292046405) |
| c452d89 合并后 Windows 本机 | 43/43，0.569 s |

真实数据回归（四份 savedrecs 文件，统计日期 2026-12-09，整改前后数量一致）：

| 项目 | 数量 |
|---|---:|
| 原始记录 | 4000 |
| 缺失 DOI / UT / 含 CR | 3 / 0 / 0 |
| 重复记录 | 674 |
| 去重后记录 | 3326 |
| selected | 3319 |
| review | 5 |
| excluded | 2 |
| 全部去重后 JCR 匹配 / 缺失 | 1369 / 1957 |
| selected shorts 记录 | 3319 |
| selected shorts 缺失 CR / JCR | 3319 / 1950 |
| selected shorts 行数 | 13276 |

数量守恒：3319 + 5 + 2 + 674 = 4000。相同 DOI、标题但不同 UT 的记录已正确记入报告。真实数据默认输出至 E:\LOAD\output；期刊 Cybernetics-Systems 大小写修正通过，四行格式检查通过。

## 4. 本地复验

在仓库根目录的已激活虚拟环境中运行：

```powershell
git pull --ff-only
python -m unittest discover -s tests -v
$wosdir = "E:\LOAD"
$config = "$PWD\data"
wos-recs filter "$wosdir\savedrecs*.txt" --deduplicate --config "$config" --reference-date 2026-12-09
wos-recs shorten "$wosdir\output\selected.txt" --config "$config" --reference-date 2026-12-09
(Get-Content "$wosdir\output\selected-shorts.txt" -Encoding UTF8).Count
```

预期 43 个测试全部通过，真实输入及配置不变时处理数量与上表一致。命令中的路径按实际情况调整。

## 5. 剩余验证与限制

- 真实含 CR 的 WOS 导出样本尚未验收；已通过构造样本的 DOI 提取与边界回归测试。
- shorts 展示软件实际兼容性、EndNote 2025 实际导入尚未验证。用户同意在这些补充验收之前合并 V1，不将其记录为已通过。
- 标题特殊 HTML/公式替换未完全迁移旧 MATLAB 规则。
- 单文件原子替换；多输出不是完整事务，异常中断后需重跑。
- 不在没有明确收益的情况下继续重构 V1。

## 6. 下一阶段

EndNote Tagged records 处理尚未开发。先研究旧 MATLAB 实现及用户实际 EndNote 2025 导出样本，再讨论读写、字段映射、JCR/IF 补充及筛选需求。保持 WOS 记录不增加 IF/JCR 字段；在 EndNote records 阶段重新引用本地 JCRZKY.txt。复用现有 config.py、历史引用指标算法及适用的基础功能。尚未决定的字段映射不得提前固化。shorts 读取/分析与引用网络不自动纳入下一阶段。

开发遵循最小修改、清晰模块职责、不提前增加实体；采用独立开发分支及英文 commit message，CI 和用户实机验收后再合并。


## 7. V2 设计交接（2026-12-09）

V2 设计已确认，代码仍为 V1。独立开发分支 feature/endnote-records-v2。最新约定见 DESIGN.md 的 V2 章节（替代第 6 节旧计划中不写 WOS 指标的限制），部署手册见 ENDNOTE-DEPLOYMENT.md，README 有明确标记的 V2 拟议命令速查。

用户已配置三个自定义文件：ISI-CE-WoS-Literature-2025.enf、EndNote-Import-Literature-2025.enf、EndNote-Export-Literature-2025.ens；Reference Types Custom 3/4/5/8 已确认。实机截图证明 WOS IF/JQ/TC 导入且 AAC 空白；EndNote %3/%4/%#/%= 导入、再导出、两位作者、多行关键词、双附件导入及打开成功。再导出附件为一个 %> 后接 file:// 路径续行；Notes 换行被 EndNote 合并为空格。Python 写入新附件仍每条 %>。WOS 再导出原文及更大规模验收未提供；实际 .enf/.ens/XML 文件未取得，RefTypeTable.xml 备份尚待用户确认。旧指标不迁移。

后续：E1 格式识别及读写；E2 统一接口/查重；E3 筛选/统计/字段精简；E4 标题期刊及指标更新；E5 附件；E6 shorts/records CLI；E7 审查与 CI；E8 本机验收及合并。尚未编写 V2 业务代码。保持旧 WOS 回归结果，更新 README 的实际参数与测试结果后才能发布。

## 8. E1 自动格式识别及 EndNote 读写（已完成本阶段开发与自动化回归）

- 业务提交：`5d8a76142f0e5e16bd409a53d48085367ff61a64`；[Draft PR #2](https://github.com/chenjing2000/literature-records-manager/pull/2)，尚未合并。
- 新增 endnote.py、records.py 及公共 API：EndNoteRecord、read_endnote、write_endnote、RecordFormat、detect_format、read_records。原 wos.py 未改变。
- 识别按每条题录六项业务字段中至少四项有效，从第一条起至多十条；不使用结构标记计分；完整解析另行校验。DOI 识别要求规范化后符合 DOI 结构，年份要求有效四位正整数。混合格式拒绝。
- EndNote 保留字段原始行及顺序、重复标签及续行、实际多附件形式；空白记录分隔统一，输出 UTF-8 BOM/CRLF。允许无指标或保留旧原生标签，但没有旧指标业务迁移。直接读取空输出集合可得到空列表，自动识别空文件报错。
- 新增 14 项专项测试；[push CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48320062930) Windows/Linux × Python 3.11/3.13 各 57/57 通过（含原 43 项，总计 228/228）。
- 真实数据回归（Python 3.13.5 Linux，本地临时副本三份源码的 Git blob SHA 与业务提交一致）：RL2026.txt 1087 条、21524 条题录内部行；第二份 EndNote 样本 18 条、456 条题录内部行。两份均自动识别 EndNote，读取→写出→重读后逐条 raw_lines 与 fields 一致；原始输入字节未改变。真实样本及输出不提交仓库。此测试不意味着文件级字节完全一致（记录分隔、编码及换行规范化）。
- 尚未执行 Windows 用户本机复验、4000 篇 WOS 真实数据回归或 Python 生成文件的 EndNote 实际导入；E2–E8 尚未完成。CLI 仍为 V1，records 入口在 E6 实现。

下一阶段 E2：统一文献语义访问接口及公共查重算法，重点保护 EndNote 用户数据；维持 WOS 回归结果。不要合并 PR，待所有阶段及用户实机验收通过。

## 9. E2 统一语义接口及查重

新增 Record Protocol 和两种记录的语义属性；共用 DOI/UT 连通分组及冲突判定。保留 WOS 原有质量优先级、撤稿规则、顺序及 API。EndNote 使用受保护字段的精确值多重集合覆盖规则，不拼接数据；只有完整覆盖保护字段且不丢失撤稿状态的候选才能自动保留，否则整组复核。保护 Notes、Research Notes、附件、自定义字段及非明确书目字段（包括未知字段）；独立 Short Title 保护。新指标仅通过新版标签读取。业务提交 `7ce0bc20103c484c2d15ae45da7a1f71d69b384c`。新增 16 项构造测试；[push CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48321844816) Windows/Linux × Python 3.11/3.13 四个测试步骤均 73/73（合计 292/292，已核对四份日志）。E2 未重跑真实数据；真实 WOS 回归及 Windows 本机验收仍待进行。保护字段按原始解析值比较，多行与重复标签表示相同附件时可能保守地报告冲突，不会自动丢弃。E3–E8 尚未实施。

下一阶段 E3：通用筛选、统计及字段精简。保持原有筛选规则、报告、输入保护和 V1 回归；增加 EndNote 的对应能力及等价样本测试。

## 10. E3 通用筛选、统计及字段精简

新增 filter_records（旧 filter_wos 同一实现）、record_stats、write_records 及通用 remove_fields。筛选用统一语义属性，原 WOS 默认值与报告判定保持；关键词字段支持 title/abstract/keywords 及原生别名，WOS DE/ID 保持独立，EndNote 合并 %K，不推断来源。EndNote 字段精简保留标签大小写，删除完整字段及续行，禁止删除 %0；group_refs.txt 可选 tags.ignore.endnote，未设置则为空，原 tags.ignore 仍仅用于 WOS。统一写出按记录类型分派，空集合须由调用方提供已知源格式（仅用于输出，无手动输入覆盖）。业务提交 `64bf6a2e734118fae5a6673011341abba2bad09e`。新增 17 项专项测试；[push CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48323053429) Windows/Linux × Python 3.11/3.13 各 90/90 通过（累计 360/360，已核对四份日志）。E3 尚未重跑真实文献样本；4000 篇 WOS 回归与用户 Windows 实机验收仍待落实。CLI 暂未切换，E4–E8 尚待开发。

下一阶段 E4：两种格式的论文标题、期刊名称标准化及指标补充，按新版字段约定和 Short Title 规则实施，复用已有配置与引用算法。

## 11. E4 名称标准化及指标更新

新增 formatting.py：format_records、enrich_records、write_enrichment_report；公共 replace_fields 仅更新指定字段，保护结构和其他原始行。两格式共享标题/期刊算法；修正全大写标题，保护已知术语、常见公式及混合大小写。独立 Short Title 保留；EndNote 多个同名标题/短标题/期刊字段保守地不改该字段。WOS IF/JQ；EndNote Journal Article %3/%4/%#，不覆盖其他文献类型的 Custom 字段；AAC 单独计算，缺失引用次数或年份保留原值。未匹配保留旧指标并报告，不迁移旧标签。API 使用调用方最新加载的配置，CLI E6 每次重新读取。业务提交 `b02bbc30ca83e1e2a36634a7ec8f46315e6eded9`，修正提交 `1d70b0e90385b431497f52b32cef8a399d8b2fe5`。首轮 CI 发现含小写 LaTeX 公式的全大写标题误判，已修复：仅普通文字参与整体大小写判定。新增 21 项测试；[修正后 push CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48324109179) Windows/Linux × Python 3.11/3.13 各 111/111（累计 444/444，已核对四份日志）。E4 未重跑真实数据，实际术语与数学表达式仍需样本复核；全大写标题中的未登记纯字母缩写不能可靠恢复；重复 EndNote 标量名称字段保守地跳过。E5–E8 尚未完成。

下一阶段 E5：PDF 附件递归搜索与关联，默认非递归，显式 --recursive，单次构建内存索引，规范化标题精确匹配，全部匹配路径写成独立 %>，已有附件跳过，禁止修改 PDF 文件。复用 replace_fields，覆盖身份歧义、目录循环、路径保护与重复执行测试。

## 12. E5 PDF 附件关联

新增 attachments.py，EndNote attach_records/build_pdf_index/write_attachment_outputs。默认非递归；显式 recursive；目录遍历一次构建内存索引，仅规范化精确匹配；全部匹配路径独立 %>；已有非空附件原样跳过；同键多条记录需共同 DOI 或 UT 且无身份/标题冲突，否则保留并报告。目录链接/联接点跳过，扫描错误报告；输出与报告共同预检，保护原始输入及已扫描 PDF。业务提交 `7f9347eff1d529a1bf847dc8b3ebe135ed3b5645`；测试路径修正 `602e3dd1b3dd331279237d293c8595d85e62ae69`。首轮 Windows 测试中临时目录的 8.3 短路径与实际输出的规范绝对路径表示不一致，修正测试基准（业务代码不变）。新增 21 项专项测试；[修正后 push CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48327208600) Windows/Linux × Python 3.11/3.13 各 132/132（累计 528/528，四份日志均 OK，无跳过）。E5 未使用用户真实 PDF 目录或执行 Python 输出的 EndNote 实机导入；链接测试覆盖目录及文件符号链接，尚无实际 Windows junction 专项测试。保留 E3 tags.ignore 与可选 tags.ignore.endnote 两套原生标签配置，不实施此前撤销的混合标签方案。CLI 仍待 E6。

下一阶段 E6：统一 shorts 与 CLI。实现九个 records 子命令，移除 wos-recs 入口，保留 WOS/EndNote 输出格式及全部已确认参数；更新 README 为实际可运行的命令手册，进行 CLI 端到端回归。随后 E7 全面审查及 E8 Windows 本机验收，暂不合并 PR。

## 13. E6 统一 shorts 及 records CLI

实现九个 records 子命令及自动格式分派，0.2.0 包版本，移除旧 wos-recs 安装入口，保留 Python API。shorts 使用语义属性，EndNote 第二行空白，实时查询 JCR 与原始引用数据。保留两套原生 tags.ignore 配置，空输出仍用已识别源格式。enrich 和 attach 输出同目录报告。README 改为正式的九命令用法及参数手册。业务提交 `a9d7e2ef16d1c9152e29f3a4b750991bf5cc7777`。新增 15 项 CLI/shorts 测试；[push CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48328876153) Windows/Linux × Python 3.11/3.13 各 147/147，累计 588/588，四份日志均 OK，无跳过，已实测安装入口 records。E6 尚未重跑真实 4000 篇 WOS 与 1105 篇 EndNote 数据；用户实际 PDF 目录、Python 输出导入 EndNote、shorts 展示软件仍待验收。E7 综合审查及 E8 本机验收尚未完成，不合并 PR。

下一阶段 E7：全面检查两格式识别/解析、查重身份冲突与用户数据保护、字段及指标、标题公式、PDF 路径保护、CLI 多输出预检及 README 一致性；重点核查所有输出命令对 PDF/配置文件的保护、真实样本回归（可获得时）、实际 Windows junction 保护。修复并新增回归测试，完成 CI 后提供 Windows 本机验收步骤。

## 14. E7 综合审查（第一批）

安全整改：所有输出入口拒绝 PDF 扩展名、已有 PDF 签名、配置保留名、最终输出符号链接；原生 WOS writer 类型校验；重复 DOI/UT 单独处理，冲突整组保留；占位符或无效 DOI 不自动查重；不同 Reference Type 不自动删除，非 Journal Article 不解读 %=；重复 WOS 名称字段保留；附件关联阻止重复身份或标题歧义。新增 14 项专项测试（Windows junction 专项仅 Windows 执行）；CI 待核实。真实数据及最终验收仍待落实。

## 15. E7 综合审查（第二批）

修正全大写标题夹混合大小写术语、紧凑公式和 HTML 上下标，增加 IFAC/AI 期刊缩写；拒绝 EndNote 内嵌不完整 WOS 文件头、JCR 非普通文件路径；PDF 文件签名误判边界收紧。新增 7 项专项/验收脚本测试。新增 tests/real_data_regression.py 与 docs/ACCEPTANCE.md，用户本机执行真实 WOS、EndNote、PDF 及展示软件验收。已独立核对当前会话真实样本原始内容：RL2026.txt 1087 条、第二份 18 条，全部 Journal Article，均无新版 %=，无重复 %T/%R/%M；不迁移旧指标。当前容器无法连接 GitHub 拉取完整源码，未以 E7 程序重新执行真实样本回归；4000 条 WOS 和实际 JCR 文件未取得。[最终 CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48331502575) 已通过：Windows 两个版本各 168/168；Linux 两个版本各 167 通过、1 跳过（Windows junction 专项），共 670 通过、2 跳过、0 失败。E7 代码整改及 CI 完成；真实数据回归转入 E8，E8 未执行，不合并 PR。

## 16. E8 合并前验收完成

详见 [ACCEPTANCE.md](ACCEPTANCE.md) 第 6 节。用户确认双附件打开及 shorts 展示软件正常，并明确授权更新文档和 Squash Merge。当时真实文献和 JCR 不提交（JCR 管理策略后续变更，见第 23 节）；本次部署手册升级 v1.3，记录新电脑 Display Fields 与 Field Editing 修复。没有业务代码变化。合并后须确认文件树及 main CI，并在本机同步、重新安装及运行测试。

## 17. PR #2 合并及 main CI

PR #2 已 Squash Merge，合并提交 `ebf375301559d4584e6b54127bcd0579e2799665`，唯一父提交 `dc9e09c076ff18bbea35ff953e0a47c9c25842ab`。完整合并树与合并前 `5e6c50e117471b9b2154f2765fb0611370685dab` 相同；main push CI 48588617520 四个 job 均 success，四份日志 Windows 各 168/168、Linux 各 167 通过 / 1 跳过，合计 670 通过、2 跳过、0 失败。本次仅记录合并证据，不改变任何业务代码。本机 main 复验已完成，见下节。

## 18. V2 最终本机验收

用户提供合并后终端日志：main 与 origin/main 同步于 `69306dca45ecc57901e98e6d2129810ea373e31c`，source/tests/data Git 树核验通过，安装 0.2.0、九个 CLI 命令正常，168 项测试中 166 通过、2 项 WinError 1314 权限跳过、0 失败，耗时 1.886 s，Windows junction 通过；真实 JCR 文件存在，工作区干净，终端显示 V2 FINAL ACCEPTANCE PASSED。V2 开发及验收正式结束。远端 feature/endnote-records-v2 位于已合并的 `5e6c50e117471b9b2154f2765fb0611370685dab`；本机该分支位于 `a4d47cb6e7d3699f7dac0be14fb91be76f9be082`，没有超出已验收开发历史的新提交。用户要求清理该分支。后续远端查询确认该开发分支已删除，GitHub 仅保留 main。本机清理结果尚无新日志。本次仅更新文档。

## 19. V2 结项及后续开发基线

远端分支清理经 GitHub 查询确认，仅 main 存在；PR #2 保持已合并状态。V2 0.2.0 正式结项，无待完成的业务开发或阻断性缺陷。后续从最新 origin/main 开始，先阅读本文件、README.md、DESIGN.md 及相关验收记录，按新需求讨论后再开发。若本机仍残留 feature/endnote-records-v2（已核验的旧提交），可删除该分支并 fetch --prune；本机最新文档同步及分支清理未独立核验。源码树 `bee51cface114d324ae7dd4e512a189ff0fcaa27`、测试树 `be820f29470b0ec4b9939e7114e32a34a64f8e22`、受 Git 管理的配置树 `3ad6dce387af60036c345094df47dd1cecc9d55a` 保持不变。当时期刊指标、文献和 PDF 由用户本地管理；JCR 数据管理已在第 23 节更新。已知非阻断限制见 ACCEPTANCE.md。无需重新执行 E0–E8。

## 20. 仓库及安装包更名（2026-12-12）

GitHub 仓库已重命名为 literature-records-manager，main 更名前基线 `80cd7334969e834773636be3f18a2c2d6b625bff`，历史提交和 PR 保留。distribution 名称改为 literature-records，虚拟环境激活提示名称使用 literature-records，目录仍为 .venv；测试同步检查新 distribution 的 records entry point。README、部署、设计、验收及交接文档同步更新。本节记录当时的更名阶段，现行命名及迁移方式以上方为准。此次不修改业务源码、数据文件及版本号。后续需用户本机更新 origin、重新安装及复验；不把远端修改等同于本机已迁移。

## 21. uv 环境管理迁移（2026-12-12）

用户要求由手工 venv/pip 安装迁移为 uv 项目管理。基线 `eab09f2b77cecae546c6ad1b7ad3f9e823bd8eed`。检查 pyproject.toml：标准 PEP 517 构建及 PEP 621 元数据已足够，setuptools>=61、src 布局、requires-python>=3.11、dependencies=[]、records entry point 均保留，不添加冗余 tool.uv、requirements.txt 或 .python-version。使用 uv 0.10.0 实际生成 uv.lock 并通过 uv lock --check；CI 使用 astral-sh/setup-uv，保留 Windows/Linux × Python 3.11/3.13 矩阵，uv sync --locked 后 uv run --locked 执行 unittest。README 和现行 docs 命令统一使用 uv，历史操作记录保留。旧 .venv 在退出激活后可由 uv 精确同步，未声明包会移除；若旧环境另有用途先备份移出仓库。业务代码、版本、配置及数据不变。本机实际迁移及复验尚待执行。

## 22. Python 源码包统一命名（2026-12-12）

用户确认完整更名方案：GitHub 仓库 literature-records-manager，建议本机目录 C:\pywork\literature-records-manager，distribution literature-records，源码包及 import literature_records，CLI records，uv 环境 .venv。11 个业务模块原样移动至 src/literature_records/（内容保持一致）；同步更新测试、真实数据回归脚本、示例及 pyproject.toml 的 CLI 入口。旧 Python 导入路径不提供兼容层，外部调用脚本需替换导入路径。版本仍为 0.2.0，业务逻辑、原生数据格式、配置与依赖声明不变；uv.lock 无依赖变化，使用 uv sync --locked 验证。CI 保留原四环境矩阵。README 与现行文档统一命名，历史目录不作为现行路径；本机迁移尚待执行。此次更名前基线 f1e68d787368ae5e2e309694d300811e60d9adc9。

## 23. JCR 正式配置文件纳入版本管理（2026-12-12）

用户本机 `E:\pywork\literature-records-manager` 已将示例文件删除（298cfc3），移除 .gitignore 对 JCRZKY.txt 的忽略规则并提交正式文件（a9aed68e7a9dfc1d8c7cc23c671f5de3d7410a82）。远端核验：data/JCRZKY.txt 有 87 条、87 个不同期刊名，每条三列 Tab 分隔，IF 数值及分区 1–4 格式有效。正式期刊指标与其他两个配置文件共同纳入 Git 管理；以后直接更新此文件并提交，真实文献和 PDF 仍不提交。用户文件未声明指标数据年，程序 --jcr-year 默认 2025 保持不变，仅作为标注，不自动验证或更新。旧示例和历史 86 期刊数据不再作为现行配置。此次文档同步不修改程序、配置或锁文件；旧真实回归结果只对应当时数据版本。
