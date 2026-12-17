import base64
import math
import httpx
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseWithCovarianceStamped
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String


class DashboardBridgeNode(Node):
    """Pushes robot pose, nav status, and annotated frames to the backend WebSocket hub."""

    def __init__(self):
        super().__init__('dashboard_bridge_node')
        self.declare_parameter('backend_url', 'http://localhost:8000')
        self.backend_url = self.get_parameter('backend_url').value

        self.latest_pose = {'x': 0.0, 'y': 0.0, 'yaw': 0.0}
        self.latest_status = 'IDLE'
        self.latest_frame_b64 = ''

        self.create_subscription(PoseWithCovarianceStamped, '/amcl_pose', self._pose_cb, 10)
        self.create_subscription(String, '/audit/nav_status', self._status_cb, 10)
        self.create_subscription(CompressedImage, '/perception/annotated_image/compressed', self._img_cb, 10)
        self.create_timer(0.5, self._push_telemetry)
        self.get_logger().info('DashboardBridgeNode initialized.')

    def _pose_cb(self, msg: PoseWithCovarianceStamped):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        self.latest_pose = {'x': round(p.x, 3), 'y': round(p.y, 3), 'yaw': round(yaw, 3)}

    def _status_cb(self, msg: String):
        self.latest_status = msg.data

    def _img_cb(self, msg: CompressedImage):
        self.latest_frame_b64 = base64.b64encode(bytes(msg.data)).decode('ascii')

    def _push_telemetry(self):
        payload = {
            'pose': self.latest_pose,
            'nav_status': self.latest_status,
            'frame_b64': self.latest_frame_b64,
        }
        try:
            with httpx.Client(timeout=1.5) as client:
                client.post(f'{self.backend_url}/api/v1/telemetry', json=payload)
        except Exception:
            pass


def main(args=None):
    rclpy.init(args=args)
    node = DashboardBridgeNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

