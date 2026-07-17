# FinSight｜东方财富年度报告研读与分析

> 一款面向上市公司年报阅读场景的可核验分析工具。<br>
> 当前版本聚焦东方财富（300059）2024—2025 年年度报告，由胡莺心独立完成。

[在线体验](https://finsight-eastmoney.streamlit.app/) ·
[项目说明 PDF](output/pdf/finsight-project-introduction.pdf) ·
[产品需求](docs/product-requirements.md) ·
[RAG 实现与评测](docs/stage-3-rag.md) ·
[界面说明](docs/stage-5-interface.md)

## 项目简介

一份上市公司年报通常包含上百页正文、财务数据和风险披露。直接阅读耗时，
使用通用大模型提问又可能遇到来源不清、年份混淆、数字难以比较等问题。

FinSight 将年报解析、检索、生成和原文核验整合在一个研究工作台中。用户既可以
直接选择预设研究主题，也可以自由提问；系统会分别检索指定年度的报告内容，
使用 DeepSeek 基于证据生成回答，并展示年度对照表、图形和报告页码。

这个项目不做股价预测，也不提供投资建议。它解决的是一个更具体的问题：
**怎样更快地从年报中找到信息、比较变化，并回到原文验证结论。**

## 界面预览

### 研究入口

首页将公司与报告范围固定在左侧，主界面只保留研读主题、分析角度和结果区域，
整体采用研究工作台而不是聊天机器人式布局。

![FinSight 研究入口](docs/assets/finsight-home.jpg)

### 结论与年度对比

回答先概括两年的关键变化，再把同口径指标整理为年度对比表，
帮助用户从连续数字中快速识别上升、下降和由正转负等变化。

![FinSight 结论与年度对比表](docs/assets/finsight-analysis.jpg)

### 图形与原文依据

金额指标会进一步生成对比图；结论下方保留实际使用的年报原文、
报告页码和来源文件，方便继续核验。

![FinSight 图形与原文依据](docs/assets/finsight-evidence.jpg)

## 在线体验

访问：[https://finsight-eastmoney.streamlit.app/](https://finsight-eastmoney.streamlit.app/)

当前研究范围：

| 公司 | 股票代码 | 报告年度 | 原始报告 |
|---|---|---:|---|
| 东方财富信息股份有限公司 | 300059 · 深交所 | 2024 | [查看 PDF](https://static.cninfo.com.cn/finalpage/2025-03-15/1222806709.PDF) |
| 东方财富信息股份有限公司 | 300059 · 深交所 | 2025 | [查看 PDF](https://pdf.dfcfw.com/pdf/H2_AN202603191820652057_1.PDF) |

首次打开云端应用时，Streamlit 可能需要短暂唤醒。生成回答会调用 DeepSeek API，
实际响应时间受模型服务和网络状态影响。

## 核心功能

| 功能 | 具体实现 | 用户价值 |
|---|---|---|
| 快速研读 | 提供 6 类研究主题和 37 个分析角度 | 不需要先想好提问方式，直接选择想看的内容 |
| 自由提问 | 支持单年研读与 2024—2025 跨年对照 | 保留开放问题入口，覆盖预设主题之外的需求 |
| 问题归一化 | 统一问号、空格和“区别/差异”等常见表达 | 降低不同措辞造成的结果波动 |
| 歧义澄清 | 对“投资”等宽泛问题要求用户选择具体方向 | 避免系统擅自猜测用户意图 |
| 分年检索 | 跨年问题对两个年度分别检索 | 防止某一年证据数量较多而挤占另一年 |
| 结构化对比 | 输出数值表、同比变化、定性对照表和柱状图 | 将连续数字转化为更直观的年度变化 |
| 原文依据 | 展示报告年度、报告页码、PDF 页码和原文片段 | 每个重要结论都能回到年报核验 |
| 资料不足拒答 | 证据覆盖不足时不调用模型强行作答 | 减少无依据补充和“看起来合理”的幻觉 |
| 反馈与记录 | 保存问题、证据、回答、运行信息和用户反馈 | 为后续评测和产品迭代保留数据 |

## 快速研读主题

快速研读不是一组简单的示例问题。每个分析角度都配置了相对稳定的研究问题、
检索表达和展示方式，使相同主题能够按照固定口径重复分析。

| 研读主题 | 可选分析角度 |
|---|---|
| 投资与收益 | 全部概览、投资收益整体变化、增加最多的项目、减少最多的项目、投资活动现金流、长期股权投资 |
| 主要业务 | 全部概览、核心业务构成、证券业务、基金销售业务、金融数据服务、AI 与技术布局 |
| 核心经营数据 | 全部概览、收入与利润、利润质量、每股收益与 ROE、资产规模、经营现金流 |
| 风险因素 | 全部风险概览、资本市场波动、系统与网络安全、宏观经济与政策、行业竞争、法律与合规 |
| 研发与技术投入 | 全部概览、研发投入金额、研发投入强度、研发人员、研发人员结构、重点项目与 AI |
| 未来经营计划 | 全部概览、战略重点、证券与资管计划、基金销售与用户服务、AI 与技术建设、治理与投资者关系、风险与应对 |

## 使用流程

### 快速研读

1. 在左侧选择“快速研读”。
2. 选择研究主题和具体分析角度。
3. 点击“查看这项分析”。
4. 依次阅读研读结论、年度对比、图形和原文依据。

### 自由提问

1. 在左侧选择“自由提问”。
2. 选择单年研读或跨年对照；单年模式可指定 2024 或 2025 年。
3. 选择常用问题，或输入自己的问题。
4. 点击“查阅年报”。
5. 如果问题含义过宽，先根据页面提示选择具体方向。

适合提问：

- “2025 年公司的主要业务有哪些？”
- “两年的收入和利润发生了什么变化？”
- “资本市场波动风险及应对措施有什么变化？”
- “研发人员数量和结构如何变化？”

不适合提问：

- “明天股价会涨吗？”
- “现在是否值得买入？”
- “请结合最新新闻判断公司前景。”

当前系统只使用项目内的两份年度报告，不接入实时行情、新闻或外部研究报告。

## 回答如何生成

```mermaid
flowchart LR
    A[2024—2025 年报 PDF] --> B[逐页解析与文本清洗]
    B --> C[保留年度、章节和页码的文本块]
    C --> D[BM25 本地检索索引]
    E[快速研读或自由提问] --> F[问题归一化与意图处理]
    F --> D
    D --> G[按年度组织证据包]
    G --> H[DeepSeek 结构化生成]
    H --> I[引用与字段校验]
    I --> J[结论、对比表、图形和原文依据]
```

### 1. 文档处理

- 按 PDF 页面提取文本，保留来源文件、报告年度、PDF 页码和报告页码。
- 清理重复页眉页脚、中文断行和明显的排版空格。
- 识别章节与小节；换页时继承上下文。
- 文本块不跨页，默认不超过 800 字符，超长内容使用重叠切分。

两份报告的实际处理结果：

| 报告 | PDF 页数 | 文本块 | 页面覆盖 |
|---|---:|---:|---:|
| 2024 年年度报告 | 177 | 654 | 177 / 177 |
| 2025 年年度报告 | 181 | 667 | 181 / 181 |
| 合计 | 358 | 1,321 | 358 / 358 |

### 2. 本地检索

项目使用 BM25 中文字符 n-gram 检索作为可复现基线，并为人工智能、经营风险、
金融科技等常见年报问题补充少量通用查询扩展。

跨年问题不会把两份报告混在一起统一取 Top-K，而是对每个年度分别检索，
再组成带有年份和页码的证据包。风险类问题还会优先使用年报中的专门风险章节。

### 3. 受约束生成

DeepSeek 接收用户问题和检索证据，并按固定 JSON 结构返回：

- 回答状态；
- 回答正文；
- 使用的证据编号；
- 可比较的 2024/2025 数值；
- 定性年度对比行。

系统提示词要求模型只能依据证据回答，不允许使用外部知识补齐，不提供投资建议。

### 4. 引用校验

模型不能直接填写来源文件或页码，只能选择本次证据包中真实存在的
`evidence_id`。程序会在模型返回后：

1. 验证证据编号是否存在；
2. 读取对应年份、来源文件和页码；
3. 从原始文本块生成展示用原文片段；
4. 去除重复引用；
5. 拒绝没有有效引用的正式回答。

这种设计把“回答生成”和“引用元数据”分开，降低模型编造页码或改写来源信息的风险。

### 5. 拒答预检

在调用模型之前，系统会计算问题关键词在检索证据中的覆盖度。证据不足时直接返回：

> 当前年报中未找到充分依据。

这一步既减少无依据回答，也避免为明显超出资料范围的问题产生不必要的 API 费用。

## 评测结果

项目使用固定问题集验证检索、正式回答、引用和拒答，不只检查页面是否能够运行。

| 评测项 | 当前结果 |
|---|---:|
| 检索 Hit@1 | 8 / 10 |
| 检索 Hit@5 | 10 / 10 |
| 正式回答成功 | 10 / 10 |
| 引用正确 | 10 / 10 |
| 回答完整 | 10 / 10 |
| 无依据问题正确拒答 | 3 / 3 |
| 自动化测试 | 39 项通过 |

其中，正式问题集包含 6 道单年题和 4 道跨年题，另有 3 道拒答题。
引用正确性和回答完整性经过逐题人工核验。以上结果只代表当前小规模测试集，
**不等同于通用准确率，也不代表系统可以替代专业研究判断。**

评测问题、检索排序和实际结果保存在 [`eval/`](eval/)；详细口径见
[`eval/README.md`](eval/README.md)。

## 技术栈

| 层级 | 技术 | 用途 |
|---|---|---|
| 界面 | Streamlit、CSS | 研究工作台、交互控件、表格、图形和证据展示 |
| 数据处理 | Python、pypdf、pdfplumber | PDF 检查、逐页提取、清洗和切分 |
| 检索 | 自实现 BM25、中文字符 n-gram | 本地证据召回、年份过滤和查询扩展 |
| 生成 | DeepSeek Chat Completions API | 基于证据的结构化回答 |
| 数据展示 | pandas、Streamlit charts | 数值格式化、跨年表格和柱状图 |
| 记录 | SQLite | 问题、证据、回答、运行信息和用户反馈 |
| 测试 | unittest | 文档处理、检索、意图识别、RAG 校验与拒答 |
| 部署 | GitHub、Streamlit Community Cloud | 代码托管与公开在线访问 |

项目使用 Python 标准库直接请求 DeepSeek API，没有引入模型厂商 SDK。

## 项目结构

```text
finsight-annual-report-assistant/
├── app/
│   ├── app.py                  # Streamlit 页面与结果展示
│   └── style.css               # 研究工作台视觉样式
├── data/
│   └── index/
│       └── bm25_index.json     # 部署所需的本地检索索引
├── docs/                       # 产品、实现过程和阶段验收记录
├── eval/                       # 检索、回答和拒答评测数据
├── src/
│   ├── process_documents.py    # PDF 清洗与切分
│   ├── build_index.py          # BM25 索引构建
│   ├── retrieval.py            # 分词、查询扩展与检索
│   ├── intents.py              # 研读主题、固定问题与歧义处理
│   ├── rag.py                  # 模型调用、证据校验和记录
│   ├── ask.py                  # 命令行问答入口
│   └── evaluate_*.py           # 检索与 RAG 评测
├── tests/                      # 39 项自动化测试
├── pyproject.toml
├── requirements.txt
└── README.md
```

原始 PDF、处理后的完整文本和本地 SQLite 数据库不提交到 GitHub。
线上运行所需的 BM25 索引已包含在仓库中。

## 本地运行

### 环境要求

- Python 3.11 或更高版本
- 一个可用的 DeepSeek API Key

### 安装

```bash
git clone https://github.com/js25040304-ship-it/finsight-annual-report-assistant.git
cd finsight-annual-report-assistant

python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows PowerShell 激活虚拟环境：

```powershell
.venv\Scripts\Activate.ps1
```

### 配置模型

在项目根目录创建 `.env`：

```text
DEEPSEEK_API_KEY=你的 DeepSeek API Key
DEEPSEEK_MODEL=deepseek-v4-flash
```

`.env` 已被 `.gitignore` 排除，请勿把真实密钥提交到公开仓库。

### 启动网页

```bash
streamlit run app/app.py
```

默认访问地址为 `http://localhost:8501`。

### 运行测试

```bash
python -m unittest discover -v
```

### 命令行问答

单年研读：

```bash
python -m src.ask "东方财富的主要业务有哪些？" \
  --year 2025 \
  --provider deepseek
```

跨年对照：

```bash
python -m src.ask "两年的风险表述有什么变化？" \
  --year 2024 \
  --year 2025 \
  --provider deepseek
```

## 从原始年报重建数据

公开仓库已经包含线上运行使用的索引。如果需要从原始 PDF 完整复现：

1. 下载两份年报并放入 `data/raw/`；
2. 运行文档处理脚本生成 `data/processed/chunks.jsonl`；
3. 基于文本块重建 BM25 索引；
4. 使用固定测试集重新评测检索结果。

```bash
python src/process_documents.py \
  --document 2024=data/raw/eastmoney_2024_annual_report.pdf \
  --document 2025=data/raw/eastmoney_2025_annual_report.pdf \
  --output data/processed/chunks.jsonl

python -m src.build_index
python -m src.evaluate_retrieval --top-k 5
```

更详细的数据结构和处理结果见
[`docs/data-structure.md`](docs/data-structure.md) 与
[`docs/stage-1-processing.md`](docs/stage-1-processing.md)。

## Streamlit 部署

1. 将仓库推送到 GitHub。
2. 在 Streamlit Community Cloud 创建应用。
3. 选择仓库和 `main` 分支。
4. 将入口文件设置为 `app/app.py`。
5. 在 **Advanced settings → Secrets** 中配置：

```toml
DEEPSEEK_API_KEY = "你的 DeepSeek API Key"
DEEPSEEK_MODEL = "deepseek-v4-flash"
```

真实密钥只保存在 Streamlit Secrets 中，不应写入代码、README、`.env.example`
或 GitHub 仓库。

## 当前边界

- 当前只分析东方财富 2024 和 2025 年年度报告，不是通用多公司平台。
- 财务表格在 PDF 解析后主要保存为线性文本，复杂表格结构仍可能影响检索和数值提取。
- BM25 是词法检索，对同义表达和隐含语义的覆盖不如成熟的混合检索系统。
- 回答质量受年报文本提取、证据召回和模型结构化输出共同影响。
- Streamlit Community Cloud 的本地 SQLite 文件不是持久化数据库，应用重启后，
  线上问答记录和反馈可能被重置。
- 系统不连接实时行情、新闻、券商研报，也不提供股票预测、评级或交易建议。

## 后续计划

- 扩展为可上传或选择不同公司的年报分析工具；
- 引入 Embedding，与当前 BM25 基线进行同测试集对照；
- 优化复杂财务表格的结构化抽取；
- 扩充问题集，分别评测检索、数值一致性、引用支持度和拒答能力；
- 将线上反馈写入持久化存储；
- 增加报告级摘要导出与项目说明 PDF。

## 相关文档

- [`docs/product-requirements.md`](docs/product-requirements.md)：产品目标、用户与第一版范围
- [`docs/stage-0-validation.md`](docs/stage-0-validation.md)：原始年报可用性验证
- [`docs/stage-1-processing.md`](docs/stage-1-processing.md)：文档解析、清洗和切分
- [`docs/stage-2-retrieval.md`](docs/stage-2-retrieval.md)：BM25 基线与检索评测
- [`docs/stage-3-rag.md`](docs/stage-3-rag.md)：RAG、引用校验、拒答与正式评测
- [`docs/rag-iteration-notes.md`](docs/rag-iteration-notes.md)：问题发现与修复记录
- [`docs/stage-5-interface.md`](docs/stage-5-interface.md)：界面设计和验收结果

## 作者

**胡莺心**
