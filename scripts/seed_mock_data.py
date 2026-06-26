"""Seed dữ liệu MOCK để test trang quản trị (dashboard / chi phí / lỗi / quota).

Tạo: vài giáo viên (mock), giáo án mỗi người, lượt gọi LLM (usage_events) trải 30 ngày với
token/chi phí/độ trễ/lỗi/mock thực tế, và hạn mức (quota) ở nhiều mức (bình thường / cảnh báo
/ nguy cơ / đã vượt). Idempotent: chạy lại sẽ XÓA dữ liệu mock cũ (email @mock.edudraft.ai)
rồi tạo lại — KHÔNG đụng tài khoản/giáo án thật.

Chạy:
    python -m scripts.seed_mock_data            # dùng DATABASE_URL trong .env
    DATABASE_URL=sqlite:///./data/edudraft.db python -m scripts.seed_mock_data   # ép DB local

Gỡ sạch dữ liệu mock:
    python -m scripts.seed_mock_data --clear
"""
from __future__ import annotations

import random
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select

from src.models.db_models import Draft, LessonProject, UsageEvent, User, UserQuota
from src.services import quota
from src.services.pricing import estimate_cost
from src.services.security import hash_password
from src.storage.database import SessionLocal, init_db

MOCK_DOMAIN = "@mock.edudraft.ai"
random.seed(42)

# Giáo viên mock: (tên, slug email, "kịch bản" quota mong muốn)
TEACHERS = [
    ("Nguyễn Văn An", "an", "normal"),
    ("Trần Thị Bình", "binh", "warning"),
    ("Lê Hoàng Cường", "cuong", "danger"),
    ("Phạm Thị Dung", "dung", "exceeded"),
    ("Vũ Minh Đức", "duc", "normal"),
    ("Hoàng Thị Em", "em", "none"),
]

LESSON_TITLES = [
    ("Phản ứng oxi hóa - khử", "Oxi hóa khử"),
    ("Axit - Bazơ - Muối", "Axit bazơ"),
    ("Bảng tuần hoàn các nguyên tố", "Bảng tuần hoàn"),
    ("Liên kết hóa học", "Liên kết"),
    ("Tốc độ phản ứng và cân bằng", "Cân bằng hóa học"),
    ("Hợp chất hữu cơ - Hiđrocacbon", "Hiđrocacbon"),
    ("Dung dịch và nồng độ", "Dung dịch"),
    ("Điện li và pH", "Điện li"),
]

# (model, trọng số chọn, token in min/max, token out min/max)
MODELS = [
    ("qwen-max", 60, (1800, 6000), (1000, 4200)),
    ("qwen-plus", 30, (1200, 4000), (700, 2600)),
    ("qwen-turbo", 10, (600, 2000), (300, 1200)),
]
KINDS = ["generate", "generate_skeleton", "propose_materials",
         "generate_materials", "sync", "evaluate"]
ERROR_TYPES = ["timeout", "rate_limit", "invalid_json", "provider_error"]


def _now_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _pick_model():
    r = random.uniform(0, 100)
    acc = 0
    for m in MODELS:
        acc += m[1]
        if r <= acc:
            return m
    return MODELS[0]


def _rand_when(days_back_max: int = 29) -> datetime:
    """Mốc trong [days_back_max ngày trước, giờ], dồn mật độ về gần đây + giờ trong ngày."""
    # 60% rơi vào 10 ngày gần nhất để dashboard 7d/today có dữ liệu.
    if random.random() < 0.6:
        days = random.uniform(0, 10)
    else:
        days = random.uniform(0, days_back_max)
    base = _now_naive() - timedelta(days=days)
    return base.replace(
        hour=random.randint(6, 22), minute=random.randint(0, 59), second=random.randint(0, 59)
    )


def clear_mock(db) -> int:
    """Xóa mọi user mock + giáo án/draft/usage/quota liên quan. Trả số user đã xóa."""
    users = list(db.scalars(select(User).where(User.email.like(f"%{MOCK_DOMAIN}"))))
    ids = [u.id for u in users]
    if ids:
        proj_ids = list(
            db.scalars(select(LessonProject.id).where(LessonProject.owner_id.in_(ids)))
        )
        if proj_ids:
            db.execute(delete(Draft).where(Draft.project_id.in_(proj_ids)))
        db.execute(delete(UsageEvent).where(UsageEvent.user_id.in_(ids)))
        db.execute(delete(UserQuota).where(UserQuota.user_id.in_(ids)))
        db.execute(delete(LessonProject).where(LessonProject.owner_id.in_(ids)))
        for u in users:
            db.delete(u)
        db.commit()
    return len(ids)


def _make_materials(n: int) -> list[dict]:
    return [
        {
            "id": f"m{i}",
            "phase_id": f"hd{i}",
            "type": random.choice(["phieu_hoc_tap", "tro_choi", "thi_nghiem"]),
            "title": f"Học liệu {i + 1}",
            "student_view": "Nội dung mẫu cho học sinh.",
            "teacher_view": "Đáp án/gợi ý cho giáo viên.",
            "approved": random.random() < 0.7,
        }
        for i in range(n)
    ]


def seed():
    init_db()
    with SessionLocal() as db:
        removed = clear_mock(db)
        if removed:
            print(f"Đã xóa {removed} user mock cũ.")

        summary = []
        for name, slug, scenario in TEACHERS:
            email = f"gv.{slug}{MOCK_DOMAIN}"
            user = User(
                email=email,
                display_name=name,
                password_hash=hash_password("mock1234"),
                role="user",
                is_active=True,
                created_at=_now_naive() - timedelta(days=random.randint(40, 120)),
            )
            db.add(user)
            db.flush()  # lấy user.id

            # Giáo án
            n_lessons = random.randint(2, 5)
            titles = random.sample(LESSON_TITLES, n_lessons)
            project_ids = []
            for title, unit in titles:
                p = LessonProject(
                    owner_id=user.id,
                    title=title,
                    grade_level=random.choice([8, 9, 10, 11]),
                    unit_topic=unit,
                    lesson_type=random.choice(["ly_thuyet", "luyen_tap", "thuc_hanh"]),
                    status=random.choice(["draft", "draft", "reviewed", "exported"]),
                    stage=random.choice(["synced", "generated", "checked", "exported"]),
                    created_at=_rand_when(),
                )
                db.add(p)
                db.flush()
                project_ids.append(p.id)
                # ~60% giáo án có học liệu -> material_count hiển thị
                if random.random() < 0.6:
                    db.add(
                        Draft(
                            project_id=p.id,
                            content_json={"generated_materials": _make_materials(
                                random.randint(1, 4)
                            )},
                            checklist_json=[],
                            source_chunks_json=[],
                        )
                    )

            # Lượt gọi LLM
            n_events = random.randint(18, 45)
            for _ in range(n_events):
                model, _w, (i0, i1), (o0, o1) = _pick_model()
                roll = random.random()
                if roll < 0.06:  # mock fallback
                    ok, used_mock, err, lat = True, True, "", 0
                    in_tok = out_tok = 0
                elif roll < 0.12:  # lỗi
                    ok, used_mock, err = False, False, random.choice(ERROR_TYPES)
                    lat = random.randint(2000, 65000) if err == "timeout" else random.randint(300, 4000)
                    in_tok, out_tok = random.randint(i0, i1), 0
                else:  # thành công thật
                    ok, used_mock, err = True, False, ""
                    lat = random.randint(8000, 58000)
                    in_tok, out_tok = random.randint(i0, i1), random.randint(o0, o1)

                cost = estimate_cost(model, in_tok, out_tok) if ok and not used_mock else 0.0
                db.add(
                    UsageEvent(
                        request_id=f"mock{random.randint(10000, 99999)}",
                        user_id=user.id,
                        project_id=random.choice(project_ids) if project_ids else None,
                        kind=random.choice(KINDS),
                        provider="qwen",
                        model=model,
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                        total_tokens=in_tok + out_tok,
                        tokens_estimated=random.random() < 0.3,
                        latency_ms=lat,
                        cost_usd=round(cost, 6),
                        used_mock=used_mock,
                        ok=ok,
                        error_type=err,
                        created_at=_rand_when(),
                    )
                )
            db.commit()
            summary.append((user, scenario))

        # Đặt quota theo kịch bản: tính usage tháng này rồi đặt hạn mức để ra đúng trạng thái.
        print("\nĐặt hạn mức theo kịch bản:")
        for user, scenario in summary:
            usage = quota.current_usage(db, user.id)
            cost_used = usage["cost"] or 0.001
            target = {
                "normal": 0.5,     # ~50%
                "warning": 0.85,   # ~85%
                "danger": 0.95,    # ~95%
                "exceeded": 1.25,  # ~125%
            }.get(scenario)
            if target is None:  # "none" = không đặt override (dùng mặc định env)
                print(f"  - {user.email}: dùng hạn mức mặc định")
                continue
            limit = round(cost_used / target, 4)
            db.add(
                UserQuota(
                    user_id=user.id,
                    monthly_cost_limit=limit,
                    monthly_token_limit=None,
                    monthly_lesson_limit=None,
                    enabled=True,
                )
            )
            db.commit()
            st = quota.status(db, user.id)
            print(
                f"  - {user.email}: cost ${cost_used:.4f}/${limit} "
                f"-> {st['state']} ({st['worst_pct']:.0f}%)"
            )

        # Tổng kết
        n_events = db.query(UsageEvent).count()
        print(
            f"\nXong. {len(summary)} giáo viên mock, {n_events} usage_events tổng trong DB."
            "\nĐăng nhập thử user mock: mật khẩu 'mock1234' (vd gv.an@mock.edudraft.ai)."
            "\nXem trang admin (đăng nhập demo@edudraft.ai / demo123)."
        )


def main():
    if "--clear" in sys.argv:
        init_db()
        with SessionLocal() as db:
            n = clear_mock(db)
        print(f"Đã xóa {n} user mock + dữ liệu liên quan.")
        return
    seed()


if __name__ == "__main__":
    main()
