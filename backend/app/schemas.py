from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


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

    class Config:
        from_attributes = True


class AuditRunOut(BaseModel):
    audit_id: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    status: str
    total_slots_scanned: int
    discrepancy_count: int

    class Config:
        from_attributes = True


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

