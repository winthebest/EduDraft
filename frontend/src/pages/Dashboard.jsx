import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";

const STATUS = {
  draft: { label: "DRAFT", cls: "draft", tone: "blue" },
  reviewed: { label: "APPROVED", cls: "approved", tone: "green" },
  exported: { label: "EXPORTED", cls: "exported", tone: "purple" },
};

const PAGE_SIZE = 8;

const PlusIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10" /><path d="M12 8v8" /><path d="M8 12h8" /></svg>
);
const ClockIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10" /><path d="M12 6v6l4 2" /></svg>
);
const DotsIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="5" r="1" /><circle cx="12" cy="12" r="1" /><circle cx="12" cy="19" r="1" /></svg>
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
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [statusF, setStatusF] = useState("all");
  const [page, setPage] = useState(1);

  useEffect(() => {
    api
      .listProjects()
      .then(setProjects)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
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

  async function handleDelete(e, p) {
    e.preventDefault();
    e.stopPropagation();
    if (!window.confirm(`Delete "${p.title}"? This cannot be undone.`)) return;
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
      <div className="dash-hero">
        <div className="dash-welcome">
          <h1>Welcome back! 👋</h1>
          <p>Here's what's happening with your projects today.</p>
        </div>
        <button className="dash-create-btn" onClick={() => navigate("/projects/new")}>
          <PlusIcon /> Create New Project
          
        </button>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      <div className="stat-grid">
        <StatCard tone="blue" icon={<CardGlyph />} label="Total Projects" value={stats.total} hint="Across all statuses" />
        <StatCard tone="blue" icon={<CardGlyph />} label="Drafts" value={stats.draft} hint="Projects in progress" hintCls="link-blue" />
        <StatCard
          tone="green"
          icon={<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10" /><path d="m9 12 2 2 4-4" /></svg>}
          label="Approved"
          value={stats.reviewed}
          hint="Ready for use"
          hintCls="link-green"
        />
        <StatCard
          tone="purple"
          icon={<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="4" y="4" width="16" height="16" rx="2" /><path d="M4 9h16" /><path d="M9 14h6" /></svg>}
          label="Exported"
          value={stats.exported}
          hint="Completed projects"
        />
      </div>

      <div className="dash-section-head">
        <h2>Recent Projects</h2>
        <div className="dash-tools">
          <label className="dash-search">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg>
            <input
              type="search"
              placeholder="Search projects..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
              aria-label="Search projects"
            />
          </label>
          <div className="dash-filter">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M22 3H2l8 9.5V20l4-2v-5.5L22 3Z" /></svg>
            <select value={statusF} onChange={(e) => setStatusF(e.target.value)} aria-label="Filter by status">
              <option value="all">All statuses</option>
              <option value="draft">Draft</option>
              <option value="reviewed">Approved</option>
              <option value="exported">Exported</option>
            </select>
          </div>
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
          <p>No projects yet. Create your first lesson.</p>
          <button className="dash-create-btn" onClick={() => navigate("/projects/new")}>
            <PlusIcon /> Create New Project
          </button>
        </div>
      )}

      {!loading && hasProjects && filtered.length === 0 && (
        <div className="dash-empty">
          <p>No projects match your filters.</p>
        </div>
      )}

      {!loading && filtered.length > 0 && (
        <div className="proj-grid">
          {paged.map((p) => {
            const st = STATUS[p.status] || STATUS.draft;
            return (
              <Link to={`/projects/${p.id}`} key={p.id} className="proj-card">
                <button
                  type="button"
                  className="proj-menu"
                  onClick={(e) => handleDelete(e, p)}
                  aria-label={`Delete ${p.title}`}
                  title="Delete project"
                >
                  <DotsIcon />
                </button>
                <div className="proj-main">
                  <div className={`proj-iconbox ${st.tone}`}>
                    <CardGlyph />
                  </div>
                  <div>
                    <h3 className="proj-title">{p.title}</h3>
                    <div className="proj-meta">
                      {p.unit_topic || "Chemistry"} &nbsp;•&nbsp; Grade {p.grade_level}
                    </div>
                  </div>
                </div>
                <span className={`proj-badge ${st.cls}`}>{st.label}</span>
                <div className="proj-footer">
                  <span className="proj-clock">
                    <ClockIcon /> Updated {new Date(p.updated_at).toLocaleDateString("en-GB")}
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
            ‹ Previous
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
            Next ›
          </button>
        </nav>
      )}
    </div>
  );
}
