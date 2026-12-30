# Code mode

A way for an AI agent to use its tools by writing a program against an API generated from the tool definitions, which runs in a sandbox, instead of calling each tool directly.

Agents · Updated Dec 30, 2026

Also called: Code execution with MCP, code actions.

In AI agents, **code mode** is a way of using tools in which the model writes a program that calls them, instead of calling them one at a time. Cloudflare named it in 2025: its agent framework converts the tools on a Model Context Protocol (MCP) server into a TypeScript API and asks the model to write code against it ([Varda and Pai, 2025](https://blog.cloudflare.com/code-mode/)). Anthropic calls the same pattern code execution with MCP ([Jones and Kelly, 2025](https://www.anthropic.com/engineering/code-execution-with-mcp)).

With direct tool calling, each call is a round trip through the model. The model emits a call, the harness runs it, and the result is appended to the context, where every later request reads it again, even when the model only needed to pass it on to another tool. In code mode, the tools appear as typed functions, and the model writes one program that uses them. The program runs in a sandbox, intermediate values stay in its memory, and only what it prints or returns enters the context. [Prompt caching](https://labs.arize.com/pr-preview/pr-27/glossary/prompt-caching.md) lowers the price of re-reading context but does not remove the extra requests.

```ts
// Direct tool calls: one model request per call, each result added to the context
listOrders({ status: "late" }) // → every late order, as full JSON
getCustomer({ id: "c_102" }) // → a customer record
sendEmail({ to: "…", template: "delay" }) // …then two calls for each other order

// Code mode: one program, run in the sandbox
const orders = await tools.listOrders({ status: "late" });
for (const order of orders) {
  const customer = await tools.getCustomer({ id: order.customerId });
  await tools.sendEmail({ to: customer.email, template: "delay" });
}
console.log(`emailed ${orders.length} customers`);
```

**Figure: What the model reads, request by request**

Illustrative token counts for one task: email the customer of each of three late orders. Each row is one request to the model, named for what the model does in it, and its bar is what the model reads. With direct tool calls, every result joins the context and is read again on each later request. In code mode the results stay in the sandbox, and the model reads its program and one printed line. Hover or focus a row for its breakdown.

Anthropic estimates that copying a two-hour meeting transcript between two tools through the model adds about 50,000 tokens, and reports that letting the agent read only the tool definitions it needs, as files, cut one example from 150,000 tokens to 2,000 ([Jones and Kelly, 2025](https://www.anthropic.com/engineering/code-execution-with-mcp)). On MCP-Bench, code execution reduced tokens, latency and turns for every model and server configuration tested, with comparable task completion in most settings ([Felendler et al., 2026](https://arxiv.org/abs/2602.15945)). The idea predates the name: CodeAct gave agents Python as their action format and, on multi-tool tasks, reached success rates up to 20 points higher than JSON or text actions with up to 30% fewer actions ([Wang et al., 2024](https://arxiv.org/abs/2402.01030)).

The cost is that you execute code a model wrote. Cloudflare runs each program in a V8 isolate with no internet access, reaching tools only through bindings that hold the credentials outside it ([Varda and Pai, 2025](https://blog.cloudflare.com/code-mode/)). Isolation is necessary but not sufficient: Felendler et al. list sixteen classes of attack on code-executing agents, and several of their successful attacks steered the agent into writing harmful code that ran within the sandbox’s limits. A program also fails as a whole. When its assumptions are wrong the model must rewrite it, whereas direct tool calls recover one step at a time ([Felendler et al., 2026](https://arxiv.org/abs/2602.15945)). Debugging is harder as well, since a bug can sit in an intermediate value that never left the sandbox ([our post on code mode](https://labs.arize.com/pr-preview/pr-27/blog/code-mode-why-your-agent-should-code.md) covers these tradeoffs).

**In practice:** use code mode when an agent has many tools, moves large payloads between them, or repeats a step over many records. With a few tools and short tasks, or when each result should change the plan, direct calls are simpler. Run the code with limits on CPU, memory and time, no network beyond the tool bindings, and credentials outside the sandbox; log each program and its tool calls, and cap the output returned to the model. In [Arize Phoenix](https://labs.arize.com/pr-preview/pr-27/blog/ui-code-mode-in-phoenix.md), replacing 58 UI tools with two, one to search a catalog of operations and one to run a script, cut the tool definitions sent with each playground request from about 14,700 tokens to about 2,300.

## See also

**Terms**

- [Prompt caching](https://labs.arize.com/pr-preview/pr-27/glossary/prompt-caching.md)

**Blog**

- [Code mode: why your agent should code](https://labs.arize.com/pr-preview/pr-27/blog/code-mode-why-your-agent-should-code.md)
- [How we built UI code mode into Arize Phoenix](https://labs.arize.com/pr-preview/pr-27/blog/ui-code-mode-in-phoenix.md)

## Related research

- Wu, B. (2025). [Introducing advanced tool use on the Claude Developer Platform](https://www.anthropic.com/engineering/advanced-tool-use). Anthropic engineering blog. Describes programmatic tool calling, a version of the pattern built into an API, and reports a 37% cut in average token use on complex research tasks.

## References

- Varda, K., and Pai, S. (2025). [Code Mode: the better way to use MCP](https://blog.cloudflare.com/code-mode/). Cloudflare blog.
- Jones, A., and Kelly, C. (2025). [Code execution with MCP: Building more efficient agents](https://www.anthropic.com/engineering/code-execution-with-mcp). Anthropic engineering blog.
- Wang, X., Chen, Y., Yuan, L., et al. (2024). [Executable Code Actions Elicit Better LLM Agents](https://arxiv.org/abs/2402.01030). ICML 2024.
- Felendler, Y., Gandhi, P. A., Habler, I., et al. (2026). [From Tool Orchestration to Code Execution: A Study of MCP Design Choices](https://arxiv.org/abs/2602.15945). arXiv.
