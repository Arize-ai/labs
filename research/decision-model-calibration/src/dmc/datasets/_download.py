"""Downloads the benchmark files that the datasets are built from."""

import pathlib
import shutil

from huggingface_hub import hf_hub_download

RAW = pathlib.Path("data/raw")
SOURCES = RAW / "sources"

# (repository, revision, file in the repository, destination). Each revision is the one the study sampled from.
FILES = [
    (
        "ScalerLab/JudgeBench",
        "57dd5e0b9817d07f05ec8f45a91b2ce1e310e308",
        "data/claude-00000-of-00001.jsonl",
        RAW / "JudgeBench__claude-00000-of-00001.jsonl",
    ),
    (
        "ScalerLab/JudgeBench",
        "57dd5e0b9817d07f05ec8f45a91b2ce1e310e308",
        "data/gpt-00000-of-00001.jsonl",
        RAW / "JudgeBench__gpt-00000-of-00001.jsonl",
    ),
    (
        "tasksource/proofwriter",
        "ee4d22d49b8486786cbc01c0b6f6f6266e56f3bd",
        "data/test-00000-of-00001-3e27b013c60e12d8.parquet",
        RAW / "proofwriter__test-00000-of-00001-3e27b013c60e12d8.parquet",
    ),
    (
        "PatronusAI/HaluBench",
        "5966a87929f51c204ab3cbef986b449495cc97b6",
        "data/test-00000-of-00001.parquet",
        RAW / "HaluBench__data_test-00000-of-00001.parquet",
    ),
    # The answer keys of the benchmarks that JudgeBench draws its questions from.
    (
        "TIGER-Lab/MMLU-Pro",
        "b189ec765aa7ed75c8acfea42df31fdae71f97be",
        "data/test-00000-of-00001.parquet",
        SOURCES / "TIGER-Lab__MMLU-Pro__data_test-00000-of-00001.parquet",
    ),
    (
        "livebench/math",
        "bb66571c8ccf32d3df9e6f48b920d3770ff4aacb",
        "data/test-00000-of-00001.parquet",
        SOURCES / "livebench__math__data_test-00000-of-00001.parquet",
    ),
    (
        "livebench/reasoning",
        "6fc6498a5dfba553f69f4413feabade1f1a2d384",
        "data/test-00000-of-00001.parquet",
        SOURCES / "livebench__reasoning__data_test-00000-of-00001.parquet",
    ),
]


def download_all() -> None:
    """Downloads every file that isn't in `data/raw` yet."""
    for repository, revision, filename, destination in FILES:
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        cached = hf_hub_download(repository, filename, repo_type="dataset", revision=revision)
        shutil.copy(cached, destination)
