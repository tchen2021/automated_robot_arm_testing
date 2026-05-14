from __future__ import annotations #for clean type annotations, preventing circular improt issues, better code modularity

import math                        #for simple geometric calculations and position math
import time                        #incorporating time into simulation
import random                      #to simulate probability-based hardware reliability
from typing import List, Tuple, Callable


class RobotArm:
    """
    Simplified 2D robot model for automated test execution.

    The robot moves as a point in a planar workspace and checks whether
    targets are reachable based on a 10-unit radius arm with the starting position at (0,0).
    """

    def __init__(
        self,                                               #self is to reference current instance of tis RobotArm class
        start_position: Tuple[float, float] = (0.0, 0.0),
        workspace_radius: float = 10.0,                     #this is dependent on the robot's arm and hence its reach. Currently set to reach an 10 unit radius area
        move_failure_probability: float = 0.05,             #5% chance of robot positioning system failure
        step_delay_s: float = 0.25,                         #seconds required for interpolating path steps, time/step
        interpolation_steps: int = 20,                      #number of steps between current position and target
    ) -> None:
        self.position = start_position
        self.workspace_radius = workspace_radius
        self.move_failure_probability = move_failure_probability
        self.step_delay_s = step_delay_s
        self.interpolation_steps = interpolation_steps

    def is_reachable(self, target: Tuple[float, float]) -> bool:
        """
        Check whether the target lies within the robot workspace.
        """
        distance_from_origin = math.hypot(target[0], target[1])
        return distance_from_origin <= self.workspace_radius

    def interpolate_path(
        self,
        start: Tuple[float, float],
        end: Tuple[float, float],
    ) -> List[Tuple[float, float]]:
        """
        Generate a simple linear path between start and end.
        """
        path: List[Tuple[float, float]] = []
        for i in range(1, self.interpolation_steps + 1):#note the +1 due to exclusive nature of stop value since starting at 1 and not 0
            alpha = i / self.interpolation_steps        #normalization of distance of current step from start based on current step #
            x = start[0] + alpha * (end[0] - start[0])  #interpolate steps by adding distance from start for x pos
            y = start[1] + alpha * (end[1] - start[1])  #interpolate steps by adding distance form start for y pos
            path.append((x, y))                         #add to the list current step position in current iteration
        return path

    def move_to(
        self,
        target: Tuple[float, float],
        on_waypoint: Callable[[Tuple[float, float]], None] | None = None,   
    ) -> Tuple[bool, str, List[Tuple[float, float]]]:
        """
        Attempt to move the robot to the target position.

        Returns:
            success: Whether movement succeeded
            message: Status or error message
            path: Interpolated movement path
        """
        if not self.is_reachable(target):
            return False, "Target is outside reachable workspace.", []
        
        start_position = self.position
        
        if start_position == target:   
            return True, "Already at target position.", []
        
        path = self.interpolate_path(self.position, target)

        # Simulate movement along the path.
        for waypoint in path:
            time.sleep(self.step_delay_s)
            self.position = waypoint  
            if on_waypoint is not None:
                on_waypoint(waypoint)
            

        # Simulate a small chance of transient movement failure.
        if random.random() < self.move_failure_probability:
            self.position = start_position
            return False, "Transient movement failure occurred.", path

        self.position = target
        return True, "Move completed successfully.", path