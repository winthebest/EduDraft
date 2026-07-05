"""FR-02 — Upload PDF nguồn, trích text cho giáo viên rà trước khi lưu.

Endpoint stateless (không gắn project): trả về text trích được, KHÔNG lưu DB.
Giáo viên sửa text rồi mới lưu nguồn qua POST /projects/{id}/documents.
"""
from __future__ import annotations

import logging
import time

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from src.api.deps import UserDep
from src.models.schemas import PdfExtractOut
from src.services.ingest import PdfIngestError, extract_pdf_smart, subject_off_topic

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/extract-pdf", response_model=PdfExtractOut)
async def extract_pdf(user: UserDep, file: UploadFile = File(...)) -> PdfExtractOut:
    """Nhận 1 file PDF -> trả text trích được (chưa lưu)."""
    name = file.filename or "upload.pdf"
    if not name.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chỉ hỗ trợ file .pdf.",
        )

    data = await file.read()
    started = time.perf_counter()
    try:
        # OCR/parse là tác vụ CPU nặng (~30-40s). Chạy trong threadpool để KHÔNG khoá event
        # loop — nếu chạy đồng bộ ở đây, 1 người trích PDF là mọi request khác bị treo (Render
        # free 1 worker). Đẩy sang thread giải phóng loop phục vụ request khác trong lúc chờ.
        result = await run_in_threadpool(extract_pdf_smart, data)
    except PdfIngestError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    elapsed = round(time.perf_counter() - started, 2)
    logger.info(
        "extract-pdf: %s (%d pages, %d KB) trong %.2fs (ocr=%s)",
        name,
        result.num_pages,
        len(data) // 1024,
        elapsed,
        result.used_ocr,
    )

    # Gác cổng môn học: nếu đọc được text mà KHÔNG phải nội dung Hóa -> chặn cứng, không
    # nhận làm nguồn (vd lỡ import đề Python). Scan hỏng/text quá ngắn không bị chặn.
    if subject_off_topic(result.text):
        logger.info("extract-pdf: từ chối '%s' — không phải tài liệu môn Hóa", name)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Tài liệu này không giống nội dung môn Hóa học nên không dùng làm nguồn. "
                "Vui lòng tải lên SGK/tài liệu Hóa học phù hợp."
            ),
        )

    return PdfExtractOut(
        filename=name,
        text=result.text,
        num_pages=result.num_pages,
        low_confidence=result.low_confidence,
        used_ocr=result.used_ocr,
    )
