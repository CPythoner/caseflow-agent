# Agent 编排与 Harness

这份设计用于第 4、9–12、14 周的实现。当前仓库已实现工单 API 和幂等写入。Agent 循环、状态图和 Harness 能力按[路线图](../ROADMAP.md)逐步交付。

## Agent 编排

编排决定业务下一步做什么。第 4 周用 Python 跑通模型和工具之间的循环，第 9 周用 LangGraph 表达分支、会话状态、人工确认和恢复。模型可以提出动作，执行端根据当前状态和工具策略决定能否调用。[LangGraph 状态持久化](https://docs.langchain.com/oss/python/langgraph/persistence) · [LangGraph 中断和恢复](https://docs.langchain.com/oss/python/langgraph/interrupts)

```mermaid
flowchart LR
    Start["收到请求"] --> Route{"识别意图"}
    Route -->|知识问答| Search["检索知识库"]
    Search --> Reply["带引用回答或说明缺少依据"]
    Route -->|查询工单| Lookup["调用只读查询工具"]
    Lookup --> Reply
    Route -->|创建工单| Draft["补全字段并生成待提交内容"]
    Draft --> Confirm{"暂停并等待用户确认"}
    Confirm -->|确认| Write["经权限检查后幂等创建"]
    Write --> Reply
    Confirm -->|修改| Draft
    Confirm -->|拒绝| Stop["结束或继续对话"]
    Route -->|意图不清| Clarify["请用户澄清"]
```

## Agent Harness

Harness 管理一次 Agent 运行，让模型、状态图和工具按照同一套执行规则协作。这里先把这些规则做进工单助手的运行层，再用实际故障用例验证。[Anthropic 关于长任务 Harness 的工程实践](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)

| 职责 | 在 Caseflow Agent 中的实现 |
|---|---|
| 模型循环与终止 | 把工具结果和必要上下文交回模型。返回答案、需要确认、预算耗尽和执行失败都有明确的运行状态。 |
| 上下文 | 从会话、当前任务和引用证据构建模型输入。限制历史、检索片段及工具输出的大小。 |
| 工具和权限 | 注册工具名、参数结构和读写权限。调用前校验身份、工具权限和参数。用户确认绑定到具体待提交内容，内容变更后重新确认。 |
| 执行预算 | 对步数、运行时间和工具等待时间设上限。只在可安全重试的条件下重试。 |
| 持久化与恢复 | 保存对话线程、执行位置和待确认内容。重复执行同一笔写入时，沿用与操作绑定的幂等键。 |
| 执行追踪 | 按运行记录节点、工具、结果状态、耗时、Token 和停止原因，按字段脱敏。 |

评测使用单独的运行程序。它通过相同的 Agent 接口运行固定用例，检查工具是否选对、状态是否正确、实际写入是否发生。离线回归用固定的模型与工具响应复现问题。真实模型评测单独记录结果和耗时。[Anthropic Agent 评测指南](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)

## 必须可演示的情形

| 场景 | 通过条件 |
|---|---|
| 一次请求需用多个工具步骤 | 运行记录能展示调用顺序和各步结果，模型收到工具结果后生成最终回答。 |
| 未确认、拒绝或修改工单草稿 | 未确认及拒绝时没有写入。修改内容后必须针对新内容确认。 |
| 确认后进程重启 | 同一会话能从持久化状态恢复，并继续完成已确认的操作。 |
| 工单已写入但响应丢失 | 恢复后用同一幂等键重试，数据库仍只有一条工单。 |
| 模型反复调用同一个工具 | 达到步数或时间上限后结束，记录停止原因。 |
| 工具调用者无权限 | 工具执行前拒绝调用，留下可追踪的结果。 |
| 本地工具切换到 MCP | 相同输入经过相同的权限和参数检查，产出相符的业务结果。 |
| 线上问题需离线复现 | 使用脱敏记录转换出的固定响应，重现失败路径并把它加入回归。 |
