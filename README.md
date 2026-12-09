# WOS EndNote Records Processor (V1)

第一版仅处理 Web of Science plain-text records，支持生成展示用 shorts.txt，暂不处理 EndNote Tagged records、shorts 读写分析或引用网络。
Python 3.11+，运行时仅使用标准库。

## 安装（Windows PowerShell）

在仓库根目录执行：

    py -m pip install -e .

将用户提供的 2025 年 JCR.txt 复制为 data/JCRZKY.txt。真实指标文件不随仓库发布。
data/group_refs.txt、data/properwords.txt 已按讨论更新。JCR 指标缺失不会被当作零或 Q4。
--config 可指定包含三个配置文件的其他目录，默认 data（相对于当前工作目录）。

## CLI

    wos-recs info "E:\Research\savedrecs*.txt"
    wos-recs merge "E:\Research\savedrecs*.txt" -o output/total.txt
    wos-recs deduplicate output/total.txt -o output/unique.txt
    wos-recs filter "E:\Research\savedrecs*.txt" --deduplicate --config data -o output
    wos-recs filter output/unique.txt --groups A B --quartiles 1 2 --min-year 2020 --exclude-words microgrid "power converter" -o output/screened
    wos-recs strip-fields output/selected.txt --config data -o output/stripped.txt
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
IF 和分区仅在 shorts 输出中查询并写入，WOS 输出保持原始字段。
缺失 CR 时第二行留空，缺失 JCR 时两个位置留空。CLI 输出缺失数量。
历史引用指标共用 legacy_citation_score；可通过 --reference-date 固定统计日期。
标题使用保守的专有词恢复及句首大写，期刊沿用原 journalcase 规则。
未实现旧 MATLAB 特殊 HTML/公式替换，不影响原始 WOS。

## Python API

参见 examples/process_wos.py。read_wos 接收路径或路径序列；deduplicate 返回
DedupResult(unique, duplicates, conflicts, notes)。筛选时可传入 conflicts。
write_wos / write_report 的 inputs 参数应传入全部原始输入路径，尤其是空输出。
使用 write_wos 前建议统一检查输出与所有输入的碰撞。normalize_title 是可选的显示处理，
不修改 WOS 标题。JCR 三列格式不包含类别，程序只使用用户提供的分区值。

## 测试

    py -m unittest discover -s tests -v

Windows / EndNote 2025 人工验收尚需完成。真实 WOS 与 JCR 数据不提交。

## Reliability notes

输出前检查全部目标文件的路径冲突和已有目录/父路径类型。单个文件使用同目录临时文件和原子替换；多个输出文件并非跨文件事务，若异常中断或磁盘错误，请重新完整执行该命令后再使用输出。原始输入不修改。由 load_config 读取的配置路径也受 shorts/report API 保护。
report.txt 逐条记录筛选结果以及 JCR 匹配/缺失数量（不含被移除的重复记录）。参考文献 DOI 按 CR 各行提取，保留原始 DOI 拼写和顺序；真实含 CR 样本仍待验收。
