# Contributing

HikeHandoff keeps a deliberately narrow single-route contract. Open an issue before widening the model or changing public JSON.

```console
uv sync --extra dev --locked
uv run --no-sync python scripts/check.py
```

Behavior changes need a failing test first. Preserve the standard-library-only runtime, deterministic output, stable exit codes, and the rule that infeasible plans create no report directory. Update the specification, examples, and changelog when a public contract changes.
