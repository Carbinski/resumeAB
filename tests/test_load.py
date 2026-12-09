"""Résumé files that are odd, hostile, or too big still fail cleanly."""

import io
import zipfile
from pathlib import Path

import pytest
from pypdf import PdfWriter

from resume_ab.load import (
    MAX_PDF_PAGES,
    DocumentTooLarge,
    EmptyDocument,
    TooManyPages,
    UnreadableDocument,
    load_resume,
)

TEXT = "Ada Lovelace\nRésumé — café owner at Crème Brûlée, 2024–2026\n"


@pytest.mark.parametrize(
    "encoded",
    [
        TEXT.encode("utf-8"),
        b"\xef\xbb\xbf" + TEXT.encode("utf-8"),
        TEXT.encode("utf-16"),
        TEXT.encode("cp1252"),
    ],
    ids=["utf-8", "utf-8-bom", "utf-16", "cp1252"],
)
def test_text_files_decode_whatever_the_server_locale(tmp_path: Path, encoded: bytes):
    path = tmp_path / "resume.txt"
    path.write_bytes(encoded)
    assert load_resume(path).text == TEXT


def test_latex_reads_the_same_encodings(tmp_path: Path):
    path = tmp_path / "resume.tex"
    path.write_bytes(r"\begin{document}Caf\'e — Crème\end{document}".encode("cp1252"))
    assert "Crème" in load_resume(path).text


def test_binary_data_in_a_text_file_is_unreadable(tmp_path: Path):
    path = tmp_path / "resume.txt"
    path.write_bytes(b"\x00\x01\x02 not text \x00")
    with pytest.raises(UnreadableDocument):
        load_resume(path)


def test_huge_latex_source_is_refused_before_parsing(tmp_path: Path):
    path = tmp_path / "resume.tex"
    path.write_text("x" * 1_000_001, encoding="utf-8")
    with pytest.raises(DocumentTooLarge):
        load_resume(path)


def _blank_pdf(path: Path, pages: int) -> Path:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=612, height=792)
    with path.open("wb") as stream:
        writer.write(stream)
    return path


def test_a_pdf_over_five_pages_is_refused(tmp_path: Path):
    with pytest.raises(TooManyPages):
        load_resume(_blank_pdf(tmp_path / "resume.pdf", MAX_PDF_PAGES + 1))


def test_a_five_page_pdf_gets_past_the_page_check(tmp_path: Path):
    # Blank pages have no text, so reaching EmptyDocument means the page count was accepted.
    with pytest.raises(EmptyDocument):
        load_resume(_blank_pdf(tmp_path / "resume.pdf", MAX_PDF_PAGES))


@pytest.mark.parametrize(
    "data",
    [
        b"%PDF-1.7\n1 0 obj << /Type /Catalog /Pages 9 0 R >>\ntrailer << /Root 1 0 R >>",
        b"not a pdf at all",
    ],
)
def test_a_broken_pdf_is_unreadable_not_a_crash(tmp_path: Path, data: bytes):
    path = tmp_path / "resume.pdf"
    path.write_bytes(data)
    with pytest.raises(UnreadableDocument):
        load_resume(path)


def test_a_docx_that_inflates_too_far_is_refused(tmp_path: Path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", b"\0" * (51 * 1024 * 1024))
    path = tmp_path / "resume.docx"
    path.write_bytes(buffer.getvalue())
    assert path.stat().st_size < 1_000_000
    with pytest.raises(DocumentTooLarge):
        load_resume(path)


def test_a_docx_that_is_not_a_zip_is_unreadable(tmp_path: Path):
    path = tmp_path / "resume.docx"
    path.write_bytes(b"PK\x03\x04 truncated")
    with pytest.raises(UnreadableDocument):
        load_resume(path)
