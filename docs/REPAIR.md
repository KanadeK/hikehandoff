# Repair guide

Start with the exit code. HikeHandoff reserves `1` for a valid trip with no complete plan and `2` for input or filesystem errors.

## `constraints_block_plan`

At least one explicit constraint excludes every complete plan.

1. Remove vehicle IDs from `never_stage` that may be needed at the finish.
2. Remove unnecessary IDs from `must_stage`.
3. Set `return_vehicle` to `null` unless one particular vehicle is mandatory.
4. Run `hikehandoff check INPUT --json` again.

## `insufficient_finish_seats`

One staged vehicle returns to the start before the route begins, so the vehicles left at the finish must seat the entire group.

- Add a higher-capacity vehicle.
- Allow another suitable vehicle to stage.
- Reduce the group size.

## `return_vehicle_too_small`

The return vehicle must carry every driver who moved a vehicle to the finish.

- Use a return vehicle with at least as many seats as staged vehicles.
- Remove unnecessary entries from `must_stage`.
- Add a larger vehicle and authorize a driver for it.

## `driver_assignment_impossible`

Every staged vehicle needs a different explicitly authorized driver. One person cannot drive two vehicles in the same convoy.

- Add the vehicle ID to the correct participant's `can_drive` list.
- Add another qualified participant.
- Change the vehicle set or staging constraints.

Never list a driving permission that the participant does not actually have.

## Exit `2`: invalid input

Read the field path in the error literally. Common fixes:

- keep exactly the documented object keys;
- use unique IDs containing only letters, numbers, `_`, `.`, or `-`;
- make every `can_drive` and constraint ID reference an existing vehicle;
- make durations and seats positive integers;
- keep `locations.start` and `locations.finish` different;
- use no more than 12 vehicles.

Check malformed JSON before solving:

```console
python -m json.tool trip.json
hikehandoff check trip.json
```

## Output path already exists

HikeHandoff never merges with or overwrites a report directory. Choose a new directory:

```console
hikehandoff plan trip.json --output trip-plan-2
```

If the old directory is disposable, remove it yourself only after checking its exact path.

## `uv` cache initialization fails on Windows

Use a repository-local cache for this shell:

```powershell
New-Item -ItemType Directory -Force .uv-cache | Out-Null
$env:UV_CACHE_DIR = (Resolve-Path .uv-cache).Path
uv sync --extra dev --locked
```

## Release gate fails

Run the failing command alone, repair that failure, then rerun the canonical gate:

```console
uv run --no-sync python scripts/check.py
```

The gate removes and rebuilds only the ignored `build/`, `dist/`, `release/`, and `.test-tmp/` directories. Its final line must be:

```text
PASS HikeHandoff 0.1.0 release gate
```

If dependency audit fails because the vulnerability service is unreachable, restore network access and rerun. Do not reinterpret a network failure as a clean audit.

## Release artifact does not run

Verify the downloaded checksum, then install the wheel in a fresh environment:

```console
python -m venv verify-env
verify-env/Scripts/python -m pip install --no-deps hikehandoff-0.1.0-py3-none-any.whl
verify-env/Scripts/hikehandoff version
verify-env/Scripts/hikehandoff check feasible.json
```

On Linux or macOS use `verify-env/bin/python` and `verify-env/bin/hikehandoff`.
