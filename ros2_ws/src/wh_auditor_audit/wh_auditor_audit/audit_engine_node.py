import rclpy
from rclpy.node import Node
from wh_auditor_interfaces.msg import SlotObservation, AuditDiscrepancy
from wh_auditor_interfaces.srv import GetExpectedInventory

from wh_auditor_audit.discrepancy_logic import (
    ObservedItemRecord,
    evaluate_slot_discrepancies,
)


class AuditEngineNode(Node):
    """Compares SlotObservations against expected inventory and emits discrepancies."""

    def __init__(self):
        super().__init__('audit_engine_node')
        self.declare_parameter('confidence_threshold', 0.55)
        self.conf_threshold = float(self.get_parameter('confidence_threshold').value)

        self.expected_client = self.create_client(GetExpectedInventory, '/inventory/get_expected')
        self.obs_sub = self.create_subscription(
            SlotObservation, '/perception/slot_observation', self._obs_callback, 10
        )
        self.disc_pub = self.create_publisher(AuditDiscrepancy, '/audit/discrepancies', 10)
        self.get_logger().info('AuditEngineNode initialized.')

    def _obs_callback(self, msg: SlotObservation):
        if not self.expected_client.wait_for_service(timeout_sec=2.0):
            self.get_logger().warn('GetExpectedInventory service unavailable.')
            return

        req = GetExpectedInventory.Request()
        req.slot_id = msg.slot_id
        future = self.expected_client.call_async(req)
        future.add_done_callback(lambda fut: self._evaluate(msg, fut.result()))

    def _evaluate(self, msg: SlotObservation, exp_res):
        if not exp_res or not exp_res.success:
            self.get_logger().warn(f'No expected record for slot {msg.slot_id}')
            return

        records = [
            ObservedItemRecord(
                sku=item.sku,
                quantity=int(item.quantity),
                detection_confidence=float(item.detection_confidence),
                id_confidence=float(item.id_confidence),
                id_source=item.id_source,
            )
            for item in msg.items
        ]

        disc = evaluate_slot_discrepancies(
            slot_id=msg.slot_id,
            expected_sku=exp_res.expected_sku,
            expected_qty=int(exp_res.expected_qty),
            items=records,
            composite_confidence=float(msg.composite_confidence),
            confidence_threshold=self.conf_threshold,
        )

        if disc:
            out = AuditDiscrepancy()
            out.header = msg.header
            out.audit_id = msg.audit_id
            out.slot_id = disc.slot_id
            out.discrepancy_type = disc.discrepancy_type
            out.expected_sku = disc.expected_sku
            out.observed_sku = disc.observed_sku
            out.expected_qty = disc.expected_qty
            out.observed_qty = disc.observed_qty
            out.confidence = float(disc.confidence)
            self.disc_pub.publish(out)
            self.get_logger().warn(
                f'Discrepancy [{disc.discrepancy_type}] at {disc.slot_id}: '
                f'expected {disc.expected_sku}x{disc.expected_qty}, '
                f'observed {disc.observed_sku}x{disc.observed_qty}'
            )


def main(args=None):
    rclpy.init(args=args)
    node = AuditEngineNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

