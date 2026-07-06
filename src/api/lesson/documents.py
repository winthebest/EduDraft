"""Documents (nguồn RAG): thêm tài liệu, nạp kho (ingest), liệt kê (mục 9)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool

from src.api.deps import DbDep, UserDep
from src.api.lesson.common import get_owned, get_readable, logger
from src.models.schemas import DocumentCreate, DocumentOut, IngestOut
from src.services.retrieval import ingest_project  # test patch điểm này
from src.storage import repositories

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post(
    "/{project_id}/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_document(project_id: int, payload: DocumentCreate, db: DbDep, user: UserDep) -> DocumentOut:
    """Thêm 1 tài liệu nguồn (dán text) vào project của user."""
    get_owned(db, project_id, user)
    doc = repositories.add_document(db, project_id, user.id, payload.filename, payload.content)
    return DocumentOut.model_validate(doc)


@router.post("/{project_id}/documents/ingest", response_model=IngestOut)
async def ingest_documents(project_id: int, db: DbDep, user: UserDep) -> IngestOut:
    """Nạp CHỦ ĐỘNG tài liệu nguồn của project vào kho RAG (tách khỏi bước sinh nội dung).

    Chunk + embed 1 lần, đánh dấu Document.status=embedded; gọi lại idempotent (không nhân
    đôi chunk). Embed nặng -> chạy threadpool để không chặn event loop. Lỗi -> status=failed.
    """
    get_owned(db, project_id, user)
    docs = repositories.list_documents(db, project_id)
    if not docs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project chưa có tài liệu nguồn để nạp.",
        )
    documents = [{"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content} for d in docs]
    try:
        summary = await run_in_threadpool(ingest_project, documents, project_id=project_id)
    except Exception as exc:  # noqa: BLE001 - đánh dấu failed + báo lỗi rõ cho người dùng
        repositories.set_documents_status(db, docs, "failed")
        logger.warning("ingest project=%d lỗi: %s", project_id, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Nạp kho thất bại (vd thiếu VOYAGE_API_KEY / quota): {exc}",
        ) from exc

    repositories.set_documents_status(db, docs, "embedded", set_hash=True)
    logger.info(
        "ingest project=%d: %d tài liệu -> %d chunk (embedded)",
        project_id,
        len(docs),
        summary["chunk_count"],
    )
    return IngestOut(
        project_id=project_id,
        document_count=len(docs),
        chunk_count=summary["chunk_count"],
        status="embedded",
    )


@router.get("/{project_id}/documents", response_model=list[DocumentOut])
async def list_project_documents(project_id: int, db: DbDep, user: UserDep) -> list[DocumentOut]:
    """Liệt kê tài liệu nguồn của project kèm status nạp kho (uploaded/embedded/failed)."""
    get_readable(db, project_id, user)
    return [DocumentOut.model_validate(d) for d in repositories.list_documents(db, project_id)]
