from __future__ import annotations

import html
from io import BytesIO
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def normalize_resume_payload(optimized_resume: dict[str, Any]) -> dict[str, Any]:
    title = str(optimized_resume.get("title") or "优化版简历").strip()
    summary = str(optimized_resume.get("summary") or "").strip()
    markdown = str(optimized_resume.get("markdown") or "").strip()

    sections: list[dict[str, Any]] = []
    for section in optimized_resume.get("sections", []) if isinstance(optimized_resume.get("sections"), list) else []:
        if not isinstance(section, dict):
            continue
        section_title = str(section.get("title") or "简历内容").strip()
        items = [
            str(item).strip()
            for item in section.get("items", [])
            if str(item).strip()
        ] if isinstance(section.get("items"), list) else []
        if section_title or items:
            sections.append(
                {
                    "title": section_title or "简历内容",
                    "items": items,
                }
            )

    if not sections and markdown:
        sections = [
            {
                "title": "简历内容",
                "items": [line.strip() for line in markdown.splitlines() if line.strip()],
            }
        ]

    return {
        "title": title,
        "summary": summary,
        "sections": sections,
        "markdown": markdown,
    }


def build_resume_text(optimized_resume: dict[str, Any]) -> str:
    normalized = normalize_resume_payload(optimized_resume)

    lines: list[str] = [normalized["title"]]
    if normalized["summary"]:
        lines.extend(["", normalized["summary"]])

    for section in normalized["sections"]:
        lines.extend(["", section["title"]])
        lines.extend(f"- {item}" for item in section["items"])

    if len(lines) <= 1 and normalized["markdown"]:
        return normalized["markdown"]
    return "\n".join(lines).strip()


def _apply_chinese_font(run: Any, font_name: str = "Microsoft YaHei") -> None:
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)


def export_resume_docx(optimized_resume: dict[str, Any]) -> bytes:
    normalized = normalize_resume_payload(optimized_resume)
    document = Document()

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title.add_run(normalized["title"])
    title_run.bold = True
    title_run.font.size = Pt(16)
    _apply_chinese_font(title_run)

    if normalized["summary"]:
        summary = document.add_paragraph()
        summary.alignment = WD_ALIGN_PARAGRAPH.CENTER
        summary_run = summary.add_run(normalized["summary"])
        summary_run.font.size = Pt(10.5)
        _apply_chinese_font(summary_run)

    for section in normalized["sections"]:
        heading = document.add_paragraph()
        heading_run = heading.add_run(section["title"])
        heading_run.bold = True
        heading_run.font.size = Pt(12)
        _apply_chinese_font(heading_run)

        for item in section["items"]:
            paragraph = document.add_paragraph(style="List Bullet")
            run = paragraph.add_run(item)
            run.font.size = Pt(10.5)
            _apply_chinese_font(run)

    if not normalized["sections"] and normalized["markdown"]:
        paragraph = document.add_paragraph()
        run = paragraph.add_run(normalized["markdown"])
        run.font.size = Pt(10.5)
        _apply_chinese_font(run)

    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


_PDF_FONT_REGISTERED = False


def _ensure_pdf_font() -> str:
    global _PDF_FONT_REGISTERED
    if not _PDF_FONT_REGISTERED:
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        _PDF_FONT_REGISTERED = True
    return "STSong-Light"


def export_resume_pdf(optimized_resume: dict[str, Any]) -> bytes:
    normalized = normalize_resume_payload(optimized_resume)
    font_name = _ensure_pdf_font()

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ResumeTitle",
        parent=styles["Title"],
        fontName=font_name,
        fontSize=18,
        leading=24,
        alignment=1,
        spaceAfter=8,
    )
    summary_style = ParagraphStyle(
        "ResumeSummary",
        parent=styles["BodyText"],
        fontName=font_name,
        fontSize=10.5,
        leading=15,
        alignment=1,
        textColor="#50627a",
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "ResumeSection",
        parent=styles["Heading2"],
        fontName=font_name,
        fontSize=12.5,
        leading=18,
        spaceBefore=8,
        spaceAfter=6,
        textColor="#18324f",
    )
    item_style = ParagraphStyle(
        "ResumeItem",
        parent=styles["BodyText"],
        fontName=font_name,
        fontSize=10.5,
        leading=16,
        leftIndent=10,
        firstLineIndent=-10,
        spaceAfter=4,
    )

    story = [Paragraph(html.escape(normalized["title"]), title_style)]
    if normalized["summary"]:
        story.append(Paragraph(html.escape(normalized["summary"]), summary_style))

    for section in normalized["sections"]:
        story.append(Paragraph(html.escape(section["title"]), section_style))
        for item in section["items"]:
            story.append(Paragraph(f"- {html.escape(item)}", item_style))
        story.append(Spacer(1, 3))

    if not normalized["sections"] and normalized["markdown"]:
        for line in normalized["markdown"].splitlines():
            line = line.strip()
            if not line:
                continue
            story.append(Paragraph(html.escape(line), item_style))

    document.build(story)
    return buffer.getvalue()
