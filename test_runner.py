from __future__ import annotations        #for clean type annotations, preventing circular improt issues, better code modularity

import random         
import time                    #for probability-based test success/failure
from datetime import datetime             #for timestamps in logs
from typing import Any, Dict, List, Tuple, Callable

from robot import RobotArm
from logger import ResultLogger, TelemetryLogger


class TestRunner:
    """
    Executes the automated hardware test workflow:
    move -> test -> retry if appropriate -> log result
    """

    def __init__(
        self,
        robot: RobotArm,
        logger: ResultLogger,
        telemetry_logger: TelemetryLogger,
        measurement_nominal: float = 1.0,       #ideal expected measurement value
        measurement_noise: float = 0.15,        #random variation around the nominal value
        pass_lower_bound: float = 0.85,         #lower bound for test/measurement to pass
        pass_upper_bound: float = 1.15,         #upper bound for test/measurement to pass
        test_failure_probability: float = 0.005,  #probability of sensor failure 
    ) -> None:
        self.robot = robot
        self.logger = logger
        self.telemetry_logger = telemetry_logger
        self.measurement_nominal = measurement_nominal
        self.measurement_noise = measurement_noise
        self.pass_lower_bound = pass_lower_bound
        self.pass_upper_bound = pass_upper_bound
        self.test_failure_probability = test_failure_probability
        self.run_start_time: float | None = None

    def run_test_plan(self, test_points: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Run all test points in sequence and return a summary list.
        """
        summary: List[Dict[str, Any]] = []
        self.run_start_time = time.time()
        
        self._log_state(  
            test_id="PLAN_START",
            attempt=0,
            state="idle",
            current_position=self.robot.position,
            target_position=self.robot.position,
            message="Test plan started.",
        )

        for test_point in test_points:
            result = self.run_single_test_point(test_point)
            summary.append(result)
            
        self._log_state(  
            test_id="PLAN_END",
            attempt=0,
            state="complete",
            current_position=self.robot.position,
            target_position=self.robot.position,
            message="Test plan finished.",
        )

        return summary

    def run_single_test_point(self, test_point: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute one test point with retry logic.
        """
        test_id = str(test_point["id"])
        position = tuple(test_point["position"])
        action = str(test_point["action"])
        max_retries = int(test_point.get("max_retries", 0)) #default to 0 if no max_retries available in the JSON file

        for attempt in range(1, max_retries + 2): #+2 due to Python's exclusive endpoint
        
            if self.robot.position != position:   
                self._log_state(
                    test_id=test_id,
                    attempt=attempt,
                    state="moving",
                    current_position=self.robot.position,
                    target_position=position,
                    message="Starting movement to target.",
                )
            
                move_success, move_message, _path = self.robot.move_to(
                    position,
                    on_waypoint=self._make_waypoint_callback(
                        test_id=test_id,
                        attempt=attempt,
                        target_position=position,
                    ),
                )
            else:   
                move_success = True
                move_message = "Already at target position; skipping movement."
                _path = []
            if not move_success:
                overall_success = False #the robot failed to move into position so we don't even perform the measurement test
                self.logger.log_result(
                    self._build_log_row(
                        test_id=test_id,
                        position=position,
                        action=action,
                        attempt=attempt,
                        move_success=False,
                        test_success=False,
                        overall_success=False,
                        message=move_message,
                    )
                )
                
                self._log_state(  
                    test_id=test_id,
                    attempt=attempt,
                    state="error",
                    current_position=self.robot.position,
                    target_position=position,
                    message=move_message,
                )

                # Retry only for transient movement failure, not unreachable target.
                if "Transient" in move_message and attempt <= max_retries:
                    self._log_state(  
                    test_id=test_id,
                    attempt=attempt,
                    state="error",
                    current_position=self.robot.position,
                    target_position=position,
                    message=move_message,
                )
                    continue

                return {
                    "test_id": test_id,
                    "success": overall_success,
                    "message": move_message,
                    "attempts_used": attempt,
                }
            
            self._log_state(  
                test_id=test_id,
                attempt=attempt,
                state="testing",
                current_position=self.robot.position,
                target_position=position,
                message=f"Performing action '{action}'.",
            )

            test_success, test_message = self.perform_test_action(action, position)
            overall_success = move_success and test_success

            self.logger.log_result(
                self._build_log_row(
                    test_id=test_id,
                    position=position,
                    action=action,
                    attempt=attempt,
                    move_success=True,
                    test_success=test_success,
                    overall_success=overall_success,
                    message=test_message,
                )
            )

            if test_success:
                self._log_state(
                    test_id=test_id,
                    attempt=attempt,
                    state="complete",
                    current_position=self.robot.position,
                    target_position=position,
                    message=test_message,
                )
                return {
                    "test_id": test_id,
                    "success": True,
                    "message": test_message,
                    "attempts_used": attempt,
                }
            
            self._log_state(  
                    test_id=test_id,
                    attempt=attempt,
                    state="complete",
                    current_position=self.robot.position,
                    target_position=position,
                    message=test_message,
                )
            

            # retries for all test failures.
            if attempt <= max_retries:
                self._log_state(  
                    test_id=test_id,
                    attempt=attempt,
                    state="retrying",
                    current_position=self.robot.position,
                    target_position=position,
                    message="Retrying after test failure.",
                )
                continue

            return {
                "test_id": test_id,
                "success": False,
                "message": test_message,
                "attempts_used": attempt,
            }
        #theoretically this block should never be reached but here in case
        return {
            "test_id": test_id,
            "success": False,
            "message": "Unexpected runner exit.",
            "attempts_used": max_retries,
        }

    def perform_test_action(
        self,
        action: str,
        position: Tuple[float, float],
    ) -> Tuple[bool, str]:
        """
        Simulate a hardware test action and determine pass/fail.
        """
        if action != "probe":
            return False, f"Unsupported action: {action}, only 'probe' is accepted"

        # Simulate an occasional transient sensor read failure.
        if random.random() < self.test_failure_probability:
            return False, "Transient test failure: sensor read error."

        measurement = random.uniform(
            self.measurement_nominal - self.measurement_noise,
            self.measurement_nominal + self.measurement_noise,
        ) #picks a random value in the range of possible measurements

        passed = self.pass_lower_bound <= measurement <= self.pass_upper_bound

        if passed:
            return True, f"Test passed with measurement={measurement:.3f}"
        return False, f"Test failed: measurement={measurement:.3f} out of range"

    def _build_log_row(
        self,
        test_id: str,
        position: Tuple[float, float],
        action: str,
        attempt: int,
        move_success: bool,
        test_success: bool,
        overall_success: bool,
        message: str,
    ) -> Dict[str, Any]:
        """
        Build a single structured log row.
        """
        return {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "test_id": test_id,
            "target_x": position[0],
            "target_y": position[1],
            "action": action,
            "attempt": attempt,
            "move_success": move_success,
            "test_success": test_success,
            "overall_success": overall_success,
            "message": message,
        }
    
    def _elapsed_time_s(self) -> float:
       """
       Seconds elapsed since the start of the full test plan.
       """
       if self.run_start_time is None:
           return 0.0
       return time.time() - self.run_start_time

    def _log_state(
       self,
       test_id: str,
       attempt: int,
       state: str,
       current_position: Tuple[float, float],
       target_position: Tuple[float, float],
       message: str,
   ) -> None:
       """
       Write a detailed telemetry event row.
       """
       self.telemetry_logger.log_event(
           {
               "elapsed_time_s": round(self._elapsed_time_s(), 3),
               "wall_time": datetime.now().isoformat(timespec="seconds"),
               "test_id": test_id,
               "attempt": attempt,
               "state": state,
               "x": round(current_position[0], 2),        
               "y": round(current_position[1], 2),        
               "target_x": round(target_position[0], 2),  
               "target_y": round(target_position[1], 2),  
               "message": message,
           }
       )

    def _make_waypoint_callback(
       self,
       test_id: str,
       attempt: int,
       target_position: Tuple[float, float],
   ) -> Callable[[Tuple[float, float]], None]:
       """
       Build a callback that logs every movement waypoint.
       """
       def _callback(waypoint: Tuple[float, float]) -> None:
           self._log_state(
               test_id=test_id,
               attempt=attempt,
               state="moving",
               current_position=waypoint,
               target_position=target_position,
               message="Moving along interpolated path.",
           )

       return _callback