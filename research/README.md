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
