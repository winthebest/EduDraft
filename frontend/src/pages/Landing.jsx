import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth, isAnyAdmin } from "../auth.jsx";
import "../landing.css";

const I = {
  spark: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <path d="M12 3 l1.7 4.6 L18.5 9.3 l-4.8 1.7 L12 16 l-1.7-5 L5.5 9.3 l4.8-1.7 Z" />
      <path d="M18.5 14 l.8 2 L21.5 17 l-2.2.9 L18.5 20 l-.8-2.1 L15.5 17 l2.2-1 Z" />
    </svg>
  ),
  book: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <path d="M4 5 a2 2 0 0 1 2-2 h5 v16 H6 a2 2 0 0 0-2 2 Z" />
      <path d="M20 5 a2 2 0 0 0-2-2 h-5 v16 h5 a2 2 0 0 1 2 2 Z" />
    </svg>
  ),
  shield: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <path d="M12 3 L20 6 V11 C20 16 16.5 19.5 12 21 C7.5 19.5 4 16 4 11 V6 Z" />
      <path d="M9 12 l2 2 l4 -4" />
    </svg>
  ),
  doc: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <path d="M7 3 h7 l4 4 v14 a1 1 0 0 1-1 1 H7 a1 1 0 0 1-1-1 V4 a1 1 0 0 1 1-1 Z" />
      <path d="M14 3 v4 h4" />
      <path d="M9 13 h6 M9 16.5 h6" />
    </svg>
  ),
  users: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <circle cx="9" cy="8" r="3" />
      <path d="M3.5 19 C3.5 15.5 6 14 9 14 C12 14 14.5 15.5 14.5 19" />
      <path d="M16 6.5 a2.5 2.5 0 0 1 0 5" />
      <path d="M17 14.2 C19 14.8 20.5 16.2 20.5 19" />
    </svg>
  ),
  gauge: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <path d="M4 19 a8 8 0 1 1 16 0" />
      <path d="M12 19 l4-5" />
      <circle cx="12" cy="19" r="1.3" fill="currentColor" stroke="none" />
    </svg>
  ),
  arrow: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M5 12 h14" /><path d="m13 6 6 6-6 6" />
    </svg>
  ),
  check: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 6 L9 17 l-5-5" />
    </svg>
  ),
};

const FEATURES = [
  { ic: I.spark, t: "Soạn bài bằng AI", d: "Tạo giáo án có cấu trúc đầy đủ mục tiêu, tiến trình, học liệu và quiz chỉ trong vài giây." },
  { ic: I.book, t: "Bám sách giáo khoa", d: "Truy hồi nội dung từ SGK/học liệu bạn tải lên để bám chương trình, chống nội dung bịa." },
  { ic: I.shield, t: "Rà soát trước khi xuất", d: "Nhắc các chỗ giáo viên nên xem lại như cấu trúc 5512, thời lượng, phương trình và đáp án quiz." },
  { ic: I.doc, t: "Xuất Word chuẩn 5512", d: "Tải file .docx trình bày đúng mẫu Công văn 5512 — in ra là dùng được ngay." },
  { ic: I.users, t: "Giáo viên toàn quyền", d: "Mọi bản nháp đều để bạn xem lại, chỉnh sửa và duyệt — AI hỗ trợ, bạn quyết định." },
  { ic: I.gauge, t: "Theo dõi & kiểm soát", d: "Quản trị theo dõi mức dùng, chi phí AI và đặt hạn mức cho từng người dùng." },
];

const STEPS = [
  { t: "Nhập thông tin bài học", d: "Chọn lớp, chủ đề, số tiết và tải SGK/học liệu (tùy chọn)." },
  { t: "AI tạo nháp giáo án", d: "Nhận bản nháp đầy đủ mục tiêu, tiến trình hoạt động, câu hỏi và đáp án." },
  { t: "Kiểm duyệt & xuất", d: "Xem trước, tinh chỉnh, duyệt rồi xuất file Word chuẩn để dùng trên lớp." },
];

const STATS = [
  { k: "Nhanh hơn 10×", v: "so với soạn tay" },
  { k: "Chuẩn 5512", v: "cấu trúc I–IV" },
  { k: "Xuất .DOCX", v: "chỉ 1 chạm" },
  { k: "Bám SGK", v: "chống bịa nội dung" },
];

export default function Landing() {
  const navigate = useNavigate();
  const { user } = useAuth();
  // Người đã đăng nhập: CTA trỏ thẳng khu làm việc (admin -> bảng điều hành); khách -> /login.
  const appHref = user ? (isAnyAdmin(user) ? "/admin/dashboard" : "/app") : "/login";
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className="lp">
      {/* NAVBAR */}
      <header className={`lp-nav${scrolled ? " scrolled" : ""}`}>
        <div className="lp-nav-inner">
          <a className="lp-logo" href="#top">
            <img src="/edudraft_icon.png" alt="" className="lp-logo-img" />
            <span>EduDraft <small>AI</small></span>
          </a>
          <nav className="lp-nav-links" aria-label="Điều hướng">
            <a href="#features">Tính năng</a>
            <a href="#how">Cách hoạt động</a>
            <a href="#why">Vì sao chọn</a>
          </nav>
          <div className="lp-nav-cta">
            <Link to={appHref} className="lp-btn primary">Bắt đầu miễn phí</Link>
          </div>
        </div>
      </header>

      <main id="top">
        {/* HERO */}
        <section className="lp-hero">
          <div className="lp-hero-inner">
            <div className="lp-hero-copy">
              <span className="lp-eyebrow">{I.spark} Trợ lý soạn giáo án Hóa học lớp 10</span>
              <h1 className="lp-h1">
                Soạn giáo án chuẩn 5512,<br />
                <span className="grad">nhanh gấp 10 lần</span>
              </h1>
              <p className="lp-lead">
                EduDraft AI tạo bản nháp giáo án có cấu trúc, bám sách giáo khoa để bạn chỉ
                việc xem lại, tinh chỉnh và xuất file Word. Dành cho giáo viên — tiết kiệm hàng
                giờ mỗi tuần.
              </p>
              <div className="lp-cta-row">
                <Link to={appHref} className="lp-btn primary lg">Bắt đầu miễn phí {I.arrow}</Link>
                <a href="#how" className="lp-btn ghost lg">Xem cách hoạt động</a>
              </div>
              <ul className="lp-hero-ticks">
                <li>{I.check} Không cần thẻ tín dụng</li>
                <li>{I.check} Xuất .docx ngay</li>
                <li>{I.check} Giáo viên kiểm duyệt</li>
              </ul>
            </div>

            {/* Faux product card */}
            <div className="lp-hero-visual" aria-hidden="true">
              <div className="lp-mock">
                <div className="lp-mock-bar">
                  <span /><span /><span />
                  <em>Giáo án — Bài 12: Oxi</em>
                </div>
                <div className="lp-mock-body">
                  <div className="lp-mock-h">I. Mục tiêu</div>
                  <div className="lp-mock-line w90" />
                  <div className="lp-mock-line w70" />
                  <div className="lp-mock-h">III. Tiến trình dạy học</div>
                  <div className="lp-mock-chip">Hoạt động 1 · Khởi động · 5'</div>
                  <div className="lp-mock-line w80" />
                  <div className="lp-mock-chip">Hoạt động 2 · Hình thành KT · 20'</div>
                  <div className="lp-mock-line w85" />
                  <div className="lp-mock-line w60" />
                </div>
                <div className="lp-mock-foot">
                  <span className="lp-pill ok">{I.check} Đạt 5512</span>
                  <span className="lp-mock-doc">{I.doc} Xuất .docx</span>
                </div>
              </div>
              <div className="lp-float lp-float-a">{I.spark} AI đang soạn…</div>
              <div className="lp-float lp-float-b">{I.shield} Đã kiểm tra chất lượng</div>
            </div>
          </div>
        </section>

        {/* TRUST / STATS */}
        <section className="lp-trust">
          {STATS.map((s) => (
            <div className="lp-stat" key={s.k}>
              <strong>{s.k}</strong>
              <span>{s.v}</span>
            </div>
          ))}
        </section>

        {/* FEATURES */}
        <section className="lp-section" id="features">
          <div className="lp-section-head">
            <span className="lp-kicker">Tính năng</span>
            <h2 className="lp-h2">Mọi thứ để soạn một giáo án tốt</h2>
            <p className="lp-sub">Từ ý tưởng đến file Word hoàn chỉnh — không bỏ sót bước nào.</p>
          </div>
          <div className="lp-features">
            {FEATURES.map((f) => (
              <article className="lp-feature" key={f.t}>
                <div className="lp-feature-ic">{f.ic}</div>
                <h3>{f.t}</h3>
                <p>{f.d}</p>
              </article>
            ))}
          </div>
        </section>

        {/* HOW IT WORKS */}
        <section className="lp-section alt" id="how">
          <div className="lp-section-head">
            <span className="lp-kicker">Cách hoạt động</span>
            <h2 className="lp-h2">Ba bước, từ trống đến hoàn chỉnh</h2>
            <p className="lp-sub">Bạn vẫn là người quyết định cuối cùng ở mọi bước.</p>
          </div>
          <div className="lp-steps">
            {STEPS.map((s, i) => (
              <div className="lp-step" key={s.t}>
                <div className="lp-step-num">{i + 1}</div>
                <h3>{s.t}</h3>
                <p>{s.d}</p>
              </div>
            ))}
          </div>
        </section>

        {/* WHY */}
        <section className="lp-section" id="why">
          <div className="lp-why">
            <div className="lp-why-copy">
              <span className="lp-kicker">Vì sao chọn EduDraft</span>
              <h2 className="lp-h2">AI hỗ trợ, giáo viên kiểm duyệt</h2>
              <p className="lp-sub">
                Khác với công cụ tạo nội dung tùy hứng, EduDraft bám sách giáo khoa và rà soát
                chất lượng tự động — giảm rủi ro sai kiến thức, vẫn để bạn toàn quyền chỉnh sửa.
              </p>
              <ul className="lp-why-list">
                <li>{I.check} Bám chương trình &amp; Công văn 5512</li>
                <li>{I.check} Cảnh báo phương trình chưa cân bằng, thiếu mục bắt buộc</li>
                <li>{I.check} Xem trước trực tiếp đúng như file Word sẽ xuất</li>
                <li>{I.check} Bạn duyệt rồi mới dùng — không có gì tự động gửi đi</li>
              </ul>
            </div>
            <div className="lp-why-card">
              <div className="lp-why-score">
                <span className="lp-why-score-num">4.6<small>/5</small></span>
                <span className="lp-why-score-cap">Điểm thẩm định trung bình</span>
              </div>
              <div className="lp-why-rows">
                <div><span>Bám mục tiêu</span><i style={{ width: "92%" }} /></div>
                <div><span>Đúng chuyên môn</span><i style={{ width: "88%" }} /></div>
                <div><span>Bám SGK</span><i style={{ width: "95%" }} /></div>
              </div>
            </div>
          </div>
        </section>

        {/* CTA BAND */}
        <section className="lp-cta-band">
          <h2>Sẵn sàng tiết kiệm hàng giờ soạn bài?</h2>
          <p>Tạo tài khoản miễn phí và soạn giáo án đầu tiên ngay hôm nay.</p>
          <button type="button" className="lp-btn light lg" onClick={() => navigate(appHref)}>
            Bắt đầu miễn phí {I.arrow}
          </button>
        </section>
      </main>

      {/* FOOTER */}
      <footer className="lp-footer">
        <div className="lp-footer-inner">
          <div className="lp-footer-brand">
            <a className="lp-logo" href="#top">
              <img src="/edudraft_icon.png" alt="" className="lp-logo-img" />
              <span>EduDraft <small>AI</small></span>
            </a>
            <p>Trợ lý tạo nháp giáo án Hóa học lớp 10 — hỗ trợ bởi AI, giáo viên kiểm duyệt.</p>
          </div>
          <nav className="lp-footer-links" aria-label="Liên kết chân trang">
            <a href="#features">Tính năng</a>
            <a href="#how">Cách hoạt động</a>
            <a href="#" onClick={(e) => e.preventDefault()}>Chính sách bảo mật</a>
            <a href="#" onClick={(e) => e.preventDefault()}>Liên hệ</a>
          </nav>
        </div>
        <div className="lp-footer-bottom">
          © {new Date().getFullYear()} EduDraft AI · Nền tảng soạn giáo án
        </div>
      </footer>
    </div>
  );
}
