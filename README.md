# Literature Records Manager

V2（0.2.0），Python 安装包（distribution）名称为 `literature-records`。支持 Web of Science plain-text records 与 EndNote Tagged records，自动识别输入格式，保持原格式输出。九个 records 命令已完成综合审查、Windows 本机及真实数据验收。Python 3.11+，运行时仅依赖标准库。

## 安装 / 更新（Windows PowerShell）

在仓库根目录执行：

    python -m venv --prompt literature-records .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -e .
    records --help

仓库 SSH 地址：`git@github.com:chenjing2000/literature-records-manager.git`。

已有旧仓库的工作副本无需重新克隆，也不必移动本地目录。先确认工作区干净并切换至 main，再执行：

    git remote set-url origin git@github.com:chenjing2000/literature-records-manager.git
    git fetch origin --prune
    git pull --ff-only origin main

已有 .venv 可继续使用。先激活旧环境，卸载旧 distribution，再从当前仓库安装新 distribution，避免两个包同时拥有 records 入口：

    .\.venv\Scripts\Activate.ps1
    python -m pip uninstall -y wos-endnote-recs-processor
    python -m pip install -e .
    python -c "from importlib.metadata import version; print(version('literature-records'))"
    records --help

新建虚拟环境仍使用已忽略的 .venv 目录，--prompt literature-records 只设置激活提示名称。已有环境若也需更新提示名称，可先退出环境，再执行 python -m venv --prompt literature-records .venv（不使用 --clear），随后重新激活。实际本地目录可保持不变。安装包改名不改变 0.2.0 版本、records 命令或 wos_endnote Python 导入路径；不再安装 wos-recs。亦可使用 python -m wos_endnote.cli --help。

## 配置

默认 --config data（相对于当前工作目录）。

| 文件 | 用途 |
|---|---|
| group_refs.txt | A/B/C 期刊分组、ignore.a/b/c 关键词、默认删除标签 |
| properwords.txt | 标题专业术语及缩写 |
| JCRZKY.txt | 本地 IF 与 JCR 分区，三列 Tab 分隔：期刊、IF、分区 |

三份文件共用。tags.ignore 仅用于 WOS；可选 tags.ignore.endnote 仅用于 EndNote，不设置时不删除任何 EndNote 字段。例如 tags.ignore.endnote\|%Z\|%+\|（仅为格式示例，按需设置）。EndNote 标签区分大小写。

将实际 JCR 数据复制为 data/JCRZKY.txt；不提交真实指标。JCRZKY.example.txt 仅为格式示例。--jcr-year 默认 2025，仅标注实际数据年份，不自动下载或选择数据。缺失 JCR 时 filter/shorten 可继续并标记，enrich 报错。EndNote 设置与多电脑部署见 [部署手册](docs/ENDNOTE-DEPLOYMENT.md)。

## 命令速查

| 命令 | 功能 | 默认输出 |
|---|---|---|
| info | 文献数量及缺失统计 | 终端 |
| merge | 合并同格式题录，不查重 | output/total.txt |
| deduplicate | DOI/UT 查重 | output/unique.txt、unique.duplicates.txt、unique.report.txt |
| filter | 筛选与复核 | output/selected.txt、review.txt、excluded.txt、duplicates.txt、report.txt |
| strip-fields | 删除指定原生标签 | output/stripped.txt |
| format | 标题及期刊标准化 | output/formatted.txt |
| enrich | IF/JCR 更新，EndNote AAC | output/enriched.txt、enrichment-report.txt |
| shorten | 四行 shorts | 输入同级 <stem>-shorts.txt |
| attach | PDF 附件关联，仅 EndNote | output/attached.txt、attachment-report.txt |

除 attach 仅支持 EndNote，其他均支持两种格式。输入可为多个同格式文件或带引号通配符；shorten 仅接受单文件。跨输入目录必须显式指定输出（info 无输出）。-o/--output 可指定文件（filter 为目录），相对路径基于当前目录。原始输入不覆盖；不同格式不可合并，无手动输入格式参数。

### 1. info

    records info "E:\LOAD\RL2026.txt"
    records info "E:\LOAD\savedrecs*.txt"

显示格式、总数、缺失 DOI/UT/标题/期刊/年份/摘要/关键词/引用次数数量、含参考文献及附件数量。

### 2. merge

    records merge "E:\LOAD\savedrecs*.txt"
    records merge "E:\LOAD\a.txt" "D:\LOAD\b.txt" -o "D:\Results\total.txt"

同格式按输入顺序合并；通配符排序、重复路径去除；不自动查重或转换格式。

### 3. deduplicate

    records deduplicate "E:\LOAD\RL2026.txt"
    records deduplicate "E:\LOAD\RL2026.txt" -o "D:\Results\unique.txt" --duplicates "D:\Results\duplicates.txt" --report "D:\Results\dedup-report.txt"

按有效 DOI 或非占位 UT 连通分组；重复冲突标识、身份冲突保留。EndNote 保护笔记、附件、自定义字段及其他用户数据，不自动拼接。--duplicates、--report 可覆盖默认同级 <stem>.duplicates.txt、<stem>.report.txt。

### 4. filter

    records filter "E:\LOAD\savedrecs*.txt" --deduplicate --groups A B --quartiles 1 2 --config data
    records filter "E:\LOAD\RL2026.txt" --include-words "reinforcement learning" "MPC" --include-fields title abstract keywords --min-year 2021
    records filter "E:\LOAD\RL2026.txt" --exclude-words "cancer diagnosis" --exclude-fields title --missing-jcr review -o "D:\Results"

| 参数 | 说明 |
|---|---|
| --deduplicate | 先查重，默认关闭 |
| --groups / --exclude-groups | 选择/排除 A B C 分组，可多值 |
| --journals / --exclude-journals | 选择/排除期刊，可多值 |
| --quartiles | JCR 1 2 3 4，可多值 |
| --min-impact-factor / --max-impact-factor | IF 上下限 |
| --min-year / --max-year | 年份上下限 |
| --min-citations | 最低原始引用次数 |
| --min-legacy-citation-score | 最低历史年均引用指标 |
| --include-words / --exclude-words | 包含/排除单词或短语，可多值，末尾 * 为前缀匹配 |
| --include-fields | 搜索包含词的字段，默认 TI AB DE ID |
| --exclude-fields | 搜索排除词的字段，默认 TI |
| --document-types | 文献类型，如 Article Review |
| --ignore-a/b/c | keep/review/exclude/off，默认 a review、b/c keep |
| --missing-jcr | keep/review/exclude，默认 keep |
| --keep-retracted | 取消默认排除撤稿论文 |
| --reference-date | YYYY-MM-DD，默认当前日期 |
| --config / --jcr-year | 配置目录、指标年份 |
| -o / --output | 输出目录 |

关键词字段通用名称 title、abstract、keywords；原生别名 TI/AB/DE/ID/%T/%X/%K。WOS DE、ID 独立，EndNote 都对应 %K。不同筛选类别为 AND，同一包含列表为 OR；明确排除优先于复核。筛选按当前配置查询 IF/JCR，不改原始字段；缺失引用次数不是零。报告逐条说明原因，联合查重时四类输出数量之和等于输入总数。

### 5. strip-fields

    records strip-fields "E:\LOAD\savedrecs.txt"
    records strip-fields "E:\LOAD\RL2026.txt"
    records strip-fields "E:\LOAD\RL2026.txt" --tags "%Z" "%+"
    records strip-fields "E:\LOAD\savedrecs.txt" --tags FU FX C1

默认按各自 tags.ignore 或 tags.ignore.endnote，--tags 显式覆盖且不读取配置。只接受本格式原生标签；删除全部对应续行及重复字段，禁止删除结构标签。--config、--jcr-year 可指定默认配置来源。

### 6. format

    records format "E:\LOAD\RL2026.txt" --config data
    records format "E:\LOAD\savedrecs.txt" --title
    records format "E:\LOAD\RL2026.txt" --journal

默认同时标准化标题和期刊；--title 或 --journal 单独处理，同时指定等于默认。Short Title 缺失/空白或与原 Title 一致时同步，独立短标题保留。保护已知专业术语；全大写文本中未登记缩写可能不能准确恢复。其他字段不变。--config、--jcr-year 可指定配置。

### 7. enrich

    records enrich "E:\LOAD\savedrecs.txt" --config data
    records enrich "E:\LOAD\RL2026.txt" --config data --reference-date 2026-12-09

WOS 写 IF/JQ，不写 AAC；EndNote Journal Article 写 %3/%4/%#，保留 %= 原始引用次数；其他 EndNote 类型的 Custom 字段不覆盖。每次重新读取 JCR，匹配成功更新，不重复标签；未匹配保留原值并报告。AAC 独立计算，缺失年份或次数保留旧值。历史公式 gap = reference_year + 1 + (month > 10) - publication_year；gap > 2 时 TC/gap 四舍五入一位小数，否则保持 TC。--reference-date、--config、--jcr-year 可指定。报告固定为输出同目录 enrichment-report.txt。无旧指标迁移。

### 8. shorten

    records shorten "E:\LOAD\RL2026.txt" --config data
    records shorten "E:\LOAD\savedrecs.txt" -o "D:\Results\shorts.txt" --reference-date 2026-12-09

仅一个输入文件，按原顺序全部输出，不筛选。UTF-8 无 BOM / CRLF，每条恰好四行。首行为作者、标题、期刊、年份、IF、JCR、引用指标及 DOI；第二行只输出 CR 中明确标注的 DOI，保留原拼写与顺序；EndNote 无 CR，第二行留空；第三、四行为空。JCR 未匹配留空，不使用存储的旧指标。不输出附件路径。--config、--jcr-year、--reference-date 可指定。

### 9. attach

    records attach "E:\LOAD\RL2026.txt" --pdf-dir "E:\Papers"
    records attach "E:\LOAD\RL2026.txt" --pdf-dir "E:\Papers" --recursive

--pdf-dir 必须指定；默认不递归，--recursive 才搜索子目录。一次建立内存索引；按规范化 Title 与 PDF 文件名精确匹配，不使用模糊匹配或 Short Title。没有附件时写入全部匹配路径，每行 %>；已有附件原样保留，不检查其是否有效。身份歧义不自动关联。跳过目录链接/联接点，扫描问题列入报告。报告固定为输出同目录 attachment-report.txt。不会移动、复制、删除或重命名 PDF。

## 安全及限制

输入自动识别：每条六项中至少四项有效，最多检查前十条，不累计，不按扩展名或 UT 判定。空文件、识别失败、混合格式报错。筛选可以写空结果文件；空文件不能再次自动识别。原生输出 UTF-8 BOM / CRLF。输出前检查输入、配置及多输出路径冲突；所有写入拒绝 PDF 扩展名、现有 PDF 签名、保留配置文件名及最终输出符号链接；附件另保护扫描所得 PDF。单文件原子替换，多文件不是事务，中断后完整重跑。旧 MATLAB 指标不兼容，无一键命令、跨格式转换、PDF 下载、引用网络或 .enl 编辑。

## Python API / 测试

    python -m unittest discover -s tests -v

公共 API 包含 read_records、write_records、record_stats、deduplicate、filter_records、remove_fields、format_records、enrich_records、shorten_records、attach_records；原 WOS Python API 保留。API 写空集合须提供已识别的源格式，并传入全部输入路径；附件使用 write_attachment_outputs 联合预检。示例见 examples/process_wos.py，设计见 [DESIGN.md](docs/DESIGN.md)，CI 及真实数据验收进展见 [HANDOFF.md](docs/HANDOFF.md)，本机验收及真实数据回归命令见 [ACCEPTANCE.md](docs/ACCEPTANCE.md)。V2 已通过 4000 篇 WOS、1000 篇 EndNote、真实 PDF 关联、EndNote 导入导出及 shorts 展示软件验收；详细结果与剩余覆盖限制见验收手册。
