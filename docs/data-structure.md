# 处理后文本数据结构

`data/processed/chunks.jsonl` 每行保存一个可以独立检索和引用的文本块。

| 字段 | 类型 | 说明 |
|---|---|---|
| `chunk_id` | string | 文本块唯一编号 |
| `company` | string | 公司全称 |
| `stock_code` | string | 股票代码 |
| `report_year` | integer | 年度报告年份 |
| `document_title` | string | 报告标题 |
| `source_file` | string | 原始 PDF 文件名 |
| `pdf_page` | integer | PDF 中的实际页序号，从 1 开始 |
| `report_page` | integer | 页面中印刷的报告页码 |
| `section` | string | 顶级章节 |
| `subsection` | string | 当前小节标题，没有时为空字符串 |
| `chunk_index` | integer | 该页内的文本块序号 |
| `text` | string | 清洗和重组后的正文 |
| `char_count` | integer | 正文字符数 |

## 设计原则

- 文本块不跨 PDF 页面，确保引用可以准确回到原文。
- 同时保留 PDF 页码和印刷页码，避免页码偏移。
- 删除每页重复的公司名称、报告名称和页码。
- 合并 PDF 排版产生的中文换行，保留章节和小节标题。
- 默认每个文本块不超过 800 字符；超长内容以 80 字符重叠切分。
