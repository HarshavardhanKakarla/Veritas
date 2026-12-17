from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from app.database import Base


class ProductCatalog(Base):
    __tablename__ = "products_catalog"

    sku = Column(String(32), primary_key=True)
    name = Column(String(128), nullable=False)
    category = Column(String(64))
    barcode_value = Column(String(64), unique=True)
    unit_width_cm = Column(Float)
    unit_height_cm = Column(Float)
    unit_depth_cm = Column(Float)


class ShelfSlot(Base):
    __tablename__ = "shelf_slots"

    slot_id = Column(String(32), primary_key=True)
    aisle = Column(String(16), nullable=False)
    rack_id = Column(String(16), nullable=False)
    tier = Column(Integer, nullable=False)
    map_x = Column(Float, nullable=False)
    map_y = Column(Float, nullable=False)
    map_z = Column(Float, nullable=False)
    waypoint_x = Column(Float, nullable=False)
    waypoint_y = Column(Float, nullable=False)
    waypoint_yaw = Column(Float, nullable=False)


class ExpectedInventory(Base):
    __tablename__ = "expected_inventory"

    slot_id = Column(String(32), ForeignKey("shelf_slots.slot_id"), primary_key=True)
    sku = Column(String(32), ForeignKey("products_catalog.sku"), primary_key=True)
    expected_qty = Column(Integer, nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class AuditRun(Base):
    __tablename__ = "audit_runs"

    audit_id = Column(String(64), primary_key=True)
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime, nullable=True)
    status = Column(String(24), default="IN_PROGRESS")
    total_slots_scanned = Column(Integer, default=0)
    discrepancy_count = Column(Integer, default=0)


class ObservedItem(Base):
    __tablename__ = "observed_items"

    obs_id = Column(Integer, primary_key=True, autoincrement=True)
    audit_id = Column(String(64), ForeignKey("audit_runs.audit_id"), nullable=False)
    slot_id = Column(String(32), ForeignKey("shelf_slots.slot_id"), nullable=False)
    detected_sku = Column(String(32), nullable=True)
    observed_qty = Column(Integer, nullable=False)
    occupancy_pct = Column(Float, nullable=True)
    confidence = Column(Float, nullable=False)
    evidence_image_path = Column(Text, nullable=True)
    observed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Discrepancy(Base):
    __tablename__ = "discrepancies"

    discrepancy_id = Column(Integer, primary_key=True, autoincrement=True)
    audit_id = Column(String(64), ForeignKey("audit_runs.audit_id"), nullable=False)
    slot_id = Column(String(32), ForeignKey("shelf_slots.slot_id"), nullable=False)
    discrepancy_type = Column(String(32), nullable=False)
    expected_sku = Column(String(32), nullable=True)
    observed_sku = Column(String(32), nullable=True)
    expected_qty = Column(Integer, nullable=True)
    observed_qty = Column(Integer, nullable=True)
    confidence = Column(Float, nullable=True)
    resolved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

