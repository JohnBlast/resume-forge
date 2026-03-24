"""Extract skills table from DOCX template for keep-mode preview."""

from __future__ import annotations

from pathlib import Path

from docx import Document

from app.providers.docx_template_filler import extract_template_skills_from_docx


def test_extract_template_skills_from_docx_pairs_paragraphs(tmp_path: Path) -> None:
    doc = Document()
    doc.add_table(rows=1, cols=1)
    skills = doc.add_table(rows=1, cols=2)
    cell_l = skills.rows[0].cells[0]
    cell_r = skills.rows[0].cells[1]
    cell_l.paragraphs[0].add_run("Cat A")
    cell_l.add_paragraph("Cat B")
    cell_r.paragraphs[0].add_run("Alpha")
    cell_r.add_paragraph("Beta")
    p = tmp_path / "skills.docx"
    doc.save(p)
    out = extract_template_skills_from_docx(p)
    assert out == [
        {"category": "Cat A", "skills_line": "Alpha"},
        {"category": "Cat B", "skills_line": "Beta"},
    ]


def test_extract_template_skills_requires_second_table(tmp_path: Path) -> None:
    doc = Document()
    doc.add_table(rows=1, cols=2)
    p = tmp_path / "one_table.docx"
    doc.save(p)
    assert extract_template_skills_from_docx(p) == []
