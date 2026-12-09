# V2 Windows 本机验收（E8）

本手册在 E7 审查期间准备。PR #2 保持 Draft，以下实机检查及真实数据回归通过后才允许合并。不得用示例 JCR 冒充实际数据；不要上传真实题录、JCR 文件或 PDF 到 GitHub。

## 1. 同步及自动化测试

在 PowerShell 执行（确保本机工作区无未提交改动）：

    Set-Location E:\pywork\wos-endnote-recs-processor
    git status --short
    git fetch origin --prune
    git switch feature/endnote-records-v2
    git pull --ff-only
    git log -1 --oneline
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -e .
    records --help
    python -m unittest discover -s tests -v

如果已有虚拟环境，可跳过创建步骤。若本机没有同名开发分支，使用 git switch --track origin/feature/endnote-records-v2。遇到未提交改动先处理，不强制覆盖。确认九个 records 子命令及测试无失败；Linux 不执行 Windows junction 专项，Windows 应执行。旧安装入口如有残留，卸载包后重新安装。

## 2. 真实数据回归

使用 tests/real_data_regression.py，输入路径替换为你本机真实文件。脚本只在系统临时目录生成测试输出，结束后删除临时输出；原始题录及配置 SHA-256 前后对比，原始文件不修改。必须使用真实 JCRZKY.txt。

    python tests/real_data_regression.py --wos "E:\LOAD\savedrecs*.txt" --config data --reference-date 2026-12-09 --expect-wos-v1
    python tests/real_data_regression.py --endnote "E:\LOAD\RL2026.txt" --config data --reference-date 2026-12-09

--expect-wos-v1 仅用于完全相同的原始 4000 条数据和配置。期望 selected=3319、review=5、excluded=2、duplicates=674、shorts=13276 行。如果数据或配置已改变，去掉该开关，核对实际统计，而非修改代码来迎合历史数量。可重复 --endnote 检查第二份 18 条样本；旧标签不迁移，若无 %=，AAC 不能由旧字段推断。

可选真实附件目录：

    python tests/real_data_regression.py --endnote "E:\LOAD\RL2026.txt" --config data --pdf-dir "E:\Papers" --recursive

脚本检验格式、原始字段往返、数量守恒、重复执行名称及指标的一致性、空输出、shorts 四行、已有附件保留；附件仅检查扫描到的文件大小/修改时间，不读取 PDF 正文，不替代 EndNote 实机打开检查。如果失败请保留终端报错及摘要，不提交私人数据。

## 3. EndNote 导入和导出闭环

按照 ENDNOTE-DEPLOYMENT.md 的菜单路径及构造样本建立两个空白临时库。将两个真实存在的 PDF 复制到独立测试目录，使用与构造样本 Title 完全匹配的文件名（可放不同子目录），不要改动原件。若 WOS 原始样本或构造样本中有合法 TC，以下用当前配置更新 IF/JQ，EndNote 用 %= 更新 AAC：

    records enrich "E:\LOAD\wos-test.txt" --config data --reference-date 2026-12-09 -o "E:\LOAD\acceptance\wos\enriched.txt"
    records enrich "E:\LOAD\endnote-test.txt" --config data --reference-date 2026-12-09 -o "E:\LOAD\acceptance\endnote\enriched.txt"
    records attach "E:\LOAD\acceptance\endnote\enriched.txt" --pdf-dir "E:\TestPapers" --recursive -o "E:\LOAD\acceptance\endnote\attached.txt"

两次 enrich 使用独立输出目录，避免题录与报告相互覆盖。attach 仅使用 EndNote enriched 文件；确保测试记录没有已有非空附件字段。具体期刊 IF/JQ 应等于实际配置；2020 年 TC=60、参考日期 2026-12-09 时 AAC=7.5，WOS 导入不写 AAC。未匹配期刊保留原值并报告。真实数据没有 %= 时不要求 AAC 非空。

使用 ISI-CE-WoS-Literature-2025 导入 WOS；使用 EndNote-Import-Literature-2025 导入 EndNote 文件；检查作者、题名、期刊、年份、DOI、UT、IF、JCR、TC、AAC、关键词、Notes、两个附件均可打开。分别使用 EndNote-Export-Literature-2025 导出 TXT，核对标签与续行；将导出文件交给 records info 检查。无需将实际 PDF 或文献库上传。

## 4. shorts 展示软件验收

    records shorten "E:\LOAD\RL2026.txt" --config data --reference-date 2026-12-09

确认输出可由原 shorts 展示软件打开，题录显示及导航正常，缺失 CR 的第二行为空。另用含 CR 的 WOS 样本检查 DOI 提取、顺序和显示兼容性。

## 5. 回报与合并条件

返回本机 HEAD、测试结果、真实回归摘要、EndNote 双格式导入导出及双附件打开结果、shorts 展示结果。若存在失败先整改。E8 通过后才进行 PR #2 Squash Merge、main 同步及最终验收；当前手册不是已通过证明。
