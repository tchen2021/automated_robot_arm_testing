from __future__ import annotations

import argparse
import math
import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib.pyplot as plt
from matplotlib import animation, patches
from matplotlib.animation import FuncAnimation, PillowWriter


@dataclass
class TelemetryFrame:
    """
    One telemetry sample used by the replay animation.
    """

    elapsed_time_s: float
    test_id: str
    attempt: int
    state: str
    x: float
    y: float
    target_x: float
    target_y: float
    message: str


@dataclass
class TargetStatusEvent:
    """
    Describes when a target changes to pass/fail in the replay.
    """

    elapsed_time_s: float
    status: str


TARGET_PENDING_COLOR = "lightgray"
TARGET_PASS_COLOR = "green"
TARGET_FAIL_COLOR = "red"
ROBOT_COLOR = "blue"
WORKSPACE_EDGE_COLOR = "black"
PANEL_FACE_COLOR = "whitesmoke"
ANIMATION_INTERVAL_MS = 33

# Keep a module-level reference so Matplotlib animation is not garbage collected.
_ACTIVE_ANIMATION: FuncAnimation | None = None


def _parse_float(value: str) -> float:
    return float(value.strip())


def _parse_int(value: str) -> int:
    return int(value.strip())


def load_telemetry(telemetry_path: str) -> List[TelemetryFrame]:
    """
    Load the telemetry CSV into sorted replay frames.
    """
    frames: List[TelemetryFrame] = []

    with open(telemetry_path, "r", encoding="utf-8", newline="") as infile:
        reader = csv.DictReader(infile)
        for row in reader:
            frames.append(
                TelemetryFrame(
                    elapsed_time_s=_parse_float(row["elapsed_time_s"]),
                    test_id=row["test_id"].strip(),
                    attempt=_parse_int(row["attempt"]),
                    state=row["state"].strip(),
                    x=_parse_float(row["x"]),
                    y=_parse_float(row["y"]),
                    target_x=_parse_float(row["target_x"]),
                    target_y=_parse_float(row["target_y"]),
                    message=row["message"].strip(),
                )
            )

    if not frames:
        raise ValueError("Telemetry file is empty. Run the automated test first.")

    frames.sort(key=lambda frame: frame.elapsed_time_s)
    return frames


def _build_target_definitions(
    frames: List[TelemetryFrame],
) -> Dict[str, Tuple[float, float]]:
    """
    Collect unique test targets from telemetry.
    """
    targets: Dict[str, Tuple[float, float]] = {}

    for frame in frames:
        if frame.test_id.startswith("PLAN_"):
            continue
        if frame.test_id not in targets:
            targets[frame.test_id] = (frame.target_x, frame.target_y)

    return targets


def _build_target_status_timeline(
    frames: List[TelemetryFrame],
) -> Dict[str, List[TargetStatusEvent]]:
    """
    Build the pass/fail timeline for each test point based on telemetry messages.
    The latest event reached in animation time determines the visible color.
    """
    timeline: Dict[str, List[TargetStatusEvent]] = {}

    for frame in frames:
        if frame.test_id.startswith("PLAN_"):
            continue

        if frame.state == "complete":
            message_lower = frame.message.lower()
            if "passed" in message_lower:
                status = "pass"
            elif "failed" in message_lower or "outside reachable workspace" in message_lower:
                status = "fail"
            else:
                continue

            timeline.setdefault(frame.test_id, []).append(
                TargetStatusEvent(
                    elapsed_time_s=frame.elapsed_time_s,
                    status=status,
                )
            )

        elif frame.state == "error" and "outside reachable workspace" in frame.message.lower():
            timeline.setdefault(frame.test_id, []).append(
                TargetStatusEvent(
                    elapsed_time_s=frame.elapsed_time_s,
                    status="fail",
                )
            )

    for events in timeline.values():
        events.sort(key=lambda event: event.elapsed_time_s)

    return timeline


def _status_to_color(status: str) -> str:
    if status == "pass":
        return TARGET_PASS_COLOR
    if status == "fail":
        return TARGET_FAIL_COLOR
    return TARGET_PENDING_COLOR


def _build_animation(
    telemetry_path: str,
    workspace_radius: float,
    target_radius: float,
    robot_radius: float,
    playback_speed: float,
) -> tuple[plt.Figure, FuncAnimation]:
    if playback_speed <= 0:
        raise ValueError("playback_speed must be greater than 0.")

    frames = load_telemetry(telemetry_path)
    targets = _build_target_definitions(frames)
    target_timeline = _build_target_status_timeline(frames)
    total_duration_s = frames[-1].elapsed_time_s

    fig, ax = plt.subplots(figsize=(13, 8))
    fig.subplots_adjust(right=0.74)
    try:
        fig.canvas.manager.set_window_title("Automated Test Replay")
    except Exception:
        pass

    plot_limit = workspace_radius + 2.0
    ax.set_xlim(-plot_limit, plot_limit)
    ax.set_ylim(-plot_limit, plot_limit)
    ax.set_aspect("equal", adjustable="box")
    ax.set_title("Robot Test Replay")
    ax.set_xlabel("X Position")
    ax.set_ylabel("Y Position")
    ax.grid(True, alpha=0.3)

    workspace_circle = patches.Circle(
        (0.0, 0.0),
        workspace_radius,
        fill=False,
        linewidth=2.0,
        edgecolor=WORKSPACE_EDGE_COLOR,
    )
    ax.add_patch(workspace_circle)

    target_patches: Dict[str, patches.Circle] = {}
    for test_id, (target_x, target_y) in targets.items():
        target_circle = patches.Circle(
            (target_x, target_y),
            target_radius,
            facecolor=TARGET_PENDING_COLOR,
            edgecolor="black",
            linewidth=1.2,
            zorder=2,
        )
        ax.add_patch(target_circle)
        target_patches[test_id] = target_circle
        ax.text(
            target_x,
            target_y + 0.48,
            test_id,
            ha="center",
            va="bottom",
            fontsize=9,
        )

    robot_patch = patches.Circle(
        (frames[0].x, frames[0].y),
        robot_radius,
        facecolor=ROBOT_COLOR,
        edgecolor="black",
        linewidth=0.8,
        zorder=3,
    )
    ax.add_patch(robot_patch)

    trail_line, = ax.plot([], [], linewidth=1.5, alpha=0.6, zorder=1)

    legend_text = (
        "Legend\n"
        "• Blue dot: Robot\n"
        "• Gray target: Pending\n"
        "• Green target: Passed\n"
        "• Red target: Failed\n"
        "• Black circle: Workspace boundary"
    )
    ax.text(
        1.02,
        0.98,
        legend_text,
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=9,
        bbox={"boxstyle": "round", "facecolor": "white", "edgecolor": "black"},
    )

    status_panel = patches.Rectangle(
        (1.02, 0.50),
        0.30,
        0.24,
        transform=ax.transAxes,
        clip_on=False,
        facecolor=PANEL_FACE_COLOR,
        edgecolor="black",
        linewidth=1.0,
    )
    ax.add_patch(status_panel)

    status_text = ax.text(
        1.04,
        0.72,
        "",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=10,
        family="monospace",
    )

    message_text = ax.text(
        0.02,
        0.02,
        "",
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=9,
        bbox={"boxstyle": "round", "facecolor": "white", "edgecolor": "black"},
    )

    def _frame_for_time(replay_elapsed_s: float) -> int:
        index = 0
        for i, frame in enumerate(frames):
            if frame.elapsed_time_s <= replay_elapsed_s:
                index = i
            else:
                break
        return index

    def _target_color_at_time(test_id: str, replay_elapsed_s: float) -> str:
        current_status = "pending"
        for event in target_timeline.get(test_id, []):
            if event.elapsed_time_s <= replay_elapsed_s:
                current_status = event.status
            else:
                break
        return _status_to_color(current_status)

    def _init() -> tuple:
        trail_line.set_data([], [])
        robot_patch.center = (frames[0].x, frames[0].y)
        for patch in target_patches.values():
            patch.set_facecolor(TARGET_PENDING_COLOR)
        status_text.set_text("")
        message_text.set_text("")
        return (robot_patch, trail_line, status_text, message_text, *target_patches.values())

    frame_step_s = ANIMATION_INTERVAL_MS / 1000.0 * playback_speed
    total_frame_count = max(
        2,
        math.ceil(total_duration_s / frame_step_s) + 1,
    )

    def _update(frame_number: int) -> tuple:
        replay_elapsed_s = min(
            frame_number * ANIMATION_INTERVAL_MS / 1000.0 * playback_speed,
            total_duration_s,
        )
        current_index = _frame_for_time(replay_elapsed_s)
        current = frames[current_index]

        trail_x = [frame.x for frame in frames[: current_index + 1]]
        trail_y = [frame.y for frame in frames[: current_index + 1]]
        trail_line.set_data(trail_x, trail_y)
        robot_patch.center = (current.x, current.y)

        for test_id, patch in target_patches.items():
            patch.set_facecolor(_target_color_at_time(test_id, replay_elapsed_s))

        status_text.set_text(
            "State Panel\n"
            f"state : {current.state}\n"
            f"test  : {current.test_id}\n"
            f"x     : {current.x:6.2f}\n"
            f"y     : {current.y:6.2f}\n"
            f"time  : {replay_elapsed_s:6.2f} s"
        )
        message_text.set_text(f"Message: {current.message}")

        return (robot_patch, trail_line, status_text, message_text, *target_patches.values())

    anim = FuncAnimation(
        fig,
        _update,
        frames=total_frame_count,
        init_func=_init,
        interval=ANIMATION_INTERVAL_MS,
        repeat=False,
        blit=False,
        cache_frame_data=False,
    )
    return fig, anim


def _save_animation(anim: FuncAnimation, output_path: str, fps: int) -> str:
    output = Path(output_path)
    suffix = output.suffix.lower()

    if suffix == ".gif":
        writer = PillowWriter(fps=fps)
        anim.save(str(output), writer=writer)
        return f"Saved animation to {output} using PillowWriter."

    if suffix in {".mp4", ".m4v", ".mov"}:
        if animation.writers.is_available("ffmpeg"):
            writer = animation.FFMpegWriter(fps=fps)
            anim.save(str(output), writer=writer)
            return f"Saved animation to {output} using FFMpegWriter."

        fallback = output.with_suffix(".gif")
        writer = PillowWriter(fps=fps)
        anim.save(str(fallback), writer=writer)
        return (
            f"ffmpeg is not available, so the animation was saved as {fallback} "
            "using PillowWriter instead."
        )

    raise ValueError(
        "Unsupported output format. Use .mp4, .m4v, .mov, or .gif for save_path."
    )


def run_replay(
    telemetry_path: str = "telemetry.csv",
    workspace_radius: float = 8.0,
    target_radius: float = 0.35,
    robot_radius: float = 0.16,
    playback_speed: float = 1.0,
    save_path: str | None = None,
    fps: int = 10,
    show_plot: bool = True,
) -> str | None:
    """
    Replay the automated test in a live 2D Matplotlib animation.

    Parameters
    ----------
    telemetry_path:
        Path to telemetry.csv.
    workspace_radius:
        Radius of the workspace circle.
    target_radius:
        Radius of the target circles.
    robot_radius:
        Radius of the robot marker.
    playback_speed:
        Replay speed multiplier. 1.0 is real time.
    save_path:
        Optional output path for saving the animation. Supported formats:
        .mp4/.m4v/.mov when ffmpeg is available, or .gif.
    fps:
        Frames per second for the saved file.
    show_plot:
        Whether to open the interactive Matplotlib window.

    Returns
    -------
    Optional status message describing the saved output.
    """
    global _ACTIVE_ANIMATION

    fig, anim = _build_animation(
        telemetry_path=telemetry_path,
        workspace_radius=workspace_radius,
        target_radius=target_radius,
        robot_radius=robot_radius,
        playback_speed=playback_speed,
    )
    _ACTIVE_ANIMATION = anim

    save_message: str | None = None

    plt.tight_layout(rect=(0, 0, 0.86, 1))

    if save_path is not None:
        save_message = _save_animation(anim, save_path, fps)
        print(save_message)

        # Critical fix for save-only runs:
        # after saving, close and return immediately so Matplotlib
        # does not try to start the animation interactively.
        if not show_plot:
            plt.close(fig)
            _ACTIVE_ANIMATION = None
            return save_message

    if show_plot:
        plt.show(block=True)
    else:
        plt.close(fig)
        _ACTIVE_ANIMATION = None

    return save_message



def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Replay and optionally save robot test telemetry animation.")
    parser.add_argument("--telemetry", default="telemetry.csv", help="Path to telemetry CSV file.")
    parser.add_argument("--workspace-radius", type=float, default=8.0, help="Workspace radius.")
    parser.add_argument("--target-radius", type=float, default=0.35, help="Target marker radius.")
    parser.add_argument("--robot-radius", type=float, default=0.16, help="Robot marker radius.")
    parser.add_argument("--speed", type=float, default=1.0, help="Playback speed multiplier.")
    parser.add_argument("--save", dest="save_path", default=None, help="Optional output animation path (.mp4 or .gif).")
    parser.add_argument("--fps", type=int, default=10, help="Frames per second for saved animation.")
    parser.add_argument(
        "--no-show",
        action="store_true",
        help="Do not open the interactive plot window. Useful when only saving.",
    )
    return parser


if __name__ == "__main__":
    args = _build_arg_parser().parse_args()
    run_replay(
        telemetry_path=args.telemetry,
        workspace_radius=args.workspace_radius,
        target_radius=args.target_radius,
        robot_radius=args.robot_radius,
        playback_speed=args.speed,
        save_path=args.save_path,
        fps=args.fps,
        show_plot=not args.no_show,
    )
