import json
import sqlite3
import httpx
import rclpy
from rclpy.node import Node
from wh_auditor_interfaces.msg import SlotObservation, AuditDiscrepancy
from wh_auditor_interfaces.srv import GetExpectedInventory


class DbSyncNode(Node):
    """Bridges ROS 2 audit events to FastAPI with an offline SQLite retry buffer."""

    def __init__(self):
        super().__init__('db_sync_node')
        self.declare_parameter('backend_url', 'http://localhost:8000')
        self.declare_parameter('buffer_db', '/tmp/veritas_sync_buffer.db')

        self.backend_url = self.get_parameter('backend_url').value
        self.buffer_db = self.get_parameter('buffer_db').value
        self._init_buffer()

        self.create_service(GetExpectedInventory, '/inventory/get_expected', self._handle_get_expected)
        self.create_subscription(SlotObservation, '/perception/slot_observation', self._obs_cb, 10)
        self.create_subscription(AuditDiscrepancy, '/audit/discrepancies', self._disc_cb, 10)
        self.create_timer(5.0, self._flush_buffer)
        self.get_logger().info('DbSyncNode initialized.')

    def _init_buffer(self):
        with sqlite3.connect(self.buffer_db) as conn:
            conn.execute(
                'CREATE TABLE IF NOT EXISTS pending_events '
                '(id INTEGER PRIMARY KEY AUTOINCREMENT, endpoint TEXT, payload TEXT)'
            )

    def _enqueue(self, endpoint: str, payload: dict):
        with sqlite3.connect(self.buffer_db) as conn:
            conn.execute(
                'INSERT INTO pending_events (endpoint, payload) VALUES (?, ?)',
                (endpoint, json.dumps(payload)),
            )

    def _handle_get_expected(self, request, response):
        try:
            with httpx.Client(timeout=3.0) as client:
                r = client.get(f'{self.backend_url}/api/v1/slots/{request.slot_id}')
                if r.status_code == 200:
                    data = r.json()
                    response.success = True
                    response.expected_sku = data.get('expected_sku') or ''
                    response.expected_qty = int(data.get('expected_qty') or 0)
                    return response
        except Exception as exc:
            self.get_logger().error(f'Backend lookup failed: {exc}')
        response.success = False
        response.expected_sku = ''
        response.expected_qty = 0
        return response

    def _obs_cb(self, msg: SlotObservation):
        primary_sku = msg.items[0].sku if msg.items else ''
        total_qty = sum(int(i.quantity) for i in msg.items)
        payload = {
            'slot_id': msg.slot_id,
            'detected_sku': primary_sku or None,
            'observed_qty': total_qty,
            'occupancy_pct': float(msg.shelf_occupancy_pct),
            'confidence': float(msg.composite_confidence),
            'evidence_image_path': msg.evidence_image_path,
        }
        self._post_or_buffer(f'/api/v1/audits/{msg.audit_id}/observations', payload)

    def _disc_cb(self, msg: AuditDiscrepancy):
        payload = {
            'slot_id': msg.slot_id,
            'discrepancy_type': msg.discrepancy_type,
            'expected_sku': msg.expected_sku,
            'observed_sku': msg.observed_sku,
            'expected_qty': int(msg.expected_qty),
            'observed_qty': int(msg.observed_qty),
            'confidence': float(msg.confidence),
        }
        self._post_or_buffer(f'/api/v1/audits/{msg.audit_id}/discrepancies', payload)

    def _post_or_buffer(self, endpoint: str, payload: dict):
        try:
            with httpx.Client(timeout=3.0) as client:
                r = client.post(f'{self.backend_url}{endpoint}', json=payload)
                r.raise_for_status()
        except Exception:
            self._enqueue(endpoint, payload)

    def _flush_buffer(self):
        with sqlite3.connect(self.buffer_db) as conn:
            rows = conn.execute('SELECT id, endpoint, payload FROM pending_events ORDER BY id LIMIT 20').fetchall()
            if not rows:
                return
            sent_ids = []
            with httpx.Client(timeout=3.0) as client:
                for row_id, endpoint, payload_str in rows:
                    try:
                        r = client.post(f'{self.backend_url}{endpoint}', json=json.loads(payload_str))
                        r.raise_for_status()
                        sent_ids.append(row_id)
                    except Exception:
                        break
            if sent_ids:
                conn.executemany('DELETE FROM pending_events WHERE id = ?', [(i,) for i in sent_ids])


def main(args=None):
    rclpy.init(args=args)
    node = DbSyncNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

