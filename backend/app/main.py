import asyncio
from datetime import datetime, timezone
import os
from typing import List, Optional, Set
import uuid

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.models import AuditRun, Discrepancy, ExpectedInventory, ObservedItem, ProductCatalog, ShelfSlot
from app.schemas import (
    AuditRunOut,
    AuditScopeIn,
    DiscrepancyIn,
    DiscrepancyOut,
    ObservationIn,
    ProductOut,
    SlotCreateIn,
    SlotOut,
    SlotUpdateIn,
    StartAuditResponse,
    TelemetryIn,
)
from app.services.report_gen import generate_csv_report, generate_pdf_report
from app.services.simulator import run_simulated_audit

Base.metadata.create_all(bind=engine)

ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
API_KEY = os.environ.get("API_KEY", "").strip()

app = FastAPI(title="Veritas Warehouse Inventory Auditor API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

simulation_lock = asyncio.Lock()


def require_api_key(x_api_key: Optional[str] = Header(default=None)):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")

latest_telemetry = {
    "pose": {"x": -7.0, "y": 0.0, "yaw": 0.0},
    "nav_status": "IDLE",
    "frame_b64": "",
}
ws_clients: Set[WebSocket] = set()


def _slot_to_out(slot: ShelfSlot, db: Session) -> SlotOut:
    exp = db.query(ExpectedInventory).filter(ExpectedInventory.slot_id == slot.slot_id).first()
    return SlotOut(
        slot_id=slot.slot_id,
        aisle=slot.aisle,
        rack_id=slot.rack_id,
        tier=slot.tier,
        map_x=slot.map_x,
        map_y=slot.map_y,
        map_z=slot.map_z,
        waypoint_x=slot.waypoint_x,
        waypoint_y=slot.waypoint_y,
        waypoint_yaw=slot.waypoint_yaw,
        expected_sku=exp.sku if exp else None,
        expected_qty=exp.expected_qty if exp else 0,
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/products", response_model=List[ProductOut])
def list_products(db: Session = Depends(get_db)):
    return db.query(ProductCatalog).order_by(ProductCatalog.sku).all()


@app.get("/api/v1/slots", response_model=List[SlotOut])
def list_slots(db: Session = Depends(get_db)):
    slots = db.query(ShelfSlot).order_by(ShelfSlot.aisle, ShelfSlot.slot_id).all()
    return [_slot_to_out(s, db) for s in slots]


@app.get("/api/v1/slots/{slot_id}", response_model=SlotOut)
def get_slot(slot_id: str, db: Session = Depends(get_db)):
    slot = db.get(ShelfSlot, slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")
    return _slot_to_out(slot, db)


def _upsert_expected_inventory(db: Session, slot_id: str, sku: Optional[str], qty: int):
    db.query(ExpectedInventory).filter(ExpectedInventory.slot_id == slot_id).delete()
    if sku:
        clean_sku = sku.strip().upper()
        if not db.get(ProductCatalog, clean_sku):
            db.add(ProductCatalog(sku=clean_sku, name=clean_sku, category="Custom", barcode_value=clean_sku))
        db.add(ExpectedInventory(slot_id=slot_id, sku=clean_sku, expected_qty=max(0, int(qty))))


@app.post("/api/v1/slots", response_model=SlotOut, dependencies=[Depends(require_api_key)])
def create_slot(payload: SlotCreateIn, db: Session = Depends(get_db)):
    slot_id = payload.slot_id.strip()
    if db.get(ShelfSlot, slot_id):
        raise HTTPException(status_code=409, detail=f"Slot {slot_id} already exists")
    slot = ShelfSlot(
        slot_id=slot_id,
        aisle=payload.aisle.strip().upper(),
        rack_id=payload.rack_id.strip(),
        tier=payload.tier,
        map_x=payload.map_x,
        map_y=payload.map_y,
        map_z=payload.map_z,
        waypoint_x=payload.waypoint_x,
        waypoint_y=payload.waypoint_y,
        waypoint_yaw=payload.waypoint_yaw,
    )
    db.add(slot)
    db.flush()
    _upsert_expected_inventory(db, slot_id, payload.expected_sku, payload.expected_qty)
    db.commit()
    return _slot_to_out(slot, db)


@app.patch("/api/v1/slots/{slot_id}", response_model=SlotOut, dependencies=[Depends(require_api_key)])
def update_slot(slot_id: str, payload: SlotUpdateIn, db: Session = Depends(get_db)):
    slot = db.get(ShelfSlot, slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")
    data = payload.model_dump(exclude_unset=True)
    exp_sku = data.pop("expected_sku", None)
    exp_qty = data.pop("expected_qty", None)
    has_exp_sku = "expected_sku" in payload.model_fields_set
    has_exp_qty = "expected_qty" in payload.model_fields_set

    for field, val in data.items():
        if field == "aisle" and isinstance(val, str):
            val = val.strip().upper()
        setattr(slot, field, val)

    if has_exp_sku or has_exp_qty:
        current = db.query(ExpectedInventory).filter(ExpectedInventory.slot_id == slot_id).first()
        final_sku = exp_sku if has_exp_sku else (current.sku if current else None)
        final_qty = exp_qty if has_exp_qty and exp_qty is not None else (current.expected_qty if current else 0)
        _upsert_expected_inventory(db, slot_id, final_sku, final_qty)

    db.commit()
    return _slot_to_out(slot, db)


@app.delete("/api/v1/slots/{slot_id}", dependencies=[Depends(require_api_key)])
def delete_slot(slot_id: str, db: Session = Depends(get_db)):
    slot = db.get(ShelfSlot, slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")
    db.query(ExpectedInventory).filter(ExpectedInventory.slot_id == slot_id).delete()
    db.query(ObservedItem).filter(ObservedItem.slot_id == slot_id).delete()
    db.query(Discrepancy).filter(Discrepancy.slot_id == slot_id).delete()
    db.delete(slot)
    db.commit()
    return {"status": "deleted", "slot_id": slot_id}


@app.post("/api/v1/audits/start", response_model=StartAuditResponse)
def start_audit(scope: Optional[AuditScopeIn] = Body(default=None), db: Session = Depends(get_db)):
    audit_id = str(uuid.uuid4())[:8]
    run = AuditRun(audit_id=audit_id, status="IN_PROGRESS")
    db.add(run)
    db.commit()
    query = db.query(ShelfSlot)
    if scope and scope.aisle:
        query = query.filter(ShelfSlot.aisle == scope.aisle)
    if scope and scope.slot_ids:
        query = query.filter(ShelfSlot.slot_id.in_(scope.slot_ids))
    slots = query.order_by(ShelfSlot.aisle, ShelfSlot.slot_id).all()
    return StartAuditResponse(audit_id=audit_id, waypoints=[_slot_to_out(s, db) for s in slots])


@app.post("/api/v1/audits/simulate", dependencies=[Depends(require_api_key)])
async def start_simulated_audit(
    scope: Optional[AuditScopeIn] = Body(default=None),
    db: Session = Depends(get_db),
):
    if simulation_lock.locked():
        raise HTTPException(status_code=409, detail="A simulated audit is already in progress")

    audit_id = str(uuid.uuid4())[:8]
    run = AuditRun(audit_id=audit_id, status="IN_PROGRESS")
    db.add(run)
    db.commit()

    async def _guarded_sim():
        async with simulation_lock:
            await run_simulated_audit(
                audit_id,
                _broadcast_telemetry,
                aisle=scope.aisle if scope else None,
                slot_ids=scope.slot_ids if scope else None,
            )

    asyncio.create_task(_guarded_sim())
    return {"audit_id": audit_id, "status": "IN_PROGRESS"}


@app.post("/api/v1/audits/{audit_id}/complete", response_model=AuditRunOut)
def complete_audit(audit_id: str, db: Session = Depends(get_db)):
    run = db.get(AuditRun, audit_id)
    if not run:
        raise HTTPException(status_code=404, detail="Audit run not found")
    run.status = "COMPLETED"
    run.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(run)
    return run


@app.get("/api/v1/audits", response_model=List[AuditRunOut])
def list_audits(db: Session = Depends(get_db)):
    return db.query(AuditRun).order_by(AuditRun.started_at.desc()).all()


@app.post("/api/v1/audits/{audit_id}/observations")
def record_observation(audit_id: str, obs: ObservationIn, db: Session = Depends(get_db)):
    run = db.get(AuditRun, audit_id)
    if not run:
        raise HTTPException(status_code=404, detail="Audit run not found")
    item = ObservedItem(audit_id=audit_id, **obs.model_dump())
    db.add(item)
    run.total_slots_scanned += 1
    db.commit()
    return {"status": "recorded", "obs_id": item.obs_id}


@app.post("/api/v1/audits/{audit_id}/discrepancies", response_model=DiscrepancyOut)
def record_discrepancy(audit_id: str, disc: DiscrepancyIn, db: Session = Depends(get_db)):
    run = db.get(AuditRun, audit_id)
    if not run:
        raise HTTPException(status_code=404, detail="Audit run not found")
    rec = Discrepancy(audit_id=audit_id, **disc.model_dump())
    db.add(rec)
    run.discrepancy_count += 1
    db.commit()
    db.refresh(rec)
    return rec


@app.get("/api/v1/audits/{audit_id}/observations")
def get_observations(audit_id: str, db: Session = Depends(get_db)):
    return (
        db.query(ObservedItem)
        .filter(ObservedItem.audit_id == audit_id)
        .order_by(ObservedItem.observed_at.desc())
        .all()
    )


@app.get("/api/v1/audits/{audit_id}/discrepancies", response_model=List[DiscrepancyOut])
def get_discrepancies(audit_id: str, db: Session = Depends(get_db)):
    return (
        db.query(Discrepancy)
        .filter(Discrepancy.audit_id == audit_id)
        .order_by(Discrepancy.created_at.desc())
        .all()
    )


@app.patch("/api/v1/discrepancies/{discrepancy_id}/resolve")
def resolve_discrepancy(discrepancy_id: int, db: Session = Depends(get_db)):
    rec = db.get(Discrepancy, discrepancy_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Discrepancy not found")
    rec.resolved = True
    db.commit()
    return {"status": "resolved", "discrepancy_id": discrepancy_id}


@app.get("/api/v1/audits/{audit_id}/report")
def export_report(
    audit_id: str,
    format: str = Query("json", pattern="^(json|csv|pdf)$"),
    db: Session = Depends(get_db),
):
    run = db.get(AuditRun, audit_id)
    if not run:
        raise HTTPException(status_code=404, detail="Audit run not found")
    discs = db.query(Discrepancy).filter(Discrepancy.audit_id == audit_id).all()
    disc_dicts = [
        {
            "discrepancy_id": d.discrepancy_id,
            "slot_id": d.slot_id,
            "discrepancy_type": d.discrepancy_type,
            "expected_sku": d.expected_sku,
            "observed_sku": d.observed_sku,
            "expected_qty": d.expected_qty,
            "observed_qty": d.observed_qty,
            "confidence": d.confidence,
            "resolved": d.resolved,
        }
        for d in discs
    ]
    run_dict = {
        "audit_id": run.audit_id,
        "status": run.status,
        "total_slots_scanned": run.total_slots_scanned,
        "discrepancy_count": run.discrepancy_count,
    }

    if format == "csv":
        csv_text = generate_csv_report(audit_id, disc_dicts)
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=audit_{audit_id}.csv"},
        )
    if format == "pdf":
        pdf_bytes = generate_pdf_report(run_dict, disc_dicts)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=audit_{audit_id}.pdf"},
        )
    return {"audit": run_dict, "discrepancies": disc_dicts}


async def _broadcast_telemetry(data: dict):
    global latest_telemetry
    latest_telemetry = data
    dead = []
    for ws in list(ws_clients):
        try:
            await ws.send_json(latest_telemetry)
        except Exception:
            dead.append(ws)
    for ws in dead:
        ws_clients.discard(ws)


@app.post("/api/v1/telemetry")
async def ingest_telemetry(payload: TelemetryIn):
    await _broadcast_telemetry(payload.model_dump())
    return {"status": "ok"}


@app.websocket("/ws/telemetry")
async def telemetry_ws(websocket: WebSocket):
    await websocket.accept()
    ws_clients.add(websocket)
    try:
        await websocket.send_json(latest_telemetry)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_clients.discard(websocket)

