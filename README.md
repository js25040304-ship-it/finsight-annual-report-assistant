# FinSight 东方财富年度报告研读与分析

FinSight 是胡莺心独立完成的年度报告研读项目。当前版本基于东方财富
2024—2025 年年度报告，提供固定主题研读、自由提问、跨年对照、
结构化表格与可核验的原文依据。

**在线体验：** [finsight-eastmoney.streamlit.app](https://finsight-eastmoney.streamlit.app/)

## 当前项目范围

当前版本处理东方财富（300059）的两份公开年报：

- [东方财富 2024 年年度报告全文](https://static.cninfo.com.cn/finalpage/2025-03-15/1222806709.PDF)
- [东方财富 2025 年年度报告全文](https://pdf.dfcfw.com/pdf/H2_AN202603191820652057_1.PDF)

当前已实现：

1. 解析、清洗和切分两份年度报告，并保留报告页码。
2. 使用本地 BM25 检索与 DeepSeek 生成基于证据的回答。
3. 提供投资与收益、主要业务、核心经营数据、风险因素、研发投入和未来经营计划六类固定研读入口。
4. 支持单年研读、跨年对照及自由提问。
5. 对可比较的数值生成年度对比表和图形，对定性内容生成结构化对照表。
6. 展示引用页码和原文片段，并对资料不足的问题拒绝作答。
7. 记录问答、缓存模型结果和用户反馈。

## 第一版不做

- 股票涨跌预测或投资建议
- 实时行情和新闻接入
- 券商研报处理
- 多家公司批量分析
- 自动交易或 Agent 交易
- 模型训练或微调

## 目标用户

需要快速阅读上市公司公开材料的证券研究助理、金融科技产品人员，以及金融专业学生。

## 技术路线

- Python：文档处理和业务逻辑
- Streamlit：网页界面
- pypdf / pdfplumber：PDF 文本和页码提取
- BM25：本地中文检索
- DeepSeek API：基于检索证据生成回答
- SQLite：保存文档、段落、问答记录和评测结果

## 项目目录

```text
finsight-annual-report-assistant/
├── README.md
├── docs/
│   ├── product-requirements.md
│   ├── jd-alignment.md
│   └── implementation-roadmap.md
├── eval/
│   └── test_questions.csv
├── data/
│   ├── raw/
│   ├── processed/
│   └── index/
├── src/
└── app/
```

## 当前状态

- [x] 明确目标岗位和能力缺口
- [x] 确定产品方向与第一版范围
- [x] 确定首批数据源
- [x] 建立初始测试问题
- [x] 下载并检查两份 PDF
- [x] 验证文本与页码提取
- [x] 完成文档解析、清洗与切分
- [x] 完成本地基础检索与首轮检索评测
- [x] 完成 RAG 提示词、引用校验、拒答预检和问答记录
- [x] 完成基础 RAG 问答
- [x] 增加引用与跨年度比较
- [x] 运行评测并记录真实结果
- [x] 完成 Streamlit Demo 界面
- [x] 完善 README
- [x] 完成线上部署
- [ ] 整理项目说明 PDF 和简历描述

阶段 0 的实际验证结果见
[`docs/stage-0-validation.md`](docs/stage-0-validation.md)。
阶段 1 的实际处理结果见
[`docs/stage-1-processing.md`](docs/stage-1-processing.md)。
阶段 2 的实际检索结果见
[`docs/stage-2-retrieval.md`](docs/stage-2-retrieval.md)。
阶段 3 的实现与真实评测结果见
[`docs/stage-3-rag.md`](docs/stage-3-rag.md)。
阶段 5 的界面实现和验收结果见
[`docs/stage-5-interface.md`](docs/stage-5-interface.md)。

## 启动 Demo

确认项目根目录的 `.env` 已配置 `DEEPSEEK_API_KEY`，然后运行：

```bash
streamlit run app/app.py
```

页面提供单年研读、跨年对照、报告页码引用和回答反馈。

## 部署

项目适配 Streamlit Community Cloud，入口文件为 `app/app.py`。部署时在
Advanced settings → Secrets 中配置：

```toml
DEEPSEEK_API_KEY = "你的 DeepSeek API Key"
DEEPSEEK_MODEL = "deepseek-v4-flash"
```

不要将真实 API Key 写入代码、`.env.example` 或 GitHub 仓库。

## 真实性规则

只有实际完成并验证过的功能和指标才写入项目说明和简历；不将该工具描述为股票预测、投资建议或真实证券业务系统。

## 作者

胡莺心
