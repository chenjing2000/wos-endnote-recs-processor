# V1 设计基线

V1（0.1.0）已通过 PR #1 Squash Merge 合入 main。正式业务代码基线为 `c452d89e81818446214e51078b2df1454be1b3a8`。本文件说明稳定设计，验收记录见 [HANDOFF.md](HANDOFF.md)。

## 范围与模块

- `wos.py`：WOS 记录读写、身份去重、字段精简、文件路径保护、历史引用指标。
- `config.py`：三个配置文件的读取、期刊匹配键及标题显示规范化。
- `filtering.py`：文献筛选、复核、排除及报告。
- `shorts.py`：单条文献格式化、CR 中 DOI 提取和 shorts 文件生成；不承担筛选。
- `cli.py`：参数解析、默认路径解析、各命令分派。Python API 与 CLI 复用业务实现。

Python 3.11+，运行时仅依赖标准库。EndNote Tagged records、shorts 读取/去重/分析和引用网络均不在 V1 范围内。

## WOS 数据与筛选

输入采用 UTF-8（可带 BOM），输出采用 UTF-8 BOM / CRLF。校验 FN、VR 1.0、PT、ER、EF 等结构标记，保留原始记录行、未知字段及其续行；除显式 strip-fields 外不删除字段。仅规范化比较键，不将 IF、JCR 分区或历史引用指标添加到 WOS 字段。

期刊 A/B/C 分组与 JCR 分区相互独立。2025 年 JCR 数据由用户本地提供，不随仓库发布。缺失 JCR 默认保留并标记；ignore.a 默认复核，b/c 默认标记。明确排除优先于复核，撤稿论文默认排除。关键词按单词/短语匹配，末尾 * 表示前缀匹配。

按规范化 DOI 或 UT 识别重复记录。身份冲突、同 DOI 但标题冲突等情况保留待核查；保留完整原始记录而非拼接字段。联合筛选时将冲突作为复核依据，明确排除条件仍优先。去重、合并、筛选可独立调用。

历史引用指标：gap = reference_year + 1 + (month > 10) - PY。gap > 2 时 TC/gap 保留一位小数，否则保持 TC。WOS 原始 TC 不变。

## 输出与安全

省略 -o/--output 时，filter 默认在输入目录的 output/ 下生成 selected、review、excluded、duplicates 和 report 文件；merge、deduplicate、strip-fields 默认生成该目录下的 total.txt、unique.txt、stripped.txt。跨输入目录须显式指定输出。显式相对路径以当前工作目录为基准；绝对路径按用户指定位置使用。

shorten 接受单个 WOS 文件，默认在其旁生成 <stem>-shorts.txt。IF、分区在生成时重新查询 JCRZKY.txt。四行记录采用 UTF-8 无 BOM / CRLF；缺失指标留空，CR 不存在时第二行留空。DOI 按 CR 各行提取，保留原拼写及顺序。显示格式规范化不改变 WOS 原始数据。

输出前统一检查路径冲突、目录类型及硬链接等；单文件使用同目录临时文件原子替换。多文件输出不是跨文件事务，中断后需完整重跑。原始输入和实际使用的配置文件受相应输出检查保护；API 调用方应传入完整 inputs 路径，尤其在输出空集合时。

## 后续阶段约束

V1 已冻结。EndNote records 开发应独立讨论格式、映射、读写与测试方案后再实施，复用既有配置和引用算法，保持 WOS 原始记录不增加 IF/JCR 字段。不要提前引入未使用的模块或依赖。
