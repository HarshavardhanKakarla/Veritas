import math
import time
from typing import List, Dict

import httpx
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import NavigateToPose
from std_msgs.msg import String
from std_srvs.srv import Trigger


def yaw_to_quaternion(yaw: float):
    return (0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0))


class WarehouseNavManager(Node):
    """Coordinates Nav2 waypoint navigation and triggers shelf perception dwells."""

    def __init__(self):
        super().__init__('warehouse_nav_manager')
        self.declare_parameter('backend_url', 'http://localhost:8000')
        self.declare_parameter('dwell_seconds', 1.8)

        self.backend_url = self.get_parameter('backend_url').value
        self.dwell_seconds = float(self.get_parameter('dwell_seconds').value)

        self.nav_client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.scan_trigger_client = self.create_client(Trigger, '/perception/trigger_scan')

        self.status_pub = self.create_publisher(String, '/audit/nav_status', 10)
        self.active_slot_pub = self.create_publisher(String, '/audit/active_slot', 10)
        self.start_srv = self.create_service(Trigger, '/audit/start_mission', self.handle_start_mission)

        self.waypoints: List[Dict] = []
        self.current_audit_id: str = ''
        self.mission_running = False
        self.get_logger().info('WarehouseNavManager initialized.')

    def handle_start_mission(self, request, response):
        if self.mission_running:
            response.success = False
            response.message = 'Audit mission already in progress.'
            return response

        try:
            with httpx.Client(timeout=5.0) as client:
                res = client.post(f'{self.backend_url}/api/v1/audits/start')
                res.raise_for_status()
                payload = res.json()
                self.current_audit_id = payload['audit_id']
                self.waypoints = payload['waypoints']
        except Exception as exc:
            self.get_logger().error(f'Failed to start audit via backend: {exc}')
            response.success = False
            response.message = str(exc)
            return response

        if not self.waypoints:
            response.success = False
            response.message = 'No waypoints returned from backend.'
            return response

        self.mission_running = True
        self.create_timer(0.5, self._run_mission_once)
        response.success = True
        response.message = f'Started audit {self.current_audit_id} with {len(self.waypoints)} slots.'
        return response

    def _run_mission_once(self):
        # Executed in a one-shot pattern
        self.destroy_timer(self._timers[-1])
        self._execute_waypoints()

    def _execute_waypoints(self):
        if not self.nav_client.wait_for_server(timeout_sec=10.0):
            self.get_logger().error('Nav2 navigate_to_pose action server unavailable.')
            self.mission_running = False
            return

        for idx, wp in enumerate(self.waypoints):
            slot_id = wp['slot_id']
            self.status_pub.publish(String(data=f'NAVIGATING:{slot_id}:{idx+1}/{len(self.waypoints)}'))
            self.active_slot_pub.publish(String(data=f'{self.current_audit_id}|{slot_id}'))

            goal_msg = NavigateToPose.Goal()
            goal_msg.pose = self._build_pose(wp['waypoint_x'], wp['waypoint_y'], wp['waypoint_yaw'])

            send_future = self.nav_client.send_goal_async(goal_msg)
            rclpy.spin_until_future_complete(self, send_future)
            goal_handle = send_future.result()

            if not goal_handle or not goal_handle.accepted:
                self.get_logger().warn(f'Goal rejected for slot {slot_id}, skipping.')
                continue

            result_future = goal_handle.get_result_async()
            rclpy.spin_until_future_complete(self, result_future)

            self.status_pub.publish(String(data=f'DWELLING:{slot_id}'))
            time.sleep(self.dwell_seconds)

            self.status_pub.publish(String(data=f'SCANNING:{slot_id}'))
            if self.scan_trigger_client.wait_for_service(timeout_sec=2.0):
                trig_future = self.scan_trigger_client.call_async(Trigger.Request())
                rclpy.spin_until_future_complete(self, trig_future, timeout_sec=8.0)

        try:
            with httpx.Client(timeout=5.0) as client:
                client.post(f'{self.backend_url}/api/v1/audits/{self.current_audit_id}/complete')
        except Exception as exc:
            self.get_logger().warn(f'Failed to mark audit complete: {exc}')

        self.status_pub.publish(String(data=f'COMPLETED:{self.current_audit_id}'))
        self.mission_running = False

    def _build_pose(self, x: float, y: float, yaw: float) -> PoseStamped:
        pose = PoseStamped()
        pose.header.frame_id = 'map'
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.pose.position.x = float(x)
        pose.pose.position.y = float(y)
        qx, qy, qz, qw = yaw_to_quaternion(float(yaw))
        pose.pose.orientation.x = qx
        pose.pose.orientation.y = qy
        pose.pose.orientation.z = qz
        pose.pose.orientation.w = qw
        return pose


def main(args=None):
    rclpy.init(args=args)
    node = WarehouseNavManager()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

