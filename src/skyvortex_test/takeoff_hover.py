#!/usr/bin/env python3
"""Take off and hover a PX4 SITL skyvortex vehicle using MAVLink offboard control."""

import argparse
import glob
import os
import sys
import threading
import time
from dataclasses import dataclass


def _ensure_pymavlink_on_path() -> None:
    try:
        import pymavlink  # noqa: F401
        return
    except ImportError:
        pass

    script_dir = os.path.dirname(os.path.abspath(__file__))
    px4_root = os.environ.get(
        "PX4_ROOT",
        os.path.abspath(os.path.join(script_dir, "..", "PX4-fully-actuated-v1.15.2")),
    )

    venv_glob = os.path.join(px4_root, ".venv-px4", "lib", "python*", "site-packages")
    for site_packages in glob.glob(venv_glob):
        if os.path.isdir(os.path.join(site_packages, "pymavlink")):
            sys.path.insert(0, site_packages)
            return

    bundled = os.path.join(px4_root, "src", "modules", "mavlink", "mavlink")
    if os.path.isdir(os.path.join(bundled, "pymavlink")):
        sys.path.insert(0, bundled)


_ensure_pymavlink_on_path()

from pymavlink import mavutil  # noqa: E402


@dataclass
class LocalPosition:
    x: float
    y: float
    z: float


class SkyvortexHover:
    def __init__(self, connection: str, height: float, rate_hz: float) -> None:
        self.connection = connection
        self.master = mavutil.mavlink_connection(connection, autoreconnect=True)
        self.height = height
        self.period = 1.0 / rate_hz
        self.stop_event = threading.Event()
        self.send_lock = threading.Lock()
        self.target = LocalPosition(0.0, 0.0, -height)
        self.latest_position = None

    def wait_for_vehicle(self, timeout: float) -> None:
        print(f"Waiting for PX4 heartbeat on {self.connection} ...")
        heartbeat = self.master.wait_heartbeat(timeout=timeout)
        if heartbeat is None:
            raise TimeoutError("No heartbeat received. Is `make px4_sitl gz_skyvortex` running?")
        print(
            "Connected: "
            f"system={self.master.target_system}, component={self.master.target_component}"
        )

    def wait_for_local_position(self, timeout: float) -> LocalPosition:
        print("Waiting for LOCAL_POSITION_NED ...")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            msg = self.master.recv_match(type="LOCAL_POSITION_NED", blocking=True, timeout=1.0)
            if msg is not None:
                self.latest_position = LocalPosition(msg.x, msg.y, msg.z)
                print(
                    "Initial local position: "
                    f"x={msg.x:.2f}, y={msg.y:.2f}, z={msg.z:.2f} m"
                )
                return self.latest_position
        raise TimeoutError("Timed out waiting for LOCAL_POSITION_NED.")

    def start_setpoint_stream(self) -> threading.Thread:
        thread = threading.Thread(target=self._setpoint_loop, daemon=True)
        thread.start()
        return thread

    def _setpoint_loop(self) -> None:
        while not self.stop_event.is_set():
            self.send_position_setpoint()
            time.sleep(self.period)

    def send_position_setpoint(self) -> None:
        now_ms = int(time.monotonic() * 1000) & 0xFFFFFFFF
        type_mask = (
            mavutil.mavlink.POSITION_TARGET_TYPEMASK_VX_IGNORE
            | mavutil.mavlink.POSITION_TARGET_TYPEMASK_VY_IGNORE
            | mavutil.mavlink.POSITION_TARGET_TYPEMASK_VZ_IGNORE
            | mavutil.mavlink.POSITION_TARGET_TYPEMASK_AX_IGNORE
            | mavutil.mavlink.POSITION_TARGET_TYPEMASK_AY_IGNORE
            | mavutil.mavlink.POSITION_TARGET_TYPEMASK_AZ_IGNORE
            | mavutil.mavlink.POSITION_TARGET_TYPEMASK_YAW_RATE_IGNORE
        )
        with self.send_lock:
            self.master.mav.set_position_target_local_ned_send(
                now_ms,
                self.master.target_system,
                self.master.target_component,
                mavutil.mavlink.MAV_FRAME_LOCAL_NED,
                type_mask,
                self.target.x,
                self.target.y,
                self.target.z,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
            )

    def set_mode(self, mode: str, timeout: float) -> None:
        print(f"Setting mode: {mode}")
        with self.send_lock:
            self.master.set_mode(mode)
        self._wait_command_ack(mavutil.mavlink.MAV_CMD_DO_SET_MODE, timeout)

    def arm(self, timeout: float) -> None:
        print("Arming ...")
        with self.send_lock:
            self.master.mav.command_long_send(
                self.master.target_system,
                self.master.target_component,
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
                0,
                1.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
            )
        self._wait_command_ack(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, timeout)

    def land(self, timeout: float) -> None:
        self.set_mode("LAND", timeout)

    def _wait_command_ack(self, command: int, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            msg = self.master.recv_match(type="COMMAND_ACK", blocking=True, timeout=1.0)
            if msg is None or msg.command != command:
                continue
            if msg.result == mavutil.mavlink.MAV_RESULT_ACCEPTED:
                return
            raise RuntimeError(f"Command {command} rejected with result {msg.result}.")
        raise TimeoutError(f"Timed out waiting for COMMAND_ACK {command}.")

    def wait_until_height(self, tolerance: float, timeout: float) -> None:
        print(f"Climbing to {self.height:.1f} m ...")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            msg = self.master.recv_match(type="LOCAL_POSITION_NED", blocking=True, timeout=1.0)
            if msg is None:
                continue
            self.latest_position = LocalPosition(msg.x, msg.y, msg.z)
            altitude = -msg.z
            print(f"  altitude={altitude:.2f} m", end="\r", flush=True)
            if abs(altitude - self.height) <= tolerance:
                print(f"\nReached hover height: {altitude:.2f} m")
                return
        raise TimeoutError(f"Vehicle did not reach {self.height:.1f} m within {timeout:.1f} s.")

    def hold(self, duration: float) -> None:
        print(f"Hovering for {duration:.1f} s. Press Ctrl+C to stop early.")
        end_time = time.monotonic() + duration
        while time.monotonic() < end_time:
            msg = self.master.recv_match(type="LOCAL_POSITION_NED", blocking=True, timeout=1.0)
            if msg is not None:
                altitude = -msg.z
                horizontal_error = ((msg.x - self.target.x) ** 2 + (msg.y - self.target.y) ** 2) ** 0.5
                print(
                    f"  altitude={altitude:.2f} m, horizontal_error={horizontal_error:.2f} m",
                    end="\r",
                    flush=True,
                )
        print("\nHover complete.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Connect to PX4 SITL, switch to Offboard, arm, take off, and hover."
    )
    parser.add_argument(
        "--connect",
        default="udpin:0.0.0.0:14540",
        help="pymavlink connection string for PX4 SITL (default: udpin:0.0.0.0:14540)",
    )
    parser.add_argument("--height", type=float, default=3.0, help="hover height above takeoff point, meters")
    parser.add_argument("--duration", type=float, default=30.0, help="hover duration, seconds")
    parser.add_argument("--rate", type=float, default=20.0, help="offboard setpoint rate, Hz")
    parser.add_argument("--tolerance", type=float, default=0.35, help="height tolerance, meters")
    parser.add_argument("--timeout", type=float, default=60.0, help="connection and climb timeout, seconds")
    parser.add_argument("--land", action="store_true", help="switch to AUTO.LAND after hovering")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.height <= 0.0:
        raise ValueError("--height must be positive.")
    if args.rate < 2.0:
        raise ValueError("--rate must be at least 2 Hz for PX4 Offboard.")

    hover = SkyvortexHover(args.connect, args.height, args.rate)
    setpoint_thread = None
    try:
        hover.wait_for_vehicle(args.timeout)
        initial = hover.wait_for_local_position(args.timeout)
        hover.target = LocalPosition(initial.x, initial.y, -args.height)

        setpoint_thread = hover.start_setpoint_stream()
        time.sleep(1.0)
        hover.set_mode("OFFBOARD", 10.0)
        hover.arm(10.0)
        hover.wait_until_height(args.tolerance, args.timeout)
        hover.hold(args.duration)

        if args.land:
            hover.land(10.0)
            print("Landing command sent.")
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
        if args.land:
            hover.land(10.0)
    finally:
        hover.stop_event.set()
        if setpoint_thread is not None:
            setpoint_thread.join(timeout=2.0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
