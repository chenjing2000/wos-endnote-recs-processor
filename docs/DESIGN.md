# V1 历史设计基线（V2 现行设计见下方）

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

期刊 A/B/C 分组与 JCR 分区相互独立。V1 当时的 JCR 数据由用户本地提供，不随仓库发布；现行 V2 配置管理见文末。缺失 JCR 默认保留并标记；ignore.a 默认复核，b/c 默认标记。明确排除优先于复核，撤稿论文默认排除。关键词按单词/短语匹配，末尾 * 表示前缀匹配。

按规范化 DOI 或 UT 识别重复记录。身份冲突、同 DOI 但标题冲突等情况保留待核查；保留完整原始记录而非拼接字段。联合筛选时将冲突作为复核依据，明确排除条件仍优先。去重、合并、筛选可独立调用。

历史引用指标：gap = reference_year + 1 + (month > 10) - PY。gap > 2 时 TC/gap 保留一位小数，否则保持 TC。WOS 原始 TC 不变。

## 输出与安全

省略 -o/--output 时，filter 默认在输入目录的 output/ 下生成 selected、review、excluded、duplicates 和 report 文件；merge、deduplicate、strip-fields 默认生成该目录下的 total.txt、unique.txt、stripped.txt。跨输入目录须显式指定输出。显式相对路径以当前工作目录为基准；绝对路径按用户指定位置使用。

shorten 接受单个 WOS 文件，默认在其旁生成 <stem>-shorts.txt。IF、分区在生成时重新查询 JCRZKY.txt。四行记录采用 UTF-8 无 BOM / CRLF；缺失指标留空，CR 不存在时第二行留空。DOI 按 CR 各行提取，保留原拼写及顺序。显示格式规范化不改变 WOS 原始数据。

输出前统一检查路径冲突、目录类型及硬链接等；单文件使用同目录临时文件原子替换。多文件输出不是跨文件事务，中断后需完整重跑。原始输入和实际使用的配置文件受相应输出检查保护；API 调用方应传入完整 inputs 路径，尤其在输出空集合时。

## 后续阶段约束

V1 已冻结。EndNote records 开发应独立讨论格式、映射、读写与测试方案后再实施，复用既有配置和引用算法，保持 WOS 原始记录不增加 IF/JCR 字段。不要提前引入未使用的模块或依赖。

---

# V2 现行设计（已验收）

本节描述已验收的 0.2.0 实现，覆盖上方 V1 中关于不写 WOS 指标、不处理 EndNote 和旧 CLI 的历史限制。原开发分支 feature/endnote-records-v2 已合入 main。

## 格式与访问
两种格式独立读写、共享语义属性和算法。识别从第一条题录开始，逐条最多检查十条；每条独立计数：标题 TI/%T、作者 AU或AF/%A、期刊 SO/%B、年份 PY/%D、DOI DI/%R、摘要 AB/%X。非空、有效的不同语义项至少四项且唯一格式才通过；UT 不计，重复标签不重复计。识别不得用 FN/VR/PT/ER/EF 或扩展名作为证据；允许用结构标记定位记录边界，识别后独立完整校验。空文件、前十条均不足、歧义或混合格式报错，无手动格式参数。不要求后续每条都有四项；空输出集合仍可安全写出，但作为新输入无法自动识别时报错。

WosRecord 与 EndNoteRecord 提供 title、authors、journal、year、doi、ut、abstract、keywords、citations、document_types、short_title、volume、issue、pages、article_number、attachments、cited_references 等语义属性；字符串缺失为空、整数为 None、集合为空元组。保留原始标签接口和 WOS API 兼容。EndNote 支持重复标签、所有字段续行（尤其 %K/%Z/%X/%>）、未知字段、BOM/LF/CRLF、空行和 EOF；保留原始字段顺序与内容，修改字段才重写其范围。识别 %9; Early Access 等实际输入形式；不把 Notes 数字推断为指标。Journal Article 使用 %B，%9 为 Type of Article；不将 Book 的 Secondary Title 视为期刊。输入 %J 原样保留，项目业务期刊使用 %B，输出用 %B。

## 共享业务
统计、同格式合并、DOI/UT 去重及冲突保护、筛选及报告、字段精简、标题及期刊标准化、shorts 均支持两种格式。保留 V1 筛选默认值、数量守恒、关键词匹配、引用算法、路径保护与四行 shorts 规范。去重不按标题自动删除；EndNote 各自有不可替代的笔记、附件等人工数据时保留并复核，不拼接。相同语义字段和条件应得到相同筛选结果。字段精简使用各自标签，保留结构字段；EndNote 未配置默认删除字段时不默认删除。缺失数据不猜测，零与未知区分。

显式 format 默认同时处理标题和期刊；--title / --journal 可单独处理。两种格式共享算法，修复全大写标题、缩写、公式等边界，保护 properwords。EndNote Short Title 缺失或空则生成，原先等于原 Title 则同步更新，独立短标题保留。其他命令不主动改标题/期刊。

## 指标
WOS enrich 在输出副本写 IF（Impact Factor）和 JQ（Journal Quartile）；EndNote enrich 写 %3、%4、%#（AAC），原始引用次数来自 %=（WOS TC），原始引用次数不变。WOS 不写 AAC，不取消已有引用指标筛选和 shorts 计算。所有期刊指标重新查 JCRZKY.txt；匹配成功更新，不重复字段；匹配失败保留旧值并报告未刷新，缺失保持缺失。配置缺失或格式错误时 enrich 报错。筛选及 shorts 使用本次查询值，不把旧存储值当作新指标。AAC 复用 V1 legacy_citation_score，原始次数或年份缺失时保留已有 AAC 并报告。XJ/XQ 和旧 MATLAB %1/%2/%[/%^ 指标约定不支持、不迁移；原生字段保留。映射及 EndNote 配置见 ENDNOTE-DEPLOYMENT.md。

## 附件
仅 EndNote attach；--pdf-dir 指定目录，默认不递归，--recursive 才扫描子目录。一次遍历建立规范化标题→路径列表内存索引。大小写、Unicode、空格、下划线、连字符和常规标点规范化后精确匹配，保留数字、词序和有语义的数学符号；无模糊匹配。已有非空附件原样跳过（不验证或修复旧路径）；无附件时添加全部匹配的不同路径。不同文献身份共享匹配键有歧义时不自动关联并报告。新增每条路径一个 %>，使用绝对路径；读取还支持 EndNote 实机导出的单 %> + file:// 路径续行。扫描失败目录报告，不跟随目录链接/联接点造成循环，不移动、复制、重命名、删除 PDF，不读 PDF 正文。报告统计记录数、匹配记录数、附件数、已有、无匹配、冲突及失败目录；结果确定性排序。

## 模块与命令
建议 records.py（统一接口、识别及分派）、wos.py、endnote.py（格式读写及字段操作）、deduplication.py、filtering.py、formatting.py、attachments.py、config.py、shorts.py、cli.py。复用公共文件安全、期刊匹配及引用算法；保持模块职责，运行时标准库，uv 管理项目环境。唯一 CLI records：info、merge、deduplicate、filter、strip-fields、format、enrich、shorten、attach。移除 wos-recs，不设一键命令，无手动格式参数。不支持跨格式合并/转换、PDF 下载及管理、引用网络、shorts 读取、直接编辑 .enl。

输出路径沿用 V1；新增 formatted.txt、enriched.txt、attached.txt 与 attachment-report.txt 默认 input/output；shorten 同级 <stem>-shorts.txt。禁止覆盖输入、配置及 PDF；单文件原子写，多输出不是事务。CLI 已在 E6 接入，验收状态见 HANDOFF.md。

## 验收
保留 V1 43 项及 4000 篇回归（3319 selected、5 review、2 excluded、674 duplicates）；新增识别阈值/第十条/第十一条/混合格式/空文件、两格式等价筛选、真实 EndNote 样本读写、续行及用户数据保护、指标更新与缺失、标题标准化、附件默认非递归及递归/全部匹配/已有跳过/路径续行、shorts 四行、CLI 及 Windows/Linux × Python 3.11/3.13 CI。EndNote 配置的小样本人工验收不等于 Python V2 验收。完成代码审查和 Windows 实机后合并。

### E3 实现细则

关键词字段可用通用 title、abstract、keywords 或原生别名 TI/AB/DE/ID/%T/%X/%K。WOS 的 DE、ID 单独指定时仍独立，通用 keywords 或 %K 搜索两者；EndNote 的 DE、ID 或 keywords 均对应 %K，无法恢复来源分类。保留 V1 匹配文本拼接方式。可选 tags.ignore.endnote（大小写敏感，不能含 %0），未配置则不默认删除任何 EndNote 字段。write_records 空集合须显式提供已识别的源格式，仅限输出 API；输入识别无手动覆盖。EndNote %9 缺失时 document_types 回退到 %0 的文献类型，不推断 Article/Review。

### E4 实现细则

标题及期刊共享规范化函数；全大写标题按句式大小写恢复已知术语，保留数字型术语、常见公式/标记与原有混合大小写，无法可靠推断全大写文本中的未登记缩写。EndNote 有重复标量名称字段时保守保留该字段；其他名称正常处理。EndNote 指标写入仅限 Journal Article，其他 Reference Types 的 Custom 字段可能有不同含义，原样保留。AAC 与 JCR 匹配独立；未匹配期刊仍可计算 AAC。enrich 输出另附 enrichment-report.txt（CLI E6 接入），报告当前 JCR 数据年、参考日期和逐条匹配/未刷新状态。API 以调用方提供的最新 Config 为准，CLI 每次重新加载本地 JCR。replace_fields 支持多个新同名字段，供附件使用。

### E5 实现细则

附件匹配键采用 NFKC、casefold、普通标点/下划线/连字符分隔、空白合并；保留数学符号、数字、词序，不删除版本/年份后缀，不使用 Short Title 或模糊匹配。同键多条题录须具有相同规范化原始标题、共同 DOI 或 UT 且无冲突 DOI；否则不自动添加（已有附件也参与歧义判断，但保持原样）。重复 Title 字段报告冲突。根目录错误报错；子目录错误和跳过的链接/联接点记录为扫描问题；不读取 PDF 内容。输出与报告预检，拒绝 PDF 路径及扫描所得 PDF 的路径/硬链接碰撞。明确保留 E3 的 tags.ignore（WOS）及可选 tags.ignore.endnote（EndNote），不混合或转换标签。

### E6 实现细则

统一 records CLI，包版本 0.2.0，保留已有 Python API；自动识别后按源格式写出包括空结果。shorten 仅一个输入，EndNote 无 CR 第二行留空。format 默认标题/期刊均处理，可独立选择；enrich/attach 报告位于输出同目录。README 为命令参数和例子的正式说明。E7/E8 验收已完成，见 ACCEPTANCE.md。

### E7 安全整改（第一批）

所有输出入口共同保护 PDF 扩展名、已有 PDF 签名和配置文件保留名，最终输出符号链接拒绝，CLI 不先解析最终链接；配置路径参与各命令预检。签名检查只读取已有目标的前 1024 字节，不读 PDF 正文。原生 WOS writer 校验记录类型。DOI/UT 按独立字段值分组；无效 DOI 或占位符不作身份键，重复冲突标识整组保留；不同 EndNote Reference Type 保护。非 Journal Article 不解释 %= 为引用次数。WOS 重复名称字段保留；附件处理不关联重复身份及标题歧义。原 WOS/EndNote 删除标签配置不变。

### E7 边界整改（第二批）

标题保留常见紧凑变量表达式、HTML 上下标以及原混合大小写术语；补充 IFAC/AI 期刊缩写。此规则不解析任意数学式，未标注复杂公式仍需人工检查。EndNote 内嵌完整 WOS 头即报错，即使后续记录不完整。JCR 路径存在但非普通文件报错。PDF 目标签名只匹配行首版本头，普通报告中的字符串不误判。新增可选本地真实数据回归脚本及 Windows 验收手册，真实数据不提交。历史配置 tags.ignore 与 tags.ignore.endnote 不变。

### E8 验收结论

V2 的现行设计已通过本机自动化测试、4000 条 WOS、1000 条新版 EndNote、PDF 关联、EndNote 导入导出及 shorts 展示软件实机验收。EndNote 的 Display Fields 与 Type of Work 省略规则须按部署手册设置；保留 DT 原始字段，不为过滤器添加新标签。真实数据与构造测试覆盖范围见 ACCEPTANCE.md。此阶段无业务代码变更。

### 项目与安装身份（2026-12-12）

仓库名称 literature-records-manager，安装包名称 literature-records，版本 0.2.0。虚拟环境默认目录 .venv，由 uv 管理，无须手动激活。源码包 src/literature_records/，Python 导入路径 literature_records，CLI 入口 literature_records.cli:main。records CLI 及九个命令保持不变。旧 Python 导入路径不提供兼容层。仓库及本机目录迁移见 README；更名未引入业务功能变化。

### uv 项目环境管理（2026-12-12）

保留标准 pyproject.toml 与 setuptools 构建后端，uv sync --locked 自动创建或同步项目 .venv 并可编辑安装本项目；uv run --locked 执行 CLI、脚本及测试。提交 uv.lock 保证项目依赖解析一致（不等于锁定隔离构建工具），.venv 不入库。Python >=3.11 保持，CI 固定 uv 0.10.0、使用 3.11/3.13 矩阵；不增加运行时依赖、requirements.txt 或单一 Python 版本限制。锁文件通过 uv lock 管理，不手工修改。

### 统一源码命名（2026-12-12）

仓库及本地目录使用 literature-records-manager，distribution 使用 literature-records，Python 包使用 literature_records，CLI 继续 records。原 11 个业务模块仅移动路径，内部相对导入不变；外部导入、测试与示例同步调整。版本 0.2.0 与依赖声明不变，锁文件无需改变依赖内容，通过 uv sync --locked 校验。

### 正式 JCR 数据管理（2026-12-12）

用户提供的 data/JCRZKY.txt 已纳入 Git 管理，当前 87 种期刊，三列 Tab 分隔（期刊名称、IF、JCR 分区）；与 group_refs.txt、properwords.txt 共同维护。已移除示例及相应忽略规则。指标表仅覆盖所列期刊，缺失期刊处理和 --jcr-year 语义不变，不自动验证指标年份。真实文献题录及 PDF 不随仓库发布。
