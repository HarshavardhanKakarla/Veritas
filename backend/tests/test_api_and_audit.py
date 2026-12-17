import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ros2_ws", "src", "wh_auditor_audit")),
)

from app.database import Base, SessionLocal, engine
from app.main import (
    create_slot,
    delete_slot,
    export_report,
    list_slots,
    record_discrepancy,
    record_observation,
    start_audit,
    update_slot,
)
from app.schemas import AuditScopeIn, DiscrepancyIn, ObservationIn, SlotCreateIn, SlotUpdateIn
from scripts_helper import ensure_seeded
from wh_auditor_audit.discrepancy_logic import ObservedItemRecord, evaluate_slot_discrepancies


def test_discrepancy_state_machine():
    # Missing item
    res = evaluate_slot_discrepancies(
        "A1-R01-T1-S1", "SKU-ELEC01", 4,
        [ObservedItemRecord("SKU-ELEC01", 2, 0.9, 1.0, "BARCODE")], 0.92
    )
    assert res is not None and res.discrepancy_type == "MISSING_ITEM"
    assert res.observed_qty == 2

    # Wrong placement
    res2 = evaluate_slot_discrepancies(
        "A1-R01-T1-S1", "SKU-ELEC01", 4,
        [ObservedItemRecord("SKU-PACK01", 4, 0.9, 1.0, "BARCODE")], 0.95
    )
    assert res2 is not None and res2.discrepancy_type == "WRONG_PLACEMENT"

    # Low confidence review
    res3 = evaluate_slot_discrepancies(
        "A1-R01-T1-S1", "SKU-ELEC01", 4,
        [ObservedItemRecord("SKU-ELEC01", 4, 0.4, 0.0, "CLASS_ONLY")], 0.41
    )
    assert res3 is not None and res3.discrepancy_type == "LOW_CONFIDENCE_REVIEW"

    # Exact match -> None
    res4 = evaluate_slot_discrepancies(
        "A1-R01-T1-S1", "SKU-ELEC01", 4,
        [ObservedItemRecord("SKU-ELEC01", 4, 0.95, 1.0, "BARCODE")], 0.96
    )
    assert res4 is None


def test_api_audit_lifecycle():
    Base.metadata.create_all(bind=engine)
    ensure_seeded()

    with SessionLocal() as db:
        slots = list_slots(db=db)
        assert len(slots) >= 6

        started = start_audit(scope=None, db=db)
        audit_id = started.audit_id

        aisle_a = start_audit(scope=AuditScopeIn(aisle="A"), db=db)
        assert len(aisle_a.waypoints) == 3
        assert all(w.aisle == "A" for w in aisle_a.waypoints)

        obs_res = record_observation(
            audit_id=audit_id,
            obs=ObservationIn(
                slot_id="A1-R01-T1-S1",
                detected_sku="SKU-ELEC01",
                observed_qty=2,
                occupancy_pct=48.5,
                confidence=0.91,
            ),
            db=db,
        )
        assert obs_res["status"] == "recorded"

        disc_res = record_discrepancy(
            audit_id=audit_id,
            disc=DiscrepancyIn(
                slot_id="A1-R01-T1-S1",
                discrepancy_type="MISSING_ITEM",
                expected_sku="SKU-ELEC01",
                observed_sku="SKU-ELEC01",
                expected_qty=4,
                observed_qty=2,
                confidence=0.91,
            ),
            db=db,
        )
        assert disc_res.discrepancy_type == "MISSING_ITEM"

        pdf_resp = export_report(audit_id=audit_id, format="pdf", db=db)
        assert pdf_resp.body.startswith(b"%PDF")

        csv_resp = export_report(audit_id=audit_id, format="csv", db=db)
        assert b"MISSING_ITEM" in csv_resp.body


def test_warehouse_slot_crud():
    Base.metadata.create_all(bind=engine)
    ensure_seeded()

    with SessionLocal() as db:
        # Clean up if left over from an interrupted run
        try:
            delete_slot("D1-TEST-T1-S1", db=db)
        except Exception:
            pass

        created = create_slot(
            SlotCreateIn(
                slot_id="D1-TEST-T1-S1",
                aisle="d",
                rack_id="rack_D1",
                tier=1,
                map_x=8.5,
                map_y=3.0,
                waypoint_x=8.5,
                waypoint_y=1.9,
                expected_sku="SKU-NEW99",
                expected_qty=5,
            ),
            db=db,
        )
        assert created.aisle == "D"
        assert created.expected_sku == "SKU-NEW99"
        assert created.expected_qty == 5

        updated = update_slot(
            "D1-TEST-T1-S1",
            SlotUpdateIn(expected_qty=9, map_x=9.0),
            db=db,
        )
        assert updated.expected_qty == 9
        assert updated.map_x == 9.0

        deleted = delete_slot("D1-TEST-T1-S1", db=db)
        assert deleted["status"] == "deleted"
