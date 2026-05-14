from __future__ import annotations #for clean type annotations, preventing circular improt issues, better code modularity
import json                        #for improting test points 
from typing import Any, Dict, List 

#importing class methods
from robot import RobotArm
from logger import ResultLogger, TelemetryLogger
from test_runner import TestRunner
from replay import run_replay


def load_test_points(path: str) -> List[Dict[str, Any]]:
    """
    Load test points from a JSON file from the project directory. Each test point is a JSON object which gets converted into a Python Dictionary
    """
    with open(path, "r", encoding="utf-8") as infile:
        return json.load(infile)


def print_summary(results: List[Dict[str, Any]]) -> None:
    """
    Print a short test execution summary.
    """
    total = len(results)
    passed = sum(1 for r in results if r["success"])
    failed = total - passed

    print("\n=== Test Execution Summary ===")
    print(f"Total test points: {total}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    print("\nDetailed Results:")
    for result in results:
        status = "PASS" if result["success"] else "FAIL"
        print(
            f"- {result['test_id']}: {status} | "
            f"attempts={result['attempts_used']} | "
            f"{result['message']}"
        )


def main() -> None:
    test_points = load_test_points("test_points.json")

    robot = RobotArm(
        start_position=(0.0, 0.0),
        workspace_radius=8.0,
        move_failure_probability=0.05,
        step_delay_s=0.25,
        interpolation_steps=15,
    )

    logger = ResultLogger(output_path="results.csv")
    telemetry_logger = TelemetryLogger(output_path="telemetry.csv")

    runner = TestRunner(
        robot=robot,
        logger=logger,
        telemetry_logger=telemetry_logger,
        measurement_nominal=1.0,
        measurement_noise=0.2,
        pass_lower_bound=0.85,
        pass_upper_bound=1.15,
        test_failure_probability=0.1,
    )

    results = runner.run_test_plan(test_points)
    print_summary(results)
    
    SAVE_REPLAY_MP4 = False

    if SAVE_REPLAY_MP4:
        run_replay("telemetry.csv", save_path="replay.mp4", show_plot=False)
    else:
        run_replay("telemetry.csv")

if __name__ == "__main__":
    main()