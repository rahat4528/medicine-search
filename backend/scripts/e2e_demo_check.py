"""Standalone E2E verification script against a running server (default http://localhost:8000).

Run after `docker compose up` and `make demo-reset`:
    python -m scripts.e2e_demo_check --base-url http://localhost:8000
"""

import argparse
from pathlib import Path

import httpx


def run_e2e(base_url: str) -> None:
    base = base_url.rstrip("/")
    sample_path = Path(__file__).resolve().parents[1] / "seed" / "sample_prescription.png"

    with httpx.Client(timeout=15.0) as client:
        health = client.get(f"{base}/api/health")
        health.raise_for_status()
        print("1. Health OK:", health.json()["status"])

        with sample_path.open("rb") as fh:
            scan = client.post(
                f"{base}/api/prescription/scan",
                files={"file": ("sample_prescription.png", fh, "image/png")},
            )
        scan.raise_for_status()
        med_ids = [
            c["matched_medicine"]["id"]
            for c in scan.json()["candidates"]
            if c.get("matched_medicine")
        ]
        assert len(med_ids) == 3, f"Expected 3 medicines from OCR, got {med_ids}"
        print("2. OCR Scan extracted medicine IDs:", med_ids)

        search = client.post(
            f"{base}/api/search",
            json={
                "lat": 23.7925,
                "lng": 90.4143,
                "radius_m": 3000,
                "medicine_ids": med_ids,
                "page_size": 30,
            },
        )
        search.raise_for_status()
        results = search.json()["results"]
        print(f"3. Search returned {len(results)} pharmacies; top = {results[0]['name']}")

        stale = next((r for r in results if r["has_stale_items"] and r["open_now"]), results[1])
        verify = client.post(
            f"{base}/api/pings/verify",
            json={"pharmacy_ids": [stale["pharmacy_id"]], "medicine_ids": med_ids},
        )
        verify.raise_for_status()
        ping_ids = verify.json()["ping_ids"]
        if ping_ids:
            ans = client.post(
                f"{base}/api/sim/pings/{ping_ids[0]}/answer",
                json={"items": [{"medicine_id": mid, "available": True} for mid in med_ids]},
            )
            ans.raise_for_status()
            print("4. Answered Verify Now ping in /sim for:", stale["name"])

        hold = client.post(
            f"{base}/api/holds",
            json={
                "pharmacy_id": results[0]["pharmacy_id"],
                "medicine_ids": med_ids,
                "patient_first_name": "DemoJudge",
                "session_id": "demo-judge-session",
            },
        )
        hold.raise_for_status()
        hold_id = hold.json()["id"]
        accept = client.post(
            f"{base}/api/sim/holds/{hold_id}/respond",
            json={"decision": "accept"},
        )
        accept.raise_for_status()
        polled = client.get(f"{base}/api/holds/{hold_id}").json()
        assert polled["status"] == "accepted"
        print(f"5. Hold #{hold_id} accepted via /sim and confirmed by polling!")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    args = parser.parse_args()
    run_e2e(args.base_url)


if __name__ == "__main__":
    main()
