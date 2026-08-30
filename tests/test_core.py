from __future__ import annotations

import json
import subprocess
import sys
import zipapp
from collections.abc import Callable
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

import hikehandoff
from hikehandoff import (
    Failure,
    FailureCode,
    InputError,
    Plan,
    ReplayState,
    load_trip_data,
    main,
    render_html,
    replay,
    solve,
)


def feasible_data() -> dict[str, Any]:
    return {
        "name": "Granite Traverse",
        "locations": {"start": "North Trailhead", "finish": "South Trailhead"},
        "drive_minutes_one_way": 35,
        "route_minutes": 240,
        "people": [
            {"id": "alex", "name": "Alex", "can_drive": ["van"]},
            {"id": "blair", "name": "Blair", "can_drive": ["hatch"]},
            {"id": "casey", "name": "Casey", "can_drive": []},
            {"id": "devon", "name": "Devon", "can_drive": []},
            {"id": "erin", "name": "Erin", "can_drive": []},
        ],
        "vehicles": [
            {"id": "van", "name": "Blue van", "seats": 5},
            {"id": "hatch", "name": "Silver hatch", "seats": 2},
        ],
        "constraints": {
            "must_stage": [],
            "never_stage": [],
            "return_vehicle": None,
        },
    }


def solve_plan(data: dict[str, Any]) -> Plan:
    result = solve(load_trip_data(data))
    assert isinstance(result, Plan)
    return result


def test_loader_builds_sorted_immutable_domain_objects() -> None:
    data = feasible_data()
    data["people"].reverse()
    data["vehicles"].reverse()

    trip = load_trip_data(data)

    assert tuple(person.id for person in trip.people) == (
        "alex",
        "blair",
        "casey",
        "devon",
        "erin",
    )
    assert tuple(vehicle.id for vehicle in trip.vehicles) == ("hatch", "van")
    with pytest.raises(AttributeError):
        trip.name = "changed"  # type: ignore[misc]


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (
            lambda data: data["people"].append(
                {"id": "alex", "name": "Other Alex", "can_drive": []}
            ),
            "duplicate people id 'alex'",
        ),
        (
            lambda data: data["people"][0]["can_drive"].append("ghost"),
            "unknown vehicle 'ghost'",
        ),
        (lambda data: data.__delitem__("name"), r"missing key\(s\): name"),
        (lambda data: data.__setitem__("extra", True), r"unknown key\(s\): extra"),
        (lambda data: data.__setitem__("name", " "), "name must be a non-empty string"),
        (
            lambda data: data.__setitem__("route_minutes", 0),
            "route_minutes must be a positive integer",
        ),
        (lambda data: data.__setitem__("people", "wrong"), "people must be an array"),
        (
            lambda data: data["people"][0].__setitem__("id", " alex"),
            "must not start or end with whitespace",
        ),
        (
            lambda data: data["people"][0].__setitem__("id", "alex smith"),
            "must contain only letters, numbers, '_', '.', or '-'",
        ),
        (
            lambda data: data["people"][0].__setitem__("can_drive", ["van", "van"]),
            "contains duplicate id 'van'",
        ),
        (
            lambda data: data["locations"].__setitem__("finish", "North Trailhead"),
            "locations.start and locations.finish must differ",
        ),
        (
            lambda data: data.__setitem__("vehicles", []),
            "vehicles must contain at least one vehicle",
        ),
        (
            lambda data: data.__setitem__("people", []),
            "people must contain at least one person",
        ),
    ],
)
def test_loader_rejects_invalid_references_and_duplicates(
    mutate: Callable[[dict[str, Any]], None], message: str
) -> None:
    data = feasible_data()
    mutate(data)

    with pytest.raises(InputError, match=message):
        load_trip_data(data)


def test_loader_requires_a_root_object() -> None:
    with pytest.raises(InputError, match="root must be an object"):
        load_trip_data([])


def test_loader_rejects_conflicting_stage_constraints() -> None:
    data = feasible_data()
    data["constraints"]["must_stage"].append("van")
    data["constraints"]["never_stage"].append("van")

    with pytest.raises(InputError, match="both must_stage and never_stage"):
        load_trip_data(data)


def test_loader_rejects_more_than_twelve_vehicles() -> None:
    data = feasible_data()
    data["vehicles"] = [
        {"id": f"car-{index:02d}", "name": f"Car {index}", "seats": 2} for index in range(13)
    ]
    data["people"] = [{"id": "alex", "name": "Alex", "can_drive": []}]

    with pytest.raises(InputError, match="at most 12 vehicles"):
        load_trip_data(data)


def test_solver_selects_minimum_convoy_and_distinct_drivers() -> None:
    plan = solve_plan(feasible_data())

    assert plan.staged_vehicle_ids == ("hatch", "van")
    assert plan.return_vehicle_id == "hatch"
    assert plan.finish_vehicle_ids == ("van",)
    assert {(item.vehicle_id, item.driver_id) for item in plan.drivers} == {
        ("hatch", "blair"),
        ("van", "alex"),
    }
    assert plan.return_rider_ids == ("alex", "blair")
    assert plan.post_route_rides[0].vehicle_id == "van"
    assert plan.post_route_rides[0].person_ids == (
        "alex",
        "blair",
        "casey",
        "devon",
        "erin",
    )
    assert plan.metrics.elapsed_minutes == 345
    assert plan.metrics.vehicle_drive_minutes == 140


def test_solver_is_independent_of_input_order() -> None:
    original = feasible_data()
    reversed_data = deepcopy(original)
    reversed_data["people"].reverse()
    reversed_data["vehicles"].reverse()

    assert solve_plan(original) == solve_plan(reversed_data)


def test_solver_reports_insufficient_finish_seats() -> None:
    data = feasible_data()
    data["vehicles"] = [
        {"id": "hatch", "name": "Hatch", "seats": 2},
        {"id": "suv", "name": "SUV", "seats": 3},
    ]
    data["people"] = [
        {"id": "alex", "name": "Alex", "can_drive": ["hatch"]},
        {"id": "blair", "name": "Blair", "can_drive": ["suv"]},
        {"id": "casey", "name": "Casey", "can_drive": []},
        {"id": "devon", "name": "Devon", "can_drive": []},
        {"id": "erin", "name": "Erin", "can_drive": []},
    ]

    result = solve(load_trip_data(data))

    assert isinstance(result, Failure)
    assert result.code is FailureCode.INSUFFICIENT_FINISH_SEATS


def test_solver_reports_return_vehicle_too_small() -> None:
    data = feasible_data()
    data["people"] = [
        {"id": "alex", "name": "Alex", "can_drive": ["a"]},
        {"id": "blair", "name": "Blair", "can_drive": ["b"]},
        {"id": "casey", "name": "Casey", "can_drive": ["c"]},
    ]
    data["vehicles"] = [
        {"id": "a", "name": "A", "seats": 2},
        {"id": "b", "name": "B", "seats": 2},
        {"id": "c", "name": "C", "seats": 2},
    ]
    data["constraints"] = {
        "must_stage": ["a", "b", "c"],
        "never_stage": [],
        "return_vehicle": None,
    }

    result = solve(load_trip_data(data))

    assert isinstance(result, Failure)
    assert result.code is FailureCode.RETURN_VEHICLE_TOO_SMALL


def test_solver_reports_impossible_distinct_driver_assignment() -> None:
    data = feasible_data()
    data["people"] = [
        {"id": "alex", "name": "Alex", "can_drive": ["hatch", "van"]},
        {"id": "blair", "name": "Blair", "can_drive": []},
        {"id": "casey", "name": "Casey", "can_drive": []},
    ]
    data["vehicles"] = [
        {"id": "hatch", "name": "Hatch", "seats": 2},
        {"id": "van", "name": "Van", "seats": 3},
    ]

    result = solve(load_trip_data(data))

    assert isinstance(result, Failure)
    assert result.code is FailureCode.DRIVER_ASSIGNMENT_IMPOSSIBLE


def test_solver_reports_constraints_that_block_every_convoy() -> None:
    data = feasible_data()
    data["constraints"]["never_stage"] = ["hatch", "van"]

    result = solve(load_trip_data(data))

    assert isinstance(result, Failure)
    assert result.code is FailureCode.CONSTRAINTS_BLOCK_PLAN


def test_replay_proves_every_person_and_vehicle_returns_to_start() -> None:
    trip = load_trip_data(feasible_data())
    result = solve(trip)
    assert isinstance(result, Plan)

    final_state = replay(trip, result)

    assert final_state.people_at_start == frozenset(person.id for person in trip.people)
    assert final_state.vehicles_at_start == frozenset(vehicle.id for vehicle in trip.vehicles)
    assert final_state.people_at_finish == frozenset()
    assert final_state.vehicles_at_finish == frozenset()


def test_solver_rejects_a_plan_with_an_invalid_replay_terminal_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def invalid_replay(_trip: object, _plan: object) -> ReplayState:
        return ReplayState(frozenset(), frozenset(), frozenset(), frozenset())

    monkeypatch.setattr(hikehandoff, "replay", invalid_replay)

    with pytest.raises(AssertionError, match="replay did not return every person and vehicle"):
        solve(load_trip_data(feasible_data()))


def test_replay_rejects_corrupted_assignments() -> None:
    trip = load_trip_data(feasible_data())
    plan = solve(trip)
    assert isinstance(plan, Plan)

    with pytest.raises(ValueError, match="return riders do not match"):
        replay(trip, replace(plan, return_rider_ids=("alex",)))

    duplicated_ride = replace(
        plan.post_route_rides[0],
        person_ids=("alex", "alex", "blair", "casey", "devon", "erin"),
    )
    with pytest.raises(ValueError, match="multiple post-route seats"):
        replay(trip, replace(plan, post_route_rides=(duplicated_ride,)))


def test_cli_checks_and_writes_three_reproducible_reports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    input_path = tmp_path / "trip.json"
    input_path.write_text(json.dumps(feasible_data()), encoding="utf-8")

    assert main(["check", str(input_path)]) == 0
    assert "OK Granite Traverse" in capsys.readouterr().out

    assert main(["check", str(input_path), "--json"]) == 0
    check_report = json.loads(capsys.readouterr().out)
    assert check_report["status"] == "feasible"

    output = tmp_path / "reports"
    assert main(["plan", str(input_path), "--output", str(output)]) == 0
    assert "plan.json, plan.md, plan.html" in capsys.readouterr().out
    report = json.loads((output / "plan.json").read_text(encoding="utf-8"))
    assert report["final_state"]["all_people_at"] == "North Trailhead"
    assert report["final_state"]["all_vehicles_at"] == "North Trailhead"
    assert "# Granite Traverse shuttle plan" in (output / "plan.md").read_text(encoding="utf-8")
    html = (output / "plan.html").read_text(encoding="utf-8")
    assert "<!doctype html>" in html
    assert "<script" not in html

    assert main(["plan", str(input_path), "--output", str(output)]) == 2
    assert "output path already exists" in capsys.readouterr().err


def test_cli_reports_infeasibility_without_creating_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = feasible_data()
    data["vehicles"] = [
        {"id": "hatch", "name": "Hatch", "seats": 2},
        {"id": "suv", "name": "SUV", "seats": 3},
    ]
    data["people"] = [
        {"id": "alex", "name": "Alex", "can_drive": ["hatch"]},
        {"id": "blair", "name": "Blair", "can_drive": ["suv"]},
        {"id": "casey", "name": "Casey", "can_drive": []},
        {"id": "devon", "name": "Devon", "can_drive": []},
        {"id": "erin", "name": "Erin", "can_drive": []},
    ]
    input_path = tmp_path / "blocked.json"
    input_path.write_text(json.dumps(data), encoding="utf-8")
    output = tmp_path / "must-not-exist"

    assert main(["plan", str(input_path), "--output", str(output)]) == 1
    captured = capsys.readouterr()
    assert "insufficient_finish_seats" in captured.err
    assert not output.exists()

    assert main(["check", str(input_path), "--json"]) == 1
    failure = json.loads(capsys.readouterr().out)
    assert failure["code"] == "insufficient_finish_seats"
    assert failure["repair"]


def test_cli_rejects_malformed_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    input_path = tmp_path / "broken.json"
    input_path.write_text("{", encoding="utf-8")

    assert main(["check", str(input_path)]) == 2
    assert "invalid JSON" in capsys.readouterr().err


def test_html_report_escapes_trip_content() -> None:
    data = feasible_data()
    data["name"] = "Granite <script>alert(1)</script>"
    trip = load_trip_data(data)
    result = solve(trip)
    assert isinstance(result, Plan)

    html = render_html(trip, result)

    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<script" not in html


def test_cli_prints_installed_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["version"]) == 0
    assert capsys.readouterr().out == "hikehandoff 0.1.0\n"


def test_standalone_zipapp_prints_version_without_site_packages(tmp_path: Path) -> None:
    archive = tmp_path / "hikehandoff.pyz"
    zipapp.create_archive(
        Path(__file__).parents[1] / "src",
        archive,
        main="hikehandoff:main",
    )

    result = subprocess.run(
        [sys.executable, "-S", str(archive), "version"],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == "hikehandoff 0.1.0\n"
