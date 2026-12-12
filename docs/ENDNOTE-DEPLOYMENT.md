# EndNote 2025 文献导入、导出与多电脑部署手册 v1.3

2026-12-11；Windows；面向 Journal Article。沿用 v1.2 指标映射，补充 E8 实机发现的 Field Editing 和 Display Fields 配置问题。V2 已完成用户本机导入导出验收。

## 1. 字段约定

| 含义 | WOS | EndNote Tagged | Journal Article 字段 |
|---|---|---|---|
| 作者 | AF（完整姓名） | %A | Author |
| 标题 | TI | %T | Title |
| 期刊 | SO | %B | Journal |
| 年份 | PY | %D | Year |
| DOI | DI | %R | DOI |
| UT | UT | %M | Accession Number |
| 摘要 | AB | %X | Abstract |
| 关键词 | DE / ID | %K | Keywords |
| 文献性质 | DT | %9 | Type of Article |
| 文章编号 | AR | %] | Article Number |
| IF | IF | %3 | Custom 3 / Impact Factor |
| JCR 分区 | JQ | %4 | Custom 4 / JCR Quartile |
| 年均引用指标 | 不写入 | %# | Custom 5 / Average Annual Citations |
| 引用次数 | TC | %= | Custom 8 / Times Cited |
| 附件 | 不适用 | %> | File Attachments |

IF、JQ 是项目自定义的 WOS 扩展标签，不是官方输出保证。XJ/XQ 不再使用；旧 MATLAB 指标约定不再支持。%1、%2、%[、%^ 保持 EndNote 自身原生含义，不迁移旧指标。EndNote Import 原生 %J → Journal 可保留；项目输出统一使用 %B。Book 的 %B 等标签有不同含义，不修改其模板。

## 2. 准备、目录及备份

先备份现有库和自定义配置。确认个人目录：

```plaintext
Edit
  → Preferences
    → Folder Locations
      → Filter Folder / Style Folder
```

通常分别为 `C:\Users\<用户名>\Documents\EndNote\Filters` 与 `C:\Users\<用户名>\Documents\EndNote\Styles`，实际以界面为准，不写程序安装目录。

```plaintext
Edit
  → Preferences
    → Reference Types
      → Export...
```

导出原始 RefTypeTable.xml 备份。配置完成后再次导出新版，分别保存。不要覆盖官方过滤器或样式。

## 3. Reference Types

```plaintext
Edit
  → Preferences
    → Reference Types
      → Modify Reference Types
        → Journal Article
```

| Generic | Journal Article | 动作 |
|---|---|---|
| Custom 1 | Legal Note | 保持 |
| Custom 2 | PMCID | 保持 |
| Custom 3 | Impact Factor | 设置 |
| Custom 4 | JCR Quartile | 设置 |
| Custom 5 | Average Annual Citations | 设置 |
| Custom 6 | NIHMSID | 保持 |
| Custom 7 | Article Number | 保持 |
| Custom 8 | Times Cited | 设置 |
| Type of Work | Type of Article | 保持 |
| Caption | Caption | 保持 |

只修改 Journal Article，确认字段未被其他用途占用，不点击 Apply to All Ref Types。用户截图确认 Custom 5 原先空闲，现已设置。

## 4. ISI-CE 导入过滤器

```plaintext
Tools
  → Import Filters
    → Open Filter Manager...
      → ISI-CE
        → Edit
          → File
            → Save As...
```

保存为 `ISI-CE-WoS-Literature-2025.enf`（个人 Filters）。已有自定义版本时直接编辑该版本。

```plaintext
Tools
  → Import Filters
    → Open Filter Manager...
      → ISI-CE-WoS-Literature-2025
        → Edit
          → Templates
            → Journal Article
```

保留 Tag 原有空格格式。Field(s) 使用 Insert Field；已存在则修改，不重复增加。

| Tag | 原映射或状态 | 最终 Field(s) |
|---|---|---|
| AF | Notes | Author |
| AU | Author | {IGNORE} |
| CA | Author | Notes（团体作者人工核查） |
| TC | {IGNORE} 或 Times Cited | Times Cited |
| PN | Notes | Part/Supplement |
| C3 | 无或 Author Address | Author Address |
| EA | 无或 Epub Date | Epub Date |
| DA | 无或 {IGNORE} | {IGNORE} |
| XJ | Impact Factor | 将 Tag 改为 IF，字段保持 |
| XQ | JCR Quartile | 将 Tag 改为 JQ，字段保持 |
| Z9 | Notes | {IGNORE} |

若原本没有 XJ/XQ，直接新增 IF/JQ，Field(s) 分别为 Impact Factor、JCR Quartile。不添加 AAC 映射。不要修改顶部 DT Paper、PT J/L/T 类型识别规则。保留 PD、PY、VL 多种格式规则及原 BP/EP 页码规则。

同一 Templates 页面，将 CL、CT、CY、EI、FU、FX、NR、OI、RI、SI、U1、U2、U3、C1、EM、RP 设为 {IGNORE}；CR 保持 {IGNORE}。DE/ID → Keywords、SN → ISSN、LA → Language、DT → Type of Article、TI → Title、SO → Journal、DI → DOI、UT → Accession Number、AB → Abstract、AR → Article Number、UR → URL 保持正确。AF 缺失的历史记录可能没有作者，需人工核查。Author Parsing、Continuation Lines、Record Layout 等其他设置保持原状，异常时专项检查。

**必须检查 Field Editing → Type of Work：** 清空 Enter text to be omitted 下方省略规则列表，特别是 Journal Article、Journal Paper、Journal、Article 四项。通过 Insert Field 保持 DT → Type of Article 的真实字段映射。建议 Change UPPERCASE text to 设为 Do NOT Lowercase，以保留原始 DT 大小写。保留 Templates 顶部 DT `Paper`、PT `J`/`L`/`T` 识别规则，不删除或重复添加。2026-12-10/11 实机发现原省略规则会删除 DT Article，导致再导出无 %9；清空四项并恢复 DT Paper 后重新导入导出，%9 Article 正常。修改过滤器不会修复已导入题录，须重新导入测试文件。

```plaintext
Filter Editor
  → File
    → Save
```

## 5. EndNote Import 导入过滤器

```plaintext
Tools
  → Import Filters
    → Open Filter Manager...
      → EndNote Import
        → Edit
          → File
            → Save As...
```

另存为 `EndNote-Import-Literature-2025.enf`（个人 Filters）。

```plaintext
Tools
  → Import Filters
    → Open Filter Manager...
      → EndNote-Import-Literature-2025
        → Edit
          → Templates
            → Reference Types
              → Journal Article
```

注意不要选 Book。以下四行原本为 {IGNORE}，使用 Insert Field 修改：

| Tag | 修改前 | 修改后 |
|---|---|---|
| %3 | {IGNORE} | Impact Factor |
| %4 | {IGNORE} | JCR Quartile |
| %# | {IGNORE} | Average Annual Citations |
| %= | {IGNORE} | Times Cited |

确认 %0 为原 Journal Article 识别规则；%A Author、%B/%J Journal、%D Year、%T Title、%! Short Title、%9 Type of Article、%R DOI、%M Accession Number、%K Keywords、%X Abstract、%Z Notes、%+ Author Address、%< Research Notes、%> File Attachments、%] Article Number、%^ Caption、%[ Access Date 等原映射保持。保留其余原生字段。

```plaintext
Filter Editor
  → File
    → Save
```

## 6. EndNote Export 导出样式

```plaintext
Tools
  → Output Styles
    → Open Style Manager...
      → EndNote Export
        → Edit
          → File
            → Save As...
```

另存为 `EndNote-Export-Literature-2025.ens`（个人 Styles）。

```plaintext
Tools
  → Output Styles
    → Open Style Manager...
      → EndNote-Export-Literature-2025
        → Edit
          → Bibliography
            → Templates
              → Journal Article
```

Generic 模板已包含 Custom 3/4/5/8，不修改。Journal Article 专用模板原缺少四项；在 %2 PMCID 后、%$ NIHMSID 前插入 %3、%4、%#；在 %] Article Number 后、%M Accession Number 前插入 %=。以下为逻辑示意，字段名不是普通文本：

```text
%1 Legal Note
%2 PMCID
%3 Impact Factor
%4 JCR Quartile
%# Average Annual Citations
%$ NIHMSID
%] Article Number
%= Times Cited
%M Accession Number
```

每行使用与相邻行相同的 Link Adjacent Text（截图的小圆圈）及段落结束符（¶），通过 Insert Field 插入真实字段；不要直接粘贴普通字段名。保持其余模板与作者、期刊名称及记录分隔设置。缺失指标不应输出无意义占位值。用户截图确认四项已添加，实际导出验证了非空字段。

```plaintext
Style Editor
  → File
    → Save
```

## 7. Display Fields

```plaintext
Edit
  → Preferences
    → Display Fields
```

保留用户当前布局：File Attachments（图标）、Author、Year、Title、Custom 3（IF）、Custom 4（JCR）、Custom 8（TC）、Custom 5（AAC）、Journal/Secondary Title。其他列按需设置。显示列不会随 .enf 或 .ens 自动迁移。务必检查实际 Field 绑定，不只检查 Heading：Custom 3 → IF，Custom 4 → JCR，Custom 5 → AAC，Custom 8 → TC。若列表显示空白，先在题录详细窗口检查字段是否有值，再检查显示列绑定。2026-12-10 新电脑实机通过调整 Display Fields 恢复指标显示，无须修改 Python 或指标映射。

## 8. 实机回归

使用独立空白临时库，每次 Import All，避免重复筛选干扰。测试值仅为构造数据，不代表真实期刊指标。

```text
FN Clarivate Analytics Web of Science
VR 1.0
PT J
AU Smith, J
AF Smith, John
TI Reinforcement learning for nonlinear control systems
SO AUTOMATICA
DT Article
PY 2020
DI 10.0000/example.test
TC 60
IF 6.5
JQ 1
AB This is a test record for the WOS import filter.
DE Reinforcement learning; Optimal control
UT WOS:000000000000001
ER

EF
```

保存为 wos-test.txt，建议 UTF-8 BOM/CRLF。

```plaintext
File
  → Import
    → File...
      → Import File: wos-test.txt
      → Import Option: Other Filters...
        → ISI-CE-WoS-Literature-2025
      → Import
```

预期 Smith, John（不重复）、IF 6.5、JCR 1、TC 60、AAC 空白。无 IF/JQ 的原始 WOS 导入时 IF/JCR 应为空。扩展测试：真实样本的作者、页码、UT、文章编号、DT、摘要、团体作者及数值排序。

另一个临时库使用 endnote-test.txt，路径替换为本机两个真实 PDF：

```text
%0 Journal Article
%A Smith, John
%A Zhang, Wei
%D 2020
%T Reinforcement learning for nonlinear control systems
%B Automatica
%9 Article
%! Reinforcement learning for nonlinear control systems
%R 10.0000/example.test
%3 6.5
%4 1
%# 7.5
%= 60
%M WOS:000000000000001
%K Reinforcement learning
Optimal control
Model predictive control
%X This is a test record for EndNote import and export.
%Z Test notes
Additional notes
%> C:\Papers\paper1.pdf
%> C:\Papers\paper2.pdf

```

```plaintext
File
  → Import
    → File...
      → Import File: endnote-test.txt
      → Import Option: Other Filters...
        → EndNote-Import-Literature-2025
      → Import
```

核对两位作者、IF 6.5、JCR 1、TC 60、AAC 7.5、关键词、Notes、UT、DOI；打开两个附件。

```plaintext
File
  → Export...
    → Save as type: Text File (*.txt)
    → Output style: EndNote-Export-Literature-2025
    → Export Selected References
    → Save
```

分别保存 wos-test-exported.txt 和 endnote-test-exported.txt，核对字段。实际 EndNote 再导出使用一个 %> 后接 file:// 路径续行，例如：

```text
%> file://C:\Papers\paper1.pdf
file://C:\Papers\paper2.pdf
```

Python 读取支持这两种附件表现；新增仍写多行 %> + 绝对路径。Notes 的两行在本次 EndNote 再导出被合并为空格，文本保留；%K 续行仍保留。EndNote 往返不保证字节一致。

2026-12-09 用户实机：Reference Types、三个文件命名、两种导入的指标显示、EndNote Import 四项映射、EndNote Export 四项指标及多行关键词、双附件导入并打开均通过。WOS 单条导入截图通过；WOS 再导出原文、原始无指标样本、较大样本及排序仍需单独核验。该轮未取得实际配置文件及导出 TXT 字节，以上证据来自界面截图和用户操作反馈。

2026-12-10/11 E8：使用 Python records enrich 生成 WOS 和 EndNote 题录，实际 Automatica 指标为 IF 6.2 / JCR 1，TC 60；WOS AAC 空、EndNote AAC 7.5。records attach 生成两个独立 %> 路径，导入后用户确认两个 PDF 均正常打开。新电脑修正 Display Fields，清空 Type of Work 四项省略规则并恢复 DT Paper 后，两种题录再导出均含 %9 Article，作者、DOI、UT、关键词、摘要、四项指标及 Notes 内容符合预期；两个附件以单 %> 加 file:// 续行导出。records info 成功读取两条记录（无 DOI/UT/引用次数/关键词缺失，1 条含附件）；最终修正 DT 后导出文本也经人工核对。该次验收时原始配置由用户保管，未提交真实文献、PDF 或 JCR 数据；现行 JCR 管理见第 9 节。

## 9. 多电脑部署

归档两个 .enf、一个 .ens、RefTypeTable.xml、新旧备份及构造测试样本。正式 data/JCRZKY.txt 已纳入 Git 管理，随仓库同步；EndNote 文献库和 PDF 本地保管，不提交 GitHub。

目标机：先按第 2 节备份；按第 3 节手动设置字段，或确认可以覆盖全部类型定义后在 Edit → Preferences → Reference Types → Import... 导入 XML；按第 2 节确认目录，复制两个 .enf 至 Filters、.ens 至 Styles（必要时重启）；按第 4 节核对 Field Editing → Type of Work 省略列表为空、DT Paper 与 PT J/L/T 规则保留；按第 7 节逐项核对显示列实际绑定（不是仅标题）；执行第 8 节重新导入、导出及附件打开测试。仅复制 .enf/.ens 不会自动迁移 Reference Types 或 Display Fields，须在目标电脑确认。

## 10. 日常使用

Python 项目现为 Literature Records Manager，仓库 SSH 地址 `git@github.com:chenjing2000/literature-records-manager.git`，安装包 `literature-records`，Python 导入路径 `literature_records`，命令仍为 `records`。项目环境通过 `uv sync --locked --python 3.13` 管理，日常执行 `uv run --locked records ...`，无需手动激活。更名与 uv 迁移不影响现有两个 .enf、一个 .ens、Reference Types 或字段映射；旧环境迁移见 [README](../README.md)。

保留原始 WOS，Python V2 enrich 输出扩展 IF/JQ 副本（不写 AAC）；用 ISI-CE 导入。EndNote 导出用定制样式，Python 可独立处理 Tagged 文件并补充 IF/JCR/AAC、附件，再用定制 EndNote Import 导入。V2 提供 `uv run --locked records enrich`，具体命令见 README；已通过上述用户本机验收。JCR 指标来自仓库版本管理的三列 Tab 分隔 data/JCRZKY.txt，不是中科院分区；查询失败保留已有指标并报告未刷新。TC 等只用于辅助文献筛选。

参考：EndNote 2025 官方文档（https://docs.endnote.com/）；本手册以用户实际 Windows 界面及验收结果为主要依据。
