#!/usr/bin/env python3
"""Receive ESP32 potentiometer leader targets over UDP and publish them for RViz."""

from __future__ import annotations

import json
import math
import socket
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import JointState

JOINTS = [
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
]
URDF_LIMITS_RAD = {
    "shoulder_pan": (-1.91986, 1.91986),
    "shoulder_lift": (-1.74533, 1.74533),
    "elbow_flex": (-1.69, 1.69),
    "wrist_flex": (-1.65806, 1.65806),
    "wrist_roll": (-2.74385, 2.84121),
    "gripper": (-0.174533, 1.74533),
}


def clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def positions_from_payload(payload: object) -> list[float] | None:
    if not isinstance(payload, dict) or payload.get("source") != "esp32_wh148_leader":
        return None
    positions = payload.get("positions_rad")
    if not isinstance(positions, dict) or not all(joint in positions for joint in JOINTS):
        return None

    result: list[float] = []
    for joint in JOINTS:
        try:
            value = float(positions[joint])
        except (TypeError, ValueError):
            return None
        if not math.isfinite(value):
            return None
        result.append(clamp(value, *URDF_LIMITS_RAD[joint]))
    return result


class Esp32PotLeaderUdpReceiver(Node):
    def __init__(self) -> None:
        super().__init__("so101_esp32_pot_leader_udp_receiver")
        self.declare_parameter("bind_ip", "0.0.0.0")
        self.declare_parameter("bind_port", 50103)
        self.declare_parameter("stale_timeout", 1.0)

        bind_ip = self.get_parameter("bind_ip").get_parameter_value().string_value
        bind_port = self.get_parameter("bind_port").get_parameter_value().integer_value
        self.stale_timeout = self.get_parameter("stale_timeout").get_parameter_value().double_value

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((bind_ip, int(bind_port)))
        self.sock.setblocking(False)

        self.joint_state_publisher = self.create_publisher(JointState, "joint_states", 10)
        self.target_publisher = self.create_publisher(JointState, "so101_esp32_leader_targets", 10)
        self.timer = self.create_timer(1.0 / 60.0, self.poll_udp)
        self.last_rx_t = 0.0
        self.last_log_seq: int | None = None
        self.get_logger().info(f"Listening for ESP32 leader targets on udp://{bind_ip}:{bind_port}")

    def poll_udp(self) -> None:
        latest: dict | None = None
        while True:
            try:
                packet, _address = self.sock.recvfrom(65535)
            except BlockingIOError:
                break

            try:
                candidate = json.loads(packet.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if positions_from_payload(candidate) is not None:
                latest = candidate

        if latest is None:
            if self.last_rx_t and time.perf_counter() - self.last_rx_t > self.stale_timeout:
                self.get_logger().warn("No fresh ESP32 leader targets; RViz is holding the last pose")
                self.last_rx_t = 0.0
            return

        positions = positions_from_payload(latest)
        if positions is None:
            return

        message = JointState()
        message.header.stamp = self.get_clock().now().to_msg()
        message.name = JOINTS
        message.position = positions
        self.joint_state_publisher.publish(message)
        self.target_publisher.publish(message)
        self.last_rx_t = time.perf_counter()

        sequence = int(latest.get("seq", 0))
        if self.last_log_seq is None or sequence - self.last_log_seq >= 50:
            self.get_logger().info(f"Displaying ESP32 leader target seq={sequence}")
            self.last_log_seq = sequence

    def close(self) -> None:
        self.sock.close()


def main() -> int:
    rclpy.init()
    node = Esp32PotLeaderUdpReceiver()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.close()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
