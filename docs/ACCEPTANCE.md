# V2 Windows 本机验收（E8）

本手册记录 V2 验收流程与已完成的 E8 实机结果。PR #2 的合并以这些验收结果为依据。不要上传真实题录或 PDF 到 GitHub。正式 JCR 配置 data/JCRZKY.txt 已纳入 Git 管理；验收应使用指定版本的实际配置。

## 1. 同步及自动化测试

在 PowerShell 执行（确保本机工作区无未提交改动）：

    Set-Location E:\pywork\literature-records-manager
    git status --short
    git fetch origin --prune
    git switch main
    git pull --ff-only
    git log -1 --oneline
    uv --version
    uv sync --locked --python 3.13
    uv run --locked python -c "from importlib.metadata import version; print(version('literature-records'))"
    uv run --locked python -c "import literature_records; print(literature_records.__file__)"
    uv run --locked records --help
    uv run --locked python -m unittest discover -s tests -v

先安装 uv（见 README），退出已激活的旧环境，再完成本地目录重命名并备份旧 .venv，由 uv 重建后执行。旧工作副本先按 README 将 origin 改为新 SSH 地址；uv sync 默认精确同步 .venv，会移除未声明的旧包，勿指向其他项目环境。历史合并前验收使用 feature/endnote-records-v2；现行验收使用 main。遇到未提交改动先处理，不强制覆盖。确认九个 records 子命令及测试无失败；Linux 不执行 Windows junction 专项，Windows 应执行。

## 2. 真实数据回归

使用 tests/real_data_regression.py，输入路径替换为你本机真实文件。脚本只在系统临时目录生成测试输出，结束后删除临时输出；原始题录及配置 SHA-256 前后对比，原始文件不修改。使用仓库中正式的 data/JCRZKY.txt，或明确指定其他实际配置。历史精确数量断言要求配置与历史基线完全一致。

    uv run --locked python tests/real_data_regression.py --wos "E:\LOAD\savedrecs*.txt" --config data --reference-date 2026-12-09 --expect-wos-v1
    uv run --locked python tests/real_data_regression.py --endnote "E:\LOAD\RL2026.txt" --config data --reference-date 2026-12-09

--expect-wos-v1 仅用于完全相同的原始 4000 条数据和配置。期望 selected=3319、review=5、excluded=2、duplicates=674、shorts=13276 行。如果数据或配置已改变，去掉该开关，核对实际统计，而非修改代码来迎合历史数量。可重复 --endnote 检查第二份 18 条样本；旧标签不迁移，若无 %=，AAC 不能由旧字段推断。

可选真实附件目录：

    uv run --locked python tests/real_data_regression.py --endnote "E:\LOAD\RL2026.txt" --config data --pdf-dir "E:\Papers" --recursive

脚本检验格式、原始字段往返、数量守恒、重复执行名称及指标的一致性、空输出、shorts 四行、已有附件保留；附件仅检查扫描到的文件大小/修改时间，不读取 PDF 正文，不替代 EndNote 实机打开检查。如果失败请保留终端报错及摘要，不提交私人数据。

## 3. EndNote 导入和导出闭环

按照 ENDNOTE-DEPLOYMENT.md 的菜单路径及构造样本建立两个空白临时库。将两个真实存在的 PDF 复制到独立测试目录，使用与构造样本 Title 完全匹配的文件名（可放不同子目录），不要改动原件。若 WOS 原始样本或构造样本中有合法 TC，以下用当前配置更新 IF/JQ，EndNote 用 %= 更新 AAC：

    uv run --locked records enrich "E:\LOAD\wos-test.txt" --config data --reference-date 2026-12-09 -o "E:\LOAD\acceptance\wos\enriched.txt"
    uv run --locked records enrich "E:\LOAD\endnote-test.txt" --config data --reference-date 2026-12-09 -o "E:\LOAD\acceptance\endnote\enriched.txt"
    uv run --locked records attach "E:\LOAD\acceptance\endnote\enriched.txt" --pdf-dir "E:\TestPapers" --recursive -o "E:\LOAD\acceptance\endnote\attached.txt"

两次 enrich 使用独立输出目录，避免题录与报告相互覆盖。attach 仅使用 EndNote enriched 文件；确保测试记录没有已有非空附件字段。具体期刊 IF/JQ 应等于实际配置；2020 年 TC=60、参考日期 2026-12-09 时 AAC=7.5，WOS 导入不写 AAC。未匹配期刊保留原值并报告。真实数据没有 %= 时不要求 AAC 非空。

使用 ISI-CE-WoS-Literature-2025 导入 WOS；使用 EndNote-Import-Literature-2025 导入 EndNote 文件；检查作者、题名、期刊、年份、DOI、UT、IF、JCR、TC、AAC、Type of Article（%9）、关键词、Notes、两个附件均可打开。新电脑同时核对 Display Fields 实际 Custom 字段绑定；WOS 过滤器 Field Editing → Type of Work 的省略列表必须为空。分别使用 EndNote-Export-Literature-2025 导出 TXT，核对标签与续行；将导出文件交给 uv run --locked records info 检查。无需将实际 PDF 或文献库上传。

## 4. shorts 展示软件验收

    uv run --locked records shorten "E:\LOAD\RL2026.txt" --config data --reference-date 2026-12-09

确认输出可由原 shorts 展示软件打开，题录显示及导航正常，缺失 CR 的第二行为空。有含 CR 的真实 WOS 样本时，另检查 DOI 提取、顺序和显示兼容性；本轮真实批次无 CR，该项由构造测试覆盖。

## 5. 回报与合并条件

返回本机 HEAD、测试结果、真实回归摘要、EndNote 双格式导入导出及双附件打开结果、shorts 展示结果。若存在失败先整改。E8 通过后才进行 PR #2 Squash Merge、main 同步及最终验收；本轮实际结果见第 6、7 节。

## 6. E8 实际验收记录（2026-12-10/11）

合并前本机代码基线 a4d47cb6e7d3699f7dac0be14fb91be76f9be082；实际目录为当时旧工作副本（现行路径见第 1 节）；Python 3.13.13，包 0.2.0。

| 项目 | 结果 |
|---|---|
| E8.1 | 168 项中 166 通过、2 因 Windows 创建符号链接权限 WinError 1314 跳过，0 失败；junction 实际通过。两项跳过测试此前均在 CI 通过 |
| E8.2 WOS | 4000 条 / 4 文件；3319 selected、5 review、2 excluded、674 duplicates、0 conflicts；原始 JCR 匹配/未匹配 1703/2297；shorts 13276 行、1950 缺失 JCR；与 V1 基准一致 |
| E8.3 EndNote | 新版 RL2026.txt 1000 条（不同于早期 1087 条旧样本）；996 selected、4 review、0 excluded、0 duplicates、0 conflicts；JCR 498/502；AAC 1000/1000；selected shorts 3984 行 |
| E8.4 PDF | C:\Downloads\files 递归：6 条匹配、994 未匹配、6 附件、0 扫描问题；原始题录/配置 SHA-256 与 PDF 大小/修改时间检查通过 |
| E8.5 | 两格式 Python 生成、EndNote 导入导出；IF 6.2、JCR 1、TC 60、WOS AAC 空、EndNote AAC 7.5；两条 %9 Article；多行关键词、Notes 内容、两个附件路径保留；用户确认两个 PDF 均打开 |
| E8.6 | 1000 条完整 EndNote shorts、4000 行、缺 CR 1000、缺 JCR 502；用户确认原展示软件正常读取、显示及浏览 |

真实数据回归脚本全部断言通过，临时输出已清理。新电脑 Display Fields 绑定及 Type of Work 省略规则问题已通过 EndNote 配置修复，无业务代码修改。用户确认合并授权。剩余覆盖限制：两批真实数据均无关键词及 CR，相关逻辑由构造测试及单条 EndNote 关键词实机导入导出覆盖；真实 CR 展示仍未验证。复杂未标注公式及未登记全大写缩写可能需人工检查；shorts 作者原有尾点可能与分隔符叠加，不阻断发布。实际 .enf/.ens/XML 由用户本机保管。

合并后的 main CI 与本机复验单独记录于 HANDOFF.md。

## 7. 合并后最终复验及结项

PR #2 已 Squash Merge（`ebf375301559d4584e6b54127bcd0579e2799665`）。合并前后完整文件树一致；[main CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48588617520) 及 [后续文档提交 CI](https://github.com/chenjing2000/literature-records-manager/actions/runs/48588834267) 四种环境均通过。用户在 main `69306dca45ecc57901e98e6d2129810ea373e31c` 完成最终复验：源码、测试和受 Git 管理的配置树匹配，版本 0.2.0，九个命令正常，166 项通过、2 项因 WinError 1314 跳过、0 失败，1.886 秒；真实 JCR 文件存在、工作区干净，显示 V2 FINAL ACCEPTANCE PASSED。已核实远端开发分支删除，仅保留 main；本机分支清理和最新文档同步尚未另行核验。V2 正式结项，后续文档提交不改变业务代码。

## 8. 更名后安装验收（2026-12-12）

仓库与安装包更名后，执行第 1 节安装及测试，确认 distribution literature-records 版本为 0.2.0、旧 distribution 已卸载，records 仍是唯一 CLI，九个子命令不变。现行 Python 导入路径为 literature_records，不保留旧模块兼容别名；不重跑已通过的全部真实数据回归（业务模块仅迁移目录，内容与配置不变）。本机迁移尚待执行，历史验收结果不等同于新安装验收。

## 9. uv 迁移验收（2026-12-12）

使用第 1 节命令检查 uv sync --locked、项目包 0.2.0、records 九个子命令及 168 项自动化测试；执行 uv lock --check 确认锁文件与项目元数据一致，git status --short 确认未意外修改跟踪文件。CI 固定 uv 0.10.0，Python 3.11/3.13 与 Windows/Linux 矩阵不变。uv.lock 由该版本实际生成并检查，项目无运行时外部依赖；隔离构建工具仍可能需要网络。迁移仅涉及环境管理、CI、锁文件、文档，不需要重新执行全部真实数据及 EndNote 实机验收。本机 uv 复验尚待用户执行。

## 10. 完整更名后复验（2026-12-12）

从 README 约定的新目录执行 uv sync --locked --python 3.13，核对 distribution 版本 0.2.0、import literature_records、records CLI 及 uv lock --check，运行完整 unittest。旧模块不再提供，外部 Python 脚本改用 literature_records 导入。历史真实数据和 EndNote 验收仍有效，业务模块内容不变；本机目录与环境复验待用户执行。

## 11. 正式 JCR 配置入库检查

用户提交 a9aed68 后，远端 data/JCRZKY.txt 包含 87 种期刊，三列 Tab 分隔，数值格式及期刊名称唯一性通过检查。旧示例已删除，Git 不再忽略正式文件。新的数据版本不能直接假定与历史真实数据回归数量一致；只有输入和配置完全相同才使用 --expect-wos-v1。真实题录及 PDF 仍在本地保存。
