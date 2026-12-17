"""Simulates a ROS 2 AMR audit mission against the FastAPI backend for local dashboard testing."""
import argparse
import base64
import io
import math
import time
from typing import Tuple

import httpx
from PIL import Image, ImageDraw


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

    # Shelf background
    draw.rectangle([40, 60, 600, 310], fill=(30, 41, 59), outline=(71, 85, 105), width=2)
    draw.line([40, 195, 600, 195], fill=(234, 88, 12), width=6)

    # Draw simulated boxes
    box_color = (239, 68, 68) if is_discrepancy else (34, 197, 94)
    count_to_draw = max(0, min(qty, 5))
    for i in range(count_to_draw):
        x1 = 75 + i * 102
        y1 = 115
        x2 = x1 + 84
        y2 = 190
        draw.rectangle([x1, y1, x2, y2], fill=(180, 145, 105), outline=box_color, width=3)
        draw.rectangle([x1 + 14, y1 + 18, x2 - 14, y2 - 18], fill=(248, 250, 252))
        draw.text((x1 + 18, y1 + 32), sku[:8], fill=(15, 23, 42))

    # HUD overlay
    draw.rectangle([0, 0, 640, 36], fill=(2, 6, 23))
    draw.text((14, 11), f"CAM_LOWER | SLOT: {slot_id} | {stage}", fill=(226, 232, 240))
    draw.text((430, 11), f"OCC: {occupancy_pct:.1f}%", fill=(56, 189, 248))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _send_telemetry(client: httpx.Client, base_url: str, pose: Tuple[float, float, float], status: str, frame_b64: str):
    x, y, yaw = pose
    client.post(
        f"{base_url}/api/v1/telemetry",
        json={
            "pose": {"x": round(x, 3), "y": round(y, 3), "yaw": round(yaw, 3)},
            "nav_status": status,
            "frame_b64": frame_b64,
        },
        timeout=3.0,
    )


def run_simulation(base_url: str, step_delay: float):
    with httpx.Client() as client:
        start_res = client.post(f"{base_url}/api/v1/audits/start", timeout=5.0)
        start_res.raise_for_status()
        payload = start_res.json()
        audit_id = payload["audit_id"]
        waypoints = payload["waypoints"]
        print(f"Started simulated audit #{audit_id} with {len(waypoints)} waypoints.")

        curr_x, curr_y, curr_yaw = -7.0, 0.0, 0.0

        # Deterministic anomaly scenarios for demonstration
        anomalies = {
            1: ("MISSING_ITEM", "SKU-ELEC02", 1, 32.0, 0.91),
            3: ("WRONG_PLACEMENT", "SKU-PACK01", 4, 78.0, 0.89),
            4: ("LOW_CONFIDENCE_REVIEW", "SKU-PACK01", 6, 85.0, 0.46),
        }

        for idx, wp in enumerate(waypoints):
            slot_id = wp["slot_id"]
            tx, ty, tyaw = float(wp["waypoint_x"]), float(wp["waypoint_y"]), float(wp["waypoint_yaw"])
            exp_sku = wp.get("expected_sku") or "SKU-UNKNOWN"
            exp_qty = int(wp.get("expected_qty") or 0)

            # 1. Navigate smoothly toward waypoint
            steps = 12
            heading = math.atan2(ty - curr_y, tx - curr_x)
            for s in range(1, steps + 1):
                t = s / steps
                px = _lerp(curr_x, tx, t)
                py = _lerp(curr_y, ty, t)
                pyaw = heading if s < steps else tyaw
                frame = _render_mock_camera_frame(slot_id, "NAVIGATING", exp_sku, exp_qty, 0.0, False)
                _send_telemetry(client, base_url, (px, py, pyaw), f"NAVIGATING:{slot_id}:{idx+1}/{len(waypoints)}", frame)
                time.sleep(step_delay)

            curr_x, curr_y, curr_yaw = tx, ty, tyaw

            # 2. Dwell
            dwell_frame = _render_mock_camera_frame(slot_id, "DWELLING", exp_sku, exp_qty, 0.0, False)
            _send_telemetry(client, base_url, (curr_x, curr_y, curr_yaw), f"DWELLING:{slot_id}", dwell_frame)
            time.sleep(step_delay * 3)

            # 3. Scan & evaluate
            if idx in anomalies:
                disc_type, obs_sku, obs_qty, occ, conf = anomalies[idx]
                is_disc = True
            else:
                disc_type, obs_sku, obs_qty, occ, conf = None, exp_sku, exp_qty, 82.5, 0.95
                is_disc = False

            scan_frame = _render_mock_camera_frame(slot_id, "SCANNING", obs_sku, obs_qty, occ, is_disc)
            _send_telemetry(client, base_url, (curr_x, curr_y, curr_yaw), f"SCANNING:{slot_id}", scan_frame)

            client.post(
                f"{base_url}/api/v1/audits/{audit_id}/observations",
                json={
                    "slot_id": slot_id,
                    "detected_sku": obs_sku,
                    "observed_qty": obs_qty,
                    "occupancy_pct": occ,
                    "confidence": conf,
                    "evidence_image_path": f"/data/evidence/{audit_id}_{slot_id}.jpg",
                },
                timeout=3.0,
            )

            if disc_type:
                client.post(
                    f"{base_url}/api/v1/audits/{audit_id}/discrepancies",
                    json={
                        "slot_id": slot_id,
                        "discrepancy_type": disc_type,
                        "expected_sku": exp_sku,
                        "observed_sku": obs_sku,
                        "expected_qty": exp_qty,
                        "observed_qty": obs_qty,
                        "confidence": conf,
                    },
                    timeout=3.0,
                )
                print(f"  [!] Flagged {disc_type} at {slot_id} (conf={conf:.2f})")
            else:
                print(f"  [OK] Verified {slot_id}: {obs_sku} x{obs_qty}")

            time.sleep(step_delay * 2)

        client.post(f"{base_url}/api/v1/audits/{audit_id}/complete", timeout=5.0)
        final_frame = _render_mock_camera_frame("DOCK", "COMPLETED", "DONE", 0, 0.0, False)
        _send_telemetry(client, base_url, (curr_x, curr_y, curr_yaw), f"COMPLETED:{audit_id}", final_frame)
        print(f"Audit #{audit_id} completed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend-url", default="http://localhost:8000")
    parser.add_argument("--step-delay", type=float, default=0.12)
    args = parser.parse_args()
    run_simulation(args.backend_url, args.step_delay)

