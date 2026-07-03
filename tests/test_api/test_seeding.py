"""Seed tài khoản lúc boot: admin chính từ ADMIN_EMAIL/ADMIN_PASSWORD; demo KHÔNG giữ admin.

Chốt hành vi bảo mật: thiết kế cũ auto-thăng demo@ lên admin mỗi lần boot (mật khẩu công
khai trong repo). Giờ acc demo phát cho beta chỉ còn user/admin_viewer; DB cũ còn demo=admin
phải bị HẠ về user khi khởi động lại.
"""
from src.models.db_models import User
from src.storage.database import SessionLocal, init_db


async def test_demo_demoted_from_admin_on_boot(client):
    # Giả lập DB cũ: demo từng được auto-thăng admin (thiết kế trước).
    with SessionLocal() as db:
        demo = db.query(User).filter(User.email == "demo@edudraft.ai").first()
        demo.role = "admin"
        db.commit()

    init_db()  # boot lại -> demo hạ về user; admin chính (env) và admin_viewer giữ nguyên

    with SessionLocal() as db:
        demo = db.query(User).filter(User.email == "demo@edudraft.ai").first()
        assert demo.role == "user"
        owner = db.query(User).filter(User.email == "admin@test.local").first()
        assert owner is not None and owner.role == "admin"
        viewer = db.query(User).filter(User.email == "adminphu@edudraft.ai").first()
        assert viewer is not None and viewer.role == "admin_viewer"
