import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useGeneration } from "../generation.jsx";
import { useOcrDraft } from "../ocrDraft.jsx";
import { formatDate } from "../utils/datetime.js";
import ShareDialog from "../components/ShareDialog.jsx";
import ActionMenu from "../components/ActionMenu.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import SelectMenu from "../components/SelectMenu.jsx";

const STATUS_OPTIONS = [
  { value: "all", label: "Tất cả trạng thái" },
  { value: "draft", label: "Bản nháp" },
  { value: "reviewed", label: "Đã duyệt" },
  { value: "exported", label: "Đã xuất" },
];

const FilterIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M22 3H2l8 9.5V20l4-2v-5.5L22 3Z" /></svg>
);
import SlideInputDialog from "../components/SlideInputDialog.jsx";
import SlidePickerDialog from "../components/SlidePickerDialog.jsx";
import { FEATURE_SLIDES } from "../flags.js";

const ShareIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="18" cy="5" r="3" /><circle cx="6" cy="12" r="3" /><circle cx="18" cy="19" r="3" /><path d="M8.6 13.5l6.8 4M15.4 6.5l-6.8 4" /></svg>
);

const STATUS = {
  draft: { label: "BẢN NHÁP", cls: "draft", tone: "blue" },
  reviewed: { label: "ĐÃ DUYỆT", cls: "approved", tone: "green" },
  exported: { label: "ĐÃ XUẤT", cls: "exported", tone: "purple" },
};

const PAGE_SIZE = 8;

const PlusIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10" /><path d="M12 8v8" /><path d="M8 12h8" /></svg>
);
const ResumeIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14" /><path d="m12 5 7 7-7 7" /></svg>
);
const SlideGlyph = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="2" y="3" width="20" height="14" rx="2" /><path d="M12 17v4M8 21h8" /></svg>
);
const ClockIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10" /><path d="M12 6v6l4 2" /></svg>
);
const CardGlyph = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M6 2h9l5 5v15H6Z" /><path d="M14 2v6h6" /></svg>
);

function StatCard({ tone, icon, label, value, hint, hintCls }) {
  return (
    <article className="stat-card">
      <div className={`stat-iconbox ${tone}`}>{icon}</div>
      <div>
        <small>{label}</small>
        <strong>{value}</strong>
        <span className={hintCls || ""}>{hint}</span>
      </div>
    </article>
  );
}

export default function Dashboard() {
  const navigate = useNavigate();
  // Đang có bài generate chạy nền -> khoá tạo bài mới (Render free 1 worker: request nặng
  // thứ 2 lúc này dễ gây 502/lag). Người dùng đợi bài hiện tại xong rồi hãy tạo bài khác.
  const { gen } = useGeneration();
  // Có bản nháp Tạo bài đang soạn dở (đang trích PDF hoặc đã đính nguồn) -> nút "Tạo bài học
  // mới" đổi thành "Quay lại bước soạn" để GV quay về form đang dở thay vì tưởng phải làm lại.
  const { extracting, sourceName } = useOcrDraft();
  const hasDraft = extracting || Boolean(sourceName);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [statusF, setStatusF] = useState("all");
  const [page, setPage] = useState(1);
  const [shared, setShared] = useState([]);
  const [shareTarget, setShareTarget] = useState(null);
  const [delTarget, setDelTarget] = useState(null); // bài đang chờ xác nhận xóa
  // Tool Tạo slide từ Dashboard: chọn bài -> sinh input slide.
  const [slidePicker, setSlidePicker] = useState(false);
  const [slideBusyId, setSlideBusyId] = useState(null);
  const [slideErr, setSlideErr] = useState("");
  const [slideData, setSlideData] = useState(null); // { projectId, markdown, prompt, apps }
  const [slideRegen, setSlideRegen] = useState(false); // đang "Tạo lại bằng AI"

  useEffect(() => {
    api
      .listProjects()
      .then(setProjects)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
    api
      .sharedWithMe()
      .then(setShared)
      .catch(() => setShared([]));
  }, []);

  const stats = useMemo(
    () => ({
      total: projects.length,
      draft: projects.filter((p) => p.status === "draft").length,
      reviewed: projects.filter((p) => p.status === "reviewed").length,
      exported: projects.filter((p) => p.status === "exported").length,
    }),
    [projects],
  );

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    return projects.filter((p) => {
      const matchQ =
        !term ||
        p.title.toLowerCase().includes(term) ||
        (p.unit_topic || "").toLowerCase().includes(term);
      const matchStatus = statusF === "all" || p.status === statusF;
      return matchQ && matchStatus;
    });
  }, [projects, q, statusF]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);

  // Khi đổi từ khóa / bộ lọc thì quay về trang 1
  useEffect(() => {
    setPage(1);
  }, [q, statusF]);

  const paged = useMemo(
    () => filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE),
    [filtered, currentPage],
  );

  // Bấm "Xóa" -> mở hộp xác nhận (thay window.confirm để khớp giao diện app).
  function doDelete(p) {
    setDelTarget(p);
  }
  async function confirmDelete() {
    const p = delTarget;
    if (!p) return;
    try {
      await api.deleteProject(p.id);
      setProjects((prev) => prev.filter((x) => x.id !== p.id));
    } catch (err) {
      setError(err.message);
    } finally {
      setDelTarget(null);
    }
  }

  const hasProjects = projects.length > 0;

  // Chọn 1 bài -> sinh slide plan -> mở dialog input (Gamma/MagicSlides…). Bài chưa soạn
  // giáo án (chưa có draft) -> báo nhẹ để GV soạn trước.
  async function pickForSlides(p) {
    setSlideBusyId(p.id);
    setSlideErr("");
    try {
      // force=false: tái dùng plan đã lưu -> mở dialog tức thì (chỉ lần đầu mới gọi LLM).
      const res = await api.generateSlidePlan(p.id);
      setSlideData({ projectId: p.id, markdown: res.markdown, prompt: res.prompt, apps: res.apps });
      setSlidePicker(false);
    } catch (e) {
      const msg = e?.message || "";
      setSlideErr(
        msg.includes("giáo án")
          ? `"${p.title}" chưa có giáo án — hãy soạn giáo án trước khi tạo slide.`
          : msg || "Tạo slide thất bại. Vui lòng thử lại.",
      );
    } finally {
      setSlideBusyId(null);
    }
  }

  // Nút "Tạo lại bằng AI" trong dialog: ép sinh lại plan bằng LLM cho bài đang mở.
  async function regenerateSlides() {
    if (!slideData) return;
    setSlideRegen(true);
    try {
      const res = await api.generateSlidePlan(slideData.projectId, true);
      setSlideData((d) => ({ ...d, markdown: res.markdown, prompt: res.prompt, apps: res.apps }));
    } catch {
      /* lỗi tạo lại -> giữ nội dung cũ, GV vẫn dán được */
    } finally {
      setSlideRegen(false);
    }
  }

  return (
    <div>
      <div className="dash-hero">
        <div className="dash-welcome">
          <h1>Bạn muốn tạo gì hôm nay? ✨</h1>
          <p>Bắt đầu một giáo án mới hoặc tiếp tục với các bài học gần đây của bạn.</p>
        </div>
        <div className="dash-hero-actions">
          {FEATURE_SLIDES && (
            <button
              className="dash-slide-btn"
              onClick={() => {
                setSlideErr("");
                setSlidePicker(true);
              }}
            >
              <SlideGlyph /> Tạo slide bằng AI
            </button>
          )}
          <button
            className="dash-create-btn"
            onClick={() => navigate("/projects/new")}
            disabled={!hasDraft && Boolean(gen)}
            title={
              hasDraft
                ? "Quay lại bài đang soạn dở (đã đính tài liệu nguồn)"
                : gen
                ? "Đang soạn bài — vui lòng đợi tạo xong rồi hãy tạo bài mới"
                : undefined
            }
          >
            {hasDraft ? <ResumeIcon /> : <PlusIcon />}
            {hasDraft ? "Quay lại bước soạn" : "Tạo bài học mới"}
          </button>
        </div>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      <div className="stat-grid">
        <StatCard tone="peach" icon={<CardGlyph />} label="Tổng số bài học" value={stats.total} hint="Trên mọi trạng thái" />
        <StatCard tone="amber" icon={<CardGlyph />} label="Bản nháp" value={stats.draft} hint="Đang soạn" hintCls="link-blue" />
        <StatCard
          tone="green"
          icon={<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10" /><path d="m9 12 2 2 4-4" /></svg>}
          label="Đã duyệt"
          value={stats.reviewed}
          hint="Sẵn sàng sử dụng"
          hintCls="link-green"
        />
        <StatCard
          tone="purple"
          icon={<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="4" y="4" width="16" height="16" rx="2" /><path d="M4 9h16" /><path d="M9 14h6" /></svg>}
          label="Đã xuất"
          value={stats.exported}
          hint="Đã hoàn thành"
        />
      </div>

      <div className="dash-section-head">
        <h2>Bài học gần đây</h2>
        <div className="dash-tools">
          <label className="dash-search">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg>
            <input
              type="search"
              placeholder="Tìm bài học..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
              aria-label="Tìm bài học"
            />
          </label>
          <SelectMenu
            value={statusF}
            onChange={setStatusF}
            options={STATUS_OPTIONS}
            icon={<FilterIcon />}
            ariaLabel="Lọc theo trạng thái"
          />
        </div>
      </div>

      {loading && (
        <div className="proj-grid" aria-hidden="true">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="proj-card skeleton" style={{ minHeight: 184 }} />
          ))}
        </div>
      )}

      {!loading && !hasProjects && !error && (
        <div className="dash-empty">
          <p>Chưa có bài học nào. Hãy tạo bài học đầu tiên của bạn.</p>
          <button
            className="dash-create-btn"
            onClick={() => navigate("/projects/new")}
            disabled={!hasDraft && Boolean(gen)}
            title={
              hasDraft
                ? "Quay lại bài đang soạn dở (đã đính tài liệu nguồn)"
                : gen
                ? "Đang soạn bài — vui lòng đợi tạo xong rồi hãy tạo bài mới"
                : undefined
            }
          >
            {hasDraft ? <ResumeIcon /> : <PlusIcon />}
            {hasDraft ? "Quay lại bước soạn" : "Tạo bài học mới"}
          </button>
        </div>
      )}

      {!loading && hasProjects && filtered.length === 0 && (
        <div className="dash-empty">
          <p>Không có bài học nào khớp bộ lọc.</p>
        </div>
      )}

      {!loading && filtered.length > 0 && (
        <div className="proj-grid">
          {paged.map((p) => {
            const st = STATUS[p.status] || STATUS.draft;
            return (
              <Link to={`/projects/${p.id}`} key={p.id} className="proj-card">
                <div
                  className="proj-actions"
                  onClick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                  }}
                >
                  <ActionMenu
                    items={[
                      { label: "Chia sẻ", onClick: () => setShareTarget(p) },
                      { label: "Xoá", danger: true, onClick: () => doDelete(p) },
                    ]}
                  />
                </div>
                <div className="proj-main">
                  <div className={`proj-iconbox ${st.tone}`}>
                    <CardGlyph />
                  </div>
                  <div>
                    <h3 className="proj-title">{p.title}</h3>
                    <div className="proj-meta">
                      {p.unit_topic || "Hóa học"} &nbsp;•&nbsp; Lớp {p.grade_level}
                    </div>
                  </div>
                </div>
                <span className={`proj-badge ${st.cls}`}>{st.label}</span>
                <div className="proj-footer">
                  <span className="proj-clock">
                    <ClockIcon /> Cập nhật {formatDate(p.updated_at)}
                  </span>
                  <span className="proj-mini-avatar" aria-hidden="true" />
                </div>
              </Link>
            );
          })}
        </div>
      )}

      {!loading && totalPages > 1 && (
        <nav className="dash-pagination" aria-label="Pagination">
          <button
            type="button"
            className="page-btn muted"
            onClick={() => setPage((pg) => Math.max(1, pg - 1))}
            disabled={currentPage === 1}
          >
‹ Trước
          </button>
          {Array.from({ length: totalPages }, (_, i) => i + 1).map((pg) => (
            <button
              type="button"
              key={pg}
              className={`page-btn${pg === currentPage ? " active" : ""}`}
              onClick={() => setPage(pg)}
              aria-current={pg === currentPage ? "page" : undefined}
            >
              {pg}
            </button>
          ))}
          <button
            type="button"
            className="page-btn muted"
            onClick={() => setPage((pg) => Math.min(totalPages, pg + 1))}
            disabled={currentPage === totalPages}
          >
Sau ›
          </button>
        </nav>
      )}

      {!loading && shared.length > 0 && (
        <section className="shared-section">
          <div className="dash-section-head">
            <h2>
              <ShareIcon /> Được chia sẻ với tôi
            </h2>
          </div>
          <div className="proj-grid">
            {shared.map((p) => (
              <Link to={`/projects/${p.id}`} key={`sh-${p.id}`} className="proj-card">
                <div className="proj-main">
                  <div className="proj-iconbox blue">
                    <CardGlyph />
                  </div>
                  <div>
                    <h3 className="proj-title">{p.title}</h3>
                    <div className="proj-meta">
                      {p.unit_topic || "Hóa học"} &nbsp;•&nbsp; Lớp {p.grade_level}
                    </div>
                  </div>
                </div>
                <span className="proj-badge approved">CHỈ XEM</span>
                <div className="proj-footer">
                  <span className="proj-clock">
                    <ShareIcon /> Chủ sở hữu: {p.owner_name || "—"}
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}

      {shareTarget && (
        <ShareDialog project={shareTarget} onClose={() => setShareTarget(null)} />
      )}

      {slidePicker && (
        <SlidePickerDialog
          projects={projects}
          onPick={pickForSlides}
          busyId={slideBusyId}
          error={slideErr}
          onClose={() => setSlidePicker(false)}
        />
      )}
      {slideData && (
        <SlideInputDialog
          data={slideData}
          onRegenerate={regenerateSlides}
          regenerating={slideRegen}
          onClose={() => setSlideData(null)}
        />
      )}

      <ConfirmDialog
        open={!!delTarget}
        title="Xóa bài học"
        message={`Xóa "${delTarget?.title}"? Thao tác này không thể hoàn tác.`}
        confirmLabel="Xóa bài học"
        danger
        onCancel={() => setDelTarget(null)}
        onConfirm={confirmDelete}
      />
    </div>
  );
}
