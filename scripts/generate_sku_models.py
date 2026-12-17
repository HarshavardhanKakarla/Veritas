"""Procedurally generates Gazebo SDF box models with QR codes and OCR-readable SKU labels."""
import argparse
import os
from PIL import Image, ImageDraw
import qrcode

SKUS = [
    ("SKU-ELEC01", "Servo Motor Pack", (215, 185, 140)),
    ("SKU-ELEC02", "LiDAR Sensor Kit", (195, 210, 225)),
    ("SKU-MECH01", "Aluminum Extrusion", (200, 200, 205)),
    ("SKU-MECH02", "Timing Belt Set", (220, 200, 170)),
    ("SKU-PACK01", "ESD Tote Bin", (140, 175, 220)),
    ("SKU-PACK02", "Thermal Label Roll", (235, 230, 215)),
]


def generate_label_texture(sku: str, name: str, bg_color: tuple, out_path: str):
    img = Image.new("RGB", (512, 512), bg_color)
    draw = ImageDraw.Draw(img)

    # White label sticker
    draw.rectangle([48, 80, 464, 432], fill=(250, 250, 250), outline=(40, 40, 40), width=4)

    # QR code
    qr = qrcode.QRCode(box_size=8, border=2)
    qr.add_data(sku)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB").resize((200, 200))
    img.paste(qr_img, (156, 110))

    draw.text((80, 335), f"{sku}", fill=(15, 23, 42))
    draw.text((80, 370), f"{name} | LOT-2026", fill=(71, 85, 105))
    img.save(out_path)


def generate_model(sku: str, name: str, bg_color: tuple, base_dir: str):
    model_dir = os.path.join(base_dir, sku.lower())
    tex_dir = os.path.join(model_dir, "materials", "textures")
    os.makedirs(tex_dir, exist_ok=True)

    tex_path = os.path.join(tex_dir, "label.png")
    generate_label_texture(sku, name, bg_color, tex_path)

    with open(os.path.join(model_dir, "model.config"), "w") as f:
        f.write(
            f"""<?xml version="1.0"?>
<model>
  <name>{sku}</name>
  <version>1.0</version>
  <sdf version="1.8">model.sdf</sdf>
  <description>{name}</description>
</model>
"""
        )

    with open(os.path.join(model_dir, "model.sdf"), "w") as f:
        f.write(
            f"""<?xml version="1.0"?>
<sdf version="1.8">
  <model name="{sku}">
    <link name="box_link">
      <inertial><mass>1.2</mass></inertial>
      <collision name="col"><geometry><box><size>0.35 0.30 0.25</size></box></geometry></collision>
      <visual name="vis">
        <geometry><box><size>0.35 0.30 0.25</size></box></geometry>
        <material>
          <pbr><metal><albedo_map>materials/textures/label.png</albedo_map></metal></pbr>
        </material>
      </visual>
    </link>
  </model>
</sdf>
"""
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out-dir",
        default=os.path.join(os.path.dirname(__file__), "..", "ros2_ws", "src", "wh_auditor_gazebo", "models"),
    )
    args = parser.parse_args()
    for sku, name, color in SKUS:
        generate_model(sku, name, color, args.out_dir)
    print(f"Generated {len(SKUS)} SKU SDF models in {args.out_dir}")


if __name__ == "__main__":
    main()

