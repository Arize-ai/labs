# Decision model versions as of December 23, 2026

Two decision models in the December 15 calibration study have newer public
releases. Gemini Decision 2 came out on publication day. Jev 1.16 followed
the next day. OpenAI still lists GPT-6 Luna as the sole model for its
Decisions API. [Original study](../../../apps/website/src/content/posts/decision-model-calibration.mdx),
[Google release](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-decision-2/),
[TypeSafe changelog](https://docs.typesafe.ai/changelog),
[OpenAI Decisions guide](https://developers.openai.com/api/docs/guides/decisions).

| Decisions API | Study model ID | Latest documented model ID | Release and availability |
| --- | --- | --- | --- |
| Google Gemini | `gemini-decision-1` | `gemini-decision-2` | December 15, available through the Gemini Developer API. Google still documents both IDs on `POST /v1beta/decisions`. [Model card](https://aistudio.google.com/docs/models/gemini-decision-2), [API guide](https://aistudio.google.com/docs/decisions-api#api-reference). |
| TypeSafe System One | `jev-1.14.0` | `jev-1.16.0` | December 16, available on `POST /v1/systemone`. TypeSafe kept 1.15 internal and still lists 1.14 as available. [Models](https://docs.typesafe.ai/models), [release](https://typesafe.ai/blog/jev-1-16). |
| OpenAI Decisions | `gpt-6-luna` | `gpt-6-luna` | The same ID was available at general availability on October 22. The current guide lists no separate successor or dated snapshot for `POST /v1/decisions`. [General availability](https://openai.com/index/decisions-api/), [Decisions guide](https://developers.openai.com/api/docs/guides/decisions). |

## Implications for the rerun

- Use the explicit Jev and Gemini version IDs and keep the original text,
  choice options, and one-question request shape. For Gemini, the documented
  changes to Boolean probability bounds and rubric score confidence apply to
  `noul` and `score`. The study uses `choice` and measures the chosen
  label's probability in both versions. Google also documents small
  probability shifts when sibling questions are added or removed.
  [Study method](../docs/method.md), [Google migration guide](https://aistudio.google.com/docs/decisions-api#calibration-migration).
- TypeSafe reports better numerical verification in Jev 1.16 and warns
  that probabilities can shift across versions. The reported change is
  directly relevant to the original FinanceBench finding, which the
  benchmark rerun can check. [TypeSafe changelog](https://docs.typesafe.ai/changelog).
- A repeat of `gpt-6-luna` would measure same-ID behavior at a later time.
  The public docs do not establish that the service ran an identical
  snapshot on both dates. [OpenAI Decisions guide](https://developers.openai.com/api/docs/guides/decisions).
- Gemini Decision 2 costs $0.10 per million input tokens on the paid tier,
  the same as its predecessor. Jev 1.16 costs $0.021 per million input
  tokens through December 31, 2026, UTC, then $0.042. Both have zero output
  token charges. [Google model pricing](https://aistudio.google.com/docs/models/gemini-decision-2#pricing),
  [TypeSafe models](https://docs.typesafe.ai/models).
