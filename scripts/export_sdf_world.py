"""Exports ShelfSlot records from the database into a Gazebo Fortress warehouse.sdf world."""
import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import ShelfSlot


def export_sdf(db_url: str, out_path: str):
    engine = create_engine(db_url, connect_args={"check_same_thread": False} if db_url.startswith("sqlite") else {})
    SessionLocal = sessionmaker(bind=engine)
    with SessionLocal() as db:
        slots = db.query(ShelfSlot).all()

    racks = {}
    for s in slots:
        racks[s.rack_id] = (s.map_x, s.map_y)

    includes = "\n".join(
        f'    <include><uri>model://pallet_rack</uri><name>{rack_id}</name><pose>{x} {y} 0 0 0 0</pose></include>'
        for rack_id, (x, y) in sorted(racks.items())
    )

    sdf = f"""<?xml version="1.0" ?>
<sdf version="1.8">
  <world name="warehouse_world">
    <physics name="1ms" type="ignored">
      <max_step_size>0.001</max_step_size>
      <real_time_factor>1.0</real_time_factor>
    </physics>
    <light type="directional" name="warehouse_sun">
      <cast_shadows>true</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>0.9 0.9 0.9 1</diffuse>
      <direction>-0.3 0.2 -0.9</direction>
    </light>
    <model name="warehouse_floor">
      <static>true</static>
      <link name="floor_link">
        <collision name="floor_col"><geometry><plane><normal>0 0 1</normal><size>32 24</size></plane></geometry></collision>
        <visual name="floor_vis"><geometry><plane><normal>0 0 1</normal><size>32 24</size></plane></geometry></visual>
      </link>
    </model>
{includes}
  </world>
</sdf>
"""
    with open(out_path, "w") as f:
        f.write(sdf)
    print(f"Exported {len(racks)} racks to {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db-url", default=os.environ.get("DATABASE_URL", "sqlite:///./backend/veritas.db"))
    parser.add_argument(
        "--out",
        default=os.path.join(os.path.dirname(__file__), "..", "ros2_ws", "src", "wh_auditor_gazebo", "worlds", "warehouse_generated.sdf"),
    )
    args = parser.parse_args()
    export_sdf(args.db_url, args.out)
