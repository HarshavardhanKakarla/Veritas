export interface Slot {
  slot_id: string;
  aisle: string;
  rack_id: string;
  tier: number;
  map_x: number;
  map_y: number;
  map_z: number;
  waypoint_x: number;
  waypoint_y: number;
  waypoint_yaw: number;
  expected_sku: string | null;
  expected_qty: number;
}

export interface Discrepancy {
  discrepancy_id: number;
  audit_id: string;
  slot_id: string;
  discrepancy_type: string;
  expected_sku: string | null;
  observed_sku: string | null;
  expected_qty: number;
  observed_qty: number;
  confidence: number;
  resolved: boolean;
  created_at: string;
}

export interface AuditRun {
  audit_id: string;
  started_at: string;
  completed_at: string | null;
  status: string;
  total_slots_scanned: number;
  discrepancy_count: number;
}

export interface Telemetry {
  pose: { x: number; y: number; yaw: number };
  nav_status: string;
  frame_b64: string;
}

