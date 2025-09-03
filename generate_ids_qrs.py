# gerar_ids_qr.py
# -*- coding: utf-8 -*-
"""
Generate certificate IDs as UUIDv4 (no prefix) + QR Codes and build emissions files.

ID format: <UUIDv4>
Example: 550e8400-e29b-41d4-a716-446655440000

Features:
- Optional input recipients CSV (name,program,hours,issued_at,status)
- Generates emissoes.csv (id,name,program,hours,issued_at,status)
- Optionally generates certificates.json for GitHub Pages validation
- Generates QR codes (.png) pointing to your GitHub Pages URL with ?code=
"""

import argparse
import csv
import json
import uuid
from pathlib import Path
from typing import List, Dict, Optional
import qrcode
from qrcode.constants import ERROR_CORRECT_M
from datetime import date

# -----------------------------
# Configuration defaults
# -----------------------------
DEFAULT_STATUS = "active"
DEFAULT_HOURS = 20
OUTPUT_EMISSIONS = Path("emissions.csv")
OUTPUT_JSON = Path("certificates.json")
QR_DIR = Path("qr")

# -----------------------------
# ID helper (UUIDv4)
# -----------------------------
def make_id() -> str:
    """
    Build an ID as canonical UUIDv4 (lower-case with hyphens).
    """
    return str(uuid.uuid4())

# -----------------------------
# QR helper
# -----------------------------
def make_qr_png(data: str, out_path: Path) -> None:
    """
    Generate a PNG QR code. Medium error correction is enough for URLs.
    """
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=10,
        border=4
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)

# -----------------------------
# Writers
# -----------------------------
def write_emissoes_csv(rows: List[Dict[str, str]], path: Path = OUTPUT_EMISSIONS) -> None:
    headers = ["id", "name", "program", "hours", "issued_at", "status"]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=headers)
        w.writeheader()
        for r in rows:
            w.writerow({
                "id": r["id"],
                "name": r["name"],
                "program": r["program"],
                "hours": r["hours"],
                "issued_at": r["issued_at"],
                "status": r["status"]
            })

def write_certificates_json(rows: List[Dict[str, str]], path: Path = OUTPUT_JSON) -> None:
    payload = []
    for r in rows:
        payload.append({
            "id": r["id"],
            "name": r["name"],
            "program": r["program"],
            "hours": int(r["hours"]),
            "issued_at": r["issued_at"],
            "status": r["status"].lower(),
            "pdf_url": f"pdfs/{r['id']}.pdf"
        })
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

# -----------------------------
# Recipients (optional)
# -----------------------------
def load_recipients(path: Path) -> List[Dict[str, str]]:
    """
    Reads recipients.csv with headers:
    name,program,hours,issued_at,status
    """
    rows = []
    with path.open(newline="", encoding="utf-8") as f:
        r = csv.DictReader(f, delimiter=",")
        if "name" not in r.fieldnames:
            raise ValueError("recipients.csv must include at least 'name' column.")
        for row in r:
            rows.append({
                "name": (row.get("name") or "").strip(),
                "program": (row.get("program") or "").strip(),
                "hours": (row.get("hours") or "").strip(),
                "issued_at": (row.get("issued_at") or "").strip(),
                "status": (row.get("status") or "").strip() or DEFAULT_STATUS
            })
    return rows

# -----------------------------
# Main builder
# -----------------------------
def build(
    base_url: str,
    count: int,
    recipients_file: Optional[Path] = None,
    default_name: str = "Mentorado",
    default_program: str = "Mentoria",
    default_hours: int = DEFAULT_HOURS,
    default_status: str = DEFAULT_STATUS,
    make_json: bool = True
):
    """
    Generate UUID IDs and QR codes. Optionally build emissoes.csv and certificates.json.
    If recipients_file is provided, it overrides defaults per row.
    """
    # Normalize base URL (ensure single trailing slash)
    base_url = base_url.strip()
    if not base_url.endswith("/"):
        base_url += "/"

    # Prepare recipients data
    if recipients_file:
        recipients = load_recipients(recipients_file)
        if len(recipients) < count:
            count = len(recipients)
    else:
        recipients = []

    output_rows = []

    for i in range(count):
        cert_id = make_id()

        # Determine row fields
        if recipients:
            src = recipients[i]
            name = src["name"] or default_name
            program = src["program"] or default_program
            hours = int(src["hours"]) if src["hours"] else int(default_hours)
            issued_at = src["issued_at"] or date.today().isoformat()
            status = (src["status"] or default_status).lower()
        else:
            name = default_name
            program = default_program
            hours = int(default_hours)
            issued_at = date.today().isoformat()
            status = default_status.lower()

        # Build verification URL for QR code
        verify_url = f"{base_url}?code={cert_id}"

        # Generate QR code PNG
        qr_path = QR_DIR / f"{cert_id}.png"
        make_qr_png(verify_url, qr_path)

        # Collect row for outputs
        output_rows.append({
            "id": cert_id,
            "name": name,
            "program": program,
            "hours": str(hours),
            "issued_at": issued_at,
            "status": status
        })

    # Write emissoes.csv
    write_emissoes_csv(output_rows, OUTPUT_EMISSIONS)

    # Optionally write certificates.json
    if make_json:
        write_certificates_json(output_rows, OUTPUT_JSON)

    print(f"Generated {len(output_rows)} certificates.")
    print(f"- QR PNGs in: {QR_DIR}/")
    print(f"- Emissions CSV: {OUTPUT_EMISSIONS}")
    if make_json:
        print(f"- certificates.json: {OUTPUT_JSON}")
    print("Done.")

# -----------------------------
# CLI
# -----------------------------
def parse_args():
    p = argparse.ArgumentParser(description="Generate UUID certificate IDs + QR codes.")
    p.add_argument("--base-url", required=True, help="Public GitHub Pages URL, e.g. https://alisonpezzott.github.io/certificate-verification/")
    p.add_argument("--count", type=int, required=True, help="How many certificates to generate")
    p.add_argument("--from-recipients", type=str, help="Optional CSV with recipients (name,program,hours,issued_at,status)")
    p.add_argument("--default-name", default="Mentorado", help="Default name if recipients file is not used")
    p.add_argument("--default-program", default="Mentoria", help="Default program if recipients file is not used")
    p.add_argument("--default-hours", type=int, default=DEFAULT_HOURS, help="Default hours if recipients file is not used")
    p.add_argument("--default-status", default=DEFAULT_STATUS, help="Default status if recipients file is not used")
    p.add_argument("--no-json", action="store_true", help="Do not write certificates.json")
    return p.parse_args()

if __name__ == "__main__":
    args = parse_args()
    recipients_path = Path(args.from_recipients) if args.from_recipients else None

    build(
        base_url=args.base_url,
        count=args.count,
        recipients_file=recipients_path,
        default_name=args.default_name,
        default_program=args.default_program,
        default_hours=args.default_hours,
        default_status=args.default_status,
        make_json=not args.no_json
    )
