# HikeHandoff

[![CI](https://github.com/KanadeK/hikehandoff/actions/workflows/ci.yml/badge.svg)](https://github.com/KanadeK/hikehandoff/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)](https://www.python.org/)
[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)

HikeHandoff is an offline CLI that computes an exact, replayable vehicle-shuttle plan for a one-way hike or paddle. Give it the people, vehicles, seat counts, driver permissions, and route times you already know. It either produces concrete staging and return assignments or explains why no plan exists.

It solves the awkward self-shuttle sequence that generic route planners leave to the group:

1. stage selected vehicles at the finish with distinct authorized drivers;
2. bring those drivers back to the start in one staged vehicle;
3. move the whole group along the trail or river to the finish;
4. assign everyone to the vehicles left there and return every person and vehicle to the start.

No accounts, maps, API keys, or network calls are required. Runtime dependencies: zero.

## Quick start

Development checkout:

```console
uv sync --extra dev --locked
uv run --no-sync hikehandoff check examples/feasible.json
```

Expected result:

```text
OK Granite Traverse: 5 people; stage 2 vehicles; return with hatch.
```

Write the three deterministic reports:

```console
uv run --no-sync hikehandoff plan examples/feasible.json --output my-plan
```

Open `my-plan/plan.html`, print `my-plan/plan.md`, or consume `my-plan/plan.json`. HikeHandoff refuses to overwrite an existing output directory.

For a release download, install the wheel without network access:

```console
python -m pip install --no-deps hikehandoff-0.1.0-py3-none-any.whl
hikehandoff check feasible.json
```

Or run the single-file zipapp:

```console
python hikehandoff-0.1.0.pyz check feasible.json
```

## Input

See [examples/feasible.json](examples/feasible.json) for a copyable file.

```json
{
  "name": "Granite Traverse",
  "locations": {"start": "North Trailhead", "finish": "South Trailhead"},
  "drive_minutes_one_way": 35,
  "route_minutes": 240,
  "people": [
    {"id": "alex", "name": "Alex", "can_drive": ["van"]},
    {"id": "blair", "name": "Blair", "can_drive": ["hatch"]}
  ],
  "vehicles": [
    {"id": "van", "name": "Blue van", "seats": 5},
    {"id": "hatch", "name": "Silver hatch", "seats": 2}
  ],
  "constraints": {
    "must_stage": [],
    "never_stage": [],
    "return_vehicle": null
  }
}
```

- `can_drive` is explicit per vehicle; HikeHandoff never guesses driver eligibility.
- `seats` includes the driver.
- `must_stage` and `never_stage` constrain the initial convoy.
- `return_vehicle` pins the vehicle that takes staging drivers back to the start.
- IDs use letters, numbers, `_`, `.`, and `-`; display names can contain Unicode.
- v0.1 accepts at most 12 vehicles so exhaustive search remains bounded and exact.

The complete contract is in [docs/SPEC.md](docs/SPEC.md).

## Results and exit codes

| Exit | Meaning | Output behavior |
|---:|---|---|
| `0` | A complete plan exists | `check` prints a summary; `plan` writes all three reports |
| `1` | Input is valid but no plan exists | Prints a stable reason and repair; writes no report directory |
| `2` | JSON, reference, I/O, or output-path error | Prints a boundary error; never overwrites an existing directory |

No-plan reasons are stable machine-readable codes:

- `constraints_block_plan`
- `insufficient_finish_seats`
- `return_vehicle_too_small`
- `driver_assignment_impossible`

Run `hikehandoff check INPUT --json` to receive structured feasible or blocked output. Runnable blocked examples and their intended repairs are in [examples/README.md](examples/README.md).

## How the exact planner works

HikeHandoff enumerates every allowed staged-vehicle subset, tries every legal return vehicle, and finds a distinct authorized driver for each staged vehicle. A candidate survives only if the return vehicle seats all staging drivers and the vehicles left at the finish seat the whole group. Surviving plans are ranked deterministically by:

1. fewest staged vehicles;
2. least unused finish capacity;
3. least unused return capacity;
4. stable vehicle and driver IDs.

The chosen plan is independently replayed before it is rendered. Replay must end with every person and every vehicle at the route start. This is an exact solver within the stated single-route model, not a heuristic suggestion engine.

## Scope and safety boundary

HikeHandoff trusts the durations, capacities, permissions, and locations supplied in the JSON. It does **not** verify road access, parking legality, trail or river conditions, weather, participant ability, vehicle condition, or emergency safety. Recheck the generated plan with the group and current local information before leaving.

Multi-leg routes, live maps, transit, GPS tracking, and optimization across multiple outings are deliberately out of scope for v0.1.

## 验收与中文快速开始

HikeHandoff 用于单程徒步、漂流等活动的自助摆渡：你提供人员、车辆座位数、每个人能开的车辆和两段时间，它会精确枚举所有合法组合，给出完整调车方案；如果无解，则返回明确原因和修复方向，不会生成半成品报告。

```powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv sync --extra dev --locked
uv run --no-sync hikehandoff check examples/feasible.json
uv run --no-sync hikehandoff plan examples/feasible.json --output my-plan
```

完整发布前验收只有一条命令：

```console
uv run --no-sync python scripts/check.py
```

它会运行测试与覆盖率、lint、格式、strict 类型检查、依赖审计、wheel/sdist/zipapp 构建、示例重放、确定性比较和干净虚拟环境安装。失败后按 [docs/REPAIR.md](docs/REPAIR.md) 的对应章节处理，再运行同一条命令。

## Development

- [Specification and acceptance contract](docs/SPEC.md)
- [Scoped novelty research](docs/RESEARCH.md)
- [Failure and build repair guide](docs/REPAIR.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

The project is intentionally small: one standard-library package, one CLI, explicit boundaries, and no speculative service layer.
