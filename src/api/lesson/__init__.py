"""Gộp các sub-router lesson thành 1 router duy nhất (giữ API y như lesson_routes cũ).

Tách lesson_routes.py (~1000 dòng) thành các nhóm: projects (CRUD + chia sẻ), documents
(nguồn RAG), flow (các bước soạn), generate (sinh/đánh giá/draft), export. routes.py chỉ cần
include ``lesson.router``.
"""

from fastapi import APIRouter

from src.api.lesson import documents, export, flow, generate, projects, slides

router = APIRouter()
router.include_router(projects.router)
router.include_router(documents.router)
router.include_router(flow.router)
router.include_router(generate.router)
router.include_router(export.router)
router.include_router(slides.router)
