# Caseflow Agent

An open-source learning project for a document-grounded support agent. The goal is a service that answers questions with citations, looks up support tickets, and asks for confirmation before creating one.

Caseflow Agent 是一个企业知识库与工单助手的开源学习项目。当前版本提供可独立运行的工单 API，作为 Agent 的工具后端。

后续会先用 Python 写一个最小 Agent 循环，再用 LangGraph 编排知识问答、工单查询和确认后创建。Agent Harness 负责上下文、工具权限、资源预算、中断恢复和执行追踪。评测程序会复用这些接口，验证每条路径的最终状态。[16 周路线图](ROADMAP.md) · [Agent 编排与 Harness 设计](docs/agent-orchestration-and-harness.md)

## 本地启动

需要 Python 3.12 或以上版本和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。

```bash
uv sync --locked
uv run --locked uvicorn caseflow_agent.app:app --app-dir src --reload
```

打开 [API 文档](http://127.0.0.1:8000/docs)，或在终端创建一条模拟工单。

```bash
curl -i -X POST http://127.0.0.1:8000/tickets \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-001' \
  -d '{"title":"申请访问示例知识库","description":"为演示账户开通只读权限。"}'
```

响应会返回工单 ID。同一个幂等键和请求内容再次提交时，会返回原工单。同一个键对应不同内容时，返回 HTTP 409。

```bash
curl -i http://127.0.0.1:8000/tickets/1
uv run --locked pytest
```

SQLite 数据默认存放在 `data/caseflow.sqlite3`。可用 `CASEFLOW_DB_PATH` 指定其他路径。当前服务用于本地开发，接入 PostgreSQL、鉴权和模型的进度见路线图。

## 面试图解手册

AI Agent 面试图解手册收录 72 道详细解答和 12 张流程图，覆盖编排、Harness、工具调用、MCP、RAG 和评测。阅读或打印可用 [PDF 版](docs/ai-agent-interview-handbook.pdf)，离线搜索和筛选可用 [HTML 版](docs/ai-agent-interview-handbook.html)。

## 贡献

欢迎提交 Issue 或 PR。说明要解决的业务问题、复现步骤和验证方式，使用公开或合成的演示数据。

MIT License.
