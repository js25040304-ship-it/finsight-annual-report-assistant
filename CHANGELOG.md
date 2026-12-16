# FinSight 更新日志

[项目首页](README.md) · [详细改进记录](docs/improvement-record.md) · [验收用例与复测方法](docs/verification.md)

日期按 Git 提交日记录。同一天的工作按功能合并说明。下列哈希指向代码或交付物提交，尚未发布版本标签。

## 2026-12-16 · Cloudflare Pages 首次发布

[访问公开版](https://finsight-annual-report.pages.dev/) · [部署验证](docs/improvement-record.md#pages)

## 2026-12-16 · 浏览器验收与四轮追问修复

[改进记录](docs/improvement-record.md#acceptance) · [验收结果](docs/verification.md#acceptance)

- 修复无密钥时第四轮追问回到普通检索的问题，复用已核对的税前测算。
- 将本地与在线历史限制在最近连续的同一主题、指标和季度范围，保留历史记录供查阅。

## 2026-12-15 · 第五阶段 AI 评测后台

[改进记录](docs/improvement-record.md#phase5) · [测试记录](docs/verification.md#phase5) · [使用说明](workbench/README.md#dashboard)

- 对比三种检索方案，查看 28 个问题与年度组合、10 个历史回答及 3 个拒答样本。
- 支持年报跳转、逐题评分、JSON 导出及恢复。独立展示本页请求耗时、用量与费用估算。

## 2026-12-15 · 第四阶段混合检索

[改进记录](docs/improvement-record.md#phase4) · [逐题排名](eval/hybrid_results.csv) · [复测](docs/verification.md#phase4)

- 本地服务支持 BM25、财务口语映射、潜在语义分析和排名融合，无需向量 API。
- 口语开发集前五命中 13/14，原标准集维持 14/14。当前样本未显示向量通道的额外命中收益。

## 2026-12-14 · 第三阶段证据补查

[实现 dc8aec9](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/commit/dc8aec926a36ddac7a5eadbfaabf33617abbaf96) · [改进记录](docs/improvement-record.md#phase3) · [复测](docs/verification.md#phase3)

- 普通检索拒答后最多补查一轮，按年度去重，沿用证据覆盖和引用验证。
- 稀释每股收益与投资收益测算分别展示相关附注、尚缺字段及口径限制。
- 真实索引和模拟模型测试通过，待验证线上回答质量与额外延迟。

## 2026-12-13 · 第二阶段财务工具调用

[实现 b0c48ba](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/commit/b0c48ba60cde36c0ccd61f57b7a977c85f7b4d22) · [改进记录](docs/improvement-record.md#financial-tools) · [复测](docs/verification.md#phase2)

- 新增单年查询、两年比较与剔除投资收益的税前测算，覆盖合并利润表十个项目。
- 从原表核对上年数和利润勾稽关系。展示差额、同比、引文和在线执行步骤。
- 离线提供同口径示例。线上工具选择使用模拟响应验证，实际模型表现待测。

## 2026-12-13 · 研究工作台第一阶段

[代码 54d3305](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/commit/54d3305d4234da3f1efd30e6c77711b4571b19fb) · [与上一版本比较](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/compare/82927e4...54d3305) · [运行说明](workbench/README.md)

本次提交在 `feature/research-workbench` 分支增加独立工作台。保留 Streamlit 入口。发布范围为 20 个文件，新增 1,408 行、删除 1 行。

| 类别 | 变化 | 如何查看 |
|---|---|---|
| 新增 | React 工作台、年度对照、季度图表、原始金额与亿元切换、CSV 及打印 | [界面实现](workbench/App.tsx) |
| 新增 | 年报第 7 页原表与数字联动，按指标、报告年、季度定位 | [提取脚本](workbench/extract.py) |
| 修复 | 口语化利润查询、盈亏方向、错误前提和年份追问 | [指标查询](workbench/facts.ts) |
| 改进 | 收益来源与利润增长分开解释，补充每股收益的差额分解 | [利润分析](workbench/earnings.ts) · [知识问答](workbench/knowledge.ts) |
| 新增 | 六类研究意图、最多六轮问题上下文、当前页面主题与改写回退 | [意图规划](src/research_intent.py) · [服务端](workbench/research.py) |
| 改进 | 独立词典与全局助手、精简答案、按来源页折叠引文 | [研究工具](workbench/Research.tsx) |

**验证范围**　分支代码通过 47 项核心 Python 测试、12 项工作台后端测试，以及前端静态渲染与问答断言。模型响应在后端测试中由模拟数据提供。尚未完成跨浏览器验收或新版在线问答的系统评测。

## 2026-12-07 · 原文页与多模态研读

- [411bfff](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/commit/411bfff) 增加表格网格、图片描述索引、按年融合页面检索和选页视觉分析。保留原文页核对入口。
- [82927e4](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/commit/82927e4) 对多模态检索中的归母净利润、扣非净利润、营收和 ROE 展开财务别名。后续口语问答改进在独立工作台完成。

## 2026-07-17 · 文本问答与首次部署

- [8d1074a](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/commit/8d1074a) 整理年报文本、检索、带引用回答、评测及 Streamlit 应用。初期四类问题见 [RAG 迭代笔记](docs/rag-iteration-notes.md)。
- [332d507 至 179d056](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/compare/8d1074a...179d056) 增加在线入口、说明与使用截图。
- [9158fb9 至 ba0a967](https://github.com/js25040304-ship-it/finsight-annual-report-assistant/compare/179d056...ba0a967) 增加项目介绍 PDF，修复换行及卡片文字布局。

## 后续记录方式

每次提交可独立验收的改动，在本页顶部增加日期、提交链接、用户可见变化与验证边界。将触发问题、失败样例、决策和未解决问题追加到详细记录。规划项在完成验证后再进入对应日期。
