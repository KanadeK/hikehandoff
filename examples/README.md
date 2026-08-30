# Runnable examples

Run these commands from the repository root after `uv sync --extra dev --locked`.

| File | Exit | Stable result | Repair direction |
|---|---:|---|---|
| `feasible.json` | `0` | two-car plan; `hatch` returns drivers | none |
| `blocked-insufficient-finish-seats.json` | `1` | `insufficient_finish_seats` | add finish capacity, stage another suitable vehicle, or reduce group size |
| `blocked-return-vehicle-too-small.json` | `1` | `return_vehicle_too_small` | use a larger return vehicle or require fewer staged vehicles |
| `blocked-driver-assignment.json` | `1` | `driver_assignment_impossible` | add a distinct authorized driver or change the vehicle set |
| `blocked-constraints.json` | `1` | `constraints_block_plan` | relax `must_stage`, `never_stage`, or `return_vehicle` |

Human-readable success:

```console
uv run --no-sync hikehandoff check examples/feasible.json
```

Machine-readable failure:

```console
uv run --no-sync hikehandoff check examples/blocked-driver-assignment.json --json
```

The committed files under `generated/` come from `feasible.json`. The release gate regenerates them in a temporary directory and requires byte-for-byte equality.
