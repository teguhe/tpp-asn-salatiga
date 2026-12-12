"""Test template & parser Master Besaran TPP (3 form jenis jabatan)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from app.services.xlsx_besaran import (
    BESARAN_COLUMNS,
    TEMPLATE_FILENAMES,
    generate_besaran_template,
    read_besaran_rows,
)
from fastapi.testclient import TestClient
from openpyxl import load_workbook

JENIS_ALL = ("STRUKTURAL", "FUNGSIONAL", "PELAKSANA")

CSV_STRUKTURAL = (
    "periode;opd_id;unit_id;jabatan_id;jenis_jabatan;nama_unit;nama_jabatan;"
    "beban_kerja;prestasi_kerja;kondisi_kerja;kelangkaan_profesi;"
    "beban_kerja_tambahan;prestasi_kerja_tambahan;kondisi_kerja_tambahan;"
    "kelangkaan_profesi_tambahan\n"
    "2026-12;117;117;117;struktural;Dinas Kebudayaan dan Pariwisata;"
    "Kepala Dinas Kebudayaan dan Pariwisata;0;0;0;0;0;0;0;0\n"
    "2026-12;117;120;120;struktural;Subbagian Umum dan Kepegawaian;"
    "Kepala Subbagian Umum dan Kepegawaian;5000000;4000000;3000000;1500000;0;0;0;0\n"
)


class TestGenerateTemplate:
    @pytest.mark.parametrize("jenis", JENIS_ALL)
    def test_file_dibuat_dengan_header_lengkap(self, tmp_path: Path, jenis: str) -> None:
        path = generate_besaran_template(tmp_path, jenis)

        assert path.name == TEMPLATE_FILENAMES[jenis]
        assert path.is_file()

        workbook = load_workbook(path)
        worksheet = workbook[workbook.sheetnames[0]]
        columns = BESARAN_COLUMNS[jenis]
        headers = [
            worksheet.cell(row=1, column=index).value
            for index in range(1, len(columns) + 1)
        ]

        assert headers == [column.label for column in columns]
        assert workbook["Petunjuk"].max_row > 1

    def test_struktural_tanpa_kolom_jabatan_id(self, tmp_path: Path) -> None:
        path = generate_besaran_template(tmp_path, "STRUKTURAL")
        labels = [column.label for column in BESARAN_COLUMNS["STRUKTURAL"]]

        assert "Jabatan ID" not in labels
        assert labels[:3] == ["Periode", "Induk ID", "Unit ID"]
        assert len(labels) == 13
        assert path.is_file()

    def test_fungsional_punya_kolom_jabatan_id(self) -> None:
        labels = [column.label for column in BESARAN_COLUMNS["FUNGSIONAL"]]

        assert labels[:4] == ["Periode", "Induk ID", "Unit ID", "Jabatan ID"]
        assert len(labels) == 14


class TestParseXlsx:
    def test_roundtrip_struktural(self, tmp_path: Path) -> None:
        path = generate_besaran_template(tmp_path, "STRUKTURAL")

        rows, errors = read_besaran_rows(path, jenis_jabatan="STRUKTURAL")

        assert errors == []
        assert len(rows) == 2
        first = rows[0]
        assert first["periode"] == "2026-12"
        assert first["induk_id"] == "117"
        assert first["unit_id"] == "117"
        assert first["jabatan_id"] == "117"  # otomatis = unit_id
        assert first["jenis_jabatan"] == "STRUKTURAL"
        assert first["nama_unit"] == "Dinas Kebudayaan dan Pariwisata"
        assert first["nama_jabatan"] == "Kepala Dinas Kebudayaan dan Pariwisata"

    def test_roundtrip_fungsional(self, tmp_path: Path) -> None:
        path = generate_besaran_template(tmp_path, "FUNGSIONAL")

        rows, errors = read_besaran_rows(path, jenis_jabatan="FUNGSIONAL")

        assert errors == []
        assert len(rows) == 2
        assert rows[0]["jabatan_id"] == "JF-ANALIS-MUDA"
        assert rows[0]["beban_kerja"] == Decimal("3600000")

    def test_nominal_negatif_ditolak(self, tmp_path: Path) -> None:
        path = generate_besaran_template(tmp_path, "FUNGSIONAL")
        workbook = load_workbook(path)
        sheet = workbook[workbook.sheetnames[0]]
        sheet["G2"] = -100
        broken = tmp_path / "negatif.xlsx"
        workbook.save(broken)

        _rows, errors = read_besaran_rows(broken, jenis_jabatan="FUNGSIONAL")

        assert len(errors) == 1
        assert errors[0].column == "Beban Kerja"
        assert "negatif" in errors[0].message

    def test_header_diubah_ditolak(self, tmp_path: Path) -> None:
        path = generate_besaran_template(tmp_path, "PELAKSANA")
        workbook = load_workbook(path)
        sheet = workbook[workbook.sheetnames[0]]
        sheet["A1"] = "Bulan"
        broken = tmp_path / "header.xlsx"
        workbook.save(broken)

        with pytest.raises(ValueError, match="Header tidak sesuai template"):
            read_besaran_rows(broken, jenis_jabatan="PELAKSANA")

    def test_sheet_hilang_ditolak(self, tmp_path: Path) -> None:
        path = generate_besaran_template(tmp_path, "PELAKSANA")
        workbook = load_workbook(path)
        del workbook[workbook.sheetnames[0]]
        broken = tmp_path / "tanpa-sheet.xlsx"
        workbook.save(broken)

        with pytest.raises(ValueError, match="tidak ditemukan"):
            read_besaran_rows(broken, jenis_jabatan="PELAKSANA")


class TestParseCsv:
    def test_csv_data_sumber_semicolon(self, tmp_path: Path) -> None:
        path = tmp_path / "sample_besaran.csv"
        path.write_text(CSV_STRUKTURAL, encoding="utf-8")

        rows, errors = read_besaran_rows(path, jenis_jabatan="STRUKTURAL")

        assert errors == []
        assert len(rows) == 2
        assert rows[0]["induk_id"] == "117"
        assert rows[0]["jabatan_id"] == "117"
        assert rows[0]["nama_jabatan"] == "Kepala Dinas Kebudayaan dan Pariwisata"
        assert rows[0]["beban_kerja"] == Decimal("0")
        assert rows[1]["beban_kerja"] == Decimal("5000000")
        assert rows[1]["tambahan_kelangkaan_profesi"] == Decimal("0")

    def test_alias_kolom_lengkap(self, tmp_path: Path) -> None:
        content = (
            "Periode,Kode OPD,Kode Unit,Kode Jabatan,Nama Unit,Nama Jabatan,Beban Kerja\n"
            "2026-12,DINKES,DINKES,JAB-ANALIS,Dinas Kesehatan,Analis,3600000\n"
        )
        path = tmp_path / "alias.csv"
        path.write_text(content, encoding="utf-8")

        rows, errors = read_besaran_rows(path, jenis_jabatan="FUNGSIONAL")

        assert errors == []
        assert rows[0]["induk_id"] == "DINKES"
        assert rows[0]["jabatan_id"] == "JAB-ANALIS"
        assert rows[0]["beban_kerja"] == Decimal("3600000")

    def test_jenis_tidak_sesuai_form_ditolak(self, tmp_path: Path) -> None:
        content = CSV_STRUKTURAL
        path = tmp_path / "salah-jenis.csv"
        path.write_text(content, encoding="utf-8")

        rows, errors = read_besaran_rows(path, jenis_jabatan="FUNGSIONAL")

        assert rows == []
        assert len(errors) == 2
        assert errors[0].column == "Jenis Jabatan"

    def test_jabatan_id_struktural_wajib_sama_dengan_unit(self, tmp_path: Path) -> None:
        content = (
            "periode;induk_id;unit_id;jabatan_id;nama_unit;nama_jabatan;beban_kerja\n"
            "2026-12;117;120;999;Subbagian Umum;Kepala Subbagian Umum;1000000\n"
        )
        path = tmp_path / "beda-jabatan.csv"
        path.write_text(content, encoding="utf-8")

        _rows, errors = read_besaran_rows(path, jenis_jabatan="STRUKTURAL")

        assert len(errors) == 1
        assert errors[0].column == "Jabatan ID"

    def test_kolom_wajib_hilang_ditolak(self, tmp_path: Path) -> None:
        path = tmp_path / "tanpa-kolom.csv"
        path.write_text("periode;unit_id\n2026-12;120\n", encoding="utf-8")

        with pytest.raises(ValueError, match="Kolom wajib"):
            read_besaran_rows(path, jenis_jabatan="STRUKTURAL")

    def test_nominal_ribuan_indonesia(self, tmp_path: Path) -> None:
        content = (
            "periode;induk_id;unit_id;jabatan_id;beban_kerja\n"
            "2026-12;117;120;120;3.600.000\n"
        )
        path = tmp_path / "ribuan.csv"
        path.write_text(content, encoding="utf-8")

        rows, errors = read_besaran_rows(path, jenis_jabatan="STRUKTURAL")

        assert errors == []
        assert rows[0]["beban_kerja"] == Decimal("3600000")


class TestBesaranImportContract:
    def test_endpoint_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/masters/tpp-besaran/template",
            "/api/v1/masters/tpp-besaran/import",
            "/api/v1/masters/units",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"
