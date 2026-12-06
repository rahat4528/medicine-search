"""Generate a clean printed sample prescription PNG for OCR testing and live demos."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def generate_sample_prescription(output_paths: list[Path]) -> None:
    width, height = 1000, 1250
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype("DejaVuSans-Bold.ttf", 36)
        font_sub = ImageFont.truetype("DejaVuSans.ttf", 24)
        font_rx = ImageFont.truetype("DejaVuSans-Bold.ttf", 44)
        font_item = ImageFont.truetype("DejaVuSans-Bold.ttf", 32)
        font_note = ImageFont.truetype("DejaVuSans.ttf", 22)
    except OSError:
        try:
            font_title = ImageFont.truetype("arialbd.ttf", 36)
            font_sub = ImageFont.truetype("arial.ttf", 24)
            font_rx = ImageFont.truetype("arialbd.ttf", 44)
            font_item = ImageFont.truetype("arialbd.ttf", 32)
            font_note = ImageFont.truetype("arial.ttf", 22)
        except OSError:
            font_title = font_sub = font_rx = font_item = font_note = ImageFont.load_default()

    # Header
    draw.rectangle([(40, 40), (width - 40, height - 40)], outline=(30, 41, 59), width=3)
    draw.text((75, 75), "Gulshan Care Clinic (Sample Prescription)", fill=(15, 23, 42), font=font_title)
    draw.text((75, 130), "Dr. S. Rahman, MBBS (DMC) — Reg: A-48210", fill=(51, 65, 85), font=font_sub)
    draw.text((75, 168), "Patient: Demo Patient   |   Age: 32Y   |   SAMPLE ONLY", fill=(71, 85, 105), font=font_sub)
    draw.line([(70, 220), (width - 70, 220)], fill=(148, 163, 184), width=2)

    # Rx symbol and medicine list
    draw.text((75, 255), "Rx", fill=(4, 120, 87), font=font_rx)

    items = [
        ("1. Tab. Napa 500 mg", "1+0+1 after meal for 3 days"),
        ("2. Cap. Sergel 20 mg", "1+0+0 before breakfast for 14 days"),
        ("3. Tab. Azithrocin 500 mg", "0+0+1 daily for 3 days"),
    ]

    y = 350
    for med_line, sig_line in items:
        draw.text((110, y), med_line, fill=(15, 23, 42), font=font_item)
        draw.text((145, y + 48), sig_line, fill=(100, 116, 139), font=font_note)
        y += 145

    draw.line([(70, 960), (width - 70, 960)], fill=(203, 213, 225), width=2)
    draw.text(
        (75, 995),
        "Notice: Sample printed prescription for Oushudh Khoj demo only.",
        fill=(100, 116, 139),
        font=font_note,
    )
    draw.text(
        (75, 1035),
        "Always confirm medicines and dosage with a licensed pharmacist.",
        fill=(100, 116, 139),
        font=font_note,
    )

    for out_path in output_paths:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path, format="PNG")
        print(f"Generated sample prescription: {out_path}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    generate_sample_prescription(
        [
            root / "backend" / "seed" / "sample_prescription.png",
            root / "frontend" / "public" / "sample_prescription.png",
        ]
    )
