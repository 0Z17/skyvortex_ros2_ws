#!/usr/bin/env python3
"""Republish PX4 local position into rqt_plot-friendly ROS 2 topics."""

import rclpy
from geometry_msgs.msg import PointStamped
from px4_msgs.msg import VehicleLocalPosition
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy
from rclpy.qos import HistoryPolicy
from rclpy.qos import QoSProfile
from rclpy.qos import ReliabilityPolicy
from std_msgs.msg import Float64


class Px4PositionPlotBridge(Node):
    def __init__(self) -> None:
        super().__init__("skyvortex_px4_position_plot_bridge")

        self.declare_parameter("input_topic", "/fmu/out/vehicle_local_position")
        self.declare_parameter("output_prefix", "/skyvortex/local_position")

        input_topic = str(self.get_parameter("input_topic").value)
        self.output_prefix = str(self.get_parameter("output_prefix").value).rstrip("/")

        px4_qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.point_pub = self.create_publisher(PointStamped, f"{self.output_prefix}/point", 10)
        self.x_pub = self.create_publisher(Float64, f"{self.output_prefix}/x", 10)
        self.y_pub = self.create_publisher(Float64, f"{self.output_prefix}/y", 10)
        self.z_pub = self.create_publisher(Float64, f"{self.output_prefix}/z_ned", 10)
        self.altitude_pub = self.create_publisher(Float64, f"{self.output_prefix}/altitude", 10)

        self.subscription = self.create_subscription(
            VehicleLocalPosition,
            input_topic,
            self.vehicle_local_position_callback,
            px4_qos,
        )

        self.get_logger().info(
            "Republishing PX4 local position for rqt_plot: "
            f"{input_topic} -> {self.output_prefix}/{{x,y,z_ned,altitude,point}}"
        )

    def vehicle_local_position_callback(self, msg: VehicleLocalPosition) -> None:
        now = self.get_clock().now().to_msg()

        point = PointStamped()
        point.header.stamp = now
        point.header.frame_id = "px4_local_ned"
        point.point.x = float(msg.x)
        point.point.y = float(msg.y)
        point.point.z = float(msg.z)
        self.point_pub.publish(point)

        self.publish_float(self.x_pub, msg.x)
        self.publish_float(self.y_pub, msg.y)
        self.publish_float(self.z_pub, msg.z)
        self.publish_float(self.altitude_pub, -msg.z)

    @staticmethod
    def publish_float(publisher, value: float) -> None:
        out = Float64()
        out.data = float(value)
        publisher.publish(out)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = Px4PositionPlotBridge()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
