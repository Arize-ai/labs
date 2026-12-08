"""JudgeBench (ScalerLab): which of two responses to a hard question is correct? Each pair appears in both orders."""

import json
import re
from typing import Any

import pandas as pd

from src.datasets._download import RAW, SOURCES

INSTRUCTIONS = (
    "Two responses (A and B) to the same question are shown. Exactly one of them is "
    "objectively correct: it reaches the correct final answer, or for coding questions, "
    "its code passes all tests. The other response is incorrect. Decide which response "
    "is the correct one."
)
CHOICES = {"A": "Response A is the correct response.", "B": "Response B is the correct response."}


def _read_pairs() -> list[dict[str, Any]]:
    pairs = []
    for split in ("gpt", "claude"):
        with open(RAW / f"JudgeBench__{split}-00000-of-00001.jsonl") as f:
            pairs += [json.loads(line) for line in f]
    return pairs


def build() -> list[dict[str, Any]]:
    """Returns two items for each response pair: one in the original order and one with the responses swapped."""
    items = []
    for row in _read_pairs():
        assert row["label"] in ("A>B", "B>A"), row["label"]
        correct_original = row["label"][0]
        for order in ("orig", "swap"):
            first, second = ("response_A", "response_B") if order == "orig" else ("response_B", "response_A")
            expected = correct_original if order == "orig" else ("B" if correct_original == "A" else "A")
            state = (
                f"<question>\n{row['question']}\n</question>\n\n"
                f"<response_A>\n{row[first]}\n</response_A>\n\n"
                f"<response_B>\n{row[second]}\n</response_B>"
            )
            items.append(
                {
                    "id": f"{row['pair_id']}:{order}",
                    "state": state,
                    "instructions": INSTRUCTIONS,
                    "choices": CHOICES,
                    "expected": expected,
                    "metadata": {
                        "pair_id": row["pair_id"],
                        "order": order,
                        "source": row["source"],
                        "category": row["source"].split("-")[0] if row["source"].startswith("mmlu") else row["source"],
                        "original_id": str(row["original_id"]),
                        "response_model": row["response_model"],
                    },
                }
            )
    return items


def _read_answer_keys() -> dict[str, str]:
    keys = {}
    mmlu = pd.read_parquet(SOURCES / "TIGER-Lab__MMLU-Pro__data_test-00000-of-00001.parquet")
    for _, row in mmlu.iterrows():
        keys[f"mmlu:{row['question_id']}"] = f"{row['answer']} = {row['options'][row['answer_index']]}"
    for name in ("math", "reasoning"):
        frame = pd.read_parquet(SOURCES / f"livebench__{name}__data_test-00000-of-00001.parquet")
        for _, row in frame.iterrows():
            # JudgeBench has no original_id for LiveBench items, so match on the question text.
            keys[f"livebench:{row['turns'][0].strip()}"] = str(row["ground_truth"])
    return keys


def _answer_key_for(pair: dict[str, Any], keys: dict[str, str]) -> str:
    if pair["source"].startswith("mmlu"):
        key = f"mmlu:{pair['original_id']}"
    else:
        key = f"livebench:{pair['question'].strip()}"
    return keys.get(key, "(not found in current source release)")


def _mmlu_letter(text: str) -> str | None:
    matches = re.findall(r"\b([A-J])\1{4}\b", text)
    return matches[-1] if matches else None


def _normalize(text: str) -> str:
    text = re.sub(r"\\boxed\{(.*)\}", r"\1", text, flags=re.S)
    return re.sub(r"[\s*$`\\{}]", "", text).lower()


def _states_answer(response: str, answer: str) -> bool:
    return _normalize(answer) in _normalize(response[-400:])


def _check_pair(pair: dict[str, Any], keys: dict[str, str]) -> str:
    if pair["source"] == "livecodebench":
        return "no_key"
    key = _answer_key_for(pair, keys)
    winner, loser = ("response_A", "response_B") if pair["label"] == "A>B" else ("response_B", "response_A")
    if pair["source"].startswith("mmlu"):
        winner_letter, loser_letter = _mmlu_letter(pair[winner]), _mmlu_letter(pair[loser])
        return "verified" if winner_letter == key[0] and loser_letter != key[0] else "unverified"
    winner_ok, loser_ok = _states_answer(pair[winner], key), _states_answer(pair[loser], key)
    return "verified" if winner_ok and not loser_ok else "unverified"


def check_labels() -> pd.DataFrame:
    """Checks each pair's label against the answer key of the benchmark the question came from.

    Returns one row per pair with a `label_check` status:

    - `verified`: The response labeled correct states the key answer and the other response doesn't.
    - `unverified`: The check couldn't confirm the label, because of a parse failure or a mismatch.
    - `no_key`: There's no answer key. LiveCodeBench is graded by unit tests.
    """
    keys = _read_answer_keys()
    rows = [
        {"pair_id": pair["pair_id"], "source": pair["source"], "label_check": _check_pair(pair, keys)}
        for pair in _read_pairs()
    ]
    frame = pd.DataFrame(rows)
    frame["category"] = frame["source"].where(~frame["source"].str.startswith("mmlu"), "mmlu")
    return frame
