# Prompt caching

Storing the attention keys and values a language model computes for the start of a prompt, so later requests that begin with the same tokens can reuse them instead of recomputing them.

Inference · Updated Dec 30, 2026

Also called: Prefix caching, context caching.

In large language model serving, **prompt caching** is the reuse of the work a model did reading the start of one prompt when a later prompt starts with the same tokens. It saves input processing only: the model still generates a new response ([OpenAI](https://developers.openai.com/api/docs/guides/prompt-caching)).

A transformer serves a request in two phases. In _prefill_ it reads every input token and, at each attention layer, computes a key and a value vector per token. In _decode_ it generates output one token at a time, attending to those stored keys and values, the _KV cache_ ([Kwon et al., 2023](https://arxiv.org/abs/2309.06180)). Prompt caching keeps the KV cache after the request ends. Attention is causal, so each token’s keys and values depend on every token before it, and the stored state is valid only for an exact prefix. A later request reuses it up to the first differing token and recomputes the rest, so a one-token change near the start invalidates almost everything. Serving engines store the cache in fixed-size blocks, hash each block together with the prefix before it, and reuse only full blocks ([vLLM](https://docs.vllm.ai/en/latest/design/prefix_caching.html)); SGLang indexes cached prefixes in a radix tree so that branching requests share their common blocks ([Zheng et al., 2024](https://arxiv.org/abs/2312.07104)).

Agents gain the most, because each turn resends the tools, the system prompt and the whole conversation so far ([our post on caching in agents](https://labs.arize.com/pr-preview/pr-27/blog/prompt-caching-ai-agents.md)). Anthropic bills a cache read at 0.1 times the base input price (0.05 or 0.025 times on some recent models), and a write at 1.25 times for a five-minute entry or 2 times for a one-hour entry ([Anthropic](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)). OpenAI’s GPT-5.6 and later models charge 1.25 times for a 30-minute write and 0.1 times for most reads ([OpenAI](https://developers.openai.com/api/docs/guides/prompt-caching)). Caching a 100,000-token document cut time to first token from 11.5 s to 2.4 s in Anthropic’s tests ([Anthropic, 2024](https://claude.com/blog/prompt-caching)). On long agentic research tasks with OpenAI, Anthropic and Google models, it lowered API costs by 41% to 80% and time to first token by 13% to 31% ([Lumer et al., 2026](https://arxiv.org/abs/2601.06007)).

**In practice:** order the prompt from least to most volatile. Anthropic builds the prefix from `tools`, then `system`, then `messages`, and editing any tool definition invalidates the whole cache ([Anthropic](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)). Serialize tools in a fixed order, keep timestamps and regenerated summaries out of the system prompt, and append to the conversation rather than editing or pruning earlier turns. In Anthropic’s API, place a `cache_control` breakpoint (up to four) after each stable section. An entry expires after five minutes unused, so a long test run between turns can make the next one a full-price miss; a one-hour entry costs more to write but survives the gap. Check the cached-token counts each response reports to confirm hits ([our post](https://labs.arize.com/pr-preview/pr-27/blog/prompt-caching-ai-agents.md)). [Code mode](https://labs.arize.com/pr-preview/pr-27/glossary/code-mode.md) attacks the same cost by making fewer model turns.

**Formally,** let a request have $n$ input tokens, of which the first $h$ match a cached prefix, rounded down to whole blocks. With base price $c$ per input token, read multiplier $\rho$ and write multiplier $\omega$, a request that writes the rest of its prompt to the cache costs

$$
C = c\,\bigl(\rho\,h + \omega\,(n - h)\bigr)
$$

Because $h$ ends at the first differing token, the cost of an edit is set by how many tokens follow it. At Anthropic’s five-minute rates ($\rho = 0.1$, $\omega = 1.25$), a 100,000-token request that matches all but its last few hundred tokens costs a little more than 10,000 uncached tokens. With a timestamp in its first line, $h \approx 0$ and it costs as much as 125,000 uncached tokens, 12.5 times the first case.

## See also

**Terms**

- [Code mode](https://labs.arize.com/pr-preview/pr-27/glossary/code-mode.md)

**Blog**

- [Prompt caching with AI agents: how to reduce cost and latency](https://labs.arize.com/pr-preview/pr-27/blog/prompt-caching-ai-agents.md)

## Related research

- Gim, I., Chen, G., Lee, S., et al. (2024). [Prompt Cache: Modular Attention Reuse for Low-Latency Inference](https://arxiv.org/abs/2311.04934). MLSys 2024. Reuses precomputed attention states for prompt modules that need not sit at the start of the prompt.
- Gu, C., Li, X. L., Kuditipudi, R., et al. (2025). [Auditing Prompt Caching in Language Model APIs](https://arxiv.org/abs/2502.07776). ICML 2025. Shows how response times can reveal other users' cached prompts.
- Zhang, Y., Guo, R., Liu, Y., et al. (2026). [Silent and Costly: Characterizing and Detecting Prompt-Caching Mis-Integration in LLM Agents](https://arxiv.org/abs/2610.34817). ICSE 2027. Studies 120 caching-related pull requests and finds that most mistakes fail silently.

## References

- OpenAI. [Prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching). OpenAI documentation.
- Kwon, W., Li, Z., Zhuang, S., et al. (2023). [Efficient Memory Management for Large Language Model Serving with PagedAttention](https://arxiv.org/abs/2309.06180). SOSP 2023.
- vLLM. [Automatic Prefix Caching](https://docs.vllm.ai/en/latest/design/prefix_caching.html). vLLM documentation.
- Zheng, L., Yin, L., Xie, Z., et al. (2024). [SGLang: Efficient Execution of Structured Language Model Programs](https://arxiv.org/abs/2312.07104). NeurIPS 2024.
- Anthropic. [Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching). Claude documentation.
- Anthropic (2024). [Prompt caching with Claude](https://claude.com/blog/prompt-caching). Anthropic blog.
- Lumer, E., Nizar, F., Jangiti, A., et al. (2026). [Don't Break the Cache: An Evaluation of Prompt Caching for Long-Horizon Agentic Tasks](https://arxiv.org/abs/2601.06007). arXiv.
