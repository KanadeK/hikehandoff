# Implementation Plan: HikeHandoff v0.1.0

## Architecture

- Parse strict JSON into immutable models.
- Enumerate vehicle subsets exactly (maximum 12 vehicles).
- Match distinct authorized drivers with deterministic backtracking.
- Rank plans by staged count, finish-seat slack, return-seat slack, then IDs.
- Create reports only after a full plan exists and independently replay it.

## Ordered work

1. Write failing tests for validation, selection, three no-plan classes, determinism, and replay.
2. Implement models, loader, exact search, driver matching, seating, and replay.
3. Implement CLI exit codes and deterministic JSON, Markdown, and HTML reports.
4. Add runnable success/failure examples and subprocess tests.
5. Add user/repair docs, CI, packaging, zipapp, and one-command release gate.
6. Review, repair, commit, publish `v0.1.0`, verify online, then send Gmail.

## Checkpoints

- Core: focused tests prove all feasibility classes.
- Vertical slice: feasible CLI output replays; failures create no output.
- Release: full local gate, clean history, remote CI, assets, and fresh install pass.

## Risks

| Risk | Mitigation |
|---|---|
| Search growth | Exact-search cap of 12 vehicles. |
| Seat-feasible but illegal drivers | Separate distinct-driver matching and diagnostic. |
| Partial failure artifacts | Solve and render before creating the output directory. |
| Invalid GitHub CLI login | Finish local gate, then use official auth and connected verification. |

Multi-leg and map-aware routing are explicitly out of scope.
