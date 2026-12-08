# Add an experiment or benchmark

Put each experiment or benchmark in its own folder under `research/`. Start the
folder name with a lowercase letter or digit, and use only lowercase letters,
digits, and hyphens. Keep the files you commit for the folder within the 50 MB
limit.

Add a `Makefile` with a `check` target that verifies your outputs without API
keys or model calls. From the repository root, run the following command with
your folder name in place of `NAME`.

```sh
make -C research/NAME check
```

The [research checks workflow](../.github/workflows/research-checks.yml) runs
this target for each changed folder. It installs [uv](https://docs.astral.sh/uv/)
for Python code. If your check needs another tool, set it up in the workflow.

Git ignores `data/` and `logs/` directly inside each folder. You can use these
optional folders for local datasets and run logs.

## Publish large files

Use the [Arize AI organization][arize-hugging-face] on Hugging Face to share
public datasets, raw run outputs, and other experiment files.

1. Sign in to Hugging Face and open [New Dataset][new-dataset]. Select
   `arize-ai` as the owner. If it isn't listed, ask an organization admin for
   Contributor access.
2. Name the dataset `labs-<folder-name>` and select **Public**. For example,
   the calibration study uses `arize-ai/labs-decision-model-calibration`.
3. In **Files and versions**, upload the files. If an experiment needs its
   folder structure to reproduce the results, upload a ZIP that preserves it.
4. Add a [dataset card][dataset-cards] that describes the files, explains how
   to use them, and states the license for Arize's work. Credit any upstream
   datasets and check their terms before including their contents.
5. Link to the release from the folder's README. If your check downloads the
   files for verification, pin the download to the full Hugging Face commit
   SHA and check that it works without signing in.

[arize-hugging-face]: https://huggingface.co/arize-ai
[new-dataset]: https://huggingface.co/new-dataset
[dataset-cards]: https://huggingface.co/docs/hub/en/datasets-cards
