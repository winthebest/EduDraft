import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { brandbarHtml, deckSectionsHtml, PRESENT_CSS } from "./renderStatic.js";

// Chế độ trình chiếu bằng reveal.js — LAZY-LOAD (dynamic import) nên reveal không nằm trong
// bundle chính, chỉ tải khi GV bấm "Trình chiếu". Reveal tự quản DOM sections (render tĩnh 1
// lần, memo hoá) -> React không re-render vùng đó. Điều khiển đáp án/ghi chú/timer làm imperative.
export default function PresentOverlay({ deck, meta = {}, startIndex = 0, onExit }) {
  const rootRef = useRef(null);
  const notesRef = useRef(null);
  const answersBtnRef = useRef(null);
  const notesBtnRef = useRef(null);
  const timerBtnRef = useRef(null);
  const revealRef = useRef(null);
  const st = useRef({ answers: false, notes: false, tId: null, left: 0, timer: 0 });
  const [phase, setPhase] = useState("loading");

  const sections = useMemo(() => deckSectionsHtml(deck), [deck]);

  useEffect(() => {
    let alive = true;
    let styleEl = null;
    const fmt = (s) => {
      s = Math.max(0, s);
      return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
    };
    const stopTimer = () => {
      if (st.current.tId) { clearInterval(st.current.tId); st.current.tId = null; }
    };
    const paintTimer = () => {
      const b = timerBtnRef.current;
      if (!b) return;
      if (st.current.timer > 0) {
        b.style.display = "inline-flex";
        b.textContent = "⏱ " + fmt(st.current.left) + (st.current.tId ? " ⏸" : " ▶");
      } else b.style.display = "none";
    };
    const toggleTimer = () => {
      if (st.current.tId) { stopTimer(); paintTimer(); return; }
      st.current.tId = setInterval(() => {
        st.current.left -= 1;
        if (st.current.left <= 0) { st.current.left = 0; stopTimer(); }
        paintTimer();
      }, 1000);
      paintTimer();
    };
    const refreshMeta = () => {
      const sec = revealRef.current && revealRef.current.getCurrentSlide();
      const notes = sec ? sec.getAttribute("data-notes") || "" : "";
      const timer = sec ? parseInt(sec.getAttribute("data-timer") || "0", 10) : 0;
      stopTimer();
      st.current.timer = timer;
      st.current.left = timer * 60;
      paintTimer();
      if (notesRef.current) {
        notesRef.current.innerHTML = "<b>📝 Ghi chú GV:</b> " + (notes ? esc(notes) : "(chưa có ghi chú)");
        notesRef.current.style.display = st.current.notes ? "block" : "none";
      }
    };
    const esc = (s) => String(s == null ? "" : s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
    const toggleAnswers = () => {
      st.current.answers = !st.current.answers;
      rootRef.current && rootRef.current.classList.toggle("rv-show-answers", st.current.answers);
      answersBtnRef.current && answersBtnRef.current.classList.toggle("ss-on", st.current.answers);
    };
    const toggleNotes = () => {
      st.current.notes = !st.current.notes;
      if (notesRef.current) notesRef.current.style.display = st.current.notes ? "block" : "none";
      notesBtnRef.current && notesBtnRef.current.classList.toggle("ss-on", st.current.notes);
    };
    // Esc thoát — bắt ở pha capture để chặn reveal (Esc của reveal = bật overview).
    const escHandler = (e) => {
      if (e.key === "Escape") { e.stopImmediatePropagation(); e.preventDefault(); onExit(); }
    };
    st.current.handlers = { toggleAnswers, toggleNotes, toggleTimer };

    (async () => {
      try {
        const [{ default: Reveal }] = await Promise.all([
          import("reveal.js"),
          import("reveal.js/dist/reveal.css"),
          import("reveal.js/dist/theme/white.css"),
        ]);
        if (!alive || !rootRef.current) return;
        styleEl = document.createElement("style");
        styleEl.textContent = PRESENT_CSS;
        document.head.appendChild(styleEl);

        const r = new Reveal(rootRef.current, {
          embedded: false, controls: true, progress: true, slideNumber: "c/t",
          hash: false, transition: "slide", keyboard: true, width: 1024, height: 576, margin: 0.06,
        });
        await r.initialize();
        revealRef.current = r;
        if (startIndex) r.slide(startIndex);
        r.addKeyBinding({ keyCode: 65, key: "A", description: "Ẩn/hiện đáp án" }, toggleAnswers);
        r.addKeyBinding({ keyCode: 83, key: "S", description: "Ghi chú GV" }, toggleNotes);
        r.on("slidechanged", refreshMeta);
        refreshMeta();
        document.addEventListener("keydown", escHandler, true);
        if (alive) setPhase("ready");
      } catch (e) {
        if (alive) setPhase("error");
      }
    })();

    return () => {
      alive = false;
      stopTimer();
      document.removeEventListener("keydown", escHandler, true);
      try { revealRef.current && revealRef.current.destroy(); } catch { /* noop */ }
      if (styleEl) styleEl.remove();
    };
  }, [startIndex, onExit]);

  const H = () => st.current.handlers || {};
  return createPortal(
    <div className="ss-present ss-present-reveal">
      <div className="reveal" ref={rootRef}>
        <div className="slides" dangerouslySetInnerHTML={{ __html: sections }} />
      </div>

      <div dangerouslySetInnerHTML={{ __html: brandbarHtml(meta) }} />

      <div className="ss-present-top">
        <button className="ss-pbtn" ref={timerBtnRef} style={{ display: "none" }} onClick={() => H().toggleTimer && H().toggleTimer()} />
        <button className="ss-pbtn" ref={answersBtnRef} onClick={() => H().toggleAnswers && H().toggleAnswers()}>👁 Đáp án (A)</button>
        <button className="ss-pbtn" ref={notesBtnRef} onClick={() => H().toggleNotes && H().toggleNotes()}>📝 Ghi chú GV (S)</button>
        <button className="ss-pbtn" onClick={onExit}>✕ Thoát (Esc)</button>
      </div>

      <div className="ss-present-notes" ref={notesRef} style={{ display: "none" }} />
      {phase === "loading" && <div className="ss-present-loading">Đang tải trình chiếu…</div>}
      {phase === "error" && <div className="ss-present-loading ss-err">Không tải được reveal.js.</div>}
    </div>,
    document.body,
  );
}
