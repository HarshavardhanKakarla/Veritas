import asyncio
import base64
import io
import math
from datetime import datetime, timezone
from typing import Awaitable, Callable, Dict, List, Optional

from PIL import Image, ImageDraw

from app.database import SessionLocal
from app.models import AuditRun, Discrepancy, ExpectedInventory, ObservedItem, ShelfSlot


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _render_mock_camera_frame(
    slot_id: str,
    stage: str,
    sku: str,
    qty: int,
    occupancy_pct: float,
    is_discrepancy: bool,
) -> str:
    img = Image.new("RGB", (640, 360), (15, 23, 42))
    draw = ImageDraw.Draw(img)

    draw.rectangle([40, 60, 600, 310], fill=(30, 41, 59), outline=(71, 85, 105), width=2)
    draw.line([40, 195, 600, 195], fill=(234, 88, 12), width=6)

    box_color = (239, 68, 68) if is_discrepancy else (34, 197, 94)
    for i in range(max(0, min(qty, 5))):
        x1 = 75 + i * 102
        y1 = 115
        x2 = x1 + 84
        y2 = 190
        draw.rectangle([x1, y1, x2, y2], fill=(180, 145, 105), outline=box_color, width=3)
        draw.rectangle([x1 + 14, y1 + 18, x2 - 14, y2 - 18], fill=(248, 250, 252))
        draw.text((x1 + 18, y1 + 32), sku[:8], fill=(15, 23, 42))

    draw.rectangle([0, 0, 640, 36], fill=(2, 6, 23))
    draw.text((14, 11), f"CAM_LOWER | SLOT: {slot_id} | {stage}", fill=(226, 232, 240))
    draw.text((430, 11), f"OCC: {occupancy_pct:.1f}%", fill=(56, 189, 248))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=75)
    return base64.b64encode(buf.getvalue()).decode("ascii")


async def run_simulated_audit(
    audit_id: str,
    broadcast_telemetry: Callable[[Dict], Awaitable[None]],
    aisle: Optional[str] = None,
    slot_ids: Optional[List[str]] = None,
    step_delay: float = 0.14,
):
    """Runs an async simulated AMR audit inside the backend and streams telemetry."""
    with SessionLocal() as db:
        query = db.query(ShelfSlot)
        if aisle:
            query = query.filter(ShelfSlot.aisle == aisle)
        if slot_ids:
            query = query.filter(ShelfSlot.slot_id.in_(slot_ids))
        slots = query.order_by(ShelfSlot.aisle, ShelfSlot.slot_id).all()
        waypoints = []
        for s in slots:
            exp = db.query(ExpectedInventory).filter(ExpectedInventory.slot_id == s.slot_id).first()
            waypoints.append(
                {
                    "slot_id": s.slot_id,
                    "wx": float(s.waypoint_x),
                    "wy": float(s.waypoint_y),
                    "wyaw": float(s.waypoint_yaw),
                    "exp_sku": exp.sku if exp else "SKU-UNKNOWN",
                    "exp_qty": int(exp.expected_qty) if exp else 0,
                }
            )

    curr_x, curr_y, curr_yaw = -7.0, 0.0, 0.0
    slot_anomalies = {
        "A1-R01-T2-S1": ("MISSING_ITEM", "SKU-ELEC02", 1, 32.0, 0.91),
        "B1-R03-T1-S1": ("WRONG_PLACEMENT", "SKU-PACK01", 4, 78.0, 0.89),
        "B2-R04-T1-S1": ("LOW_CONFIDENCE_REVIEW", "SKU-PACK01", 6, 85.0, 0.46),
        "C1-R05-T1-S1": ("MISSING_ITEM", "SKU-PACK02", 2, 44.0, 0.92),
    }

    for idx, wp in enumerate(waypoints):
        slot_id = wp["slot_id"]
        tx, ty, tyaw = wp["wx"], wp["wy"], wp["wyaw"]
        exp_sku, exp_qty = wp["exp_sku"], wp["exp_qty"]

        steps = 8
        heading = math.atan2(ty - curr_y, tx - curr_x)
        for s in range(1, steps + 1):
            t = s / steps
            px, py = _lerp(curr_x, tx, t), _lerp(curr_y, ty, t)
            pyaw = heading if s < steps else tyaw
            frame = _render_mock_camera_frame(slot_id, "NAVIGATING", exp_sku, exp_qty, 0.0, False)
            await broadcast_telemetry(
                {
                    "pose": {"x": round(px, 3), "y": round(py, 3), "yaw": round(pyaw, 3)},
                    "nav_status": f"NAVIGATING:{slot_id}:{idx+1}/{len(waypoints)}",
                    "frame_b64": frame,
                }
            )
            await asyncio.sleep(step_delay)

        curr_x, curr_y, curr_yaw = tx, ty, tyaw

        dwell_frame = _render_mock_camera_frame(slot_id, "DWELLING", exp_sku, exp_qty, 0.0, False)
        await broadcast_telemetry(
            {
                "pose": {"x": round(curr_x, 3), "y": round(curr_y, 3), "yaw": round(curr_yaw, 3)},
                "nav_status": f"DWELLING:{slot_id}",
                "frame_b64": dwell_frame,
            }
        )
        await asyncio.sleep(step_delay * 2)

        if slot_id in slot_anomalies:
            disc_type, obs_sku, obs_qty, occ, conf = slot_anomalies[slot_id]
            is_disc = True
        else:
            disc_type, obs_sku, obs_qty, occ, conf = None, exp_sku, exp_qty, 82.5, 0.95
            is_disc = False

        scan_frame = _render_mock_camera_frame(slot_id, "SCANNING", obs_sku, obs_qty, occ, is_disc)
        await broadcast_telemetry(
            {
                "pose": {"x": round(curr_x, 3), "y": round(curr_y, 3), "yaw": round(curr_yaw, 3)},
                "nav_status": f"SCANNING:{slot_id}",
                "frame_b64": scan_frame,
            }
        )

        with SessionLocal() as db:
            run = db.get(AuditRun, audit_id)
            if run:
                db.add(
                    ObservedItem(
                        audit_id=audit_id,
                        slot_id=slot_id,
                        detected_sku=obs_sku,
                        observed_qty=obs_qty,
                        occupancy_pct=occ,
                        confidence=conf,
                        evidence_image_path=f"/data/evidence/{audit_id}_{slot_id}.jpg",
                    )
                )
                run.total_slots_scanned += 1
                if disc_type:
                    db.add(
                        Discrepancy(
                            audit_id=audit_id,
                            slot_id=slot_id,
                            discrepancy_type=disc_type,
                            expected_sku=exp_sku,
                            observed_sku=obs_sku,
                            expected_qty=exp_qty,
                            observed_qty=obs_qty,
                            confidence=conf,
                        )
                    )
                    run.discrepancy_count += 1
                db.commit()

        await asyncio.sleep(step_delay * 2)

    with SessionLocal() as db:
        run = db.get(AuditRun, audit_id)
        if run:
            run.status = "COMPLETED"
            run.completed_at = datetime.now(timezone.utc)
            db.commit()

    done_frame = _render_mock_camera_frame("DOCK", "COMPLETED", "DONE", 0, 0.0, False)
    await broadcast_telemetry(
        {
            "pose": {"x": round(curr_x, 3), "y": round(curr_y, 3), "yaw": round(curr_yaw, 3)},
            "nav_status": f"COMPLETED:{audit_id}",
            "frame_b64": done_frame,
        }
    )

