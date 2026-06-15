import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import Icon from "../components/Icon.jsx";

const STATUS_LABEL = {
  draft: { text: "Bản nháp", cls: "badge-draft" },
  reviewed: { text: "Đã duyệt", cls: "badge-reviewed" },
  exported: { text: "Đã export", cls: "badge-exported" },
};

export default function Dashboard() {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [statusF, setStatusF] = useState("all");
  const [gradeF, setGradeF] = useState("all");

  useEffect(() => {
    api
      .listProjects()
      .then(setProjects)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    return projects.filter((p) => {
      const matchQ =
        !term ||
        p.title.toLowerCase().includes(term) ||
        (p.unit_topic || "").toLowerCase().includes(term);
      const matchStatus = statusF === "all" || p.status === statusF;
      const matchGrade = gradeF === "all" || String(p.grade_level) === gradeF;
      return matchQ && matchStatus && matchGrade;
    });
  }, [projects, q, statusF, gradeF]);

  async function handleDelete(e, p) {
    e.preventDefault();
    e.stopPropagation();
    if (!window.confirm(`Xóa bài "${p.title}"? Hành động này không thể hoàn tác.`)) return;
    try {
      await api.deleteProject(p.id);
      setProjects((prev) => prev.filter((x) => x.id !== p.id));
    } catch (err) {
      setError(err.message);
    }
  }

  const hasProjects = projects.length > 0;

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Lesson projects</h1>
          <p className="muted">Quản lý và soạn nháp các bài giảng Hóa học của bạn.</p>
        </div>
        <Link to="/projects/new" className="btn btn-primary">
          <Icon name="plus" /> Tạo bài mới
        </Link>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          <Icon name="warning" /> {error}
        </p>
      )}

      {hasProjects && (
        <div className="toolbar">
          <div className="search">
            <Icon name="search" />
            <input
              type="search"
              placeholder="Tìm theo tên hoặc chủ đề…"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              aria-label="Tìm kiếm bài học"
            />
          </div>
          <select value={statusF} onChange={(e) => setStatusF(e.target.value)} aria-label="Lọc trạng thái">
            <option value="all">Mọi trạng thái</option>
            <option value="draft">Bản nháp</option>
            <option value="reviewed">Đã duyệt</option>
            <option value="exported">Đã export</option>
          </select>
          <select value={gradeF} onChange={(e) => setGradeF(e.target.value)} aria-label="Lọc khối lớp">
            <option value="all">Mọi khối lớp</option>
            <option value="8">Lớp 8</option>
            <option value="9">Lớp 9</option>
          </select>
          <span className="count muted small">{filtered.length}/{projects.length} bài</span>
        </div>
      )}

      {loading && (
        <div className="grid" aria-hidden="true">
          {[0, 1, 2].map((i) => (
            <div key={i} className="card skeleton sk-card" />
          ))}
        </div>
      )}

      {!loading && !hasProjects && !error && (
        <div className="card empty">
          <Icon name="file" style={{ width: "2rem", height: "2rem" }} />
          <p>Chưa có bài học nào. Hãy tạo bài đầu tiên.</p>
          <Link to="/projects/new" className="btn btn-primary">
            <Icon name="plus" /> Tạo bài mới
          </Link>
        </div>
      )}

      {!loading && hasProjects && filtered.length === 0 && (
        <div className="card empty">
          <Icon name="search" style={{ width: "2rem", height: "2rem" }} />
          <p>Không có bài nào khớp bộ lọc.</p>
        </div>
      )}

      {!loading && filtered.length > 0 && (
        <div className="grid">
          {filtered.map((p) => {
            const st = STATUS_LABEL[p.status] || STATUS_LABEL.draft;
            return (
              <Link to={`/projects/${p.id}`} key={p.id} className="card project-card">
                <div className="card-top">
                  <span className={`badge ${st.cls}`}>{st.text}</span>
                  {p.has_draft && <span className="badge badge-has-draft">Có draft</span>}
                  <button
                    type="button"
                    className="btn btn-sm btn-ghost card-del"
                    style={{ marginLeft: "auto" }}
                    onClick={(e) => handleDelete(e, p)}
                    aria-label={`Xóa bài ${p.title}`}
                    title="Xóa bài"
                  >
                    <Icon name="trash" />
                  </button>
                </div>
                <h3>{p.title}</h3>
                <p className="project-meta">
                  Lớp {p.grade_level} · {p.unit_topic || "—"}
                </p>
                <div className="project-foot">
                  <span className="project-meta small">
                    <Icon name="clock" /> {new Date(p.updated_at).toLocaleDateString("vi-VN")}
                  </span>
                  <span className="open-link">
                    Mở <Icon name="chevronRight" />
                  </span>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
