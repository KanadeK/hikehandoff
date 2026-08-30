from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from html import escape
from itertools import combinations
from pathlib import Path
from typing import cast

__version__ = "0.1.0"


class InputError(ValueError):
    """Raised when JSON input does not satisfy the public contract."""


@dataclass(frozen=True, slots=True)
class Person:
    id: str
    name: str
    can_drive: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Vehicle:
    id: str
    name: str
    seats: int


@dataclass(frozen=True, slots=True)
class Constraints:
    must_stage: frozenset[str]
    never_stage: frozenset[str]
    return_vehicle: str | None


@dataclass(frozen=True, slots=True)
class Trip:
    name: str
    start: str
    finish: str
    drive_minutes_one_way: int
    route_minutes: int
    people: tuple[Person, ...]
    vehicles: tuple[Vehicle, ...]
    constraints: Constraints


@dataclass(frozen=True, slots=True)
class DriverAssignment:
    vehicle_id: str
    driver_id: str


@dataclass(frozen=True, slots=True)
class RideAssignment:
    vehicle_id: str
    person_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Metrics:
    staged_vehicle_count: int
    finish_seat_capacity: int
    finish_seat_slack: int
    elapsed_minutes: int
    vehicle_drive_minutes: int


@dataclass(frozen=True, slots=True)
class Plan:
    trip_name: str
    start: str
    finish: str
    staged_vehicle_ids: tuple[str, ...]
    return_vehicle_id: str
    finish_vehicle_ids: tuple[str, ...]
    drivers: tuple[DriverAssignment, ...]
    return_rider_ids: tuple[str, ...]
    post_route_rides: tuple[RideAssignment, ...]
    metrics: Metrics


class FailureCode(StrEnum):
    CONSTRAINTS_BLOCK_PLAN = "constraints_block_plan"
    INSUFFICIENT_FINISH_SEATS = "insufficient_finish_seats"
    RETURN_VEHICLE_TOO_SMALL = "return_vehicle_too_small"
    DRIVER_ASSIGNMENT_IMPOSSIBLE = "driver_assignment_impossible"


@dataclass(frozen=True, slots=True)
class Failure:
    code: FailureCode
    message: str
    repair: str


@dataclass(frozen=True, slots=True)
class ReplayState:
    people_at_start: frozenset[str]
    people_at_finish: frozenset[str]
    vehicles_at_start: frozenset[str]
    vehicles_at_finish: frozenset[str]


def _object(value: object, path: str) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise InputError(f"{path} must be an object")
    return cast(dict[str, object], value)


def _array(value: object, path: str) -> list[object]:
    if not isinstance(value, list):
        raise InputError(f"{path} must be an array")
    return cast(list[object], value)


def _exact_keys(value: dict[str, object], expected: set[str], path: str) -> None:
    missing = sorted(expected - value.keys())
    extra = sorted(value.keys() - expected)
    if missing:
        raise InputError(f"{path} is missing key(s): {', '.join(missing)}")
    if extra:
        raise InputError(f"{path} has unknown key(s): {', '.join(extra)}")


def _text(value: object, path: str, *, identifier: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{path} must be a non-empty string")
    if identifier and value != value.strip():
        raise InputError(f"{path} must not start or end with whitespace")
    if identifier and any(
        not (character.isascii() and (character.isalnum() or character in "_.-"))
        for character in value
    ):
        raise InputError(f"{path} must contain only letters, numbers, '_', '.', or '-'")
    return value


def _positive_int(value: object, path: str) -> int:
    if type(value) is not int or value <= 0:
        raise InputError(f"{path} must be a positive integer")
    return value


def _id_list(value: object, path: str) -> tuple[str, ...]:
    items = tuple(
        _text(item, f"{path}[{index}]", identifier=True)
        for index, item in enumerate(_array(value, path))
    )
    duplicate = next((item for item in items if items.count(item) > 1), None)
    if duplicate is not None:
        raise InputError(f"{path} contains duplicate id '{duplicate}'")
    return tuple(sorted(items))


def load_trip_data(data: object) -> Trip:
    root = _object(data, "root")
    _exact_keys(
        root,
        {
            "name",
            "locations",
            "drive_minutes_one_way",
            "route_minutes",
            "people",
            "vehicles",
            "constraints",
        },
        "root",
    )

    locations = _object(root["locations"], "locations")
    _exact_keys(locations, {"start", "finish"}, "locations")
    start = _text(locations["start"], "locations.start")
    finish = _text(locations["finish"], "locations.finish")
    if start == finish:
        raise InputError("locations.start and locations.finish must differ")

    vehicle_items = _array(root["vehicles"], "vehicles")
    if not vehicle_items:
        raise InputError("vehicles must contain at least one vehicle")
    if len(vehicle_items) > 12:
        raise InputError("vehicles supports at most 12 vehicles in v0.1")

    vehicles: list[Vehicle] = []
    for index, item in enumerate(vehicle_items):
        path = f"vehicles[{index}]"
        raw = _object(item, path)
        _exact_keys(raw, {"id", "name", "seats"}, path)
        vehicle_id = _text(raw["id"], f"{path}.id", identifier=True)
        if any(vehicle.id == vehicle_id for vehicle in vehicles):
            raise InputError(f"duplicate vehicles id '{vehicle_id}'")
        vehicles.append(
            Vehicle(
                id=vehicle_id,
                name=_text(raw["name"], f"{path}.name"),
                seats=_positive_int(raw["seats"], f"{path}.seats"),
            )
        )
    vehicles.sort(key=lambda vehicle: vehicle.id)
    vehicle_ids = frozenset(vehicle.id for vehicle in vehicles)

    people_items = _array(root["people"], "people")
    if not people_items:
        raise InputError("people must contain at least one person")
    people: list[Person] = []
    for index, item in enumerate(people_items):
        path = f"people[{index}]"
        raw = _object(item, path)
        _exact_keys(raw, {"id", "name", "can_drive"}, path)
        person_id = _text(raw["id"], f"{path}.id", identifier=True)
        if any(person.id == person_id for person in people):
            raise InputError(f"duplicate people id '{person_id}'")
        can_drive = _id_list(raw["can_drive"], f"{path}.can_drive")
        unknown = next(
            (vehicle_id for vehicle_id in can_drive if vehicle_id not in vehicle_ids), None
        )
        if unknown is not None:
            raise InputError(f"{path}.can_drive references unknown vehicle '{unknown}'")
        people.append(
            Person(
                id=person_id,
                name=_text(raw["name"], f"{path}.name"),
                can_drive=can_drive,
            )
        )
    people.sort(key=lambda person: person.id)

    raw_constraints = _object(root["constraints"], "constraints")
    _exact_keys(
        raw_constraints,
        {"must_stage", "never_stage", "return_vehicle"},
        "constraints",
    )
    must_stage = frozenset(_id_list(raw_constraints["must_stage"], "constraints.must_stage"))
    never_stage = frozenset(_id_list(raw_constraints["never_stage"], "constraints.never_stage"))
    for field, values in (("must_stage", must_stage), ("never_stage", never_stage)):
        unknown = next(
            (vehicle_id for vehicle_id in sorted(values) if vehicle_id not in vehicle_ids), None
        )
        if unknown is not None:
            raise InputError(f"constraints.{field} references unknown vehicle '{unknown}'")
    overlap = sorted(must_stage & never_stage)
    if overlap:
        raise InputError(f"vehicle '{overlap[0]}' is in both must_stage and never_stage")

    raw_return = raw_constraints["return_vehicle"]
    return_vehicle = (
        None
        if raw_return is None
        else _text(raw_return, "constraints.return_vehicle", identifier=True)
    )
    if return_vehicle is not None and return_vehicle not in vehicle_ids:
        raise InputError(
            f"constraints.return_vehicle references unknown vehicle '{return_vehicle}'"
        )
    if return_vehicle in never_stage:
        raise InputError("constraints.return_vehicle cannot also be in never_stage")

    return Trip(
        name=_text(root["name"], "name"),
        start=start,
        finish=finish,
        drive_minutes_one_way=_positive_int(root["drive_minutes_one_way"], "drive_minutes_one_way"),
        route_minutes=_positive_int(root["route_minutes"], "route_minutes"),
        people=tuple(people),
        vehicles=tuple(vehicles),
        constraints=Constraints(must_stage, never_stage, return_vehicle),
    )


def load_trip(path: Path) -> Trip:
    try:
        data: object = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise InputError(
            f"invalid JSON at line {error.lineno}, column {error.colno}: {error.msg}"
        ) from error
    return load_trip_data(data)


def _assign_drivers(
    trip: Trip, vehicle_ids: tuple[str, ...]
) -> tuple[DriverAssignment, ...] | None:
    eligible = {
        vehicle_id: tuple(person.id for person in trip.people if vehicle_id in person.can_drive)
        for vehicle_id in vehicle_ids
    }
    if any(not drivers for drivers in eligible.values()):
        return None
    ordered = tuple(
        sorted(vehicle_ids, key=lambda vehicle_id: (len(eligible[vehicle_id]), vehicle_id))
    )
    chosen: dict[str, str] = {}

    def search(index: int, used: frozenset[str]) -> bool:
        if index == len(ordered):
            return True
        vehicle_id = ordered[index]
        for person_id in eligible[vehicle_id]:
            if person_id not in used:
                chosen[vehicle_id] = person_id
                if search(index + 1, used | {person_id}):
                    return True
                del chosen[vehicle_id]
        return False

    if not search(0, frozenset()):
        return None
    return tuple(DriverAssignment(vehicle_id, chosen[vehicle_id]) for vehicle_id in sorted(chosen))


def _assign_post_route_rides(
    trip: Trip,
    finish_vehicles: tuple[Vehicle, ...],
    drivers: tuple[DriverAssignment, ...],
) -> tuple[RideAssignment, ...]:
    driver_by_vehicle = {assignment.vehicle_id: assignment.driver_id for assignment in drivers}
    finish_driver_ids = {driver_by_vehicle[vehicle.id] for vehicle in finish_vehicles}
    waiting = [person.id for person in trip.people if person.id not in finish_driver_ids]
    rides: list[RideAssignment] = []
    cursor = 0
    for vehicle in finish_vehicles:
        occupants = [driver_by_vehicle[vehicle.id]]
        available = vehicle.seats - 1
        occupants.extend(waiting[cursor : cursor + available])
        cursor += available
        rides.append(RideAssignment(vehicle.id, tuple(sorted(occupants))))
    if cursor < len(waiting):
        raise AssertionError("solver passed an insufficient finish capacity to seating")
    return tuple(rides)


def solve(trip: Trip) -> Plan | Failure:
    allowed = tuple(
        vehicle for vehicle in trip.vehicles if vehicle.id not in trip.constraints.never_stage
    )
    if len(allowed) < 2 or not trip.constraints.must_stage.issubset(
        vehicle.id for vehicle in allowed
    ):
        return Failure(
            FailureCode.CONSTRAINTS_BLOCK_PLAN,
            "Stage constraints leave fewer than two usable convoy vehicles.",
            "Allow another vehicle to stage or remove a conflicting must_stage/never_stage rule.",
        )

    people_count = len(trip.people)
    saw_subset = False
    finish_possible = False
    return_possible = False
    driver_possible = False
    ranked: list[tuple[tuple[object, ...], Plan]] = []

    for size in range(2, len(allowed) + 1):
        for subset in combinations(allowed, size):
            subset_ids = tuple(vehicle.id for vehicle in subset)
            if not trip.constraints.must_stage.issubset(subset_ids):
                continue
            if trip.constraints.return_vehicle is not None:
                return_choices = tuple(
                    vehicle for vehicle in subset if vehicle.id == trip.constraints.return_vehicle
                )
            else:
                return_choices = subset
            if not return_choices:
                continue
            saw_subset = True
            for return_vehicle in return_choices:
                finish_vehicles = tuple(vehicle for vehicle in subset if vehicle != return_vehicle)
                finish_capacity = sum(vehicle.seats for vehicle in finish_vehicles)
                if finish_capacity < people_count:
                    continue
                finish_possible = True
                if return_vehicle.seats < size:
                    continue
                return_possible = True
                drivers = _assign_drivers(trip, subset_ids)
                if drivers is None:
                    continue
                driver_possible = True
                finish_vehicle_ids = tuple(vehicle.id for vehicle in finish_vehicles)
                rides = _assign_post_route_rides(trip, finish_vehicles, drivers)
                finish_slack = finish_capacity - people_count
                plan = Plan(
                    trip_name=trip.name,
                    start=trip.start,
                    finish=trip.finish,
                    staged_vehicle_ids=subset_ids,
                    return_vehicle_id=return_vehicle.id,
                    finish_vehicle_ids=finish_vehicle_ids,
                    drivers=drivers,
                    return_rider_ids=tuple(sorted(item.driver_id for item in drivers)),
                    post_route_rides=rides,
                    metrics=Metrics(
                        staged_vehicle_count=size,
                        finish_seat_capacity=finish_capacity,
                        finish_seat_slack=finish_slack,
                        elapsed_minutes=trip.route_minutes + 3 * trip.drive_minutes_one_way,
                        vehicle_drive_minutes=2 * size * trip.drive_minutes_one_way,
                    ),
                )
                score: tuple[object, ...] = (
                    size,
                    finish_slack,
                    return_vehicle.seats - size,
                    subset_ids,
                    return_vehicle.id,
                    tuple((item.vehicle_id, item.driver_id) for item in drivers),
                )
                ranked.append((score, plan))

    if ranked:
        plan = min(ranked, key=lambda item: item[0])[1]
        final_state = replay(trip, plan)
        expected_state = ReplayState(
            people_at_start=frozenset(person.id for person in trip.people),
            people_at_finish=frozenset(),
            vehicles_at_start=frozenset(vehicle.id for vehicle in trip.vehicles),
            vehicles_at_finish=frozenset(),
        )
        if final_state != expected_state:
            raise AssertionError("replay did not return every person and vehicle to the start")
        return plan
    if not saw_subset:
        return Failure(
            FailureCode.CONSTRAINTS_BLOCK_PLAN,
            "No vehicle subset satisfies the stage and fixed-return constraints.",
            "Relax must_stage, never_stage, or the fixed return_vehicle constraint.",
        )
    if not finish_possible:
        return Failure(
            FailureCode.INSUFFICIENT_FINISH_SEATS,
            f"After one convoy vehicle returns, the vehicles left at the finish cannot seat all {people_count} people.",
            "Add a higher-capacity vehicle, stage another vehicle, or reduce the group size.",
        )
    if not return_possible:
        return Failure(
            FailureCode.RETURN_VEHICLE_TOO_SMALL,
            "No allowed return vehicle can seat every staging driver.",
            "Use a larger return vehicle or reduce the number of vehicles that must stage.",
        )
    if not driver_possible:
        return Failure(
            FailureCode.DRIVER_ASSIGNMENT_IMPOSSIBLE,
            "Seat constraints are feasible, but the staged vehicles cannot receive distinct authorized drivers.",
            "Add a qualified driver for the blocked vehicle or change which vehicles may stage.",
        )
    raise AssertionError("unreachable solver state")


def replay(trip: Trip, plan: Plan) -> ReplayState:
    people_start = {person.id for person in trip.people}
    people_finish: set[str] = set()
    vehicles_start = {vehicle.id for vehicle in trip.vehicles}
    vehicles_finish: set[str] = set()

    for assignment in plan.drivers:
        vehicles_start.remove(assignment.vehicle_id)
        vehicles_finish.add(assignment.vehicle_id)
        people_start.remove(assignment.driver_id)
        people_finish.add(assignment.driver_id)

    if people_finish != set(plan.return_rider_ids):
        raise ValueError("return riders do not match the staging drivers")
    vehicles_finish.remove(plan.return_vehicle_id)
    vehicles_start.add(plan.return_vehicle_id)
    people_start.update(people_finish)
    people_finish.clear()

    people_finish.update(people_start)
    people_start.clear()
    assigned_people: set[str] = set()
    for ride in plan.post_route_rides:
        vehicles_finish.remove(ride.vehicle_id)
        vehicles_start.add(ride.vehicle_id)
        for person_id in ride.person_ids:
            if person_id in assigned_people:
                raise ValueError(f"person '{person_id}' has multiple post-route seats")
            people_finish.remove(person_id)
            people_start.add(person_id)
            assigned_people.add(person_id)

    return ReplayState(
        people_at_start=frozenset(people_start),
        people_at_finish=frozenset(people_finish),
        vehicles_at_start=frozenset(vehicles_start),
        vehicles_at_finish=frozenset(vehicles_finish),
    )


def plan_to_dict(trip: Trip, plan: Plan) -> dict[str, object]:
    vehicle_names = {vehicle.id: vehicle.name for vehicle in trip.vehicles}
    person_names = {person.id: person.name for person in trip.people}
    return {
        "schema_version": 1,
        "status": "feasible",
        "trip": {
            "name": plan.trip_name,
            "start": plan.start,
            "finish": plan.finish,
        },
        "metrics": {
            "staged_vehicle_count": plan.metrics.staged_vehicle_count,
            "finish_seat_capacity": plan.metrics.finish_seat_capacity,
            "finish_seat_slack": plan.metrics.finish_seat_slack,
            "elapsed_minutes": plan.metrics.elapsed_minutes,
            "vehicle_drive_minutes": plan.metrics.vehicle_drive_minutes,
        },
        "steps": [
            {
                "kind": "stage_convoy",
                "from": plan.start,
                "to": plan.finish,
                "vehicles": [
                    {
                        "id": item.vehicle_id,
                        "name": vehicle_names[item.vehicle_id],
                        "driver_id": item.driver_id,
                        "driver_name": person_names[item.driver_id],
                    }
                    for item in plan.drivers
                ],
            },
            {
                "kind": "return_drivers",
                "from": plan.finish,
                "to": plan.start,
                "vehicle_id": plan.return_vehicle_id,
                "vehicle_name": vehicle_names[plan.return_vehicle_id],
                "rider_ids": list(plan.return_rider_ids),
            },
            {
                "kind": "complete_route",
                "from": plan.start,
                "to": plan.finish,
                "people": len(trip.people),
                "duration_minutes": trip.route_minutes,
            },
            {
                "kind": "return_group",
                "from": plan.finish,
                "to": plan.start,
                "rides": [
                    {
                        "vehicle_id": ride.vehicle_id,
                        "vehicle_name": vehicle_names[ride.vehicle_id],
                        "person_ids": list(ride.person_ids),
                    }
                    for ride in plan.post_route_rides
                ],
            },
        ],
        "final_state": {
            "all_people_at": plan.start,
            "all_vehicles_at": plan.start,
        },
        "limitations": [
            "Uses only the durations, capacities, and permissions supplied in the input.",
            "Does not verify roads, parking, route conditions, weather, or participant safety.",
        ],
    }


def failure_to_dict(failure: Failure) -> dict[str, object]:
    return {
        "schema_version": 1,
        "status": "infeasible",
        "code": failure.code.value,
        "message": failure.message,
        "repair": failure.repair,
    }


def render_json(trip: Trip, plan: Plan) -> str:
    return json.dumps(plan_to_dict(trip, plan), ensure_ascii=False, indent=2) + "\n"


def render_markdown(trip: Trip, plan: Plan) -> str:
    vehicle_names = {vehicle.id: vehicle.name for vehicle in trip.vehicles}
    person_names = {person.id: person.name for person in trip.people}
    lines = [
        f"# {plan.trip_name} shuttle plan",
        "",
        f"**Result:** feasible · {len(trip.people)} people · {plan.metrics.staged_vehicle_count} staged vehicles",
        "",
        "## 1. Stage the vehicles",
        "",
        f"Drive from **{plan.start}** to **{plan.finish}**:",
        "",
    ]
    for item in plan.drivers:
        lines.append(f"- {vehicle_names[item.vehicle_id]} — {person_names[item.driver_id]} drives")
    lines.extend(
        [
            "",
            "## 2. Return the staging drivers",
            "",
            f"Everyone above rides in **{vehicle_names[plan.return_vehicle_id]}** back to **{plan.start}**.",
            f"Leave {', '.join(vehicle_names[item] for item in plan.finish_vehicle_ids)} at **{plan.finish}**.",
            "",
            "## 3. Complete the route",
            "",
            f"All {len(trip.people)} people travel from **{plan.start}** to **{plan.finish}** ({trip.route_minutes} minutes supplied).",
            "",
            "## 4. Return the group",
            "",
        ]
    )
    for ride in plan.post_route_rides:
        names = ", ".join(person_names[person_id] for person_id in ride.person_ids)
        lines.append(f"- {vehicle_names[ride.vehicle_id]}: {names}")
    lines.extend(
        [
            "",
            "## Proof metrics",
            "",
            f"- Finish capacity: {plan.metrics.finish_seat_capacity} seats ({plan.metrics.finish_seat_slack} spare)",
            f"- Elapsed plan time: {plan.metrics.elapsed_minutes} minutes",
            f"- Vehicle-driving load: {plan.metrics.vehicle_drive_minutes} vehicle-minutes",
            "- Final state: every person and every vehicle is back at the route start.",
            "",
            "> This plan does not verify roads, parking, route conditions, weather, or participant safety.",
            "",
        ]
    )
    return "\n".join(lines)


def render_html(trip: Trip, plan: Plan) -> str:
    vehicle_names = {vehicle.id: vehicle.name for vehicle in trip.vehicles}
    person_names = {person.id: person.name for person in trip.people}
    convoy = "".join(
        f"<li><strong>{escape(vehicle_names[item.vehicle_id])}</strong><span>{escape(person_names[item.driver_id])} drives</span></li>"
        for item in plan.drivers
    )
    rides = "".join(
        f"<li><strong>{escape(vehicle_names[ride.vehicle_id])}</strong><span>{escape(', '.join(person_names[item] for item in ride.person_ids))}</span></li>"
        for ride in plan.post_route_rides
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(plan.trip_name)} shuttle plan</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:900px;margin:auto;padding:32px;color:#18312b;background:#f4f1e8}}h1{{font-size:clamp(2rem,6vw,4rem);line-height:1}}.summary{{background:#18312b;color:white;padding:20px;border-radius:14px}}.steps{{display:grid;gap:16px;margin:28px 0}}section{{background:white;border-left:8px solid #e98243;padding:20px;border-radius:10px}}h2{{margin-top:0}}ul{{padding-left:20px}}li span{{display:block;color:#52645f}}.metrics{{display:flex;gap:12px;flex-wrap:wrap}}.metric{{background:#dce8df;padding:10px 14px;border-radius:999px}}footer{{border-top:1px solid #aebdb5;padding-top:16px;color:#52645f}}</style></head>
<body><header><p>HIKEHANDOFF / VERIFIED PLAN</p><h1>{escape(plan.trip_name)}</h1><div class="summary">{len(trip.people)} people · {plan.metrics.staged_vehicle_count} staged vehicles · {plan.metrics.finish_seat_slack} spare finish seats</div></header>
<main class="steps"><section><h2>1 · Stage vehicles</h2><p>{escape(plan.start)} → {escape(plan.finish)}</p><ul>{convoy}</ul></section>
<section><h2>2 · Return drivers</h2><p>All staging drivers ride in <strong>{escape(vehicle_names[plan.return_vehicle_id])}</strong> back to {escape(plan.start)}.</p></section>
<section><h2>3 · Complete route</h2><p>All {len(trip.people)} people travel to {escape(plan.finish)} in the supplied {trip.route_minutes}-minute route window.</p></section>
<section><h2>4 · Return group</h2><p>{escape(plan.finish)} → {escape(plan.start)}</p><ul>{rides}</ul></section></main>
<div class="metrics"><span class="metric">{plan.metrics.elapsed_minutes} elapsed minutes</span><span class="metric">{plan.metrics.vehicle_drive_minutes} vehicle-minutes</span><span class="metric">all people + vehicles return to start</span></div>
<footer><p>Uses supplied durations, capacities, and permissions only. It does not verify roads, parking, route conditions, weather, or participant safety.</p></footer></body></html>
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hikehandoff", description="Plan a one-way outdoor vehicle shuttle."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    check = subparsers.add_parser("check", help="check feasibility without writing files")
    check.add_argument("input")
    check.add_argument("--json", action="store_true", dest="as_json")
    plan = subparsers.add_parser("plan", help="write JSON, Markdown, and HTML reports")
    plan.add_argument("input")
    plan.add_argument("--output", required=True)
    subparsers.add_parser("version", help="print the installed version")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    command = cast(str, args.command)
    if command == "version":
        print(f"hikehandoff {__version__}")
        return 0

    try:
        trip = load_trip(Path(cast(str, args.input)))
        result = solve(trip)
        if isinstance(result, Failure):
            if bool(getattr(args, "as_json", False)):
                print(json.dumps(failure_to_dict(result), ensure_ascii=False, indent=2))
            else:
                print(
                    f"BLOCKED [{result.code.value}]: {result.message}\nREPAIR: {result.repair}",
                    file=sys.stderr,
                )
            return 1
        if command == "check":
            if bool(getattr(args, "as_json", False)):
                print(render_json(trip, result), end="")
            else:
                print(
                    f"OK {trip.name}: {len(trip.people)} people; "
                    f"stage {result.metrics.staged_vehicle_count} vehicles; "
                    f"return with {result.return_vehicle_id}."
                )
            return 0

        output = Path(cast(str, args.output))
        if output.exists():
            raise FileExistsError(f"output path already exists: {output}")
        json_report = render_json(trip, result)
        markdown_report = render_markdown(trip, result)
        html_report = render_html(trip, result)
        output.mkdir(parents=True)
        (output / "plan.json").write_text(json_report, encoding="utf-8", newline="\n")
        (output / "plan.md").write_text(markdown_report, encoding="utf-8", newline="\n")
        (output / "plan.html").write_text(html_report, encoding="utf-8", newline="\n")
        print(f"WROTE {output}: plan.json, plan.md, plan.html")
        return 0
    except (InputError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


__all__ = [
    "Failure",
    "FailureCode",
    "InputError",
    "Plan",
    "ReplayState",
    "Trip",
    "__version__",
    "failure_to_dict",
    "load_trip",
    "load_trip_data",
    "main",
    "plan_to_dict",
    "render_html",
    "render_json",
    "render_markdown",
    "replay",
    "solve",
]
