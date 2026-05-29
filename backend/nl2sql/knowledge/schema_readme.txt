NL2SQL Agent 知识库
==================

此目录用于存放数据库文档、表说明、业务术语表等。
Agent 会使用 RAG 检索这些文档来辅助 SQL 生成。

示例文件类型：
- schema_docs.sql: 数据库建表 DDL
- business_terms.txt: 业务术语与字段映射（例如 "GMV = gross_merchandise_volume"）
- query_examples.txt: 常用查询示例

放置 .txt 文件后，可通过 API 的 /knowledge/reload 端点热加载。
或重启服务后自动重建索引。
