from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class SlotOut(BaseModel):
    slot_id: str
    aisle: str
    rack_id: str
    tier: int
    map_x: float
    map_y: float
    map_z: float
    waypoint_x: float
    waypoint_y: float
    waypoint_yaw: float
    expected_sku: Optional[str] = None
    expected_qty: int = 0


class SlotCreateIn(BaseModel):
    slot_id: str
    aisle: str
    rack_id: str
    tier: int = 1
    map_x: float
    map_y: float
    map_z: float = 0.35
    waypoint_x: float
    waypoint_y: float
    waypoint_yaw: float = 1.57
    expected_sku: Optional[str] = None
    expected_qty: int = 0


class SlotUpdateIn(BaseModel):
    aisle: Optional[str] = None
    rack_id: Optional[str] = None
    tier: Optional[int] = None
    map_x: Optional[float] = None
    map_y: Optional[float] = None
    map_z: Optional[float] = None
    waypoint_x: Optional[float] = None
    waypoint_y: Optional[float] = None
    waypoint_yaw: Optional[float] = None
    expected_sku: Optional[str] = None
    expected_qty: Optional[int] = None


class ProductOut(BaseModel):
    sku: str
    name: str
    category: Optional[str] = None
    barcode_value: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ObservationIn(BaseModel):
    slot_id: str
    detected_sku: Optional[str] = None
    observed_qty: int
    occupancy_pct: Optional[float] = None
    confidence: float
    evidence_image_path: Optional[str] = None


class DiscrepancyIn(BaseModel):
    slot_id: str
    discrepancy_type: str
    expected_sku: Optional[str] = None
    observed_sku: Optional[str] = None
    expected_qty: Optional[int] = 0
    observed_qty: Optional[int] = 0
    confidence: float


class DiscrepancyOut(DiscrepancyIn):
    discrepancy_id: int
    audit_id: str
    resolved: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuditRunOut(BaseModel):
    audit_id: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    status: str
    total_slots_scanned: int
    discrepancy_count: int

    model_config = ConfigDict(from_attributes=True)


class StartAuditResponse(BaseModel):
    audit_id: str
    waypoints: List[SlotOut]


class AuditScopeIn(BaseModel):
    aisle: Optional[str] = None
    slot_ids: Optional[List[str]] = None


class TelemetryIn(BaseModel):
    pose: dict
    nav_status: str
    frame_b64: str = ""

