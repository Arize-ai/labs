"""Build the benchmark examples shared by every model.

One list, ``build_examples()``, holding the decisions of the three datasets. Each
example is a dict with ``labels``, ``descriptions``, ``gold`` (the index of the
correct label), ``ordered`` and the context in ``state``.
"""

from src.datasets import _decision_bench, _halubench, _jevbench


def labels_are_valid(example):
    # Gemini only accepts option names of at most 128 characters without surrounding
    # spaces. A few rows break this rule; we drop them so all models see the same rows.
    return all(len(label) <= 128 and label == label.strip() for label in example["labels"])


def build_examples():
    examples = _decision_bench.examples() + _halubench.examples() + _jevbench.examples()
    return [example for example in examples if labels_are_valid(example)]
