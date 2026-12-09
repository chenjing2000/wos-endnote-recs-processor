# WOS EndNote Records Processor

> 当前已实现 V1 (0.1.0)；V2 设计及拟议命令见文末。

V1（0.1.0）已完成开发、综合整改、Windows 实机回归及 PR #1 合并。当前维护分支为 main。
本阶段仅处理 Web of Science plain-text records，支持生成展示用 shorts.txt，暂不处理 EndNote Tagged records、shorts 读写分析或引用网络。
Python 3.11+，运行时仅使用标准库。

## 安装（Windows PowerShell）

在仓库根目录执行：

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -e .

将用户提供的 2025 年 JCR.txt 复制为 data/JCRZKY.txt。真实指标文件不随仓库发布，JCRZKY.txt 已被 .gitignore 忽略；data/JCRZKY.example.txt 仅为格式示例，不能当作真实期刊指标。
data/group_refs.txt、data/properwords.txt 已按讨论更新。JCR 指标缺失不会被当作零或 Q4。
--config 可指定包含三个配置文件的其他目录，默认 data（相对于当前工作目录）。

## CLI

    wos-recs info "E:\Research\savedrecs*.txt"
    wos-recs merge "E:\Research\savedrecs*.txt"
    wos-recs deduplicate "E:\Research\output\total.txt" -o "E:\Research\output\unique.txt"
    wos-recs filter "E:\Research\savedrecs*.txt" --deduplicate --config data
    wos-recs filter "E:\Research\output\unique.txt" --groups A B --quartiles 1 2 --min-year 2020 --exclude-words microgrid "power converter" -o "E:\Research\output\screened"
    wos-recs strip-fields "E:\Research\output\selected.txt" --config data -o "E:\Research\output\stripped.txt"
    wos-recs filter --help

filter 输出 selected.txt、review.txt、excluded.txt、duplicates.txt 和 report.txt。
前四项是 WOS 格式（UTF-8 BOM / CRLF）。空集合也有完整文件头尾。
filter 默认不去重；--deduplicate 启用去重。明确排除优先于复核。
ignore.a 默认复核；b/c 默认标记。--ignore-a/b/c 可设置 keep/review/exclude/off。
默认包含词匹配 TI/AB/DE/ID，排除词和分组词默认只匹配标题。
关键词采用单词/短语匹配，连字符与空格等效，末尾 * 表示词根前缀。
同类包含条件 OR，不同类别 AND。缺失 JCR 默认 keep；其他缺失且启用对应条件时复核。
撤稿论文（DT 包含 Retracted Publication）默认排除；--keep-retracted 可取消。
原始 TC 不变；历史引用指标使用 --reference-date 指定计算日期。
输出文件覆盖同名输出，但拒绝覆盖输入文件（CLI 对所有输入预检查）。
字段精简单独执行；默认 filter 不修改记录内容。
CLI --tags 可指定要删除的字段，不允许删除结构标记。

## 默认输出位置

保留 -o / --output 的 Path 参数类型。省略时 filter 输出至输入目录/output，
merge、deduplicate、strip-fields 分别输出至输入目录/output/total.txt、unique.txt、stripped.txt。
显式指定的相对路径仍相对于当前工作目录；绝对路径直接使用。跨输入目录时必须显式指定输出。
shorten 接受单个 WOS 文件，默认输出在输入文件旁，命名为 <stem>-shorts.txt。

    wos-recs filter "E:\Research\savedrecs*.txt" --deduplicate --config data
    wos-recs shorten "E:\Research\output\selected.txt" --config data
    wos-recs shorten "E:\Research\output\selected.txt" -o "D:\Results\shorts.txt" --config data

shorts 格式为四行，UTF-8 无 BOM / CRLF，按输入顺序全部转换，不筛选。
筛选时可查询 IF 和 JCR 分区，但不添加到 WOS 记录；生成 shorts 时重新查询并填入对应位置。
缺失 CR 时第二行留空，缺失 JCR 时两个位置留空。CLI 输出缺失数量。
历史引用指标共用 legacy_citation_score；可通过 --reference-date 固定统计日期。
标题使用保守的专有词恢复及句首大写，期刊采用原 journalcase 规则并修正连字符后的大小写。
未实现旧 MATLAB 特殊 HTML/公式替换，不影响原始 WOS。

## Python API

参见 examples/process_wos.py。read_wos 接收路径或路径序列；deduplicate 返回
DedupResult(unique, duplicates, conflicts, notes)。筛选时可传入 conflicts。
write_wos / write_report 的 inputs 参数应传入全部原始输入路径，尤其是空输出。
使用 write_wos 前建议统一检查输出与所有输入的碰撞。normalize_title 是可选的显示处理，
不修改 WOS 标题。JCR 三列格式不包含类别，程序只使用用户提供的分区值。

## 测试

    python -m unittest discover -s tests -v

在已激活的虚拟环境中执行。V1 共 43 个测试用例，合并前 Windows/Linux × Python 3.11/3.13 CI 全部通过；合并后 main CI 及 Windows 本机 43/43 通过。真实 4,000 条 WOS 记录回归结果：3,319 selected、5 review、2 excluded、674 duplicates；shorts 共 13,276 行。详见 [交接说明](docs/HANDOFF.md)。

尚未完成真实含 CR 数据的专项验收、shorts 展示软件实际兼容性测试和 EndNote 2025 实际导入测试。真实 WOS 与 JCR 数据不提交。

## 可靠性说明

输出前检查全部目标文件的路径冲突和已有目录/父路径类型。单个文件使用同目录临时文件和原子替换；多个输出文件并非跨文件事务，若异常中断或磁盘错误，请重新完整执行该命令后再使用输出。原始输入不修改。由 load_config 读取的配置路径也受 shorts/report API 保护。
report.txt 逐条记录筛选结果以及 JCR 匹配/缺失数量（不含被移除的重复记录）。参考文献 DOI 按 CR 各行提取，保留原始 DOI 拼写和顺序；真实含 CR 样本仍待验收。


## V2 命令速查（设计目标，尚未实现）

本分支目前仍运行 V1，以下命令不能当作已交付功能。V2 完成后唯一入口为 records，自动识别 WOS 或 EndNote；旧 wos-recs 将移除。安装仍为 python -m pip install -e .。EndNote 配置见 [部署手册](docs/ENDNOTE-DEPLOYMENT.md)。

| 命令 | 用途 | 默认输出 |
|---|---|---|
| info | 统计文献 | 终端 |
| merge | 合并同格式文件 | output/total.txt |
| deduplicate | DOI/UT 查重 | output/unique.txt |
| filter | 条件筛选 | output/selected.txt、review.txt、excluded.txt、duplicates.txt、report.txt |
| strip-fields | 删除指定字段 | output/stripped.txt |
| format | 标题及期刊标准化 | output/formatted.txt |
| enrich | WOS IF/JQ 或 EndNote IF/JCR/AAC 更新 | output/enriched.txt |
| shorten | 四行 shorts | 输入同级 <stem>-shorts.txt |
| attach | EndNote 附件关联 | output/attached.txt、attachment-report.txt |

```powershell
records info "E:\LOAD\RL2026.txt"
records merge "E:\LOAD\savedrecs*.txt"
records deduplicate "E:\LOAD\RL2026.txt"
records filter "E:\LOAD\RL2026.txt" --deduplicate --groups A B --quartiles 1 2 --config data
records strip-fields "E:\LOAD\RL2026.txt" --tags "%Z"
records format "E:\LOAD\RL2026.txt" --config data
records format "E:\LOAD\savedrecs.txt" --title
records enrich "E:\LOAD\savedrecs.txt" --config data
records enrich "E:\LOAD\RL2026.txt" --config data
records shorten "E:\LOAD\RL2026.txt" --config data
records attach "E:\LOAD\RL2026.txt" --pdf-dir "E:\Papers"
records attach "E:\LOAD\RL2026.txt" --pdf-dir "E:\Papers" --recursive
```

- info：查看总数、关键字段缺失等；merge：同格式多文件，支持通配符；deduplicate：去重，不删除身份冲突记录，支持 --duplicates 和 --report。
- filter：默认不去重；--deduplicate 启用。--groups/--exclude-groups、--journals/--exclude-journals、--quartiles、--min-impact-factor/--max-impact-factor、--min-year/--max-year、--min-citations、--min-legacy-citation-score、--include-words/--exclude-words、--include-fields/--exclude-fields、--document-types；--ignore-a/b/c keep/review/exclude/off，默认 a review、b/c keep；--missing-jcr keep/review/exclude，默认 keep；--keep-retracted 取消默认排除撤稿；--reference-date YYYY-MM-DD 固定引用计算日期。关键词字段参数的跨格式名称在实现时核实并更新 README。
- strip-fields：--tags 指定输入格式的原生标签；WOS 默认使用 tags.ignore，EndNote 未配置默认删除字段时不默认删除。format：默认标题与期刊同时标准化；--title 或 --journal 单独执行。
- enrich：重新查 JCRZKY.txt；WOS 写 IF/JQ，不写 AAC；EndNote 写 %3/%4/%#，引用次数不修改。未匹配保留旧值并报告。shorten：单文件，保留原四行格式。
- attach：--pdf-dir 必须指定；默认只查当前目录，--recursive 查所有子目录；精确匹配，全部匹配 PDF 写入无附件题录。保留已有附件。
- 输出命令使用 -o/--output 覆盖默认输出路径；filter 指定输出目录，其余指定文件；跨目录多输入必须显式指定。--config 默认 data，--jcr-year 和 --reference-date 适用于相应指标命令。最终参数及 help 以实现与测试为准。无一键处理命令，无手动格式参数。
