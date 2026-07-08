import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth, isAnyAdmin } from "../auth.jsx";
import "../landing.css";

// Video demo YouTube: dán ID clip của bạn vào đây (đoạn sau "watch?v=" trong link,
// hoặc phần cuối link youtu.be/XXXX). VD link https://youtu.be/abc123XYZ -> "abc123XYZ".
// Dùng youtube-nocookie để đỡ gắn cookie theo dõi khách vào trang.
const YOUTUBE_ID = "gqLVuOZsKQk";

// Icon inline (Lucide-style) — giữ nhất quán, không phụ thuộc lib.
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
  edit: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 20h9" />
      <path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4z" />
    </svg>
  ),
  grid: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" />
      <rect x="14" y="14" width="7" height="7" rx="1.5" />
    </svg>
  ),
  sync: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 12a9 9 0 0 1-15 6.7L3 16" />
      <path d="M3 12a9 9 0 0 1 15-6.7L21 8" />
      <path d="M21 3v5h-5" /><path d="M3 21v-5h5" />
    </svg>
  ),
  info: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" /><path d="M12 16v-4" /><path d="M12 8h.01" />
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
  play: (
    <svg viewBox="0 0 24 24" fill="currentColor" stroke="none">
      <path d="M8 5v14l11-7z" />
    </svg>
  ),
  external: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 4h6v6" /><path d="M20 4 10 14" /><path d="M18 13v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h6" />
    </svg>
  ),
};

// ---- Dữ liệu section (copy chốt theo docs/LANDING_PAGE_PLAN.md) ----
const WORKFLOW = [
  { t: "Nhập thông tin bài học", d: "Môn, lớp, tên bài, số tiết, yêu cầu cần đạt (tùy chọn tải SGK/tài liệu nguồn).", img: "/shots/step-1.webp" },
  { t: "Tạo khung giáo án", d: "AI dựng khung giáo án đầy đủ các mục theo chuẩn.", img: "/shots/step-2.webp" },
  { t: "Chọn học liệu", d: "Gợi ý loại học liệu phù hợp từng hoạt động; bạn tích chọn.", img: "/shots/step-3.webp" },
  { t: "Tạo học liệu", d: "Tạo phiếu học tập, câu hỏi, trắc nghiệm, bảng kiểm, bài tập phân hóa, hình ảnh…", img: "/shots/step-4.webp" },
  { t: "Đồng bộ vào giáo án", d: "Đưa học liệu vào đúng vị trí (mục II, III, phụ lục).", img: "/shots/step-5.webp" },
  { t: "Rà soát & xuất file", d: "Chỉnh bản A4 trực tiếp, kiểm tra lần cuối, xuất Word/PDF.", img: "/shots/step-6.webp" },
];

const MATERIALS = [
  { ic: I.doc, t: "Phiếu học tập", d: "Bản cho học sinh + bản hướng dẫn cho giáo viên." },
  { ic: I.book, t: "Bộ câu hỏi", d: "Câu hỏi theo mục tiêu và tiến trình dạy học." },
  { ic: I.check, t: "Câu hỏi trắc nghiệm", d: "Kèm đáp án, dùng để kiểm tra nhanh." },
  { ic: I.shield, t: "Bảng kiểm đánh giá", d: "Tiêu chí rõ ràng, dùng ngay trên lớp." },
  { ic: I.gauge, t: "Bài tập phân hóa 3 mức", d: "Hỗ trợ · đạt yêu cầu · mở rộng." },
  { ic: I.spark, t: "Tình huống · hình ảnh · trò chơi", d: "Học liệu tổ chức hoạt động và minh họa (kèm sơ đồ, video)." },
];

const CASES = [
  { ic: I.users, t: "Giáo viên cá nhân", d: "Soạn nhanh bản nháp đúng cấu trúc, chỉnh theo phong cách dạy của mình rồi xuất Word/PDF." },
  { ic: I.grid, t: "Tổ chuyên môn", d: "Thống nhất khung giáo án, chia sẻ và chuẩn hóa học liệu, rà nội dung của nhau dễ hơn." },
  { ic: I.shield, t: "Nhà trường", d: "Chuẩn hóa quy trình soạn bài, giảm thời gian chuẩn bị và quản lý kho tài liệu tập trung." },
];

const PRICING = [
  {
    name: "EduDraft Free",
    tag: "Dùng ngay",
    feat: true,
    price: "Luôn miễn phí",
    note: "có hạn mức tạo",
    cta: "Tạo giáo án miễn phí",
    items: [
      "Hạn mức tạo cho các bước lõi: khung giáo án · học liệu · đồng bộ",
      "Đầy đủ loại học liệu: phiếu học tập, câu hỏi, trắc nghiệm, bảng kiểm, bài tập phân hóa",
      "Chỉnh bản A4 trực tiếp và rà soát trong hạn mức",
      "Xuất Word/PDF, có bản cho học sinh và bản cho giáo viên",
      "Ngữ cảnh đầu vào giới hạn (chủ đề, yêu cầu cần đạt, tài liệu tải lên)",
    ],
  },
  {
    name: "EduDraft Pro",
    tag: "Đang phát triển",
    soon: true,
    price: "Sắp ra mắt",
    note: "định hướng tương lai",
    cta: "Sắp ra mắt",
    items: [
      "Tạo giáo án & học liệu không giới hạn",
      "Biến góp ý rà soát thành bản chỉnh tự động",
      "Thêm rubric, hỗ trợ đọc & bản dịch cho học liệu",
      "Xử lý bài dài, nhiều tài liệu nguồn, bám sát nhiều yêu cầu cần đạt hơn",
      "Không gian Tổ chuyên môn: chia sẻ & chuẩn hóa giáo án toàn tổ",
    ],
  },
];

const REVIEW_CHECK = [
  "Đã có mục tiêu bài học.",
  "Đã có thiết bị dạy học và học liệu.",
  "Các hoạt động có nhiệm vụ học tập.",
  "Có sản phẩm học tập dự kiến.",
  "Có nội dung đánh giá.",
  "Có học liệu chưa đồng bộ cần xem lại.",
  "Sẵn sàng xuất Word/PDF sau khi rà soát.",
];

const VALUES = ["Đúng cấu trúc giáo án", "Bản HS + bản GV", "Xuất Word/PDF", "Bảo vệ nội dung chỉnh tay"];
const PROBLEMS = [
  "Viết lại khung giáo án cho từng bài, dù cấu trúc gần như giống nhau.",
  "Mỗi loại học liệu (phiếu, câu hỏi, đề, đáp án) là một file Word riêng.",
  "Ghép học liệu vào đúng hoạt động rồi canh lại định dạng thủ công.",
  "Sửa một chỗ nhưng phải dò lại toàn bộ giáo án để khỏi lệch.",
];
const DIFF_BULLETS = [
  "Chỉnh trực tiếp trên bản A4 trước khi xuất — khỏi tải ra Word rồi sửa.",
  "Sửa theo từng phần: mục tiêu, hoạt động, học liệu, đánh giá.",
  "Không tự ghi đè nội dung bạn đã chỉnh tay.",
  "Học liệu thay đổi → hệ thống báo để bạn chọn cập nhật hoặc để sau.",
];
const SYNC_BULLETS = [
  "Biết học liệu nào đã thay đổi sau lần đồng bộ.",
  "Biết block nào trong giáo án bị ảnh hưởng.",
  "Cho bạn chọn đồng bộ lại hoặc để sau.",
  "Luôn ưu tiên bảo vệ nội dung bạn đã chỉnh tay.",
];

// Khối ảnh sản phẩm. `src` -> ảnh chụp thật (public/shots/…). `scroll` -> khung cao cố định
// cuộn xem trọn ảnh dài. `bare` -> ảnh minh họa không khung. Không có src -> khung placeholder.
function Shot({ tag, children, tall, src, alt, scroll, bare }) {
  if (src) {
    if (bare) {
      return (
        <figure className="lp-shot-bare">
          <img src={src} alt={alt || ""} loading="lazy" />
        </figure>
      );
    }
    return (
      <figure className={`lp-shot shot-img${scroll ? " shot-scroll" : ""}${tall ? " tall" : ""}`}>
        <img src={src} alt={alt || ""} loading="lazy" />
      </figure>
    );
  }
  return (
    <div className={`lp-shot${tall ? " tall" : ""}`} aria-hidden="true">
      <span className="lp-shot-tag">{tag}</span>
      <span className="lp-shot-cap">{children}</span>
    </div>
  );
}
function Bullets({ items }) {
  return (
    <ul className="lp-why-list">
      {items.map((t) => (
        <li key={t}>{I.check} {t}</li>
      ))}
    </ul>
  );
}

// Gallery quy trình: bấm 1 bước -> hiện ảnh chụp thật của bước đó (cuộn xem trọn màn).
function WorkflowGallery() {
  const [active, setActive] = useState(0);
  const cur = WORKFLOW[active];
  return (
    <div className="lp-flow">
      <ol className="lp-flow-steps">
        {WORKFLOW.map((s, i) => (
          <li key={s.t}>
            <button
              type="button"
              className={`lp-flow-step${i === active ? " active" : ""}`}
              onClick={() => setActive(i)}
              aria-current={i === active ? "true" : undefined}
            >
              <span className="lp-flow-num">{i + 1}</span>
              <span className="lp-flow-tx">
                <b>{s.t}</b>
                <span>{s.d}</span>
              </span>
            </button>
          </li>
        ))}
      </ol>
      <figure className="lp-shot shot-img shot-scroll lp-flow-shot">
        <img key={active} src={cur.img} alt={`Bước ${active + 1} — ${cur.t}`} loading="lazy" />
        <figcaption className="lp-flow-cap">
          <span className="lp-flow-cap-num">Bước {active + 1}/6</span> {cur.t}
        </figcaption>
      </figure>
    </div>
  );
}

export default function Landing() {
  const { user } = useAuth();
  // Đã đăng nhập -> CTA vào thẳng khu làm việc; khách -> mở SẴN tab Đăng ký (?mode=register)
  // vì "Tạo giáo án miễn phí" hàm ý tạo tài khoản mới. Nút "Đăng nhập" riêng vẫn trỏ /login.
  const appHref = user ? (isAnyAdmin(user) ? "/admin/dashboard" : "/app") : "/login?mode=register";
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className="lp">
      {/* NAV — tối giản, tập trung 1 CTA */}
      <header className={`lp-nav${scrolled ? " scrolled" : ""}`}>
        <div className="lp-nav-inner">
          <a className="lp-logo" href="#top">
            <img src="/edudraft_icon.png" alt="" className="lp-logo-img" />
            <span>EduDraft <small>AI</small></span>
          </a>
          <div className="lp-nav-cta">
            <Link to="/login" className="lp-btn ghost">Đăng nhập</Link>
            <Link to={appHref} className="lp-btn primary">Tạo giáo án miễn phí</Link>
          </div>
        </div>
      </header>

      <main id="top">
        {/* 1 · HERO */}
        <section className="lp-hero">
          <div className="lp-hero-inner centered">
            <div className="lp-hero-copy">
              <span className="lp-eyebrow">{I.spark} Soạn theo Công văn 5512</span>
              <h1 className="lp-h1">
                Soạn giáo án nhanh hơn,<br />
                <span className="grad">chuẩn cấu trúc, sẵn học liệu</span>
              </h1>
              <p className="lp-lead">
                Từ thông tin bài học đến bản Word/PDF hoàn chỉnh chỉ trong 6 bước: tạo khung giáo án,
                sinh học liệu theo từng hoạt động, chỉnh bản A4 trực tiếp và rà soát trước khi xuất —
                nhanh hơn nhiều so với soạn tay, mà vẫn đúng chuẩn Công văn 5512.
              </p>
              <div className="lp-cta-row">
                <Link to={appHref} className="lp-btn primary lg">Tạo giáo án miễn phí {I.arrow}</Link>
                <a href="#workflow" className="lp-btn ghost lg">Xem quy trình 6 bước</a>
              </div>
              <ul className="lp-hero-ticks">
                <li>{I.check} Miễn phí để bắt đầu</li>
                <li>{I.check} Không cần thẻ</li>
                <li>{I.check} Đang mở rộng đa môn</li>
              </ul>
            </div>
          </div>
        </section>

        {/* 2 · VIDEO DEMO */}
        <section className="lp-section" id="video">
          <div className="lp-section-head">
            <span className="lp-kicker">Video demo</span>
            <h2 className="lp-h2">Xem EduDraft AI tạo một giáo án hoàn chỉnh</h2>
            <p className="lp-sub">
              Từ thông tin bài học → khung giáo án → học liệu đi kèm → bản A4 rà soát → file Word/PDF.
            </p>
          </div>
          <div className="lp-video-wrap">
            <iframe
              className="lp-video-el"
              src={`https://www.youtube-nocookie.com/embed/${YOUTUBE_ID}`}
              title="Video demo EduDraft AI"
              loading="lazy"
              allow="encrypted-media; picture-in-picture; fullscreen"
              allowFullScreen
            />
          </div>
        </section>

        {/* 3 · PROBLEM */}
        <section className="lp-section alt">
          <div className="lp-why">
            <div className="lp-why-copy">
              <span className="lp-kicker">Vấn đề</span>
              <h2 className="lp-h2">Cái tốn thời gian nhất không phải viết khung — mà là sửa, ghép và rà lại.</h2>
              <p className="lp-sub">
                Với mỗi bài, giáo viên lặp lại gần như cùng một chuỗi việc trên nhiều file Word rời rạc.
                Chỉ cần sửa một học liệu, cả giáo án lại có nguy cơ lệch và phải dò lại từ đầu — đó
                mới là chỗ ngốn thời gian nhất, chứ không phải lúc bắt đầu.
              </p>
              <Bullets items={PROBLEMS} />
            </div>
            <Shot
              bare
              src="/shots/problem-before.webp"
              alt="Minh họa: nhiều file Word rời rạc (giáo án, phiếu học tập, đề, đáp án) chồng chéo, dễ lệch phiên bản."
            />
          </div>
        </section>

        {/* WHY-NOW · Số liệu OECD TALIS 2024 — đặt sát mục Vấn đề */}
        <section className="lp-section">
          <div className="lp-section-head">
            <span className="lp-kicker">Phát triển từ nhu cầu thật</span>
            <h2 className="lp-h2">Được thiết kế quanh thói quen làm việc của giáo viên</h2>
            <p className="lp-sub">
              Soạn theo khung, chỉnh bản Word, tạo học liệu và rà soát trước khi lên lớp — EduDraft AI
              bám sát đúng cách giáo viên đang làm.
            </p>
          </div>
          {/* Số liệu — Tạp chí Giáo dục (VJE) 2025 (34.571 GV) + so sánh OECD TALIS 2024 */}
          <div className="lp-proof">
            <div className="lp-proof-stat">
              <b>76%</b>
              <span>giáo viên phổ thông Việt Nam đã dùng AI trong dạy học <em>(khảo sát 34.571 giáo viên, 6/2025)</em></span>
            </div>
            <div className="lp-proof-stat">
              <b>62%</b>
              <span>dùng AI để <strong>thiết kế hoạt động dạy học</strong>; 46% để soạn kế hoạch bài dạy — đúng việc EduDraft làm</span>
            </div>
            <div className="lp-proof-stat">
              <b>84%</b>
              <span>giáo viên <strong>THPT</strong> đã dùng AI — tỷ lệ cao nhất trong các cấp học</span>
            </div>
          </div>
          <div className="lp-proof-srcwrap">
            <a
              className="lp-proof-src"
              href="https://tcgd.tapchigiaoduc.edu.vn/index.php/tapchi/article/view/4379"
              target="_blank"
              rel="noopener noreferrer"
            >
              <span className="lp-proof-src-badge">Nguồn</span>
              <span>Tạp chí Giáo dục (VJE) · <strong>2025</strong> — Viện KHGD Việt Nam &amp; UNICEF</span>
              {I.external}
            </a>
            <a
              className="lp-proof-src2"
              href="https://www.oecd.org/en/publications/results-from-talis-2024-country-notes_e127f9e2-en/viet-nam_2a361394-en.html"
              target="_blank"
              rel="noopener noreferrer"
            >
              Cao gần gấp đôi trung bình OECD · TALIS 2024 {I.external}
            </a>
          </div>
          <div className="lp-values">
            {VALUES.map((v) => (
              <span className="lp-value" key={v}>{I.check} {v}</span>
            ))}
          </div>
        </section>

        {/* 4 · WORKFLOW (mục tiêu cuộn của CTA phụ) */}
        <section className="lp-section alt" id="workflow">
          <div className="lp-section-head">
            <span className="lp-kicker">Quy trình</span>
            <h2 className="lp-h2">Một quy trình liền mạch từ khung giáo án đến bản A4 cuối cùng</h2>
            <p className="lp-sub">
              Nhập thông tin → tạo khung → chọn học liệu → tạo học liệu → đồng bộ vào giáo án → rà soát và xuất file.
            </p>
          </div>
          <WorkflowGallery />
        </section>

        {/* 5 · KEY DIFFERENTIATOR */}
        <section className="lp-section">
          <div className="lp-why">
            <div className="lp-why-copy">
              <span className="lp-kicker">Điểm khác biệt</span>
              <h2 className="lp-h2">Chỉnh bản A4 như Word — nhưng không làm vỡ cấu trúc giáo án</h2>
              <p className="lp-sub">
                Ở bước cuối, bạn bấm thẳng vào bản in để sửa như trên Word. Vì mỗi phần được quản lý
                theo block, EduDraft biết chỗ nào bạn đã chỉnh tay, chỗ nào còn khớp học liệu và chỗ
                nào cần xem lại — nên sửa nhanh mà không sợ hỏng bố cục hay mất công định dạng.
              </p>
              <Bullets items={DIFF_BULLETS} />
            </div>
            <Shot
              scroll
              src="/shots/editor-a4.webp"
              alt="Bản giáo án A4 hoàn chỉnh — cuộn để xem trọn các mục và phụ lục học liệu."
            />
          </div>
        </section>

        {/* 6 · LEARNING MATERIALS */}
        <section className="lp-section alt">
          <div className="lp-section-head">
            <span className="lp-kicker">Học liệu</span>
            <h2 className="lp-h2">Tạo học liệu đi kèm từng hoạt động, không phải ghép thủ công</h2>
            <p className="lp-sub">
              Từ khung giáo án, EduDraft AI gợi ý loại học liệu phù hợp. Bạn chọn loại cần dùng, AI tạo
              nội dung và đồng bộ vào đúng vị trí — mỗi học liệu có bản cho học sinh và bản hướng dẫn cho giáo viên.
            </p>
          </div>
          <div className="lp-features">
            {MATERIALS.map((m) => (
              <article className="lp-feature" key={m.t}>
                <div className="lp-feature-ic">{m.ic}</div>
                <h3>{m.t}</h3>
                <p>{m.d}</p>
              </article>
            ))}
          </div>
          {/* Mock 2 cột bản HS | bản GV */}
          <div className="lp-hsgv">
            <div className="lp-hsgv-col">
              <h4>{I.users} Bản học sinh</h4>
              <div className="lp-mock-line w90" /><div className="lp-mock-line w80" /><div className="lp-mock-line w60" />
            </div>
            <div className="lp-hsgv-col">
              <h4>{I.doc} Bản giáo viên</h4>
              <div className="lp-mock-line w85" /><div className="lp-mock-line w70" /><div className="lp-mock-line w80" />
            </div>
          </div>
        </section>

        {/* 7 · SYNC & SAFETY */}
        <section className="lp-section">
          <div className="lp-why">
            <div className="lp-why-copy">
              <span className="lp-kicker">Đồng bộ an toàn</span>
              <h2 className="lp-h2">Sửa học liệu sau khi đồng bộ? Hệ thống sẽ không tự ghi đè bản bạn đã chỉnh</h2>
              <p className="lp-sub">
                Nếu bạn đã chỉnh bản A4 rồi quay lại sửa học liệu, EduDraft AI phát hiện phần liên quan
                và hiện lựa chọn rõ ràng — bạn quyết định cập nhật hay để sau.
              </p>
              <Bullets items={SYNC_BULLETS} />
            </div>
            {/* Minh họa UI thật của thông báo */}
            <div className="lp-sync-demo">
              <div className="lp-sync-note">
                <span className="lp-sync-ic">{I.info}</span>
                <div className="lp-sync-body">
                  <b>Bản giáo án chưa cập nhật</b>
                  <span>Học liệu bạn vừa sửa chưa được đưa vào bản giáo án in.</span>
                  <div className="lp-sync-btns">
                    <button type="button" className="b1">Đồng bộ lại</button>
                    <button type="button" className="b2">Để sau</button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 8 · REVIEW BEFORE EXPORT */}
        <section className="lp-section alt">
          <div className="lp-why">
            <div className="lp-why-copy">
              <span className="lp-kicker">Rà soát trước khi xuất</span>
              <h2 className="lp-h2">AI hỗ trợ soạn nhanh, giáo viên vẫn là người duyệt cuối</h2>
              <p className="lp-sub">
                Trước khi xuất file, EduDraft AI nhắc bạn rà cấu trúc CV 5512, đáp án, phương trình,
                nội dung thí nghiệm và các điểm chuyên môn cần kiểm tra. Bản nháp AI luôn được đánh dấu
                để bạn chủ động xác minh.
              </p>
            </div>
            <div className="lp-check-card">
              <div className="lp-check-card-head">{I.shield} Checklist rà soát</div>
              <ul className="lp-why-list">
                {REVIEW_CHECK.map((t) => (
                  <li key={t}>{I.check} {t}</li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        {/* 9 · USE CASES */}
        <section className="lp-section">
          <div className="lp-section-head">
            <span className="lp-kicker">Đối tượng</span>
            <h2 className="lp-h2">Hợp với giáo viên cá nhân, tổ chuyên môn và nhà trường</h2>
            <p className="lp-sub">
              Dù bạn soạn cho riêng mình hay chuẩn hóa cho cả tổ, EduDraft rút ngắn quãng đường từ ý
              tưởng đến bản giáo án hoàn chỉnh — và giữ mọi tài liệu ở cùng một chỗ.
            </p>
          </div>
          <div className="lp-features">
            {CASES.map((c) => (
              <article className="lp-feature" key={c.t}>
                <div className="lp-feature-ic">{c.ic}</div>
                <h3>{c.t}</h3>
                <p>{c.d}</p>
              </article>
            ))}
          </div>
        </section>

        {/* 11 · PRICING — 2 gói: Free (dùng ngay) + Pro (đang phát triển) */}
        <section className="lp-section alt">
          <div className="lp-section-head">
            <span className="lp-kicker">Gói dịch vụ</span>
            <h2 className="lp-h2">Bắt đầu miễn phí — bản Pro đang được phát triển</h2>
            <p className="lp-sub">
              Bạn có thể tạo giáo án hoàn chỉnh ngay hôm nay với gói miễn phí (có hạn mức tạo). Gói Pro —
              tạo không giới hạn và nhiều tính năng nâng cao — đang trong lộ trình phát triển.
            </p>
          </div>
          <div className="lp-pricing lp-pricing-2">
            {PRICING.map((p) => (
              <div className={`lp-plan${p.feat ? " feat" : ""}${p.soon ? " soon" : ""}`} key={p.name}>
                <div className="lp-plan-head">
                  <h3>{p.name}</h3>
                  {p.tag && <span className={`lp-plan-tag${p.soon ? " soon" : ""}`}>{p.tag}</span>}
                </div>
                <div className="lp-plan-price">
                  <b>{p.price}</b>
                  {p.note && <span>{p.note}</span>}
                </div>
                <ul className="lp-plan-list">
                  {p.items.map((it) => (
                    <li key={it}>{I.check} {it}</li>
                  ))}
                </ul>
                {p.soon ? (
                  <span className="lp-btn ghost lp-plan-cta is-disabled" aria-disabled="true">{p.cta}</span>
                ) : (
                  <Link to={appHref} className="lp-btn primary lp-plan-cta">{p.cta}</Link>
                )}
              </div>
            ))}
          </div>
        </section>

        {/* 12 · FINAL CTA */}
        <section className="lp-cta-band">
          <h2>Tạo giáo án đầu tiên của bạn trong vài phút</h2>
          <p>Nhập môn học, lớp, tên bài và mục tiêu. EduDraft AI sẽ giúp bạn tạo khung giáo án, học liệu đi kèm và bản A4 sẵn sàng để rà soát.</p>
          <Link to={appHref} className="lp-btn light lg">Bắt đầu tạo giáo án miễn phí {I.arrow}</Link>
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
            <p>Trợ lý soạn giáo án — AI hỗ trợ, giáo viên kiểm duyệt.</p>
          </div>
          <nav className="lp-footer-links" aria-label="Liên kết chân trang">
            <a href="#workflow">Quy trình</a>
            <a href="#video">Video demo</a>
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
