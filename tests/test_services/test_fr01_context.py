"""FR-01 — bộ sách / tên bài / số tiết chảy vào prompt generator."""
from src.services.generator import _context_block


def test_context_block_includes_fr01_fields():
    ctx = {
        "title": "Axit",
        "lesson_name": "Bài 12 — Axit và bazơ",
        "textbook_series": "KNTT",
        "num_periods": 2,
        "duration_minutes": 90,
    }
    block = _context_block(ctx, None)
    # tên bài ưu tiên lesson_name
    assert "Bài 12 — Axit và bazơ" in block
    # bộ sách hiển thị tên đầy đủ, không phải mã
    assert "Kết nối tri thức" in block
    assert "Số tiết: 2" in block
