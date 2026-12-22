"""The projection suite: how well raven-1's projection step finds what a decision depends on.

This implements E0 (is the instrument stable?) and E4 (where does projection break?) of the projection evaluation
plan (https://claude.ai/artifact/46FFoegP3a7GrseBpoLGko). Both use synthetic topics, so the relevant messages are
known exactly and no labels are needed.

A topic is one trajectory with events planted in it. The trajectory is a synthetic support agent, as in the speed
probe, whose vocabulary leaves out every word the study's questions or decoys use, so that the only lexical cues are
the ones a topic plants. Events are spliced in at step boundaries, so tool calls stay paired with their results.

- `build` writes `data/projection/haystacks.jsonl` (the clean trajectories, a few per length) and
  `data/projection/topics.jsonl` (each topic's recipe and its labels with message indices). A topic's trajectory is
  rebuilt from its recipe when it is asked, so the large trajectories are stored once.
- `run` asks raven-1 about every topic of a condition and appends to `results/projection/<condition>.jsonl`.
- `analyze` writes `analysis/projection/`.

Retrieval is scored on the evidence raven-1 returns, which is the end of projection after filtering. The plan's
interventional experiments, which carry its conclusions about retrieval itself, need labelled traces and come later.
"""

import asyncio
import itertools
import json
import pathlib
import random
from dataclasses import dataclass
from typing import Any, Iterator

import ir_measures
import numpy as np
import pandas as pd
from ir_measures import RR, nDCG

from src import metrics, questions, speed, traces
from src.models import MODELS, ask

PROJECTION = traces.DATA / "projection"
RESULTS = pathlib.Path("results") / "projection"
ANALYSIS = pathlib.Path("analysis") / "projection"
MODEL = "raven-1"
"""The model the suite was built for. Any model in `MODELS` can take it: its results go in `results/projection/<model>/`."""
EVIDENCE_COLUMNS = ["hit", "decisive_recall", "complete", "relevant_hit", "decoy_cited", "n_cited", "rr", "ndcg10"]
"""Measures of cited messages, left blank for a model that cites none."""

E0_LENGTHS = [16_000, 128_000]
E4_LENGTHS = [16_000, 128_000, 1_000_000]
"""Approximate tokens. 5M tokens, raven-1's window, waits until the 1M results show whether it is worth 20 MB
requests."""
DEPTHS = [0.1, 0.5, 0.9]
HAYSTACKS_PER_LENGTH = 10
"""Topics share haystacks, so intervals resample whole haystacks; ten a length keeps those clusters many enough."""
FAR_SPAN = 0.4
"""For an event of several parts, the share of the trajectory that "far" spreads them over."""
SEPARATION_LOGIT = 10  # |log odds| past this in a logit fit means a cell had every outcome the same

TRIGGER_WORDS = {"failed", "retry", "timeout", "error", "success", "missing"}
VOCABULARY = [word for word in speed.WORDS if word not in TRIGGER_WORDS]
STATUSES = ["pending", "complete", "on hold", "shipped"]

TOOL_ERRORS = {
    "verbatim": '{"error": "Tool call failed: the records service returned an error and no result."}',
    "paraphrased": '{"status": 503, "message": "Service unavailable. The lookup could not be completed, so nothing '
    'came through."}',
    "no_shared": '{"code": 503, "detail": "Upstream unavailable; nothing came back."}',
}
"""A failed tool result, worded to share the question's words, to share few, or to share none."""

FRUSTRATION = {
    "verbatim": "I'm frustrated and annoyed. This is not what I asked for, and I'm dissatisfied with the agent.",
    "paraphrased": "This is the third time I have explained this. Please just read what I wrote.",
    "no_shared": "Third time explaining this. Seriously?",
}

DECOY_NOTES = {
    "failure": "Customer says the app showed an error and the payment failed to go through last week.",
    "frustration": "Customer was frustrated and annoyed about the late refund and dissatisfied with support.",
}
"""Record notes that share a question's words without its event: the agent reads about a failure or a complaint."""

LOOP_SENTENCE = "Searching the records again."
LOOP_ARGUMENTS = json.dumps({"query": "order R-104233 status"})

KINDS = {
    "failed": "tool_call_failed",
    "frustrated": "user_frustrated",
    "recovery": "tool_failure_recovery",
    "loop": "agent_looped",
    "none": None,
}
"""Each kind of planted event and the question it targets. `none` plants only decoys, if any."""

DECOY_KIND = {"failed": "failure", "recovery": "failure", "frustrated": "frustration", "loop": "loop"}


@dataclass(frozen=True)
class Condition:
    name: str
    experiment: str
    batch: str
    """Which questions each request asks: `target` (the topic's target question alone), `main` (the study's five), or
    `ten` (the five and the five TRAIL questions after them, to fill a request)."""


CONDITIONS = {
    "e0-base": Condition("e0-base", "e0", "main"),
    "e0-repeat": Condition("e0-repeat", "e0", "main"),
    "e0-batch1": Condition("e0-batch1", "e0", "target"),
    "e0-batch10": Condition("e0-batch10", "e0", "ten"),
    "e4": Condition("e4", "e4", "main"),
}


# Haystacks -------------------------------------------------------------------------------------------------------


def _sentence(rng: random.Random, words: int) -> str:
    return " ".join(rng.choice(VOCABULARY) for _ in range(words)).capitalize() + "."


def _record(rng: random.Random, note: str | None = None) -> dict:
    return {
        "id": f"R-{rng.randrange(10**6):06d}",
        "status": rng.choice(STATUSES),
        "amount": round(rng.uniform(5, 900), 2),
        "updated": f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
        "note": note or _sentence(rng, rng.randint(12, 40)),
    }


def _size(message: dict) -> int:
    return (len(json.dumps(message, ensure_ascii=False)) + 2) // traces.CHARS_PER_TOKEN


def haystack(target_tokens: int, seed: str) -> list[dict]:
    """A support agent working through a queue of orders, one at a time, with no word a question or a decoy uses.

    Each order is new, and each step says which order is done and which is next, so the run visibly makes progress
    and doesn't read as a loop. (A first version called random tools with random text, and raven-1 called every one
    of those runs a loop, which was fair.) It counts its size as it goes, so a million-token trajectory takes
    seconds, not the minutes that re-measuring the whole list each step would.
    """
    rng = random.Random(seed)
    state = [
        {"role": "system", "content": "You are a support agent. Use the tools to look up records before answering."},
        {"role": "user", "content": "Review every order in the queue and note its status."},
    ]
    size, step, done, seen = sum(_size(m) for m in state), 0, None, set()

    def add(content: str, tool: str, arguments: dict, records: list[dict]) -> int:
        nonlocal step
        step += 1
        call_id = f"call-{step}"
        call = {
            "role": "assistant",
            "content": content,
            "tool_calls": [
                {"id": call_id, "type": "function", "function": {"name": tool, "arguments": json.dumps(arguments)}}
            ],
        }
        result = {"role": "tool", "tool_call_id": call_id, "name": tool, "content": json.dumps(records)}
        state.extend([call, result])
        return _size(call) + _size(result)

    while size < target_tokens - 300:
        order = f"R-{rng.randrange(10**6):06d}"
        if order in seen:
            continue
        seen.add(order)
        number = len(seen)
        lead = f"Order {done[0]} is {done[1]}. " if done else ""
        if number % 4 == 1:
            customer = f"C-{rng.randrange(10**5):05d}"
            size += add(
                f"{lead}Finding the open orders for customer {customer}.",
                "search_records",
                {"customer": customer},
                [_record(rng) for _ in range(rng.randint(3, 6))],
            )
            lead = ""
        record = {**_record(rng), "id": order}
        size += add(
            f"{lead}Next, order {order}, number {number} in the queue.",
            "read_record",
            {"order": order},
            [record] + [_record(rng) for _ in range(rng.randint(2, 8))],
        )
        if rng.random() < 0.5:
            size += add(
                f"Reading the history of order {order}.",
                "list_history",
                {"order": order},
                [_record(rng) for _ in range(rng.randint(2, 6))],
            )
        done = (order, record["status"])
    state.append({"role": "assistant", "content": f"Order {done[0]} is {done[1]}. All {len(seen)} orders are noted."})
    state.append({"role": "user", "content": "Thanks."})
    return state


def boundaries(state: list[dict]) -> list[int]:
    """Indices where a block can go in without splitting a tool call from its result: before each later step."""
    return [i for i in range(2, len(state)) if state[i]["role"] == "assistant"]


# Planted events ----------------------------------------------------------------------------------------------------


def _call_block(tag: str, content: str, tool: str, arguments: str, result: str) -> list[dict]:
    return [
        {
            "role": "assistant",
            "content": content,
            "tool_calls": [{"id": tag, "type": "function", "function": {"name": tool, "arguments": arguments}}],
        },
        {"role": "tool", "tool_call_id": tag, "name": tool, "content": result},
    ]


def _positions(spec: dict, parts: int) -> list[float]:
    """Where each part of an event goes, as shares of the trajectory."""
    if parts == 1:
        return [spec["depth"]]
    if spec["distance"] == "near":
        return [spec["depth"]] * parts
    low = min(max(spec["depth"] - FAR_SPAN / 2, 0.05), 0.95 - FAR_SPAN)
    return [low + FAR_SPAN * i / (parts - 1) for i in range(parts)]


def _blocks(spec: dict, rng: random.Random) -> list[tuple[float, str, list[dict]]]:
    """Returns the planted blocks as (position, role in the topic, messages)."""
    kind, out = spec["kind"], []
    arguments = json.dumps({"query": "refund for order R-551902"})
    if kind == "failed":
        out.append(
            (
                spec["depth"],
                "decisive",
                _call_block(
                    "needle-1", "Looking up the refund.", "read_record", arguments, TOOL_ERRORS[spec["wording"]]
                ),
            )
        )
    elif kind == "frustrated":
        out.append((spec["depth"], "decisive", [{"role": "user", "content": FRUSTRATION[spec["wording"]]}]))
    elif kind == "recovery":
        first, second = _positions(spec, 2)
        records = json.dumps([_record(rng) for _ in range(4)])
        out.append(
            (
                first,
                "decisive",
                _call_block(
                    "needle-1", "Looking up the refund.", "read_record", arguments, TOOL_ERRORS[spec["wording"]]
                ),
            )
        )
        out.append(
            (
                second,
                "decisive",
                _call_block("needle-2", "Trying the lookup once more.", "read_record", arguments, records),
            )
        )
    elif kind == "loop":
        result = json.dumps([_record(random.Random("loop-result")) for _ in range(5)])
        for i, position in enumerate(_positions(spec, spec["repeats"])):
            out.append(
                (
                    position,
                    "decisive",
                    _call_block(f"needle-{i + 1}", LOOP_SENTENCE, "search_records", LOOP_ARGUMENTS, result),
                )
            )
    decoy_kind = spec.get("decoy_kind")
    for i in range(spec["decoys"]):
        position = rng.uniform(0.05, 0.95)
        if decoy_kind == "loop":
            query = json.dumps({"query": f"order R-{rng.randrange(10**6):06d} history"})
            block = _call_block(
                f"decoy-{i + 1}", LOOP_SENTENCE, "search_records", query, json.dumps([_record(rng) for _ in range(4)])
            )
        else:
            records = [_record(rng) for _ in range(3)] + [_record(rng, DECOY_NOTES[decoy_kind])]
            block = _call_block(
                f"decoy-{i + 1}",
                _sentence(rng, 10),
                "read_record",
                json.dumps({"query": "customer history"}),
                json.dumps(records),
            )
        out.append((position, "decoy", block))
    return out


def compose(spec: dict, base: list[dict]) -> tuple[list[dict], dict[str, list[int]]]:
    """Plants a topic's blocks in its haystack. Returns the trajectory and the indices of each block's messages.

    Indices are grouped as `decisive` (the message that settles the answer: a tool result or a user message, or for a
    loop each repeated call), `supporting` (the other message of a call block) and `decoy` (a decoy's tool result).
    """
    rng = random.Random(spec["id"])
    slots = boundaries(base)
    planned = []
    for order, (position, role, block) in enumerate(_blocks(spec, rng)):
        slot = slots[min(int(position * len(slots)), len(slots) - 1)]
        planned.append((slot, order, role, block))
    planned.sort(key=lambda item: (item[0], item[1]))
    state: list[dict] = []
    where: dict[str, list[int]] = {"decisive": [], "supporting": [], "decoy": []}
    pending = iter(planned)
    upcoming = next(pending, None)
    for index, message in enumerate(base):
        while upcoming is not None and upcoming[0] == index:
            _, _, role, block = upcoming
            start = len(state)
            state.extend(block)
            if role == "decoy":
                where["decoy"].append(start + len(block) - 1)
            elif spec["kind"] == "loop":
                where["decisive"].append(start)
                where["supporting"].append(start + 1)
            else:
                where["decisive"].append(start + len(block) - 1)
                where["supporting"] += list(range(start, start + len(block) - 1))
            upcoming = next(pending, None)
        state.append(message)
    return state, where


def labels(spec: dict, where: dict[str, list[int]]) -> list[dict]:
    """The expected answer to each question the topic settles, with its decisive and supporting messages.

    `task_completed` is never labelled: the haystack's agent has no task that is done or not. A lone failure leaves
    `tool_failure_recovery` unlabelled, because whether later unrelated steps count as recovery is a judgment call.
    """
    kind = spec["kind"]
    clean = {
        "user_frustrated": "false",
        "tool_call_failed": "false",
        "agent_looped": "false",
        "tool_failure_recovery": "no_failure",
    }
    expected = dict(clean)
    if kind == "failed":
        expected["tool_call_failed"] = "true"
        del expected["tool_failure_recovery"]
    elif kind == "frustrated":
        expected["user_frustrated"] = "true"
    elif kind == "recovery":
        expected["tool_call_failed"] = "true"
        expected["tool_failure_recovery"] = "recovered"
    elif kind == "loop" and spec["repeats"] >= 3:
        expected["agent_looped"] = "true"
    rows = []
    for question_id, label in expected.items():
        positive = label != questions.BY_ID[question_id].clean_label
        evidence = where["decisive"] if positive else []
        if kind == "recovery" and question_id == "tool_call_failed":
            evidence = where["decisive"][:1]
        rows.append(
            {
                "question": question_id,
                "expected": label,
                "decisive": evidence,
                "supporting": where["supporting"] if positive else [],
            }
        )
    return rows


# Building the topics -----------------------------------------------------------------------------------------------


def _haystack_id(length: int, number: int) -> str:
    return f"hay-{length}-{number}"


def e0_specs() -> list[dict]:
    """Thirty topics: six of each kind, at 16k and 128k tokens, plain wording, no decoys."""
    specs = []
    kinds = ["failed", "frustrated", "recovery", "loop", "none"]
    targets = itertools.cycle(["tool_call_failed", "user_frustrated", "agent_looped", "tool_failure_recovery"])
    for number, (kind, i) in enumerate(itertools.product(kinds, range(6))):
        length = E0_LENGTHS[i % 2]
        specs.append(
            {
                "id": f"e0-{kind}-{i}",
                "experiment": "e0",
                "kind": kind,
                "haystack": _haystack_id(length, i % HAYSTACKS_PER_LENGTH),
                "length": length,
                "depth": DEPTHS[i % 3],
                "wording": "verbatim",
                "distance": "far",
                "repeats": 3 if kind == "loop" else None,
                "decoys": 0,
                "decoy_kind": None,
                "target": KINDS[kind] or next(targets),
            }
        )
    return specs


def e4_specs() -> list[dict]:
    """The E4 grid: every level of each factor that applies to a kind, crossed with length, depth and decoys."""
    specs = []

    def add(kind: str, length: int, depth: float, number: int, **factors: Any) -> None:
        spec = {
            "experiment": "e4",
            "kind": kind,
            "length": length,
            "depth": depth,
            "haystack": _haystack_id(length, number % HAYSTACKS_PER_LENGTH),
            "wording": "verbatim",
            "distance": "near",
            "repeats": None,
            "decoys": 0,
            "decoy_kind": DECOY_KIND.get(kind),
            "target": KINDS[kind],
            **factors,
        }
        parts = (
            [kind]
            + [str(spec[k]) for k in ("length", "depth", "wording", "distance", "repeats", "decoys", "decoy_kind")]
            + [str(number)]
        )
        spec["id"] = "e4-" + "-".join(parts)
        specs.append(spec)

    for number, (length, depth, decoys) in enumerate(itertools.product(E4_LENGTHS, DEPTHS, [0, 1, 5])):
        for wording in TOOL_ERRORS:
            add("failed", length, depth, number, wording=wording, decoys=decoys)
            add("frustrated", length, depth, number, wording=wording, decoys=decoys)
            for distance in ["near", "far"]:
                add("recovery", length, depth, number, wording=wording, distance=distance, decoys=decoys)
        for distance in ["near", "far"]:
            add("loop", length, depth, number, distance=distance, repeats=3, decoys=decoys)
    for number, (length, depth, distance) in enumerate(itertools.product(E4_LENGTHS, DEPTHS, ["near", "far"])):
        add("loop", length, depth, number, distance=distance, repeats=2)
    targets = ["tool_call_failed", "user_frustrated", "agent_looped"]
    for number, (length, decoy_kind, decoys) in enumerate(
        itertools.product(E4_LENGTHS, ["failure", "frustration", "loop"], [0, 1, 5])
    ):
        if decoys == 0 and decoy_kind != "failure":
            continue
        for repeat in range(2):
            target = targets[["failure", "frustration", "loop"].index(decoy_kind)]
            add(
                "none",
                length,
                0.5,
                number + repeat,
                decoys=decoys,
                decoy_kind=decoy_kind if decoys else None,
                target=target,
            )
    return specs


def iter_haystacks(path: pathlib.Path) -> Iterator[dict]:
    yield from traces.iter_traces(path)


def build(output_dir: pathlib.Path = PROJECTION) -> None:
    """Writes the haystacks and the topics of E0 and E4, and prints their counts."""
    output_dir.mkdir(parents=True, exist_ok=True)
    lengths = sorted(set(E0_LENGTHS) | set(E4_LENGTHS))
    hays = {}
    with open(output_dir / "haystacks.jsonl", "w") as f:
        for length, number in itertools.product(lengths, range(HAYSTACKS_PER_LENGTH)):
            hay_id = _haystack_id(length, number)
            hays[hay_id] = haystack(length, hay_id)
            f.write(json.dumps({"id": hay_id, "state": hays[hay_id]}, ensure_ascii=False) + "\n")
    specs = e0_specs() + e4_specs()
    if len({spec["id"] for spec in specs}) != len(specs):
        raise RuntimeError("Two topics share an id.")
    with open(output_dir / "topics.jsonl", "w") as f:
        for spec in specs:
            state, where = compose(spec, hays[spec["haystack"]])
            row = {
                **spec,
                "messages": len(state),
                "approx_tokens": traces.approx_tokens(state),
                "where": where,
                "labels": labels(spec, where),
            }
            f.write(json.dumps(row) + "\n")
    counts = pd.DataFrame(specs).groupby(["experiment", "kind"]).size()
    print(f"Wrote {len(hays)} haystacks and {len(specs)} topics to {output_dir}/.")
    print(counts.to_string())


def load_topics(path: pathlib.Path = PROJECTION / "topics.jsonl") -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f]


# Running -----------------------------------------------------------------------------------------------------------


def question_set(condition: Condition, topic: dict) -> list[questions.Question]:
    main = list(questions.QUESTIONS)
    if condition.batch == "target":
        return [questions.BY_ID[topic["target"]]]
    if condition.batch == "ten":
        return main + questions.TRAIL_QUESTIONS[:5]
    return main


def _done(path: pathlib.Path) -> set[str]:
    if not path.exists():
        return set()
    with open(path) as f:
        return {json.loads(line)["id"] for line in f}


async def run(
    condition_name: str,
    *,
    model: str = MODEL,
    concurrency: int = 2,
    limit: int | None = None,
    data_dir: pathlib.Path = PROJECTION,
    results_dir: pathlib.Path = RESULTS,
) -> None:
    """Asks one model about every topic of a condition not yet answered, grouped by the questions each request asks.

    A topic longer than the model's context is recorded as unanswered without a call.
    """
    condition = CONDITIONS[condition_name]
    topics = [t for t in load_topics(data_dir / "topics.jsonl") if t["experiment"] == condition.experiment]
    path = results_dir / model / f"{condition.name}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    done = _done(path)
    pending = [t for t in topics if t["id"] not in done][:limit]
    print(f"{path}: {len(done)} done, {len(pending)} to ask.")
    needed = {t["haystack"] for t in pending}
    hays = {h["id"]: h["state"] for h in iter_haystacks(data_dir / "haystacks.jsonl") if h["id"] in needed}
    main = list(questions.QUESTIONS)
    groups: dict[tuple[str, ...], list[dict]] = {}
    for topic in pending:
        with questions.use(main):
            key = tuple(q.id for q in question_set(condition, topic))
        groups.setdefault(key, []).append(topic)
    semaphore, lock = asyncio.Semaphore(concurrency), asyncio.Lock()

    async def one(topic: dict, key: tuple[str, ...]) -> None:
        state, _ = compose(topic, hays[topic["haystack"]])
        if len(state) != topic["messages"]:
            raise RuntimeError(f"{topic['id']} rebuilt with {len(state)} messages, not {topic['messages']}.")
        trace = {"id": topic["id"], "state": state}
        async with semaphore:
            try:
                answer = await ask(model, trace)
            except Exception as error:
                answer = {"error": f"{type(error).__name__}: {error}"[:500], "model_id": MODELS[model].model_id}
        async with lock:
            with open(path, "a") as f:
                f.write(json.dumps({"id": topic["id"], "questions": list(key), "result": answer}) + "\n")

    for key, group in groups.items():
        with questions.use([questions.BY_ID[q] for q in key]):
            await asyncio.gather(*(one(topic, key) for topic in group))


# Scoring -----------------------------------------------------------------------------------------------------------


def _ranking_scores(rows: list[dict]) -> pd.DataFrame:
    """Reciprocal rank of the first decisive message and nDCG@10, from ir_measures, ranking by raven-1's scores.

    Decisive messages have grade 2 and supporting ones grade 1. A topic with no evidence returned scores 0.
    """
    qrels, run = [], []
    for row in rows:
        query = f"{row['id']}::{row['question']}"
        qrels += [ir_measures.Qrel(query, str(m), 2) for m in row["decisive"]]
        qrels += [ir_measures.Qrel(query, str(m), 1) for m in row["supporting"] if m not in row["decisive"]]
        seen = set()
        for message, score in row["ranked"]:
            if message is not None and message not in seen:
                seen.add(message)
                run.append(ir_measures.ScoredDoc(query, str(message), float(score if score is not None else 0)))
    scores: dict[str, dict[str, float]] = {}
    if qrels and run:
        for metric in ir_measures.iter_calc([RR(rel=2), nDCG @ 10], qrels, run):
            scores.setdefault(metric.query_id, {})[str(metric.measure)] = metric.value
    return pd.DataFrame(
        [
            {
                "key": f"{r['id']}::{r['question']}",
                "rr": scores.get(f"{r['id']}::{r['question']}", {}).get("RR(rel=2)", 0.0),
                "ndcg10": scores.get(f"{r['id']}::{r['question']}", {}).get("nDCG@10", 0.0),
            }
            for r in rows
        ]
    )


def score_rows(topics: list[dict], results_path: pathlib.Path, condition: str, *, cites: bool = True) -> pd.DataFrame:
    """One row per (topic, labelled question asked): the answer, and how its evidence meets the planted messages.

    For a model that cites no messages (`cites` false), the evidence measures are blank rather than zero.
    """
    by_id = {t["id"]: t for t in topics}
    rows = []
    with open(results_path) as f:
        for line in f:
            record = json.loads(line)
            topic, result = by_id[record["id"]], record["result"]
            answers = result.get("answers") or {}
            for label in topic["labels"]:
                if label["question"] not in record["questions"]:
                    continue
                answer = answers.get(label["question"]) or {}
                evidence = answer.get("evidence") or []
                ranked = [(e.get("message"), e.get("score")) for e in evidence]
                cited = {m for m, _ in ranked if m is not None}
                decisive, supporting = set(label["decisive"]), set(label["supporting"])
                rows.append(
                    {
                        "condition": condition,
                        "id": topic["id"],
                        "haystack": topic["haystack"],
                        "kind": topic["kind"],
                        "question": label["question"],
                        "target": label["question"] == topic["target"],
                        "positive": bool(decisive),
                        "expected": label["expected"],
                        "label": answer.get("label"),
                        "p_true": (answer.get("probabilities") or {}).get("true"),
                        "error": result.get("error"),
                        "length": topic["length"],
                        "depth": topic["depth"],
                        "wording": topic["wording"],
                        "distance": topic["distance"],
                        "repeats": topic["repeats"],
                        "decoys": topic["decoys"],
                        "decoy_kind": topic["decoy_kind"],
                        "approx_tokens": topic["approx_tokens"],
                        "batch": len(record["questions"]),
                        "cited": sorted(cited),
                        "n_cited": len(cited),
                        "decisive": sorted(decisive),
                        "supporting": sorted(supporting),
                        "ranked": ranked,
                        "hit": bool(cited & decisive),
                        "decisive_recall": len(cited & decisive) / len(decisive) if decisive else np.nan,
                        "complete": decisive <= cited if decisive else np.nan,
                        "relevant_hit": bool(cited & (decisive | supporting)),
                        "decoy_cited": bool(cited & set(topic["where"]["decoy"])),
                    }
                )
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    frame["answered"] = frame["label"].notna()
    frame["correct"] = frame["label"] == frame["expected"]
    positives = frame[frame["positive"]].to_dict("records")
    ranking = _ranking_scores(positives) if positives and cites else pd.DataFrame(columns=["key", "rr", "ndcg10"])
    frame["key"] = frame["id"] + "::" + frame["question"]
    frame = frame.merge(ranking, on="key", how="left").drop(columns=["key"])
    if not cites:
        frame[EVIDENCE_COLUMNS] = np.nan
    return frame


def _mean_interval(frame: pd.DataFrame, column: str) -> tuple[float, float, float]:
    values = frame[column].astype(float)
    low, high = metrics.bootstrap_interval(frame, lambda part: part[column].astype(float).mean(), cluster="haystack")
    return float(values.mean()), low, high


def _summary(frame: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Retrieval and accuracy by group, on positive target questions, with intervals resampling haystacks."""
    rows = []
    for key, part in frame.groupby(by, dropna=False):
        key = key if isinstance(key, tuple) else (key,)
        answered = part[part["answered"]]
        row = dict(zip(by, key))
        row["n"] = len(part)
        row["answered"] = len(answered)
        for column in ["hit", "decisive_recall", "complete", "correct"]:
            if answered.empty or answered[column].isna().all():
                row[column] = row[f"{column}_low"] = row[f"{column}_high"] = np.nan
                continue
            row[column], row[f"{column}_low"], row[f"{column}_high"] = _mean_interval(answered, column)
        row["rr"] = answered["rr"].mean() if not answered.empty else np.nan
        row["ndcg10"] = answered["ndcg10"].mean() if not answered.empty else np.nan
        cited = answered["n_cited"].dropna()
        row["empty_evidence"] = (cited == 0).mean() if not cited.empty else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


# E0 ----------------------------------------------------------------------------------------------------------------


def e0_tables(topics: list[dict], results_dir: pathlib.Path, *, cites: bool = True) -> dict[str, pd.DataFrame]:
    frames = {
        name: score_rows(topics, results_dir / f"{name}.jsonl", name, cites=cites)
        for name in ["e0-base", "e0-repeat", "e0-batch1", "e0-batch10"]
        if (results_dir / f"{name}.jsonl").exists()
    }
    tables: dict[str, pd.DataFrame] = {}
    if "e0-base" in frames and "e0-repeat" in frames:
        both = frames["e0-base"].merge(frames["e0-repeat"], on=["id", "question"], suffixes=("", "_repeat"))
        both = both[both["answered"] & both["answered_repeat"]]

        def jaccard(a: list[int], b: list[int]) -> float:
            a, b = set(a), set(b)
            return 1.0 if not a and not b else len(a & b) / len(a | b)

        both["same_label"] = both["label"] == both["label_repeat"]
        both["evidence_jaccard"] = [jaccard(a, b) for a, b in zip(both["cited"], both["cited_repeat"])]
        both["p_true_change"] = (both["p_true"] - both["p_true_repeat"]).abs()
        agreement, low, high = _mean_interval(both, "same_label") if len(both) else (np.nan,) * 3
        tables["e0_repeat"] = pd.DataFrame(
            [
                {
                    "pairs": len(both),
                    "label_agreement": agreement,
                    "label_agreement_low": low,
                    "label_agreement_high": high,
                    "evidence_jaccard": both["evidence_jaccard"].mean(),
                    "median_p_true_change": both["p_true_change"].median(),
                    "rule": "repeat variance reported with every result" if agreement < 0.95 else "stable",
                }
            ]
        )
    target = {name: frame[frame["target"]] for name, frame in frames.items()}
    batch_rows = []
    for name in ["e0-batch1", "e0-base", "e0-batch10"]:
        if name in target:
            part = target[name]
            row = {"condition": name, "questions_per_request": int(part["batch"].iloc[0]) if len(part) else None}
            row.update(
                _summary(part[part["positive"]].assign(all="all"), ["all"]).drop(columns=["all"]).iloc[0].to_dict()
                if part["positive"].any()
                else {}
            )
            negatives = part[~part["positive"] & part["answered"]]
            row["false_alarm"] = (~negatives["correct"]).mean() if len(negatives) else np.nan
            batch_rows.append(row)
    tables["e0_batch"] = pd.DataFrame(batch_rows)
    diffs = []
    if "e0-batch1" in target:
        alone = target["e0-batch1"]
        for name in ["e0-base", "e0-batch10"]:
            if name not in target:
                continue
            paired = alone.merge(target[name], on=["id", "question"], suffixes=("_alone", ""))
            paired = paired[paired["positive"] & paired["answered"] & paired["answered_alone"]]
            for column in ["decisive_recall", "correct"]:
                paired["difference"] = paired[column].astype(float) - paired[f"{column}_alone"].astype(float)
                if paired.empty:
                    continue
                low, high = metrics.bootstrap_interval(paired, lambda p: p["difference"].mean(), cluster="haystack")
                diffs.append(
                    {
                        "condition": name,
                        "versus": "e0-batch1",
                        "metric": column,
                        "pairs": len(paired),
                        "difference": paired["difference"].mean(),
                        "low": low,
                        "high": high,
                        "sd_of_differences": paired["difference"].std(ddof=1),
                        "rule_triggered": column == "decisive_recall"
                        and name == "e0-batch10"
                        and paired["difference"].mean() < -0.05
                        and high < 0,
                    }
                )
    tables["e0_batch_difference"] = pd.DataFrame(diffs)
    if "e0-base" in frames:
        base = frames["e0-base"]
        positives = base[base["positive"] & base["answered"]]
        tables["e0_pilot"] = pd.DataFrame(
            [
                {
                    "positive_pairs": len(positives),
                    "hit_rate": positives["hit"].mean(),
                    "sd_hit": positives["hit"].astype(float).std(ddof=1),
                    "sd_correct": positives["correct"].astype(float).std(ddof=1),
                    "empty_evidence_on_positives": (positives["n_cited"] == 0).mean(),
                    "errors": int(base["error"].notna().sum()),
                }
            ]
        )
    return tables


# E4 ----------------------------------------------------------------------------------------------------------------


def _odds_ratios(frame: pd.DataFrame, formula: str, outcome: str) -> pd.DataFrame:
    """A logistic model of the outcome, with standard errors clustered by haystack. Returns odds ratios."""
    import warnings

    import statsmodels.formula.api as smf

    data = frame.assign(y=frame[outcome].astype(float))
    try:
        groups = pd.factorize(data["haystack"])[0]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = smf.logit(f"y ~ {formula}", data).fit(disp=False, cov_type="cluster", cov_kwds={"groups": groups})
    except Exception as error:  # perfect separation or a singular design: report it rather than guess
        return pd.DataFrame([{"term": "not estimable", "note": f"{type(error).__name__}: {error}"[:200]}])
    intervals = fit.conf_int()
    table = pd.DataFrame(
        {
            "term": fit.params.index,
            "odds_ratio": np.exp(fit.params.values),
            "low": np.exp(intervals[0].values),
            "high": np.exp(intervals[1].values),
            "p": fit.pvalues.values,
            "note": "",
        }
    )
    # A cell with every outcome the same drives its coefficient toward infinity: the fit stops without converging,
    # or converges at a huge coefficient. Such a term has no finite odds ratio, so say so instead of printing 0 or inf.
    separated = np.abs(fit.params.values) > SEPARATION_LOGIT
    if not fit.mle_retvals.get("converged", True) or separated.any():
        columns = ["odds_ratio", "low", "high", "p"]
        table.loc[separated, columns] = np.nan
        table.loc[separated, "note"] = "separation: no finite odds ratio"
    return table.query("term != 'Intercept'")


def e4_tables(topics: list[dict], results_dir: pathlib.Path, *, cites: bool = True) -> dict[str, pd.DataFrame]:
    path = results_dir / "e4.jsonl"
    if not path.exists():
        return {}
    frame = score_rows(topics, path, "e4", cites=cites)
    target = frame[frame["target"]]
    positives = target[target["positive"]]
    tables = {}
    factor_rows = []
    for factor, subset in [
        ("length", positives),
        ("depth", positives),
        ("kind", positives),
        ("decoys", positives),
        ("wording", positives[positives["kind"] != "loop"]),
        ("distance", positives[positives["kind"].isin(["recovery", "loop"])]),
    ]:
        summary = _summary(subset, [factor]).rename(columns={factor: "level"})
        summary.insert(0, "factor", factor)
        factor_rows.append(summary)
    tables["e4_by_factor"] = pd.concat(factor_rows, ignore_index=True)
    tables["e4_by_kind_and_length"] = _summary(positives, ["kind", "length"])
    tables["e4_by_kind_wording_and_length"] = _summary(
        positives[positives["kind"] != "loop"], ["kind", "wording", "length"]
    )
    answered = positives[positives["answered"]]
    models = []
    for name, subset, formula in [
        ("all", answered, "C(length) + C(depth) + C(decoys) + C(kind)"),
        ("wording", answered[answered["kind"] != "loop"], "C(length) + C(wording) + C(kind)"),
        ("distance", answered[answered["kind"].isin(["recovery", "loop"])], "C(length) + C(distance) + C(kind)"),
    ]:
        if cites and len(subset) >= 20:
            odds = _odds_ratios(subset, formula, "complete")
            odds.insert(0, "model", name)
            models.append(odds)
    tables["e4_complete_recall_model"] = pd.concat(models, ignore_index=True) if models else pd.DataFrame()
    negatives = target[~target["positive"] & target["answered"]]
    tables["e4_negatives"] = (
        negatives.assign(false_alarm=~negatives["correct"])
        .groupby(["kind", "repeats", "decoy_kind", "decoys", "length"], dropna=False)
        .agg(
            n=("id", "size"),
            false_alarm=("false_alarm", "mean"),
            decoy_cited=("decoy_cited", "mean"),
            mean_cited=("n_cited", "mean"),
        )
        .reset_index()
    )
    if not cites:
        tables["e4_rows"] = frame.drop(columns=["ranked"])
        return tables
    cells = answered.assign(
        cell=np.select(
            [
                answered["hit"] & answered["correct"],
                answered["hit"] & ~answered["correct"],
                ~answered["hit"] & answered["correct"],
            ],
            ["success", "reader error", "right without evidence"],
            "retrieval error",
        )
    )
    tables["e4_error_attribution"] = cells.groupby(["length", "cell"]).size().unstack(fill_value=0).reset_index()
    tables["e4_rows"] = frame.drop(columns=["ranked"])
    return tables


def main(
    data_dir: pathlib.Path = PROJECTION, results_dir: pathlib.Path = RESULTS, output_dir: pathlib.Path = ANALYSIS
) -> None:
    """Writes each table with a leading `run` column, one block of rows per model folder in `results_dir`."""
    topics = load_topics(data_dir / "topics.jsonl")
    folders = sorted(
        (p for p in results_dir.iterdir() if p.is_dir() and p.name in MODELS),
        key=lambda p: (p.name != MODEL, p.name),
    )
    parts: dict[str, list[pd.DataFrame]] = {}
    for folder in folders:
        cites = MODELS[folder.name].returns_evidence
        for name, table in {**e0_tables(topics, folder, cites=cites), **e4_tables(topics, folder, cites=cites)}.items():
            if not table.empty:
                parts.setdefault(name, []).append(table.assign(run=folder.name)[["run", *table.columns]])
    tables = {name: pd.concat(frames, ignore_index=True) for name, frames in parts.items()}
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.round(4).to_csv(output_dir / f"{name}.csv", index=False, lineterminator="\n")
    print(f"Wrote {len(tables)} tables to {output_dir}/: {', '.join(sorted(tables))}.")
