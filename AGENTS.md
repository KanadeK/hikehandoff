# HikeHandoff contributor rules

## Stack and commands

- Python 3.11+, standard-library runtime, `uv` development environment.
- Full gate: `uv run --no-sync python scripts/check.py`.
- Focused tests: `uv run --no-sync pytest tests/test_solver.py -q`.
- Format/lint/type: `uv run --no-sync ruff format .`, `uv run --no-sync ruff check .`, `uv run --no-sync mypy src tests`.

## Conventions

- Keep validated domain values immutable.
- Use plain functions and dataclasses; add no abstraction for one call site.
- Deterministic ordering is a public behavior.
- Validate JSON, CLI, and filesystem boundaries; trust internal models.
- Never create an output directory until a complete feasible plan exists.
- Never infer route conditions, permissions, or drivers.

## Boundaries

- Do not add runtime dependencies for v0.1.
- Do not widen the single-route/two-location model without changing the spec first.
- Do not overwrite output directories or suppress exceptions.
- Do not claim the plan establishes outdoor, road, parking, or participant safety.
