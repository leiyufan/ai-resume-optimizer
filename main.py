from __future__ import annotations

import logging
import re
import zipfile
from collections.abc import Iterable
from io import BytesIO
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote
from xml.etree import ElementTree as ET

from docx import Document
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, field_validator
from pypdf import PdfReader
from starlette.concurrency import run_in_threadpool

from ai_service import ResumeAIService
from export_service import export_resume_docx, export_resume_pdf
from rag_service import ResumeRAGService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)
WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = DATA_DIR / "chroma_db"
DATA_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="AI Resume Optimizer RAG",
    version="1.0.0",
    description="RAG-enhanced resume optimization and job matching system.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

rag_service = ResumeRAGService(db_path=CHROMA_DIR)
ai_service = ResumeAIService(rag_service=rag_service)


class AnalyzeRequest(BaseModel):
    resume_text: str = Field(..., description="Resume content in plain text")
    job_description: str = Field(default="", description="Target job description")
    resume_name: str = Field(default="这份简历", description="Name for the resume")

    @field_validator("resume_text")
    @classmethod
    def validate_resume_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("resume_text 不能为空")
        return value


class ResumeItem(BaseModel):
    resume_name: str = Field(..., description="Resume title")
    resume_text: str = Field(..., description="Resume content")

    @field_validator("resume_name", "resume_text")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("字段不能为空")
        return value


class CompareRequest(BaseModel):
    resumes: list[ResumeItem]
    job_description: str = Field(default="", description="Target job description")

    @field_validator("resumes")
    @classmethod
    def validate_resumes(cls, value: list[ResumeItem]) -> list[ResumeItem]:
        if len(value) < 2:
            raise ValueError("至少需要两份简历才能对比")
        return value


class ExportRequest(BaseModel):
    resume_name: str = Field(default="优化版简历", description="Base file name")
    format: Literal["docx", "pdf"] = Field(..., description="Export file format")
    optimized_resume: dict[str, Any] = Field(..., description="Optimized resume payload")

    @field_validator("resume_name")
    @classmethod
    def validate_resume_name(cls, value: str) -> str:
        value = value.strip()
        return value or "优化版简历"


def decode_text_file(raw_bytes: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gbk", "gb18030"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise HTTPException(status_code=400, detail="无法识别文本编码，请转成 UTF-8 后重试")


def _dedupe_lines(lines: Iterable[str]) -> list[str]:
    cleaned_lines: list[str] = []
    seen: set[str] = set()

    for line in lines:
        normalized = re.sub(r"\s+", " ", line).strip(" \t|")
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        cleaned_lines.append(normalized)

    return cleaned_lines


def _extract_table_lines(tables: Iterable[object]) -> list[str]:
    rows: list[str] = []

    for table in tables:
        for row in getattr(table, "rows", []):
            cell_texts: list[str] = []
            for cell in getattr(row, "cells", []):
                paragraphs = [
                    paragraph.text.strip()
                    for paragraph in getattr(cell, "paragraphs", [])
                    if paragraph.text and paragraph.text.strip()
                ]
                cell_text = " ".join(paragraphs).strip()
                if cell_text:
                    cell_texts.append(cell_text)
            if cell_texts:
                rows.append(" | ".join(_dedupe_lines(cell_texts)))

    return rows


def _extract_docx_xml_lines(xml_bytes: bytes) -> list[str]:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return []

    lines: list[str] = []
    for paragraph in root.iter():
        local_name = paragraph.tag.rsplit("}", 1)[-1] if isinstance(paragraph.tag, str) else ""
        if local_name != "p":
            continue

        chunks: list[str] = []
        for node in paragraph.iter():
            local_name = node.tag.rsplit("}", 1)[-1] if isinstance(node.tag, str) else ""
            if local_name in {"t", "delText", "instrText"} and node.text:
                chunks.append(node.text)
            elif local_name in {"tab", "br", "cr"}:
                chunks.append(" ")
        line = re.sub(r"\s+", " ", "".join(chunks)).strip()
        if line:
            lines.append(line)
    return lines


def extract_docx_text(raw_bytes: bytes) -> str:
    fragments: list[str] = []

    try:
        document = Document(BytesIO(raw_bytes))
        fragments.extend(
            paragraph.text.strip()
            for paragraph in document.paragraphs
            if paragraph.text and paragraph.text.strip()
        )
        fragments.extend(_extract_table_lines(document.tables))

        for section in document.sections:
            fragments.extend(
                paragraph.text.strip()
                for paragraph in section.header.paragraphs
                if paragraph.text and paragraph.text.strip()
            )
            fragments.extend(
                paragraph.text.strip()
                for paragraph in section.footer.paragraphs
                if paragraph.text and paragraph.text.strip()
            )
            fragments.extend(_extract_table_lines(section.header.tables))
            fragments.extend(_extract_table_lines(section.footer.tables))
    except Exception:
        logger.warning("python-docx failed to parse docx directly, fallback to xml scan", exc_info=True)

    try:
        with zipfile.ZipFile(BytesIO(raw_bytes)) as archive:
            xml_names = sorted(
                name
                for name in archive.namelist()
                if name.startswith("word/")
                and name.endswith(".xml")
                and "/_rels/" not in name
            )
            for xml_name in xml_names:
                fragments.extend(_extract_docx_xml_lines(archive.read(xml_name)))
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="DOCX 文件损坏，无法读取") from exc

    text = "\n".join(_dedupe_lines(fragments)).strip()
    return re.sub(r"\n{3,}", "\n\n", text)


async def extract_text_from_upload(file: UploadFile) -> str:
    filename = file.filename or "resume.txt"
    suffix = Path(filename).suffix.lower()
    content = await file.read()

    if not content:
        raise HTTPException(status_code=400, detail="上传文件为空")

    if suffix in {".txt", ".md"}:
        return decode_text_file(content).strip()
    if suffix == ".pdf":
        reader = PdfReader(BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    if suffix == ".docx":
        extracted = extract_docx_text(content)
        if extracted:
            return extracted
        raise HTTPException(
            status_code=400,
            detail="当前 DOCX 未提取到可读文本，请确认文档不是纯图片模板或扫描版简历",
        )

    raise HTTPException(
        status_code=400,
        detail="仅支持 .txt / .md / .pdf / .docx 文件",
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(Exception)
async def generic_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "服务内部异常，请稍后重试"})


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    try:
        return templates.TemplateResponse(request=request, name="index.html", context={})
    except TypeError:
        return templates.TemplateResponse("index.html", {"request": request})


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "ai-resume-optimizer-rag"}


@app.post("/api/extract-text")
async def extract_text(file: UploadFile = File(...)) -> dict[str, str]:
    text = await extract_text_from_upload(file)
    if not text:
        raise HTTPException(status_code=400, detail="未能从文件中提取到文本内容")
    return {
        "filename": file.filename or "resume.txt",
        "text": text,
    }


@app.post("/api/analyze")
async def analyze_resume(payload: AnalyzeRequest) -> dict[str, object]:
    result = await run_in_threadpool(
        ai_service.analyze_resume,
        payload.resume_text,
        payload.job_description,
        payload.resume_name,
    )
    return result


@app.post("/api/compare")
async def compare_resumes(payload: CompareRequest) -> dict[str, object]:
    result = await run_in_threadpool(
        ai_service.compare_resumes,
        [item.model_dump() for item in payload.resumes],
        payload.job_description,
    )
    return result


@app.post("/api/export-resume")
async def export_resume(payload: ExportRequest) -> StreamingResponse:
    optimized_resume = payload.optimized_resume or {}
    if payload.format == "docx":
        content = await run_in_threadpool(export_resume_docx, optimized_resume)
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        suffix = "docx"
    else:
        content = await run_in_threadpool(export_resume_pdf, optimized_resume)
        media_type = "application/pdf"
        suffix = "pdf"

    safe_name = re.sub(r'[\\/:*?"<>|]+', "_", payload.resume_name).strip() or "优化版简历"
    filename = f"{safe_name}-优化版简历.{suffix}"
    content_disposition = f"attachment; filename*=UTF-8''{quote(filename)}"

    return StreamingResponse(
        BytesIO(content),
        media_type=media_type,
        headers={"Content-Disposition": content_disposition},
    )
