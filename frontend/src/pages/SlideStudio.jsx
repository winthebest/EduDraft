import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import { TEMPLATES, GROUP_VI, TIER_VI, TIER_SHORT } from "../slides/registry.js";
import {
  buildDeckFromPlan, newSlide, normalizeDeck, scaffoldDeck, serializeDeck,
} from "../slides/deckModel.js";
import SlideStage from "../slides/SlideStage.jsx";
import AddSlideDialog from "../slides/AddSlideDialog.jsx";
import PresentOverlay from "../slides/PresentOverlay.jsx";
import { downloadDeckHtml } from "../slides/exportHtml.js";
import "../slides/slides.css";

export default function SlideStudio() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [deck, setDeck] = useState(null);
  const [cur, setCur] = useState(0);
  const [editing, setEditing] = useState(false);
  const [showAnswers, setShowAnswers] = useState(false);
  const [presenting, setPresenting] = useState(false);
  const [showAdd, setShowAdd] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [savedNote, setSavedNote] = useState("");
  const [meta, setMeta] = useState({ lessonName: "Bài học", kicker: "", subtitle: "" });

  const dirtyRef = useRef(false);
  const saveTimer = useRef(null);

  // ---- Nạp project + deck đã lưu (hoặc dựng khung rỗng) ----
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const [project, draft] = await Promise.all([
          api.getProject(id),
          api.getDraft(id).catch(() => null),
        ]);
        if (!alive) return;
        const m = {
          lessonName: project.lesson_name || project.title || "Bài học",
          kicker: `${project.subject || "Hóa học"} ${project.grade_level || ""} · ${project.textbook_series || ""}`.replace(/ · $/, ""),
          subtitle: project.num_periods ? `${project.num_periods} tiết` : "",
        };
        setMeta(m);
        const saved = draft && draft.draft ? normalizeDeck(draft.draft.slide_deck) : null;
        setDeck(saved || scaffoldDeck());
      } catch (e) {
        if (alive) setError(e.message || "Không tải được bài học.");
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, [id]);

  // ---- Tự lưu (debounce) khi deck đổi và đã "bẩn" ----
  const scheduleSave = useCallback(() => {
    dirtyRef.current = true;
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(save, 1200);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  async function save() {
    if (!dirtyRef.current) return;
    try {
      await api.updateDraft(id, { draft: { slide_deck: serializeDeck(deckRef.current) }, recompute_checklist: false });
      dirtyRef.current = false;
      setSavedNote("Đã lưu " + new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" }));
    } catch (e) {
      setSavedNote("Lưu lỗi: " + (e.message || ""));
    }
  }

  // deckRef để hàm save (debounce) đọc bản mới nhất mà không phụ thuộc closure.
  const deckRef = useRef(deck);
  useEffect(() => { deckRef.current = deck; }, [deck]);

  // commit: làm mới UI (thumbnail/inspector) + hẹn lưu.
  const commit = useCallback(() => {
    setDeck((d) => (d ? { ...d, slides: [...d.slides] } : d));
    scheduleSave();
  }, [scheduleSave]);

  const touch = commit; // sửa field xong -> commit

  // ---- Hành động ----
  async function aiFill() {
    const hasEdits = deck && deck.slides.some((s) => s.filled);
    if (hasEdits && !window.confirm("Dựng lại bộ slide từ giáo án sẽ thay nội dung hiện tại. Tiếp tục?")) return;
    setBusy("ai");
    setError("");
    try {
      const res = await api.generateSlidePlan(id);
      const built = buildDeckFromPlan(res.slide_plan, meta);
      setDeck(built);
      setCur(0);
      dirtyRef.current = true;
      await saveDeck(built);
      if (res.used_mock) setSavedNote("Đã dựng slide (mẫu tất định — chưa có API key LLM).");
    } catch (e) {
      setError(e.message || "Không tạo được slide.");
    } finally {
      setBusy("");
    }
  }

  async function saveDeck(d) {
    try {
      await api.updateDraft(id, { draft: { slide_deck: serializeDeck(d) }, recompute_checklist: false });
      dirtyRef.current = false;
      setSavedNote("Đã lưu " + new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" }));
    } catch (e) {
      setSavedNote("Lưu lỗi: " + (e.message || ""));
    }
  }

  async function doExport() {
    setBusy("export");
    try {
      await downloadDeckHtml(deck, meta);
    } catch (e) {
      setError("Xuất HTML lỗi: " + (e.message || ""));
    } finally {
      setBusy("");
    }
  }

  function resetScaffold() {
    if (!window.confirm("Đưa về bộ khung rỗng 17 slide? Nội dung hiện tại sẽ mất.")) return;
    const d = scaffoldDeck();
    setDeck(d); setCur(0); dirtyRef.current = true; saveDeck(d);
  }

  function addSlide(key) {
    setShowAdd(false);
    setDeck((d) => {
      const slides = [...d.slides];
      slides.splice(cur + 1, 0, newSlide(key));
      return { ...d, slides };
    });
    setCur((c) => c + 1);
    scheduleSave();
  }

  function move(delta) {
    setDeck((d) => {
      const j = cur + delta;
      if (j < 0 || j >= d.slides.length) return d;
      const slides = [...d.slides];
      [slides[cur], slides[j]] = [slides[j], slides[cur]];
      setCur(j);
      return { ...d, slides };
    });
    scheduleSave();
  }
  function dup() {
    setDeck((d) => {
      const clone = JSON.parse(JSON.stringify(d.slides[cur]));
      clone.id = "s" + Date.now().toString(36) + Math.random().toString(36).slice(2, 5);
      const slides = [...d.slides];
      slides.splice(cur + 1, 0, clone);
      return { ...d, slides };
    });
    setCur((c) => c + 1);
    scheduleSave();
  }
  function del() {
    setDeck((d) => {
      if (d.slides.length <= 1) return d;
      const slides = d.slides.filter((_, i) => i !== cur);
      setCur((c) => Math.min(c, slides.length - 1));
      return { ...d, slides };
    });
    scheduleSave();
  }

  if (loading) return <div className="ss-loading">Đang tải Slide Studio…</div>;
  if (error && !deck) return <div className="ss-loading ss-err">{error}</div>;

  const slide = deck.slides[cur];
  const t = TEMPLATES[slide.key] || {};

  return (
    <div className="ss-root">
      {/* ---- Thanh công cụ ---- */}
      <header className="ss-bar">
        <button className="ss-btn ss-ghost" onClick={() => navigate(`/projects/${id}`)}>← Giáo án</button>
        <div className="ss-title">🎓 Slide · <b>{meta.lessonName}</b></div>
        <div className="ss-sp" />
        <button className="ss-btn ss-ghost" onClick={resetScaffold} title="Đưa về khung rỗng 17 slide">↺ Khung rỗng</button>
        <button className="ss-btn ss-primary" onClick={aiFill} disabled={busy === "ai"}>
          {busy === "ai" ? "Đang dựng…" : "✨ AI tự điền"}
        </button>
        <button className="ss-btn" onClick={() => setShowAdd(true)}>＋ Thêm slide</button>
        <button className={"ss-btn ss-ghost" + (editing ? " ss-on" : "")} onClick={() => { setEditing((e) => !e); }}>
          {editing ? "✓ Xong" : "✎ Sửa"}
        </button>
        <button className={"ss-btn ss-ghost" + (showAnswers ? " ss-on" : "")} onClick={() => setShowAnswers((s) => !s)}>👁 Đáp án</button>
        <button className="ss-btn ss-ghost" onClick={() => setPresenting(true)}>▶ Trình chiếu</button>
        <button className="ss-btn ss-ghost" onClick={doExport} disabled={busy === "export"} title="Tải file .html tự chứa, chạy reveal.js offline">
          {busy === "export" ? "Đang xuất…" : "⬇ Xuất HTML"}
        </button>
      </header>

      {/* ---- Chú giải ---- */}
      <div className="ss-legend">
        <span><i className="ss-dot ss-g-fixed" /> Cố định</span>
        <span><i className="ss-dot ss-g-activity" /> Hoạt động</span>
        <span><i className="ss-dot ss-g-material" /> Học liệu</span>
        <span className="ss-sp2">Mức AI:</span>
        <span className="ss-tier ss-tier-green">AI tự điền</span>
        <span className="ss-tier ss-tier-amber">AI gợi ý · GV rà</span>
        <span className="ss-tier ss-tier-blue">GV tự làm</span>
        <div className="ss-sp" />
        {savedNote && <span className="ss-saved">{savedNote}</span>}
      </div>

      {error && <div className="ss-inline-err">{error}</div>}

      <div className="ss-main">
        {/* Rail thumbnail */}
        <nav className="ss-rail">
          {deck.slides.map((s, i) => {
            const tt = TEMPLATES[s.key] || {};
            return (
              <button key={s.id} className={"ss-thumb" + (i === cur ? " ss-active" : "")} onClick={() => setCur(i)}>
                <span className="ss-idx">{i + 1}</span>
                <div className="ss-thumb-title">{s.fields.title || tt.name}</div>
                <div className="ss-thumb-meta">
                  <i className={"ss-dot ss-g-" + tt.group} />
                  <span className={"ss-tier ss-tier-" + tt.tier}>{TIER_SHORT[tt.tier]}</span>
                  {tt.req && <span className="ss-req">•</span>}
                </div>
              </button>
            );
          })}
        </nav>

        {/* Sân khấu */}
        <section className="ss-stagewrap">
          <SlideStage key={slide.id + (editing ? "-e" : "")} slide={slide} editable={editing} showAnswers={showAnswers} onChange={() => {}} onCommit={touch} />
        </section>

        {/* Inspector */}
        <aside className="ss-inspector">
          <div className="ss-insp-sec">
            <h5>Slide {cur + 1}/{deck.slides.length}</h5>
            <div className="ss-kv"><span>Template</span><b>{t.name}</b></div>
            <div className="ss-kv"><span>Nhóm</span><span><i className={"ss-dot ss-g-" + t.group} /> {GROUP_VI[t.group]}</span></div>
            <div className="ss-kv"><span>Mức AI</span><span className={"ss-tier ss-tier-" + t.tier}>{TIER_VI[t.tier]}</span></div>
            <div className="ss-kv"><span>Bắt buộc</span><b>{t.req ? "Có" : "Tùy chọn"}</b></div>
          </div>

          <div className="ss-insp-sec">
            <h5>Đồng bộ ngược</h5>
            <div className="ss-src">
              {slide.source_ref
                ? <>Nối với <b>{slide.source_ref}</b> trong giáo án. Sửa giáo án → có thể cập nhật lại slide.</>
                : <><i>Chưa nối với giáo án</i> — slide do GV thêm/sửa.</>}
            </div>
          </div>

          <div className="ss-insp-sec">
            <h5>📝 Ghi chú người trình bày</h5>
            <textarea
              className="ss-field ss-notes"
              placeholder="Lời giảng chi tiết, câu hỏi gợi mở… (chỉ GV thấy khi trình chiếu)"
              value={slide.fields.notes || ""}
              onChange={(e) => { slide.fields.notes = e.target.value; commit(); }}
            />
          </div>

          {t.tier !== "gray" && (
            <div className="ss-insp-sec">
              <h5>⏱ Timer hoạt động</h5>
              <div className="ss-timerrow">
                <input type="number" min="0" className="ss-field ss-timer" value={slide.fields.timer || 0}
                  onChange={(e) => { slide.fields.timer = +e.target.value || 0; commit(); }} />
                <span className="ss-muted ss-small">phút — hiện đồng hồ đếm ngược khi trình chiếu</span>
              </div>
            </div>
          )}

          <div className="ss-insp-sec">
            <h5>Thao tác slide</h5>
            <div className="ss-toolrow">
              <button className="ss-btn ss-small" onClick={() => move(-1)}>↑ Lên</button>
              <button className="ss-btn ss-small" onClick={() => move(1)}>↓ Xuống</button>
              <button className="ss-btn ss-small" onClick={dup}>⎘ Nhân bản</button>
              <button className="ss-btn ss-small ss-danger" onClick={del}>🗑 Xoá</button>
            </div>
          </div>
        </aside>
      </div>

      {showAdd && <AddSlideDialog onPick={addSlide} onClose={() => setShowAdd(false)} />}
      {presenting && <PresentOverlay deck={deck} meta={meta} startIndex={cur} onExit={() => setPresenting(false)} />}
    </div>
  );
}
