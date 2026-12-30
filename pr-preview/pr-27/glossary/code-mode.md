# Code mode

A way for an AI agent to use its tools by writing a program against an API generated from the tool definitions, which runs in a sandbox, instead of calling each tool directly.

Agents · Updated Dec 30, 2026

Also called: Code execution with MCP, code actions.

In AI agents, **code mode** is a way of using tools in which the model writes a short program that calls them, instead of calling them one at a time. Cloudflare named it in 2025 ([Varda and Pai, 2025](https://blog.cloudflare.com/code-mode/)), and Anthropic calls the same pattern code execution with MCP ([Jones and Kelly, 2025](https://www.anthropic.com/engineering/code-execution-with-mcp)).

An agent normally uses tools in a loop. The model asks for one tool call, the agent’s harness runs it, and the result is added to the model’s context before the model decides what to do next. Ten tool calls take ten trips through the model, and every result, however large, stays in the context for every later step.

Code mode moves the calls out of the model and into a program. It has three parts:

- **A typed API.** The harness turns each tool’s definition, such as one from a Model Context Protocol (MCP) server, into a function like `tools.getCustomer(id)`, and shows the model those functions.
- **A program.** The model writes code against that API, with loops, conditions and one tool’s output passed straight to the next.
- **A sandbox.** The harness runs the program somewhere it can reach the tools and nothing else. Intermediate results stay in the program’s variables, and only what it prints goes back to the model.

**Figure: Direct tool calls compared with code mode**

The same tools, reached two ways. On the left, every call is a round trip through the model, and every result stays in its context. On the right, the model writes one program; the sandbox makes the calls, and only what the program prints comes back.

The saving is in what the model no longer has to read. Anthropic estimates that copying a two-hour meeting transcript from one tool to another through the model adds about 50,000 tokens to its context ([Jones and Kelly, 2025](https://www.anthropic.com/engineering/code-execution-with-mcp)). In code mode, the transcript moves between the tools inside the sandbox. Models are also practiced at writing code, which fills their training data, while tool calls appear there far less often ([Varda and Pai, 2025](https://blog.cloudflare.com/code-mode/)). Agents that acted by writing Python succeeded up to 20 points more often on multi-tool tasks than agents that emitted JSON tool calls, and needed up to 30% fewer steps ([Wang et al., 2024](https://arxiv.org/abs/2402.01030)).

The cost is that you run code a model wrote. Cloudflare runs each program in an isolate cut off from the internet, which reaches the tools only through bindings, and keeps the credentials outside it, so the code can’t leak them ([Varda and Pai, 2025](https://blog.cloudflare.com/code-mode/)). A program also fails as a whole: if it assumes something wrong, the model has to rewrite it, whereas direct calls let it adjust after every step ([Felendler et al., 2026](https://arxiv.org/abs/2602.15945)).

**In practice:** use code mode when an agent has many tools, moves large results between them, or repeats a step over many records. With a few tools and short tasks, or when each result should change the plan, direct calls are simpler. Limit the sandbox’s CPU, memory, time and network, keep credentials outside it, and log each program with the tool calls it made. In [Arize Phoenix](https://labs.arize.com/pr-preview/pr-27/blog/ui-code-mode-in-phoenix.md), replacing 58 UI tools with two, one to search for operations and one to run a script, cut the tool definitions sent with each request from about 14,700 tokens to about 2,300. [Our post on code mode](https://labs.arize.com/pr-preview/pr-27/blog/code-mode-why-your-agent-should-code.md) goes further into the tradeoffs.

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
