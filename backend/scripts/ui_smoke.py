"""Smoke test UI end-to-end (Playwright) terhadap backend + frontend lokal.

Prasyarat:
1. PostgreSQL lokal berisi data demo:
   `python -m scripts.seed_demo_data --periode 2026-12 --unit DINKES --reset`
2. Backend berjalan di http://127.0.0.1:8000
3. Frontend dev berjalan di http://127.0.0.1:5173

Contoh:
    python -m scripts.ui_smoke --out artifacts/ui-preview
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import Page, sync_playwright

PAGES = (
    ("dashboard", "/dashboard", ("Selamat Datang", "Jumlah User")),
    ("pengajuan", "/proses/pengajuan", ("Daftar Pengajuan", "DINKES")),
    ("monitoring", "/monitoring", ("Monitoring", "Total ASN")),
    ("ptkp", "/master/ptkp", ("Master PTKP", "Ahmad Fauzi")),
)


def api_json(page: Page, path: str) -> dict:
    """Ambil JSON dari REST API lewat halaman (memakai sesi mock browser)."""
    payload = page.evaluate(
        """async (path) => {
            const response = await fetch(path);
            return response.ok ? await response.json() : null;
        }""",
        path,
    )

    return payload or {}


def find_detail_id(page: Page, periode: str, unit_id: str) -> int | None:
    """Cari ID pengajuan terbaru untuk periode/OPD melalui API."""
    query = f"/api/v1/pengajuan?periode={quote(periode)}&unit_id={quote(unit_id)}"
    payload = api_json(page, query)
    items = payload.get("items") or []

    if not items:
        return None

    return int(items[0]["id"])


def run(base_url: str, out_dir: Path, periode: str, unit_id: str) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    failures: list[str] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            locale="id-ID",
            device_scale_factor=1,
        )
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))

        for name, path, expected_texts in PAGES:
            try:
                page.goto(f"{base_url}{path}", wait_until="networkidle", timeout=30_000)

                for text in expected_texts:
                    page.get_by_text(text, exact=False).first.wait_for(
                        state="visible",
                        timeout=20_000,
                    )

                target = out_dir / f"{name}.png"
                page.screenshot(path=str(target), full_page=True)
                print(f"OK   {name:<12} {path} -> {target.name}")
            except Exception as exc:  # noqa: BLE001 - laporkan semua kegagalan UI
                failures.append(f"{name} ({path}): {exc}")
                print(f"GAGAL {name:<12} {path}")

        # Halaman detail pengajuan (bila data demo tersedia).
        detail_id = find_detail_id(page, periode, unit_id)

        if detail_id is not None:
            try:
                path = f"/proses/pengajuan/{detail_id}"
                page.goto(f"{base_url}{path}", wait_until="networkidle", timeout=30_000)

                for text in ("Detail Pengajuan TPP", "Ahmad Fauzi", "Simpan Input"):
                    page.get_by_text(text, exact=False).first.wait_for(
                        state="visible",
                        timeout=20_000,
                    )

                target = out_dir / "pengajuan-detail.png"
                page.screenshot(path=str(target), full_page=True)
                print(f"OK   {'detail':<12} {path} -> {target.name}")
            except Exception as exc:  # noqa: BLE001
                failures.append(f"detail: {exc}")
                print("GAGAL detail")
        else:
            print("LEWATI detail: tidak ada pengajuan untuk periode/OPD tersebut")

        # Ambil ringkasan API untuk laporan.
        summary = api_json(page, f"/api/v1/dashboard/summary?periode={periode}")
        if summary:
            (out_dir / "dashboard-summary.json").write_text(
                json.dumps(summary, indent=2),
                encoding="utf-8",
            )

        context.close()
        browser.close()

    if errors:
        print("\nPAGE ERRORS:")
        for error in errors:
            print(" -", error)

    if failures:
        print("\nFAILURES:")
        for failure in failures:
            print(" -", failure)

    print(f"\nOutput: {out_dir.resolve()}")

    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke test UI e-TPP ASN.")
    parser.add_argument("--base-url", default="http://127.0.0.1:5173")
    parser.add_argument("--out", default="artifacts/ui-preview")
    parser.add_argument("--periode", default="2026-12")
    parser.add_argument("--unit", default="DINKES")
    args = parser.parse_args(argv)

    return run(args.base_url, Path(args.out), args.periode, args.unit)


if __name__ == "__main__":
    sys.exit(main())
