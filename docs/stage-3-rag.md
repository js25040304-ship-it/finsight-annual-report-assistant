# 阶段 3：RAG 回答与引用

完成日期：2026-07-17

## 实现结果

已接入 `deepseek-v4-flash`，完成真实 RAG 回答、页码引用、跨年度比较、拒答和问答记录。

当前能力：

- 单年问题只提供指定年份证据。
- 跨年问题分别提供两年的证据。
- 模型只能选择本次证据包中的 `evidence_id`。
- 页码、来源文件和证据片段由程序从原始文本生成，不接受模型自行填写。
- 回答状态为 `answered` 时至少需要一条有效引用。
- 证据不足时统一返回“当前年报中未找到充分依据。”
- 问题、证据、回答、引用和运行信息记录到 SQLite。

## DeepSeek 接入

项目使用 DeepSeek 官方 Chat Completions API 和 JSON Output，默认模型为 `deepseek-v4-flash`。

- API 地址：`https://api.deepseek.com/chat/completions`
- 密钥环境变量：`DEEPSEEK_API_KEY`
- 模型环境变量：`DEEPSEEK_MODEL`
- 思考模式：关闭，降低简单年报问答的延迟和费用

项目使用 Python 标准库发起 HTTPS 请求，不依赖额外 SDK。

参考：

- [DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion)
- [DeepSeek JSON Output](https://api-docs.deepseek.com/guides/json_mode/)

## 引用安全规则

模型只返回证据编号。系统随后：

1. 检查证据编号是否存在于本次证据包。
2. 根据编号读取真实年份、PDF 页码和来源文件。
3. 从原始文本块生成展示用证据片段。
4. 去除重复引用。
5. 拒绝没有有效引用的回答。

这种方式避免了模型抄录原文时修改空格、改写文字或编造页码。

## 真实评测

测试集包含 6 道单年题、4 道跨年题和 3 道拒答题。

| 指标 | 结果 |
|---|---:|
| 检索 Hit@1 | 8 / 10 |
| 检索 Hit@5 | 10 / 10 |
| 正式回答成功 | 10 / 10 |
| 引用正确 | 10 / 10 |
| 回答完整 | 10 / 10 |
| 无依据问题正确拒答 | 3 / 3 |

引用正确性和回答完整性由人工逐题核验。该结果只适用于当前 10 道小规模测试题，不代表通用准确率。

正式结果见 [`../eval/rag_results.csv`](../eval/rag_results.csv)，详细评测口径见 [`../eval/README.md`](../eval/README.md)。

## 自动测试

项目当前有 23 项自动测试，覆盖：

- PDF 清洗、页码和跨页元数据。
- BM25 文档频率、排序和年份隔离。
- 风险问题的章节过滤。
- DeepSeek 和 Gemini REST 响应解析。
- JSON 状态和证据编号校验。
- 拒答预检、证据预览和 SQLite 记录。

全部测试通过。

## 配置和运行

`.env`：

```text
DEEPSEEK_API_KEY=你的密钥
DEEPSEEK_MODEL=deepseek-v4-flash
```

单年问题：

```bash
python -m src.ask "东方财富的主要业务有哪些？" \
  --year 2025 \
  --provider deepseek
```

跨年问题：

```bash
python -m src.ask "两年的风险表述有什么变化？" \
  --year 2024 \
  --year 2025 \
  --provider deepseek
```

批量评测：

```bash
python -m src.evaluate_rag \
  --provider deepseek \
  --output eval/rag_results.csv
```

## 迭代证据

真实评测过程中发现并修复了模型引文改写、BM25 文档频率统计、风险章节噪声和分页误判问题。详见
[`rag-iteration-notes.md`](rag-iteration-notes.md)。
