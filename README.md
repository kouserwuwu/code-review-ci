# AI Agents - OA Platform

企业内部 AI 智能平台，集成 RAG 知识库问答和 NL2SQL 自然语言数据分析两大核心能力。

## 功能

- **智能问答** — 基于 RAG 的企业内部知识库对话，支持多轮对话、知识库管理（上传/删除/重载）、思考过程展示、引用来源标注
- **数据分析** — 自然语言生成 SQL 查询，安全模式人工确认，Ant Design Table 结果渲染，数据库表浏览器
- **工作台** — 服务健康状态概览，快捷功能入口

## 技术栈

| 层 | 技术 |
|---|------|
| 前端 | React + TypeScript + Vite + Ant Design 5 |
| 后端 (Chatbot) | Python FastAPI + LangChain + ChromaDB (RAG) |
| 后端 (NL2SQL) | Python FastAPI + SQLAlchemy + LangChain (Text-to-SQL) |
| AI | OpenAI-compatible API |

## 快速开始

### Windows
双击 `start.bat` 即可自动启动所有服务并打开浏览器。

### 手动启动
```bash
# 终端1: 启动 Chatbot 后端 (port 8000)
cd backend/chatbot
pip install -e .
python -m chatbot.api.server

# 终端2: 启动 NL2SQL 后端 (port 8001)
cd backend/nl2sql
pip install -e .
python -m nl2sql.api.server

# 终端3: 启动前端 (port 5174)
cd frontend
npm install
npm run dev
```

打开 http://localhost:5174

## 项目结构

```
oa-platform/
├── start.bat              # 一键启动脚本
├── frontend/              # React 前端 (Ant Design)
│   └── src/
│       ├── pages/
│       │   ├── chat/      # 智能问答页
│       │   ├── analytics/ # 数据分析页
│       │   └── profile/   # 个人中心
│       └── components/
└── backend/
    ├── chatbot/           # 内部知识库 RAG 问答 (port 8000)
    │   ├── src/chatbot/
    │   └── knowledge/
    └── nl2sql/            # 自然语言→SQL 分析 (port 8001)
        └── src/nl2sql/
```
