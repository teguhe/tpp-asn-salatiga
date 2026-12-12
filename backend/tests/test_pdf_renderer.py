"""Test pemilihan mesin PDF: WeasyPrint (produksi) → Chromium (fallback lokal)."""

from __future__ import annotations

import pytest
from app.core.exceptions import ServiceUnavailableError
from app.services import report_renderer

PDF_BYTES = b"%PDF-1.7 mock-renderer"


@pytest.fixture(autouse=True)
def _reset_engine() -> None:
    report_renderer.reset_pdf_engine_cache()
    yield
    report_renderer.reset_pdf_engine_cache()


class TestEngineSelection:
    def test_auto_fallback_ke_chromium_bila_weasyprint_tidak_ada(self, monkeypatch) -> None:
        monkeypatch.setattr(report_renderer, "_weasyprint_available", lambda: False)
        monkeypatch.setattr(report_renderer, "_chromium_available", lambda: True)
        monkeypatch.setattr(
            report_renderer,
            "_render_pdf_chromium_threaded",
            lambda html: PDF_BYTES,
        )

        assert report_renderer.render_pdf("<html></html>") == PDF_BYTES

    def test_auto_prioritas_weasyprint(self, monkeypatch) -> None:
        calls: list[str] = []

        def render_weasy(html: str) -> bytes:
            calls.append("weasyprint")

            return PDF_BYTES

        def render_chromium(html: str) -> bytes:
            calls.append("chromium")

            return PDF_BYTES

        monkeypatch.setattr(report_renderer, "_weasyprint_available", lambda: True)
        monkeypatch.setattr(report_renderer, "_render_pdf_weasyprint", render_weasy)
        monkeypatch.setattr(report_renderer, "_render_pdf_chromium_threaded", render_chromium)

        assert report_renderer.render_pdf("<html></html>") == PDF_BYTES
        assert calls == ["weasyprint"]

    def test_weasyprint_gagal_beralih_ke_chromium(self, monkeypatch) -> None:
        def gagal_weasy(html: str) -> bytes:
            raise OSError("pango/cairo tidak ditemukan")

        monkeypatch.setattr(report_renderer, "_weasyprint_available", lambda: True)
        monkeypatch.setattr(report_renderer, "_render_pdf_weasyprint", gagal_weasy)
        monkeypatch.setattr(
            report_renderer,
            "_render_pdf_chromium_threaded",
            lambda html: PDF_BYTES,
        )

        assert report_renderer.render_pdf("<html></html>") == PDF_BYTES
        # Cache engine beralih ke Chromium: panggilan berikutnya tidak lagi
        # mencoba WeasyPrint.
        assert report_renderer.render_pdf("<html></html>") == PDF_BYTES

    def test_tanpa_mesin_pdf_error_menyebut_format_html(self, monkeypatch) -> None:
        monkeypatch.setattr(report_renderer, "_weasyprint_available", lambda: False)
        monkeypatch.setattr(report_renderer, "_chromium_available", lambda: False)

        with pytest.raises(ServiceUnavailableError, match="format=html"):
            report_renderer.render_pdf("<html></html>")


class TestForcedRenderer:
    def test_paksa_chromium(self, monkeypatch) -> None:
        monkeypatch.setattr(report_renderer.settings, "pdf_renderer", "chromium")
        monkeypatch.setattr(report_renderer, "_chromium_available", lambda: True)
        monkeypatch.setattr(
            report_renderer,
            "_render_pdf_chromium_threaded",
            lambda html: PDF_BYTES,
        )

        assert report_renderer.render_pdf("<html></html>") == PDF_BYTES

    def test_paksa_weasyprint_tanpa_fallback(self, monkeypatch) -> None:
        monkeypatch.setattr(report_renderer.settings, "pdf_renderer", "weasyprint")

        def gagal_weasy(html: str) -> bytes:
            raise OSError("GTK tidak terpasang")

        monkeypatch.setattr(report_renderer, "_render_pdf_weasyprint", gagal_weasy)

        with pytest.raises(ServiceUnavailableError, match="format=html"):
            report_renderer.render_pdf("<html></html>")

    def test_paksa_chromium_bila_playwright_tidak_ada(self, monkeypatch) -> None:
        monkeypatch.setattr(report_renderer.settings, "pdf_renderer", "chromium")
        monkeypatch.setattr(report_renderer, "_chromium_available", lambda: False)

        with pytest.raises(ServiceUnavailableError):
            report_renderer.render_pdf("<html></html>")
