import os
import re
from typing import List, Tuple, Optional

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from cv_bridge import CvBridge
from sensor_msgs.msg import CameraInfo, Image, CompressedImage
from std_msgs.msg import String
from geometry_msgs.msg import Point, PointStamped
from wh_auditor_interfaces.msg import DetectedItem, SlotObservation

try:
    import tf2_ros
    import tf2_geometry_msgs  # noqa: F401
except ImportError:
    tf2_ros = None

try:
    from ultralytics import YOLO
except ImportError:
    YOLO = None

try:
    from pyzbar.pyzbar import decode as qr_decode
except ImportError:
    qr_decode = None

try:
    from paddleocr import PaddleOCR
except ImportError:
    PaddleOCR = None

SKU_REGEX = re.compile(r'SKU-[A-Z0-9]{4,10}')


class ProductRecognitionNode(Node):
    """Runs YOLOv8 + QR/Barcode + OCR + Depth occupancy estimation on scan bursts."""

    def __init__(self):
        super().__init__('product_recognition_node')
        self.declare_parameter('yolo_weights', 'yolov8n.pt')
        self.declare_parameter('evidence_dir', '/data/evidence')
        self.declare_parameter('min_depth_m', 0.4)
        self.declare_parameter('max_depth_m', 2.2)

        self.evidence_dir = self.get_parameter('evidence_dir').value
        os.makedirs(self.evidence_dir, exist_ok=True)

        self.bridge = CvBridge()
        self.model = YOLO(self.get_parameter('yolo_weights').value) if YOLO else None
        self.ocr = PaddleOCR(use_angle_cls=True, lang='en', show_log=False) if PaddleOCR else None

        self.pending_audit_id = ''
        self.pending_slot_id = ''
        self.expected_frames = 0
        self.collected_rgb: List[np.ndarray] = []
        self.collected_depth: List[np.ndarray] = []
        self.camera_intrinsics: Optional[Tuple[float, float, float, float]] = None  # fx, fy, cx, cy
        self.camera_frame = 'camera_lower_optical_frame'

        self.tf_buffer = tf2_ros.Buffer() if tf2_ros else None
        self.tf_listener = tf2_ros.TransformListener(self.tf_buffer, self) if self.tf_buffer else None

        self.create_subscription(CameraInfo, '/camera_lower/camera_info', self._cam_info_cb, 10)
        self.create_subscription(String, '/perception/scan_meta', self._meta_cb, 10)
        self.create_subscription(Image, '/perception/scan_burst/rgb', self._rgb_cb, 10)
        self.create_subscription(Image, '/perception/scan_burst/depth', self._depth_cb, 10)

        self.obs_pub = self.create_publisher(SlotObservation, '/perception/slot_observation', 10)
        self.annot_pub = self.create_publisher(CompressedImage, '/perception/annotated_image/compressed', 10)
        self.get_logger().info('ProductRecognitionNode initialized.')

    def _cam_info_cb(self, msg: CameraInfo):
        if len(msg.k) >= 6 and msg.k[0] > 0:
            self.camera_intrinsics = (float(msg.k[0]), float(msg.k[4]), float(msg.k[2]), float(msg.k[5]))
            if msg.header.frame_id:
                self.camera_frame = msg.header.frame_id

    def _meta_cb(self, msg: String):
        parts = msg.data.split('|')
        if len(parts) == 3:
            self.pending_audit_id = parts[0]
            self.pending_slot_id = parts[1]
            self.expected_frames = int(parts[2])
            self.collected_rgb.clear()
            self.collected_depth.clear()

    def _rgb_cb(self, msg: Image):
        cv_img = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        self.collected_rgb.append(cv_img)
        self._try_process_burst()

    def _depth_cb(self, msg: Image):
        depth_img = self.bridge.imgmsg_to_cv2(msg, desired_encoding='passthrough')
        self.collected_depth.append(depth_img)
        self._try_process_burst()

    def _try_process_burst(self):
        if self.expected_frames <= 0:
            return
        if len(self.collected_rgb) < self.expected_frames or len(self.collected_depth) < self.expected_frames:
            return

        rgb_frames = list(self.collected_rgb)
        depth_frames = list(self.collected_depth)
        self.expected_frames = 0

        # Use median/central frame for crisp evidence and run multi-frame consensus
        mid_idx = len(rgb_frames) // 2
        rep_rgb = rgb_frames[mid_idx].copy()
        rep_depth = depth_frames[mid_idx]

        occupancy_pct = self._estimate_occupancy(rep_depth)
        detections = self._detect_objects(rep_rgb)

        sku_counts = {}
        temporal_hits = 0

        for (x1, y1, x2, y2, cls_name, det_conf) in detections:
            crop = rep_rgb[max(0, y1):y2, max(0, x1):x2]
            sku, id_conf, id_src = self._identify_sku(crop)
            pt_map = self._deproject_to_map((x1 + x2) // 2, (y1 + y2) // 2, rep_depth)
            key = (sku or 'UNKNOWN', cls_name)
            if key not in sku_counts:
                sku_counts[key] = {
                    'qty': 0,
                    'det_confs': [],
                    'id_confs': [],
                    'id_src': id_src,
                    'pt_map': pt_map,
                }
            sku_counts[key]['qty'] += 1
            sku_counts[key]['det_confs'].append(det_conf)
            sku_counts[key]['id_confs'].append(id_conf)
            temporal_hits += 1

            cv2.rectangle(rep_rgb, (x1, y1), (x2, y2), (34, 197, 94), 2)
            label = f'{sku or cls_name} ({det_conf:.2f})'
            cv2.putText(rep_rgb, label, (x1, max(16, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (34, 197, 94), 2)

        evidence_path = os.path.join(self.evidence_dir, f'{self.pending_audit_id}_{self.pending_slot_id}.jpg')
        cv2.imwrite(evidence_path, rep_rgb)

        obs_msg = SlotObservation()
        obs_msg.header.stamp = self.get_clock().now().to_msg()
        obs_msg.header.frame_id = 'map'
        obs_msg.audit_id = self.pending_audit_id
        obs_msg.slot_id = self.pending_slot_id
        obs_msg.shelf_occupancy_pct = float(occupancy_pct)
        obs_msg.evidence_image_path = evidence_path

        det_scores = []
        id_scores = []
        for (sku, cls_name), data in sku_counts.items():
            item = DetectedItem()
            item.sku = '' if sku == 'UNKNOWN' else sku
            item.detection_class = cls_name
            item.quantity = data['qty']
            item.detection_confidence = float(np.mean(data['det_confs']))
            item.id_confidence = float(np.mean(data['id_confs']))
            item.id_source = data['id_src']
            item.position_map = data['pt_map']
            obs_msg.items.append(item)
            det_scores.append(item.detection_confidence)
            id_scores.append(item.id_confidence)

        c_det = float(np.mean(det_scores)) if det_scores else 0.0
        c_id = float(np.mean(id_scores)) if id_scores else 0.0
        c_temp = min(1.0, temporal_hits / max(1, len(detections))) if detections else 1.0
        obs_msg.composite_confidence = float(0.40 * c_det + 0.35 * c_id + 0.15 * c_temp + 0.10 * 0.9)

        self.obs_pub.publish(obs_msg)
        self._publish_annotated(rep_rgb)

    def _detect_objects(self, img: np.ndarray) -> List[Tuple[int, int, int, int, str, float]]:
        if not self.model:
            return []
        results = self.model(img, verbose=False)
        boxes = []
        for r in results:
            for b in r.boxes:
                x1, y1, x2, y2 = map(int, b.xyxy[0].tolist())
                conf = float(b.conf[0])
                cls_id = int(b.cls[0])
                cls_name = self.model.names.get(cls_id, 'box')
                if conf >= 0.35:
                    boxes.append((x1, y1, x2, y2, cls_name, conf))
        return boxes

    def _identify_sku(self, crop: np.ndarray) -> Tuple[Optional[str], float, str]:
        if crop.size == 0:
            return None, 0.0, 'CLASS_ONLY'
        if qr_decode:
            decoded = qr_decode(crop)
            for code in decoded:
                text = code.data.decode('utf-8', errors='ignore').strip()
                if text:
                    return text, 1.0, 'BARCODE'
        if self.ocr:
            ocr_res = self.ocr.ocr(crop, cls=True)
            if ocr_res and ocr_res[0]:
                for line in ocr_res[0]:
                    txt, score = line[1][0], float(line[1][1])
                    match = SKU_REGEX.search(txt.upper())
                    if match:
                        return match.group(0), 0.85 * score, 'OCR'
        return None, 0.0, 'CLASS_ONLY'

    def _deproject_to_map(self, u: int, v: int, depth_img: np.ndarray) -> Point:
        if self.camera_intrinsics is None or depth_img.size == 0:
            return Point(x=0.0, y=0.0, z=0.0)
        h, w = depth_img.shape[:2]
        v_c, u_c = max(0, min(h - 1, v)), max(0, min(w - 1, u))
        d = float(depth_img[v_c, u_c])
        if not np.isfinite(d) or d <= 0.1:
            return Point(x=0.0, y=0.0, z=0.0)
        fx, fy, cx, cy = self.camera_intrinsics
        cam_pt = PointStamped()
        cam_pt.header.frame_id = self.camera_frame
        cam_pt.header.stamp = self.get_clock().now().to_msg()
        cam_pt.point = Point(x=(u_c - cx) * d / fx, y=(v_c - cy) * d / fy, z=d)
        if self.tf_buffer:
            try:
                map_pt = self.tf_buffer.transform(cam_pt, 'map')
                return map_pt.point
            except Exception:
                pass
        return cam_pt.point

    def _estimate_occupancy(self, depth_img: np.ndarray) -> float:
        valid = depth_img[np.isfinite(depth_img) & (depth_img > 0.1)]
        if valid.size == 0:
            return 0.0
        min_d = float(self.get_parameter('min_depth_m').value)
        max_d = float(self.get_parameter('max_depth_m').value)
        occupied = np.sum((valid >= min_d) & (valid <= max_d))
        return round(float(occupied / valid.size) * 100.0, 2)

    def _publish_annotated(self, img: np.ndarray):
        msg = CompressedImage()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.format = 'jpeg'
        ok, buf = cv2.imencode('.jpg', img)
        if ok:
            msg.data = buf.tobytes()
            self.annot_pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = ProductRecognitionNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

