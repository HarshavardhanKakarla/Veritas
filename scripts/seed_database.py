"""Seeds the database with warehouse catalog, shelf slots, and expected inventory."""
import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Base, ProductCatalog, ShelfSlot, ExpectedInventory


PRODUCTS = [
    ("SKU-ELEC01", "Servo Motor Pack", "Electronics", "SKU-ELEC01", 35.0, 25.0, 30.0),
    ("SKU-ELEC02", "LiDAR Sensor Kit", "Electronics", "SKU-ELEC02", 30.0, 22.0, 28.0),
    ("SKU-MECH01", "Aluminum Extrusion", "Mechanical", "SKU-MECH01", 40.0, 20.0, 30.0),
    ("SKU-MECH02", "Timing Belt Set", "Mechanical", "SKU-MECH02", 28.0, 18.0, 25.0),
    ("SKU-PACK01", "ESD Tote Bin", "Packaging", "SKU-PACK01", 42.0, 28.0, 35.0),
    ("SKU-PACK02", "Thermal Label Roll", "Packaging", "SKU-PACK02", 25.0, 20.0, 25.0),
]

SLOTS = [
    ("A1-R01-T1-S1", "A", "rack_A1", 1, -4.5, 3.0, 0.35, -4.5, 1.9, 1.57, "SKU-ELEC01", 4),
    ("A1-R01-T2-S1", "A", "rack_A1", 2, -4.5, 3.0, 1.05, -4.5, 1.9, 1.57, "SKU-ELEC02", 3),
    ("A2-R02-T1-S1", "A", "rack_A2", 1, -4.5, -3.0, 0.35, -4.5, -1.9, -1.57, "SKU-MECH01", 5),
    ("B1-R03-T1-S1", "B", "rack_B1", 1, 1.0, 3.0, 0.35, 1.0, 1.9, 1.57, "SKU-MECH02", 4),
    ("B2-R04-T1-S1", "B", "rack_B2", 1, 1.0, -3.0, 0.35, 1.0, -1.9, -1.57, "SKU-PACK01", 6),
    ("C1-R05-T1-S1", "C", "rack_C1", 1, 6.0, 3.0, 0.35, 6.0, 1.9, 1.57, "SKU-PACK02", 4),
]


def seed(db_url: str):
    engine = create_engine(db_url, connect_args={"check_same_thread": False} if db_url.startswith("sqlite") else {})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as db:
        for sku, name, cat, barcode, w, h, d in PRODUCTS:
            if not db.get(ProductCatalog, sku):
                db.add(ProductCatalog(
                    sku=sku, name=name, category=cat, barcode_value=barcode,
                    unit_width_cm=w, unit_height_cm=h, unit_depth_cm=d,
                ))

        for slot_id, aisle, rack, tier, mx, my, mz, wx, wy, wyaw, exp_sku, exp_qty in SLOTS:
            if not db.get(ShelfSlot, slot_id):
                db.add(ShelfSlot(
                    slot_id=slot_id, aisle=aisle, rack_id=rack, tier=tier,
                    map_x=mx, map_y=my, map_z=mz,
                    waypoint_x=wx, waypoint_y=wy, waypoint_yaw=wyaw,
                ))
            if not db.get(ExpectedInventory, (slot_id, exp_sku)):
                db.add(ExpectedInventory(slot_id=slot_id, sku=exp_sku, expected_qty=exp_qty))

        db.commit()
    print(f"Seeded {len(PRODUCTS)} products and {len(SLOTS)} shelf slots into {db_url}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db-url", default=os.environ.get("DATABASE_URL", "sqlite:///./veritas.db"))
    args = parser.parse_args()
    seed(args.db_url)

