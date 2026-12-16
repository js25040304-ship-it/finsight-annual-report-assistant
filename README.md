# FinSight ｜ 年报研读工作台

**[打开在线工作台 ↗](https://finsight-annual-report.pages.dev/)**　·　[工作台源码](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/tree/feature/research-workbench/workbench)　·　[评测结果](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/feature/research-workbench/eval/hybrid_results.csv)　·　[迭代记录](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/feature/research-workbench/docs/improvement-record.md)

东方财富 2025 年归母净利润增长了 25.75%，为什么经营现金流却从净流入转为净流出？

FinSight 把两年财务指标、管理层解释和年报原文放在同一个界面里。打开「现金流量」，选择「经营现金流为什么转负？」，可以对照第 7 页的数字和第 17 页的变动说明，逐条核对回答。

当前覆盖东方财富（300059）2024、2025 年年报，共 **358 页、1,321 个带页码的文本块**。公开版无需登录或配置 API 密钥。

## 用四个问题试一次

打开左侧「AI 研究助手」，在同一主题里依次输入以下问题。四轮都可以在公开版完成。

| 提问 | 你会看到什么 |
|---|---|
| 2024 年赚了多少钱？ | 归母净利润 **96.10 亿元**，可定位到 2024 年报第 7 页 |
| 那 25 年呢？ | 沿用归母口径，切换到 2025 年的 **120.85 亿元** |
| 为什么多了这么多？ | 归母净利润增加约 **24.74 亿元**，并列出手续费及佣金净收入、营业总成本等项目的变化 |
| 那如果不算投资收益呢？ | 两年均剔除投资收益后，**税前利润**从 78.71 亿元增至 113.66 亿元，同比增长 **44.41%** |

**为什么最后一问换成了税前利润？** 合并利润表可以直接复算「利润总额 − 投资收益」。要进一步计算归母净利润，还需要知道该项收益对应的税费和股东归属。工作台会展示补查到的附注和仍缺少的字段。金额按原始元数计算后再换算为亿元，表中显示值相减可能相差 0.01 亿元。

[核对两年原始金额和公式](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/feature/research-workbench/docs/improvement-record.md#financial-tools)　·　[2024 年报第 74 页](https://static.cninfo.com.cn/finalpage/2025-03-15/1222806709.PDF#page=74)　·　[2025 年报第 74 页](https://pdf.dfcfw.com/pdf/H2_AN202603191820652057_1.PDF#page=74)

## 从结论回到原文

- **查数字**　切换财务概览、盈利表现、现金流量、每股收益与回报、资产规模五个主题。点选图表或对照表中的数字，查看第 7 页高亮单元格。支持 9 项年度指标和 4 项分季度指标。
- **查口径**　点击指标旁的 ⓘ 查看定义和公式。比较基本与稀释每股收益时，可分别核对每股收益增量和稀释差额的变化。
- **查回答质量**　打开「AI 评测后台」，按年度筛选未命中样本，展开历史回答核对引用，记录人工评分。评分可以导出为 JSON 并恢复。

## 选择运行方式

| 使用方式 | 可用能力 |
|---|---|
| [Cloudflare Pages 公开版](https://finsight-annual-report.pages.dev/) | 浏览器内的财务查询、指定追问、关键词检索、原表核验、情景测算和历史评测 |
| [本地工作台](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/feature/research-workbench/workbench/README.md) | 增加按年度隔离的 BM25 与语义向量混合检索，无需模型密钥 |
| 本地工作台 + DeepSeek | 增加自由问答、工具选择、证据补查和请求用量统计。普通检索证据不足时最多补查一轮 |

公开版展示的混合检索成绩来自预先运行的评测。公网没有部署 Python 服务，也不会使用作者的模型额度。当前仅支持上述两份报告，不提供股价预测或投资建议。

## 系统如何处理问题

```mermaid
flowchart TD
    PDF["两份年报 PDF"] --> T["提取指标与原表坐标"]
    PDF --> D["按章节切分并记录年份和页码"]
    Q["用户提问"] --> L{"浏览器能直接回答？"}
    T --> A["指标、公式与情景测算"]
    L -->|能| A
    L -->|需要检索| R{"运行方式"}
    R -->|公开版| K["原文关键词检索"]
    R -->|本地服务| H["按年度混合检索"]
    D --> K
    D --> H
    H -->|无密钥| S["展示相关片段"]
    H -->|启用模型问答| G["生成回答并校验引用"]
    G -->|证据不足| B["最多补查一次，仍不足则说明缺口"]
    A --> V["核对原表或年报页"]
    K --> V
    S --> V
    G -->|证据可用| V
```

本地模型还可选择财务查询、跨年比较和税前测算工具。Python 检查参数、报告年度、单位、上年比较数及利润表勾稽关系，再计算金额。引用编号校验能确认片段存在，引用是否支持具体结论仍需人工判断。

## 检索效果

评测按「问题 × 报告年度」计数。前五个候选片段中有一个落在预设年报页，即记为命中。跨年问题按两个年度分别计算。

| 样本 | BM25 | 加入年份清理和口语映射 | 再加入语义向量 |
|---|---:|---:|---:|
| 标准问题集 · 10 题 | 14/14 | 14/14 | 14/14 |
| 口语开发集 · 12 题 | 5/14（35.7%） | 13/14（92.9%） | 13/14（92.9%） |

口语开发集参与了规则调整。提升出现在年份清理和口语映射阶段，加入向量后前五命中数持平。**92.9% 衡量检索页码命中率，回答准确率需另外评定。**

例如，问「客户借钱炒股的余额有多少」，系统首条返回第 109 页的融出资金附注。评测预设的是第 69 页合并资产负债表，因此 C09 仍计为未命中。这个例子也说明了保留逐题结果的重要性。

[查看逐题排名](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/feature/research-workbench/eval/hybrid_results.csv)　·　[评测口径与已知局限](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/feature/research-workbench/docs/improvement-record.md#phase4)　·　[浏览器验收记录](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/feature/research-workbench/docs/verification.md#acceptance)

## 在本地运行

默认分支 `main` 保留 Streamlit 应用。要运行上面的研究工作台，请按下方命令克隆 `feature/research-workbench` 分支。

需要 Python 3.11+ 和 Node.js 22+。以下命令适用于 macOS 或 Linux。

```bash
git clone --branch feature/research-workbench https://github.com/js25040304-ship-it/finsight-annual-report-assistant.git
cd finsight-annual-report-assistant
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cd workbench
npm install
python extract.py
npm run build
cd ..
python workbench/research.py
```

启动后浏览器会打开本机地址。只想离线查看时，直接打开构建生成的 `workbench/FinSight.html` 即可。

**可选模型配置**　在项目根目录的 `.env` 文件中设置 `DEEPSEEK_API_KEY`，重启服务。启用后，问题、当前主题、同主题最近六轮问题摘要和相关年报片段可能发送至 DeepSeek 并产生费用。请勿提交密钥。

<details>
<summary>运行测试与复现检索评测</summary>

在项目根目录、虚拟环境已激活且工作台完成构建后运行。最后一条命令会重新生成检索评测 CSV。

```bash
python -m unittest discover -s tests
(cd workbench && npm test && python -m unittest test_research)
python -m src.evaluate_hybrid
```

</details>

<details>
<summary>原有 Streamlit 应用、截图与部署说明</summary>

[Streamlit 在线入口](https://finsight-eastmoney.streamlit.app/) · [完整运行、数据重建与部署说明](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/82927e448cb34e86634ff4c1daf41d837f94f728/README.md) · [项目介绍 PDF](output/pdf/finsight-project-introduction.pdf)

安装 Python 依赖并配置模型后，在仓库根目录运行 `streamlit run app/app.py`。以下为 Streamlit 版本的原文核验界面。

![Streamlit 版年报证据核验界面](docs/assets/finsight-evidence.jpg)

</details>

## 项目文档

[产品需求](docs/product-requirements.md) · [年报解析](docs/stage-1-processing.md) · [RAG 实现](docs/stage-3-rag.md) · [工作台部署](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/feature/research-workbench/workbench/README.md#pages) · [更新日志](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/feature/research-workbench/CHANGELOG.md) · [详细改进记录](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/blob/feature/research-workbench/docs/improvement-record.md)

独立开发 · 胡莺心
