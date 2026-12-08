# Add a project

Put each experiment or benchmark in its own folder under `projects/`. Start the
folder name with a lowercase letter or digit, and use only lowercase letters,
digits, and hyphens. Keep the files you commit for the project within the 50 MB
limit.

Add a `Makefile` with a `check` target that verifies your project's outputs
without API keys or model calls. From the repository root, run the following
command with your folder name in place of `PROJECT`.

```sh
make -C projects/PROJECT check
```

The [project checks workflow](../.github/workflows/project-checks.yml) runs
this target for each changed project. It installs [uv](https://docs.astral.sh/uv/)
for Python projects. If your check needs another tool, set it up in the workflow.

Git ignores `data/` and `logs/` directly inside each project. You can use these
optional folders for local datasets and run logs.
