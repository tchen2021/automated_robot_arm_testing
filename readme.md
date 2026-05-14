Submission for Epia Neuro Hardware Engineering Intern Take-home Assignment by Thai Sheng (Tyson) Chen



Project Outputs:
    -results.csv (summary of each test point, messages)
    -telemetry.csv detailed raw data (time-series robot position, state, testid, attempt #, message)
    -replay.mp4 (an animation of the automated test)
    
    
Expectations met:
    -Execute multiple test points
    -Show robot movement
    -Simulate a test action
    -Log results (success/failure, position, timestamp)
    -Visualization
    -Retry logic
    
    
Approach and Architecture:
-This automated robotic arm testing system simulates a robot arm in a 2D testing space moving from its initial position to a series of testing points, performing a test action, and logging results.
-The solution is Python-based and uses standard Python libraries without necessity for higher-level libaries such as PyBullet.
-The system focuses on prioritizing a modular, repeatable, and clear simulation framework over high-fidelity physics/robotics dynamics simulation. The system is implemented as a state-driven workflow (idle, moving, testing, complete/retrying).
-The functionality of the simulation is broken down into major, distinct components:
    -main.py(loading test points defined in test_points.json, creating new Objects for executing parametric tests, printing test summary, and calling visualization Class Method.)
    -robot.py(simulating robot movement, includes a reachable error handling to test if robot can reach test object)
    -logger.py(recording temporary test data and exporting them into a .csv file for review and visualization ResultLogger records summary results and TelemetryLogger records raw telemetry data)
    -test_runner.py(the main component utilizing most other components to run the test. The retry logic is embedded here)
    -replay.py(the visualization, saving to mp4, and animation functionality is implemented here, and called at the end of main())


Primary assumptions of the system:
    -The system operates in a 2D testing environment. The robot is assumed to be stationary, and its arm to be able to reach any test point positioned a certain radius from its base, located at the origin (0,0)
    -Real world reliability is considered and implemented using Python's "random" library in the following ways, and a certain number of retries are allowed for the robot to re-attempt the test before recording a "fail" and continuing:
        -Robot movement is simulated to have a 5% chance of movement failure
        -There is a 0.5% chance of the end effector device to fail (a sensor)
        -There is some simulated noise to the measurement. The measurement is considered a fail if the measured value is beyond the range of accepted values.
        -Only when the robot successfully moves to the test point, measures an acceptable value, and the end effector does not fail, is the test point considered a success.
    -The robot moves linearly between test points, and it takes 15 movement iterations between each test point (0.25 seconds per iteration)
    
    
Edge Cases
    -The test point is outside the circle of reach of the robot arm. The test point is considered a fail and immediately skipped
    -The test is not completed within the allotted attempts. The test is marked a fail
    
    
Configurable Parameters
    -Workspace radius
    -Movement step delay and interpolation steps
    -Measurement noise and pass thresholds
    -Failure probabilities
    -Retry count per test point (defined in JSON)


How to Run
-after unzipping the .zip file and reading this file, navigate to "main.py" and click "run" in current IDE.
-The system is set to pop-up a "live replay" of the automated test after simulation.
-If you wish to change the experiment though parameters and/or test points, you can re-run the simulation and see the animation.
-To save the animation, go to the end of main.py and change SAVE_REPLAY_MP4 = False to True (line 71)


Future Improvements
-Replace linear interpolation with trajectory planning (e.g., velocity profiles)
-Add 3D simulation for realistic kinematics
-Implement hardware abstraction layer (for real robot integration)
-Introduce a user-friendly GUI


Development Notes
I developed the system design, component structure, and testing logic independently. AI-assisted tools were used selectively to accelerate implementation (e.g., syntax refinement, boilerplate generation, and debugging support)
All core design decisions, system architecture, documentation, and validation/testing were performed and verified by me to ensure correctness and clarity.
