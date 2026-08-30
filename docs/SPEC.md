# Spec: HikeHandoff v0.1.0

## Objective

HikeHandoff is an offline command-line planner for groups completing one-way hikes or paddles with their own vehicles. It turns a participant list, vehicle seat counts, and explicit driving permissions into a complete, replayable shuttle plan:

1. which vehicles drive from the route start to the finish before the trip;
2. which vehicle returns those staging drivers to the start;
3. which vehicles remain at the finish while everyone completes the route; and
4. how everyone rides back to the start afterward so every person and vehicle finishes together.

The primary user is a small outdoor group currently solving this with messages or a fragile spreadsheet. HikeHandoff does not provide maps, navigation, trail conditions, driving directions, or safety advice.

## Tech Stack

- Python 3.11 or newer.
- Python standard library only at runtime.
- `uv` for locked development environments.
- pytest, coverage, Ruff, mypy, build, and pip-audit for development and release checks.
- JSON input; deterministic JSON, Markdown, and script-free HTML output.

## Commands

```console
uv sync --extra dev --locked
uv run --no-sync pytest --cov=hikehandoff --cov-branch --cov-fail-under=90
uv run --no-sync ruff format --check .
uv run --no-sync ruff check .
uv run --no-sync mypy src tests
uv run --no-sync python -m build
uv run --no-sync python scripts/check.py

uv run --no-sync hikehandoff check examples/feasible.json
uv run --no-sync hikehandoff plan examples/feasible.json --output build/demo
```

Exit codes are part of the public contract:

- `0`: a plan exists and the requested operation completed;
- `1`: the input is valid, but no shuttle plan exists;
- `2`: invalid input, command usage, or filesystem failure.

## Input Contract

The v0.1 model deliberately covers one route with two trailheads. Every person and vehicle begins at `start`; all people complete the route from `start` to `finish`; the generated shuttle returns all people and vehicles to `start` afterward.

```json
{
  "name": "Granite Traverse",
  "locations": {"start": "North Trailhead", "finish": "South Trailhead"},
  "drive_minutes_one_way": 35,
  "route_minutes": 240,
  "people": [
    {"id": "alex", "name": "Alex", "can_drive": ["van"]}
  ],
  "vehicles": [
    {"id": "van", "name": "Blue van", "seats": 5}
  ],
  "constraints": {
    "must_stage": [],
    "never_stage": [],
    "return_vehicle": null
  }
}
```

Rules:

- IDs are non-empty and unique within their collection.
- A vehicle seat count includes its driver and is at least one.
- Every `can_drive` and constraint reference names a declared vehicle.
- `must_stage` and `never_stage` are disjoint.
- At most 12 vehicles are accepted because v0.1 performs an exact exhaustive search.
- A valid plan stages at least two vehicles. One returns all staging drivers to the start; the others remain at the finish and must seat the full group after the route.
- Every staged vehicle receives a distinct authorized driver.

## Project Structure

```text
src/hikehandoff/       Runtime package and CLI
tests/                 Unit and integration tests
examples/              Runnable success and failure fixtures
docs/                  Specification, scoped research, and repair guidance
tasks/                 Implementation plan and completion checklist
scripts/check.py       One-command local release gate
.github/workflows/     CI configuration
```

## Code Style

Use immutable dataclasses for validated domain data and plain functions for search and rendering. Validate only at JSON/CLI/filesystem boundaries; internal functions receive trusted domain objects and fail loudly on programming errors.

```python
@dataclass(frozen=True, slots=True)
class Vehicle:
    id: str
    name: str
    seats: int


def solve(trip: Trip) -> Plan | Failure:
    ...
```

Names are descriptive, public functions are typed, and no abstraction is introduced for a single use.

## Testing Strategy

- Unit tests prove validation, exact vehicle selection, distinct-driver matching, deterministic tie-breaking, passenger assignment, and diagnostic classification.
- Integration tests invoke the installed-style CLI, verify exit codes, confirm blocking inputs create no output directory, and parse every produced artifact.
- A replay test independently applies the generated steps and proves every person and vehicle ends at the start.
- Release verification builds wheel and sdist, installs the wheel into a clean environment, runs the console entry point, and generates the committed example reports.
- Branch coverage must be at least 90%; no skipped tests are allowed.

## Boundaries

- Always: deterministic results, explicit assumptions, no network access at runtime, exact authorized-driver matching, tests before behavior code, tests before every commit.
- Ask first: widening beyond a single start/finish route, adding third-party runtime dependencies, publishing to a package index, or changing the public JSON contract after v0.1.0.
- Never: infer drivers, fetch routes or live conditions, claim outdoor safety, overwrite an existing output directory, write partial reports for an infeasible plan, commit secrets, or silently choose an approximate result.

## Success Criteria

1. `examples/feasible.json` produces a deterministic plan whose replay ends with all people and vehicles at the start.
2. The plan includes convoy drivers, the returning vehicle, vehicles left at the finish, post-route seating, elapsed minutes, and total vehicle-minutes.
3. Four valid-but-infeasible examples distinguish blocked constraints, insufficient finish seats, insufficient return capacity, and impossible distinct-driver assignment; each exits `1` and writes no output directory.
4. Malformed JSON and invalid references exit `2` with a concise boundary error.
5. JSON, Markdown, and script-free HTML reports are produced from the same plan.
6. The documented release gate passes tests, coverage, format, lint, strict typing, dependency audit, package build, clean installation, example behavior, and deterministic artifacts.
7. Git history and contributors contain only the intended author; GitHub `main` and tag CI pass; annotated `v0.1.0` has a non-draft, non-prerelease Release with wheel, sdist, zipapp, example bundle, and checksums.
8. A fresh environment installs the published wheel and generates a verified example plan before Gmail notification is sent.

## Open Questions

None block v0.1. The user delegated product, repository, license, and release decisions; the working choices are `KanadeK/hikehandoff`, MIT, English primary documentation with a Chinese quick start, and GitHub Release distribution without PyPI publication.
