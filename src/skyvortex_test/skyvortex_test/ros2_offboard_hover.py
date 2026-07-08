#!/usr/bin/env python3
"""PX4 ROS 2 offboard hover node for the skyvortex SITL vehicle."""

from enum import Enum

import rclpy
from px4_msgs.msg import OffboardControlMode
from px4_msgs.msg import TrajectorySetpoint
from px4_msgs.msg import VehicleCommand
from px4_msgs.msg import VehicleLocalPosition
from px4_msgs.msg import VehicleStatus
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy
from rclpy.qos import HistoryPolicy
from rclpy.qos import QoSProfile
from rclpy.qos import ReliabilityPolicy


class FlightPhase(Enum):
    PREFLIGHT = 0
    OFFBOARD_REQUESTED = 1
    HOVERING = 2
    LAND_REQUESTED = 3


class Ros2OffboardHover(Node):
    """Publish PX4 offboard position setpoints through the ROS 2 DDS bridge."""

    def __init__(self) -> None:
        super().__init__("skyvortex_ros2_offboard_hover")

        self.declare_parameter("target_x", 0.0)
        self.declare_parameter("target_y", 0.0)
        self.declare_parameter("height", 5.0)
        self.declare_parameter("yaw", -3.14)
        self.declare_parameter("hover_duration", 0.0)
        self.declare_parameter("land_after_hover", False)
        self.declare_parameter("setpoint_warmup_count", 10)
        self.declare_parameter("timer_period", 0.1)
        self.declare_parameter("target_system", 1)
        self.declare_parameter("target_component", 1)

        self.target_x = float(self.get_parameter("target_x").value)
        self.target_y = float(self.get_parameter("target_y").value)
        self.height = float(self.get_parameter("height").value)
        self.yaw = float(self.get_parameter("yaw").value)
        self.hover_duration = float(self.get_parameter("hover_duration").value)
        self.land_after_hover = bool(self.get_parameter("land_after_hover").value)
        self.setpoint_warmup_count = int(self.get_parameter("setpoint_warmup_count").value)
        self.target_system = int(self.get_parameter("target_system").value)
        self.target_component = int(self.get_parameter("target_component").value)

        if self.height <= 0.0:
            raise ValueError("height must be positive")
        if self.setpoint_warmup_count < 1:
            raise ValueError("setpoint_warmup_count must be at least 1")

        px4_qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.offboard_control_mode_publisher = self.create_publisher(
            OffboardControlMode,
            "/fmu/in/offboard_control_mode",
            10,
        )
        self.trajectory_setpoint_publisher = self.create_publisher(
            TrajectorySetpoint,
            "/fmu/in/trajectory_setpoint",
            10,
        )
        self.vehicle_command_publisher = self.create_publisher(
            VehicleCommand,
            "/fmu/in/vehicle_command",
            10,
        )

        self.vehicle_local_position_subscriber = self.create_subscription(
            VehicleLocalPosition,
            "/fmu/out/vehicle_local_position",
            self.vehicle_local_position_callback,
            px4_qos,
        )
        self.vehicle_status_subscriber = self.create_subscription(
            VehicleStatus,
            "/fmu/out/vehicle_status",
            self.vehicle_status_callback,
            px4_qos,
        )

        self.offboard_setpoint_counter = 0
        self.phase = FlightPhase.PREFLIGHT
        self.hover_started_time = None
        self.vehicle_local_position = None
        self.vehicle_status = None

        timer_period = float(self.get_parameter("timer_period").value)
        self.timer = self.create_timer(timer_period, self.timer_callback)

        self.get_logger().info(
            "ROS 2 offboard hover ready: "
            f"target=({self.target_x:.1f}, {self.target_y:.1f}, {-self.height:.1f}) NED, "
            f"yaw={self.yaw:.2f} rad"
        )

    def vehicle_local_position_callback(self, msg: VehicleLocalPosition) -> None:
        self.vehicle_local_position = msg

    def vehicle_status_callback(self, msg: VehicleStatus) -> None:
        self.vehicle_status = msg

    def timer_callback(self) -> None:
        if self.offboard_setpoint_counter == self.setpoint_warmup_count:
            self.engage_offboard_mode()
            self.arm()
            self.phase = FlightPhase.OFFBOARD_REQUESTED

        self.publish_offboard_control_mode()
        self.publish_trajectory_setpoint()

        if self.offboard_setpoint_counter < self.setpoint_warmup_count + 1:
            self.offboard_setpoint_counter += 1

        if self.phase == FlightPhase.OFFBOARD_REQUESTED and self.is_vehicle_in_offboard():
            self.phase = FlightPhase.HOVERING
            self.hover_started_time = self.get_clock().now()
            self.get_logger().info("PX4 is in offboard mode; holding position setpoint.")

        if self.phase == FlightPhase.HOVERING:
            self.log_hover_state()
            if self.should_land_after_hover():
                self.land()
                self.phase = FlightPhase.LAND_REQUESTED

    def publish_offboard_control_mode(self) -> None:
        msg = OffboardControlMode()
        msg.position = True
        msg.velocity = False
        msg.acceleration = False
        msg.attitude = False
        msg.body_rate = False
        msg.thrust_and_torque = False
        msg.direct_actuator = False
        msg.timestamp = self.timestamp_us()
        self.offboard_control_mode_publisher.publish(msg)

    def publish_trajectory_setpoint(self) -> None:
        msg = TrajectorySetpoint()
        msg.position = [self.target_x, self.target_y, -self.height]
        msg.yaw = self.yaw
        msg.timestamp = self.timestamp_us()
        self.trajectory_setpoint_publisher.publish(msg)

    def engage_offboard_mode(self) -> None:
        self.get_logger().info("Switching PX4 to offboard mode.")
        self.publish_vehicle_command(
            VehicleCommand.VEHICLE_CMD_DO_SET_MODE,
            param1=1.0,
            param2=6.0,
        )

    def arm(self) -> None:
        self.get_logger().info("Arming vehicle.")
        self.publish_vehicle_command(
            VehicleCommand.VEHICLE_CMD_COMPONENT_ARM_DISARM,
            param1=1.0,
        )

    def land(self) -> None:
        self.get_logger().info("Hover duration elapsed; requesting landing.")
        self.publish_vehicle_command(VehicleCommand.VEHICLE_CMD_NAV_LAND)

    def publish_vehicle_command(
        self,
        command: int,
        *,
        param1: float = 0.0,
        param2: float = 0.0,
        param3: float = 0.0,
        param4: float = 0.0,
        param5: float = 0.0,
        param6: float = 0.0,
        param7: float = 0.0,
    ) -> None:
        msg = VehicleCommand()
        msg.param1 = param1
        msg.param2 = param2
        msg.param3 = param3
        msg.param4 = param4
        msg.param5 = param5
        msg.param6 = param6
        msg.param7 = param7
        msg.command = command
        msg.target_system = self.target_system
        msg.target_component = self.target_component
        msg.source_system = 1
        msg.source_component = 1
        msg.from_external = True
        msg.timestamp = self.timestamp_us()
        self.vehicle_command_publisher.publish(msg)

    def is_vehicle_in_offboard(self) -> bool:
        if self.vehicle_status is None:
            return False
        return self.vehicle_status.nav_state == VehicleStatus.NAVIGATION_STATE_OFFBOARD

    def should_land_after_hover(self) -> bool:
        if not self.land_after_hover or self.hover_duration <= 0.0 or self.hover_started_time is None:
            return False
        elapsed = (self.get_clock().now() - self.hover_started_time).nanoseconds / 1e9
        return elapsed >= self.hover_duration

    def log_hover_state(self) -> None:
        if self.vehicle_local_position is None:
            return
        altitude = -self.vehicle_local_position.z
        self.get_logger().info(
            f"hover setpoint active, altitude={altitude:.2f} m",
            throttle_duration_sec=2.0,
        )

    def timestamp_us(self) -> int:
        return int(self.get_clock().now().nanoseconds / 1000)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = Ros2OffboardHover()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
