from collections import deque
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from std_srvs.srv import Trigger
import message_filters


class InventoryScannerNode(Node):
    """Buffers synchronized RGB-D frames and dispatches scan bursts on trigger."""

    def __init__(self):
        super().__init__('inventory_scanner_node')
        self.declare_parameter('burst_size', 5)
        self.burst_size = int(self.get_parameter('burst_size').value)

        self.frame_buffer = deque(maxlen=self.burst_size)
        self.active_audit_id = ''
        self.active_slot_id = ''

        self.rgb_sub = message_filters.Subscriber(self, Image, '/camera_lower/image_raw')
        self.depth_sub = message_filters.Subscriber(self, Image, '/camera_lower/depth/image_raw')
        self.sync = message_filters.ApproximateTimeSynchronizer(
            [self.rgb_sub, self.depth_sub], queue_size=10, slop=0.1
        )
        self.sync.registerCallback(self._rgbd_callback)

        self.create_subscription(String, '/audit/active_slot', self._slot_callback, 10)
        self.scan_rgb_pub = self.create_publisher(Image, '/perception/scan_burst/rgb', 10)
        self.scan_depth_pub = self.create_publisher(Image, '/perception/scan_burst/depth', 10)
        self.scan_meta_pub = self.create_publisher(String, '/perception/scan_meta', 10)

        self.trigger_srv = self.create_service(Trigger, '/perception/trigger_scan', self._handle_trigger)
        self.get_logger().info('InventoryScannerNode ready.')

    def _slot_callback(self, msg: String):
        parts = msg.data.split('|', 1)
        if len(parts) == 2:
            self.active_audit_id, self.active_slot_id = parts

    def _rgbd_callback(self, rgb_msg: Image, depth_msg: Image):
        self.frame_buffer.append((rgb_msg, depth_msg))

    def _handle_trigger(self, request, response):
        if not self.frame_buffer:
            response.success = False
            response.message = 'No synchronized RGB-D frames available in buffer.'
            return response

        frames = list(self.frame_buffer)
        self.scan_meta_pub.publish(
            String(data=f'{self.active_audit_id}|{self.active_slot_id}|{len(frames)}')
        )
        for rgb_msg, depth_msg in frames:
            self.scan_rgb_pub.publish(rgb_msg)
            self.scan_depth_pub.publish(depth_msg)

        response.success = True
        response.message = f'Dispatched {len(frames)} RGB-D frames for slot {self.active_slot_id}.'
        return response


def main(args=None):
    rclpy.init(args=args)
    node = InventoryScannerNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

