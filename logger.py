from __future__ import annotations

import csv
import os
from typing import Dict, Any


class ResultLogger:
    """
    Logs test results to a CSV file.
    """

    FIELDNAMES = [
        "timestamp",
        "test_id",
        "target_x",
        "target_y",
        "action",
        "attempt",
        "move_success",
        "test_success",
        "overall_success",
        "message",
    ]

    def __init__(self, output_path: str = "results.csv") -> None:
        self.output_path = output_path
        self._initialize_file()

    def _initialize_file(self) -> None:
        """
        Create the CSV file with headers if it does not exist.
        """
        file_exists = os.path.exists(self.output_path)
        if not file_exists:
            with open(self.output_path, mode="w", newline="", encoding="utf-8") as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=self.FIELDNAMES)
                writer.writeheader()

    def log_result(self, row: Dict[str, Any]) -> None:
        """
        Append one result row to the CSV file.
        """
        with open(self.output_path, mode="a", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.FIELDNAMES)
            writer.writerow(row)
            
class TelemetryLogger:
    """
    Logs detailed robot execution telemetry to a CSV file.
    Intended for live visualization / replay.
    """

    FIELDNAMES = [
        "elapsed_time_s",
        "wall_time",
        "test_id",
        "attempt",
        "state",
        "x",
        "y",
        "target_x",
        "target_y",
        "message",
    ]

    def __init__(self, output_path: str = "telemetry.csv") -> None:
        self.output_path = output_path
        self._initialize_file()

    def _initialize_file(self) -> None:
        """
        Create the telemetry CSV file with headers if it does not exist.
        """
        file_exists = os.path.exists(self.output_path)
        if not file_exists:
            with open(self.output_path, mode="w", newline="", encoding="utf-8") as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=self.FIELDNAMES)
                writer.writeheader()

    def log_event(self, row: Dict[str, Any]) -> None:
        """
        Append one telemetry/event row to the CSV file.
        """
        with open(self.output_path, mode="a", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.FIELDNAMES)
            writer.writerow(row)