import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import Checklist from "../components/Checklist.jsx";
import Icon from "../components/Icon.jsx";

const linesToArr = (s) => s.split("\n").map((x) => x.trim()).filter(Boolean);
const arrToLines = (a) => (Array.isArray(a) ? a.join("\n") : "");

// Module phức tạp chỉnh qua JSON textarea (editor đơn giản — mục 6.7).
const JSON_FIELDS = ["quiz", "answer_key"];

const LESSON_TYPE_LABEL = {
  ly_thuyet: "Lý thuyết",
  thuc_hanh: "Thực hành / thí nghiệm",
  luyen_tap: "Luyện tập",
  on_tap: "Ôn tập",
};

export default function Editor() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const generateInFlight = useRef(false);
  const [project, setProject] = useState(null);
  const [draft, setDraft] = useState(null);
  const [checklist, setChecklist] = useState([]);
  const [sources, setSources] = useState([]);
  const [warnings, setWarnings] = useState([]);
  const [usedMock, setUsedMock] = useState(false);
  // FR-18: đề xuất loại bài cần giáo viên xác nhận trước khi sinh nháp.
  const [classifyResult, setClassifyResult] = useState(null);
  const [chosenType, setChosenType] = useState("");
  const [jsonText, setJsonText] = useState({});
  const [jsonErr, setJsonErr] = useState({});
  const [status, setStatus] = useState("draft");
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  // FR-10: cột đang sinh lại (rỗng = không có); citations lưu trong draft.
  const [regenBusy, setRegenBusy] = useState("");
  // Hoạt động đang sinh phiếu học tập (-1 = không có).
  const [phieuBusy, setPhieuBusy] = useState(-1);

  const syncJsonText = useCallback((d) => {
    const next = {};
    JSON_FIELDS.forEach((k) => (next[k] = JSON.stringify(d[k] ?? [], null, 2)));
    setJsonText(next);
  }, []);

  const generate = useCallback(async () => {
    if (generateInFlight.current) return;
    generateInFlight.current = true;
    setBusy("generate");
    setError("");
    setMsg("");
    try {
      const res = await api.generate(id);
      setDraft(res.draft);
      setChecklist(res.checklist);
      setSources(res.source_chunks);
      setWarnings(res.warnings);
      setUsedMock(res.used_mock);
      syncJsonText(res.draft);
      setMsg(`Đã sinh nháp trong ${res.elapsed_seconds}s.`);
    } catch (e) {
      setError(e.message);
    } finally {
      generateInFlight.current = false;
      setBusy("");
    }
  }, [id, syncJsonText]);

  useEffect(() => {
    (async () => {
      try {
        const p = await api.getProject(id);
        setProject(p);
        setStatus(p.status);
        try {
          const d = await api.getDraft(id);
          setDraft(d.draft);
          setChecklist(d.checklist);
          setSources(d.source_chunks);
          syncJsonText(d.draft);
        } catch {
          // Chưa có draft. Nếu đến từ form (?generate=1): FR-18 đề xuất loại bài
          // để giáo viên xác nhận TRƯỚC khi sinh; classify lỗi -> sinh luôn.
          if (params.get("generate") === "1") {
            try {
              const c = await api.classify(id);
              setClassifyResult(c);
              setChosenType(c.lesson_type);
            } catch {
              await generate();
            }
          }
        }
      } catch (e) {
        setError(e.message);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  // FR-18: lưu loại bài giáo viên đã xác nhận (nếu đổi) rồi mới sinh nháp.
  async function confirmAndGenerate() {
    if (chosenType && project && chosenType !== project.lesson_type) {
      try {
        await api.updateProject(id, { lesson_type: chosenType });
        setProject((p) => ({ ...p, lesson_type: chosenType }));
      } catch (e) {
        setError(e.message);
      }
    }
    setClassifyResult(null);
    await generate();
  }

  const setField = (k, v) => setDraft((d) => ({ ...d, [k]: v }));

  function buildDraftPayload() {
    const out = { ...draft };
    for (const k of JSON_FIELDS) {
      try {
        out[k] = JSON.parse(jsonText[k] || "[]");
      } catch {
        throw new Error(`JSON không hợp lệ ở module "${k}"`);
      }
    }
    return out;
  }

  // FR-10: sinh lại đúng 1 cột, giữ nguyên các cột khác. Gửi draft hiện tại (kèm
  // sửa tay chưa lưu) để LLM bám nhất quán; ghép value + citation vào state, giáo
  // viên rà rồi tự lưu như thường.
  async function regenField(fieldKey, label) {
    setError("");
    setMsg("");
    let curDraft;
    try {
      curDraft = buildDraftPayload();
    } catch (e) {
      setError(e.message);
      return;
    }
    setRegenBusy(fieldKey);
    try {
      const res = await api.regenerateField(id, { field: fieldKey, draft: curDraft });
      setDraft((d) => ({
        ...d,
        [fieldKey]: res.value,
        citations: { ...(d.citations || {}), [fieldKey]: res.citation || "" },
      }));
      if (JSON_FIELDS.includes(fieldKey)) {
        setJsonText((t) => ({ ...t, [fieldKey]: JSON.stringify(res.value ?? [], null, 2) }));
      }
      setMsg(
        res.used_mock
          ? `Đã sinh lại “${label}” (mock fallback — chưa có API key thật).`
          : `Đã sinh lại “${label}”.`,
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setRegenBusy("");
    }
  }

  // Sinh phiếu học tập cho 1 hoạt động (gọi AI), ghép vào procedure[i] để GV sửa tiếp.
  async function genPhieu(i, step) {
    setError("");
    setMsg("");
    setPhieuBusy(i);
    try {
      const res = await api.generatePhieu(id, {
        phase: step.phase || "",
        muc_tieu: step.muc_tieu || "",
        noi_dung: step.noi_dung || "",
        san_pham: step.san_pham || "",
      });
      setDraft((d) => ({
        ...d,
        procedure: (d.procedure || []).map((s, idx) =>
          idx === i ? { ...s, phieu_hoc_tap: res.items } : s,
        ),
      }));
      setMsg(
        res.used_mock
          ? "Đã sinh phiếu học tập (mock fallback — chưa có API key thật)."
          : "Đã sinh phiếu học tập.",
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setPhieuBusy(-1);
    }
  }

  async function save(newStatus) {
    setBusy("save");
    setError("");
    setMsg("");
    try {
      const payload = { draft: buildDraftPayload(), recompute_checklist: true };
      if (newStatus) payload.status = newStatus;
      const res = await api.updateDraft(id, payload);
      setChecklist(res.checklist);
      if (newStatus) setStatus(newStatus);
      setMsg("Đã lưu draft.");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  async function exportDocx() {
    setBusy("export");
    setError("");
    try {
      await api.exportDocx(id);
      setStatus("exported");
      setMsg("Đã tải file DOCX.");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  if (error && !project) {
    return (
      <p className="banner warn-banner" role="alert">
        <Icon name="warning" /> {error}
      </p>
    );
  }
  if (!project) {
    return (
      <div>
        <div className="card skeleton" style={{ height: 64, marginBottom: "1rem" }} />
        <div className="card skeleton" style={{ height: 320 }} />
      </div>
    );
  }

  const hasFail = checklist.some((c) => c.status === "fail");
  const citations = (draft && draft.citations) || {};
  // Props chung cho footer mỗi cột: nút sinh lại + nguồn đối chiếu + citation.
  const fp = (key) => ({
    fieldKey: key,
    onRegen: regenField,
    regenBusy,
    sources,
    citation: citations[key],
  });

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>{project.title}</h1>
          <p className="muted">
            Lớp {project.grade_level} · {project.unit_topic || "—"} · Trạng thái: {status}
          </p>
        </div>
        <div className="head-actions">
          <button className="btn btn-primary" onClick={generate} disabled={busy === "generate"}>
            {busy === "generate" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
            {busy === "generate" ? "Đang sinh…" : draft ? "Sinh lại" : "Sinh nháp"}
          </button>
        </div>
      </div>

      {msg && (
        <p className="banner ok-banner" role="status">
          <Icon name="checkCircle" /> {msg}
        </p>
      )}
      {error && (
        <p className="banner warn-banner" role="alert">
          <Icon name="warning" /> {error}
        </p>
      )}
      {usedMock && (
        <p className="banner warn-banner">
          <Icon name="warning" />
          <span>
            Một phần nội dung dùng <b>mock fallback</b> (chưa có API key thật hoặc LLM lỗi).
          </span>
        </p>
      )}
      {warnings.length > 0 && (
        <div className="banner warn-banner small">
          <Icon name="warning" />
          <ul>
            {warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}
      <p className="banner warn-banner small">
        <Icon name="shield" />
        <span>Nội dung thí nghiệm, hóa chất, phương trình và đáp án cần giáo viên kiểm tra trước khi dùng.</span>
      </p>

      {!draft && classifyResult ? (
        <div className="card">
          <h3>
            <Icon name="sparkles" /> AI nhận diện loại bài
          </h3>
          <p>
            AI nhận định đây là bài <b>{LESSON_TYPE_LABEL[classifyResult.lesson_type]}</b> (độ tin cậy{" "}
            {Math.round((classifyResult.confidence || 0) * 100)}%).
          </p>
          {classifyResult.reason && <p className="muted small">{classifyResult.reason}</p>}
          {classifyResult.used_mock && (
            <p className="muted small">
              <Icon name="warning" /> Đề xuất bằng quy tắc từ khóa (chưa có API key thật).
            </p>
          )}
          <label htmlFor="ltype-confirm" className="small">
            Xác nhận / đổi loại bài trước khi sinh:
          </label>
          <select id="ltype-confirm" value={chosenType} onChange={(e) => setChosenType(e.target.value)}>
            <option value="ly_thuyet">Lý thuyết</option>
            <option value="thuc_hanh">Thực hành / thí nghiệm</option>
          </select>
          <div className="side-actions" style={{ marginTop: "0.75rem" }}>
            <button className="btn btn-primary" onClick={confirmAndGenerate} disabled={busy === "generate"}>
              {busy === "generate" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {busy === "generate" ? "Đang sinh…" : "Xác nhận & sinh nháp"}
            </button>
          </div>
          {chosenType === "thuc_hanh" && (
            <p className="banner warn-banner small" style={{ marginTop: "0.75rem" }}>
              <Icon name="shield" />
              <span>Bài thực hành sẽ bắt buộc có lưu ý an toàn khi sinh nháp.</span>
            </p>
          )}
        </div>
      ) : !draft ? (
        <div className="card empty">
          <Icon name="sparkles" style={{ width: "2rem", height: "2rem" }} />
          <p>Chưa có bản nháp. Bấm “Sinh nháp” để tạo.</p>
        </div>
      ) : (
        <div className="editor-layout">
          <div className="editor-main">
            <Field icon="file" label="Tổng quan" {...fp("lesson_overview")}>
              <textarea rows={3} value={draft.lesson_overview || ""} onChange={(e) => setField("lesson_overview", e.target.value)} />
            </Field>

            <Field icon="check" label="Mục tiêu (CV 5512 — mỗi dòng 1)" {...fp("objectives")}>
              <ObjectivesEditor value={draft.objectives} onChange={(v) => setField("objectives", v)} />
            </Field>

            <Field icon="clock" label="Tiến trình (45 phút)" {...fp("procedure")}>
              <ProcedureEditor value={draft.procedure || []} onChange={(v) => setField("procedure", v)} onGenPhieu={genPhieu} phieuBusy={phieuBusy} />
            </Field>

            <Field icon="dashboard" label="Thiết bị & học liệu — mục II (AI đề xuất, bạn sửa được; mỗi dòng 1)" {...fp("materials")}>
              <textarea rows={3} value={arrToLines(draft.materials)} onChange={(e) => setField("materials", linesToArr(e.target.value))} />
            </Field>

            <Field icon="shield" label="Lưu ý an toàn (mỗi dòng 1)" {...fp("safety_notes")}>
              <textarea rows={3} value={arrToLines(draft.safety_notes)} onChange={(e) => setField("safety_notes", linesToArr(e.target.value))} />
            </Field>

            <Field icon="dashboard" label="Phân hóa" {...fp("differentiation")}>
              <DiffEditor value={draft.differentiation || {}} onChange={(v) => setField("differentiation", v)} />
            </Field>

            {JSON_FIELDS.map((k) => (
              <Field key={k} icon="file" label={`${k} (JSON)`} {...fp(k)}>
                <textarea
                  className={jsonErr[k] ? "json json-bad" : "json"}
                  rows={8}
                  value={jsonText[k] || ""}
                  onChange={(e) => {
                    setJsonText({ ...jsonText, [k]: e.target.value });
                    try {
                      JSON.parse(e.target.value);
                      setJsonErr({ ...jsonErr, [k]: false });
                    } catch {
                      setJsonErr({ ...jsonErr, [k]: true });
                    }
                  }}
                />
                {jsonErr[k] && <span className="error small">JSON chưa hợp lệ</span>}
              </Field>
            ))}

            <Field icon="dashboard" label="Slide outline (mỗi dòng 1)" {...fp("slide_outline")}>
              <textarea rows={4} value={arrToLines(draft.slide_outline)} onChange={(e) => setField("slide_outline", linesToArr(e.target.value))} />
            </Field>

            <Field icon="file" label="Bài tập về nhà" {...fp("homework")}>
              <textarea rows={2} value={draft.homework || ""} onChange={(e) => setField("homework", e.target.value)} />
            </Field>
          </div>

          <aside className="editor-side">
            <div className="card sticky">
              <h3>Hành động</h3>
              <div className="side-actions">
                <button className="btn btn-primary block" onClick={() => save()} disabled={busy === "save"}>
                  {busy === "save" ? <Icon name="clock" className="spin" /> : <Icon name="save" />} Lưu draft
                </button>
                <button className="btn block" onClick={() => save("reviewed")} disabled={busy === "save"}>
                  <Icon name="check" /> Đánh dấu đã duyệt
                </button>
                <button className="btn btn-cta block" onClick={exportDocx} disabled={busy === "export"}>
                  {busy === "export" ? <Icon name="clock" className="spin" /> : <Icon name="download" />} Export DOCX
                </button>
              </div>
              {hasFail && (
                <p className="banner warn-banner small">
                  <Icon name="warning" />
                  <span>Checklist còn mục thiếu — vẫn export được nhưng nên xem lại.</span>
                </p>
              )}
            </div>

            <div className="card">
              <h3>Quality checklist</h3>
              <Checklist items={checklist} />
            </div>

            {sources.length > 0 && (
              <div className="card">
                <h3>
                  <Icon name="file" /> Đối chiếu nguồn (SGK)
                </h3>
                <p className="muted small">
                  Các đoạn SGK đã dùng để sinh giáo án. Đối chiếu công thức, số liệu, định nghĩa
                  trong giáo án với đoạn gốc trước khi duyệt.
                </p>
                <ul className="src-list">
                  {sources.map((s, i) => (
                    <li key={i} className="src-item">
                      <details>
                        <summary>
                          <b>{s.heading || s.filename || `Đoạn ${i + 1}`}</b>{" "}
                          <span className="muted small">
                            {s.filename && s.heading ? `· ${s.filename} ` : ""}
                            ({Number(s.score).toFixed(2)})
                          </span>
                        </summary>
                        <p className="src-text">{s.text}</p>
                      </details>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}

function Field({ icon, label, children, fieldKey, onRegen, regenBusy, sources, citation }) {
  return (
    <div className="field-block card">
      <p className="field-label">
        <Icon name={icon} /> {label}
      </p>
      {children}
      {fieldKey && (
        <FieldFooter
          fieldKey={fieldKey}
          label={label}
          onRegen={onRegen}
          regenBusy={regenBusy}
          sources={sources}
          citation={citation}
        />
      )}
    </div>
  );
}

// Footer mỗi cột: sinh lại riêng cột + nguồn SGK để đối chiếu + citation của AI.
function FieldFooter({ fieldKey, label, onRegen, regenBusy, sources, citation }) {
  const busy = regenBusy === fieldKey;
  const hasSources = Array.isArray(sources) && sources.length > 0;
  return (
    <div className="field-foot">
      <div className="field-foot-actions">
        <button
          type="button"
          className="btn btn-sm btn-ghost"
          disabled={Boolean(regenBusy)}
          onClick={() => onRegen(fieldKey, label)}
        >
          {busy ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
          {busy ? "Đang sinh…" : "Sinh lại mục này"}
        </button>
      </div>
      {citation && (
        <p className="field-citation">
          <Icon name="file" /> <b>AI trích nguồn:</b> {citation}
        </p>
      )}
      {hasSources && (
        <details className="field-src">
          <summary>Nguồn SGK để đối chiếu ({sources.length})</summary>
          <ul className="src-list">
            {sources.map((s, i) => (
              <li key={i} className="src-item">
                <b>{s.heading || s.filename || `Đoạn ${i + 1}`}</b>
                <p className="src-text">{s.text}</p>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

// CV 5512: mục tiêu tách 3 phần. Chấp nhận cả shape cũ (list) lẫn mới (dict).
const OBJ_PARTS = [
  ["kien_thuc", "1. Về kiến thức"],
  ["nang_luc", "2. Về năng lực"],
  ["pham_chat", "3. Về phẩm chất"],
];

function ObjectivesEditor({ value, onChange }) {
  const obj = Array.isArray(value)
    ? { kien_thuc: value, nang_luc: [], pham_chat: [] }
    : value || {};
  const setPart = (k) => (e) => onChange({ ...obj, [k]: linesToArr(e.target.value) });
  return (
    <div className="diff">
      {OBJ_PARTS.map(([k, label]) => (
        <div key={k}>
          <label className="small">{label}</label>
          <textarea rows={3} value={arrToLines(obj[k])} onChange={setPart(k)} />
        </div>
      ))}
    </div>
  );
}

const PROC_PARTS = [
  ["muc_tieu", "a) Mục tiêu"],
  ["noi_dung", "b) Nội dung"],
  ["san_pham", "c) Sản phẩm"],
  ["to_chuc_thuc_hien", "d) Tổ chức thực hiện"],
];

// Hoạt động Khởi động/Mở đầu không dùng phiếu học tập -> ẩn ô phiếu.
const WARMUP_KW = ["khởi động", "mở đầu", "mở bài", "xác định vấn đề", "ổn định", "warm"];
const isWarmupPhase = (phase) => {
  const low = (phase || "").toLowerCase();
  return WARMUP_KW.some((k) => low.includes(k));
};

function ProcedureEditor({ value, onChange, onGenPhieu, phieuBusy }) {
  const update = (i, k, v) => {
    const next = value.map((s, idx) => (idx === i ? { ...s, [k]: v } : s));
    onChange(next);
  };
  const remove = (i) => onChange(value.filter((_, idx) => idx !== i));
  const add = () =>
    onChange([
      ...value,
      { phase: "", duration_minutes: 0, muc_tieu: "", noi_dung: "", san_pham: "", to_chuc_thuc_hien: "", phieu_hoc_tap: [] },
    ]);

  return (
    <div className="proc">
      {value.map((s, i) => (
        <div key={i} className="proc-row">
          <div className="proc-head">
            <input className="proc-phase" value={s.phase || ""} placeholder="Tên hoạt động" onChange={(e) => update(i, "phase", e.target.value)} />
            <input className="proc-dur" type="number" value={s.duration_minutes || 0} onChange={(e) => update(i, "duration_minutes", Number(e.target.value))} aria-label="Số phút" />
            <span className="proc-unit">phút</span>
            <button type="button" className="btn btn-sm btn-ghost" onClick={() => remove(i)} aria-label="Xóa hoạt động">
              <Icon name="trash" />
            </button>
          </div>
          {PROC_PARTS.map(([k, label]) => (
            <div key={k} className="proc-field">
              <label className="small">{label}</label>
              <textarea
                rows={2}
                value={s[k] || ""}
                onChange={(e) => update(i, k, e.target.value)}
                aria-label={label}
              />
            </div>
          ))}
          {!isWarmupPhase(s.phase) && (
            <div className="proc-field">
              <label className="small">Phiếu học tập (mỗi dòng 1 câu/nhiệm vụ)</label>
              <textarea
                rows={2}
                placeholder="Để trống nếu hoạt động không dùng phiếu"
                value={arrToLines(s.phieu_hoc_tap)}
                onChange={(e) => update(i, "phieu_hoc_tap", linesToArr(e.target.value))}
                aria-label="Phiếu học tập"
              />
              <button
                type="button"
                className="btn btn-sm btn-ghost"
                disabled={phieuBusy === i}
                onClick={() => onGenPhieu(i, s)}
              >
                {phieuBusy === i ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
                {phieuBusy === i ? "Đang sinh…" : "Sinh phiếu học tập"}
              </button>
            </div>
          )}
        </div>
      ))}
      <button type="button" className="btn btn-sm" onClick={add}>
        <Icon name="plus" /> Thêm hoạt động
      </button>
    </div>
  );
}

function DiffEditor({ value, onChange }) {
  const set = (k) => (e) => onChange({ ...value, [k]: e.target.value });
  return (
    <div className="diff">
      {[["basic", "Cơ bản"], ["standard", "Trung bình"], ["advanced", "Nâng cao"]].map(([k, label]) => (
        <div key={k}>
          <label className="small">{label}</label>
          <textarea rows={2} value={value[k] || ""} onChange={set(k)} />
        </div>
      ))}
    </div>
  );
}
