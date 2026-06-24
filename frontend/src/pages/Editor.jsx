import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import Checklist from "../components/Checklist.jsx";
import Icon from "../components/Icon.jsx";

const linesToArr = (s) => s.split("\n").map((x) => x.trim()).filter(Boolean);
const arrToLines = (a) => (Array.isArray(a) ? a.join("\n") : "");

// Module phức tạp chỉnh qua JSON textarea (editor đơn giản — mục 6.7).
const JSON_FIELDS = ["quiz", "answer_key"];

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
  const [jsonText, setJsonText] = useState({});
  const [jsonErr, setJsonErr] = useState({});
  const [status, setStatus] = useState("draft");
  // Vị trí trong flow tạo giáo án theo giai đoạn (info -> skeleton -> proposed -> …).
  const [stage, setStage] = useState("info");
  // Bước 3-4: đề xuất học liệu theo hoạt động + lựa chọn của GV.
  const [proposals, setProposals] = useState({});
  const [selections, setSelections] = useState({});
  // Bước 6: học liệu đã sinh (bản HS + bản GV).
  const [materials, setMaterials] = useState([]);
  // Bước 9: kết quả kiểm tra trước xuất.
  const [precheck, setPrecheck] = useState(null);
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
      setStage("synced"); // one-shot sinh đủ -> nhảy thẳng synced
      syncJsonText(res.draft);
      setMsg(`Đã sinh nháp trong ${res.elapsed_seconds}s.`);
    } catch (e) {
      setError(e.message);
    } finally {
      generateInFlight.current = false;
      setBusy("");
    }
  }, [id, syncJsonText]);

  // Flow Bước 2: sinh CHỈ khung giáo án (mục tiêu + thiết bị dự kiến + tiến trình).
  const genSkeleton = useCallback(async () => {
    if (generateInFlight.current) return;
    generateInFlight.current = true;
    setBusy("skeleton");
    setError("");
    setMsg("");
    setClassifyResult(null);
    try {
      const res = await api.generateSkeleton(id);
      setDraft(res.draft);
      setStage(res.stage);
      setUsedMock(res.used_mock);
      syncJsonText(res.draft);
      setMsg(
        res.used_mock
          ? `Đã tạo khung giáo án (mock fallback — chưa có API key thật) trong ${res.elapsed_seconds}s.`
          : `Đã tạo khung giáo án trong ${res.elapsed_seconds}s. Rà soát rồi bấm “Duyệt khung”.`,
      );
    } catch (e) {
      setError(e.message);
    } finally {
      generateInFlight.current = false;
      setBusy("");
    }
  }, [id, syncJsonText]);

  // "Duyệt khung": lưu chỉnh sửa khung + tiến stage skeleton -> proposed.
  async function duyetKhung() {
    setBusy("duyet");
    setError("");
    setMsg("");
    try {
      const res = await api.updateDraft(id, {
        draft: buildDraftPayload(),
        recompute_checklist: false,
        stage: "proposed",
      });
      setStage(res.stage);
      setMsg("Đã duyệt khung. Bấm “AI đề xuất học liệu” để tiếp tục.");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  // Bước 3: gọi AI đề xuất loại học liệu cho từng hoạt động.
  async function propose() {
    setBusy("propose");
    setError("");
    setMsg("");
    try {
      const res = await api.proposeMaterials(id);
      setProposals(res.proposals || {});
      setStage(res.stage);
      setUsedMock(res.used_mock);
      setMsg(
        res.used_mock
          ? "Đã đề xuất học liệu (mock fallback — chưa có API key thật). Chọn rồi bấm “Tiếp tục”."
          : "Đã đề xuất học liệu cho từng hoạt động. Chọn rồi bấm “Tiếp tục”.",
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  // Bước 4: bật/tắt chọn 1 đề xuất.
  const toggleSelect = (phaseId, proposalId) =>
    setSelections((sel) => {
      const phase = { ...(sel[phaseId] || {}) };
      const cur = phase[proposalId]?.selected;
      phase[proposalId] = { ...(phase[proposalId] || {}), selected: !cur };
      return { ...sel, [phaseId]: phase };
    });

  // Bước 4 -> 5: lưu lựa chọn + tiến sang configured.
  async function confirmSelections() {
    setBusy("selections");
    setError("");
    setMsg("");
    try {
      const res = await api.updateSelections(id, { selections, stage: "configured" });
      setStage(res.stage);
      setMsg("Đã lưu lựa chọn. Cấu hình nhanh rồi bấm “Sinh học liệu”.");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  // Bước 5: cập nhật cấu hình của 1 học liệu đã chọn.
  const setConfig = (phaseId, proposalId, key, value) =>
    setSelections((sel) => {
      const phase = { ...(sel[phaseId] || {}) };
      const item = { selected: true, ...(phase[proposalId] || {}) };
      item.config = { ...(item.config || {}), [key]: value };
      phase[proposalId] = item;
      return { ...sel, [phaseId]: phase };
    });

  // Bước 6: lưu cấu hình rồi sinh nội dung các học liệu đã chọn.
  async function genMaterials() {
    setBusy("genmat");
    setError("");
    setMsg("");
    try {
      await api.updateSelections(id, { selections }); // lưu config trước khi sinh
      const res = await api.generateMaterials(id);
      setMaterials(res.materials || []);
      setStage(res.stage);
      setUsedMock(res.used_mock);
      setMsg(
        res.used_mock
          ? `Đã sinh ${res.materials.length} học liệu (mock fallback — chưa có API key thật).`
          : `Đã sinh ${res.materials.length} học liệu. Xem trước và duyệt.`,
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  // Bước 7: duyệt / bỏ duyệt 1 học liệu.
  async function approveMat(materialId, approved) {
    setError("");
    try {
      const res = await api.approveMaterial(id, materialId, approved);
      setMaterials((ms) => ms.map((m) => (m.id === materialId ? res.material : m)));
    } catch (e) {
      setError(e.message);
    }
  }

  // Bước 7: sinh lại 1 học liệu (kèm yêu cầu sửa của GV).
  async function regenMat(materialId, instruction) {
    setBusy(`regen-${materialId}`);
    setError("");
    setMsg("");
    try {
      const res = await api.regenerateMaterial(id, materialId, instruction || "");
      setMaterials((ms) => ms.map((m) => (m.id === materialId ? res.material : m)));
      setMsg(
        res.used_mock
          ? "Đã sinh lại học liệu (mock fallback — chưa có API key thật)."
          : "Đã sinh lại học liệu. Hãy duyệt lại.",
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  // Bước 9: kiểm tra trước xuất (tổng thời lượng + cảnh báo mạng).
  async function runPrecheck() {
    setBusy("precheck");
    setError("");
    setMsg("");
    try {
      const res = await api.precheck(id);
      setPrecheck(res);
      setStage(res.stage);
      setMsg(
        res.warnings.length
          ? `Đã kiểm tra: ${res.warnings.length} cảnh báo cần xem.`
          : "Đã kiểm tra: không có cảnh báo. Sẵn sàng xuất.",
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  // Bước 8: đồng bộ học liệu đã duyệt vào giáo án -> stage synced (về editor đầy đủ).
  async function syncGiaoAn() {
    setBusy("sync");
    setError("");
    setMsg("");
    try {
      const res = await api.syncGiaoAn(id);
      setDraft(res.draft);
      setStage(res.stage);
      syncJsonText(res.draft);
      setMsg("Đã đồng bộ học liệu vào giáo án (mục II, mục III và phụ lục).");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  useEffect(() => {
    (async () => {
      try {
        const p = await api.getProject(id);
        setProject(p);
        setStatus(p.status);
        setStage(p.stage || "info");
        try {
          const d = await api.getDraft(id);
          setDraft(d.draft);
          setChecklist(d.checklist);
          setSources(d.source_chunks);
          setStage(d.stage || p.stage || "info");
          setProposals(d.draft.material_proposals || {});
          setSelections(d.draft.selections || {});
          setMaterials(d.draft.generated_materials || []);
          setPrecheck(d.draft.precheck || null);
          syncJsonText(d.draft);
        } catch {
          // Chưa có draft. Đến từ form (?generate=1) -> sinh nháp one-shot luôn.
          if (params.get("generate") === "1") {
            await generate();
          }
        }
      } catch (e) {
        setError(e.message);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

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

  // Bước 10: tải trọn bộ ZIP (giáo án + phiếu HS + đáp án GV) -> stage exported.
  async function exportBundle() {
    setBusy("bundle");
    setError("");
    try {
      await api.exportBundle(id);
      setStatus("exported");
      setStage("exported");
      setMsg("Đã tải trọn bộ (ZIP).");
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
          {stage === "info" || stage === "skeleton" ? (
            <>
              <button className="btn btn-primary" onClick={genSkeleton} disabled={Boolean(busy)}>
                {busy === "skeleton" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
                {busy === "skeleton"
                  ? "Đang tạo khung…"
                  : stage === "skeleton"
                    ? "Tạo lại khung"
                    : "Tạo khung giáo án"}
              </button>
              <button className="btn" onClick={generate} disabled={Boolean(busy)} title="Bỏ qua flow, sinh đầy đủ giáo án + học liệu + quiz">
                <Icon name="sparkles" /> Sinh nhanh toàn bộ
              </button>
            </>
          ) : (
            <button className="btn btn-primary" onClick={generate} disabled={busy === "generate"}>
              {busy === "generate" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {busy === "generate" ? "Đang sinh…" : draft ? "Sinh lại" : "Sinh nháp"}
            </button>
          )}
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

      {!draft ? (
        <div className="card empty">
          <Icon name="sparkles" style={{ width: "2rem", height: "2rem" }} />
          <p>Chưa có giáo án. Tạo khung trước rồi chọn học liệu, hoặc sinh nhanh toàn bộ.</p>
          <div className="side-actions" style={{ marginTop: "0.75rem" }}>
            <button className="btn btn-primary" onClick={genSkeleton} disabled={Boolean(busy)}>
              {busy === "skeleton" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {busy === "skeleton" ? "Đang tạo khung…" : "Tạo khung giáo án"}
            </button>
            <button className="btn" onClick={generate} disabled={Boolean(busy)}>
              <Icon name="sparkles" /> Sinh nhanh toàn bộ
            </button>
          </div>
        </div>
      ) : stage === "skeleton" ? (
        <SkeletonStage
          draft={draft}
          setField={setField}
          onDuyet={duyetKhung}
          busy={busy}
        />
      ) : stage === "proposed" ? (
        <ProposeStage
          draft={draft}
          proposals={proposals}
          selections={selections}
          onPropose={propose}
          onToggle={toggleSelect}
          onContinue={confirmSelections}
          busy={busy}
        />
      ) : stage === "configured" ? (
        <ConfigureStage
          draft={draft}
          proposals={proposals}
          selections={selections}
          onSetConfig={setConfig}
          onGenerate={genMaterials}
          busy={busy}
        />
      ) : stage === "generated" ? (
        <GeneratedView
          materials={materials}
          busy={busy}
          onApprove={approveMat}
          onRegen={regenMat}
          onRegenerateAll={genMaterials}
          onSync={syncGiaoAn}
        />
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
                <button className="btn block" onClick={exportBundle} disabled={busy === "bundle"}>
                  {busy === "bundle" ? <Icon name="clock" className="spin" /> : <Icon name="download" />} Xuất trọn bộ (ZIP)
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
              <h3>Kiểm tra trước xuất</h3>
              <p className="muted small">
                Tổng thời lượng và cảnh báo phụ thuộc Internet trước khi xuất giáo án.
              </p>
              <button
                className="btn block"
                onClick={runPrecheck}
                disabled={busy === "precheck"}
              >
                {busy === "precheck" ? <Icon name="clock" className="spin" /> : <Icon name="shield" />}
                {busy === "precheck" ? "Đang kiểm tra…" : "Kiểm tra trước xuất"}
              </button>
              {precheck && (
                <div className="precheck-result">
                  <p className="small" style={{ marginTop: "0.6rem" }}>
                    Tổng thời lượng: <b>{precheck.total_minutes}</b>/{precheck.target_minutes} phút
                  </p>
                  {precheck.warnings.length === 0 ? (
                    <p className="banner ok-banner small">
                      <Icon name="checkCircle" /> <span>Không có cảnh báo. Sẵn sàng xuất.</span>
                    </p>
                  ) : (
                    <ul className="precheck-warns">
                      {precheck.warnings.map((w, i) => (
                        <li key={i} className="banner warn-banner small">
                          <Icon name="warning" />
                          <span>
                            <b>{w.message}</b>
                            {w.suggestion ? <div className="muted">{w.suggestion}</div> : null}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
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

// Bước 2 (flow): màn KHUNG giáo án — chỉ mục tiêu + thiết bị dự kiến + tiến trình
// (mục tiêu/nội dung/sản phẩm). CHƯA có phiếu/video/quiz (chọn ở bước sau).
function SkeletonStage({ draft, setField, onDuyet, busy }) {
  const procedure = draft.procedure || [];
  const total = procedure.reduce((sum, s) => sum + (Number(s.duration_minutes) || 0), 0);
  return (
    <div className="editor-layout">
      <div className="editor-main">
        <p className="banner ok-banner small">
          <Icon name="sparkles" />
          <span>
            Đây mới là <b>khung giáo án</b>. Học liệu (phiếu học tập, video, quiz…) sẽ được
            đề xuất và sinh ở các bước sau — rà soát khung rồi bấm <b>“Duyệt khung”</b>.
          </span>
        </p>

        <Field icon="file" label="Tổng quan">
          <textarea
            rows={3}
            value={draft.lesson_overview || ""}
            onChange={(e) => setField("lesson_overview", e.target.value)}
          />
        </Field>

        <Field icon="check" label="Mục tiêu (CV 5512 — mỗi dòng 1)">
          <ObjectivesEditor value={draft.objectives} onChange={(v) => setField("objectives", v)} />
        </Field>

        <Field icon="dashboard" label="Thiết bị & học liệu dự kiến — mục II (mỗi dòng 1)">
          <textarea
            rows={3}
            value={arrToLines(draft.materials)}
            onChange={(e) => setField("materials", linesToArr(e.target.value))}
          />
        </Field>

        <Field icon="clock" label={`Tiến trình — khung (tổng ${total} phút)`}>
          <SkeletonProcedureEditor
            value={procedure}
            onChange={(v) => setField("procedure", v)}
          />
        </Field>
      </div>

      <aside className="editor-side">
        <div className="card sticky">
          <h3>Bước 2 / Tạo khung</h3>
          <p className="muted small">
            Khung gồm mục tiêu, thiết bị dự kiến và tiến trình các hoạt động. Duyệt xong sẽ
            sang bước đề xuất học liệu.
          </p>
          <div className="side-actions">
            <button className="btn btn-primary block" onClick={onDuyet} disabled={Boolean(busy)}>
              {busy === "duyet" ? <Icon name="clock" className="spin" /> : <Icon name="check" />}
              {busy === "duyet" ? "Đang lưu…" : "Duyệt khung →"}
            </button>
          </div>
        </div>
      </aside>
    </div>
  );
}

// Tiến trình ở bước khung: chỉ a) Mục tiêu, b) Nội dung, c) Sản phẩm — chưa tổ chức
// thực hiện / phiếu (để bước sinh học liệu). Không thêm/xóa hoạt động ở đây để giữ phase_id.
function SkeletonProcedureEditor({ value, onChange }) {
  const update = (i, k, v) => onChange(value.map((s, idx) => (idx === i ? { ...s, [k]: v } : s)));
  const parts = PROC_PARTS.slice(0, 3); // muc_tieu / noi_dung / san_pham
  return (
    <div className="proc">
      {value.map((s, i) => (
        <div key={s.phase_id || i} className="proc-row">
          <div className="proc-head">
            <input
              className="proc-phase"
              value={s.phase || ""}
              placeholder="Tên hoạt động"
              onChange={(e) => update(i, "phase", e.target.value)}
            />
            <input
              className="proc-dur"
              type="number"
              value={s.duration_minutes || 0}
              onChange={(e) => update(i, "duration_minutes", Number(e.target.value))}
              aria-label="Số phút"
            />
            <span className="proc-unit">phút</span>
          </div>
          {parts.map(([k, label]) => (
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
        </div>
      ))}
    </div>
  );
}

// Bước 3-4 (flow): màn ĐỀ XUẤT học liệu theo hoạt động + GV chọn nhanh.
function ProposeStage({ draft, proposals, selections, onPropose, onToggle, onContinue, busy }) {
  const procedure = draft.procedure || [];
  const hasProposals = Object.keys(proposals || {}).length > 0;
  const selectedCount = Object.values(selections || {}).reduce(
    (n, phase) => n + Object.values(phase || {}).filter((x) => x?.selected).length,
    0,
  );

  if (!hasProposals) {
    return (
      <div className="card empty">
        <Icon name="sparkles" style={{ width: "2rem", height: "2rem" }} />
        <p>
          Khung đã duyệt. Bước này AI <b>gợi ý loại học liệu</b> cho từng hoạt động — chưa
          sinh nội dung. Bạn sẽ chọn cái cần dùng.
        </p>
        <div className="side-actions" style={{ marginTop: "0.75rem" }}>
          <button className="btn btn-primary" onClick={onPropose} disabled={Boolean(busy)}>
            {busy === "propose" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
            {busy === "propose" ? "Đang đề xuất…" : "AI đề xuất học liệu"}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="editor-layout">
      <div className="editor-main">
        <p className="banner ok-banner small">
          <Icon name="sparkles" />
          <span>
            AI mới <b>gợi ý loại học liệu</b> — chưa sinh nội dung. Tích chọn những thứ cần
            dùng cho mỗi hoạt động, rồi bấm <b>“Tiếp tục”</b> để cấu hình & sinh.
          </span>
        </p>

        {procedure.map((step, i) => {
          const pid = step.phase_id || `hd${i + 1}`;
          const items = proposals[pid] || [];
          if (items.length === 0) return null;
          return (
            <div key={pid} className="field-block card">
              <p className="field-label">
                <Icon name="clock" /> {step.phase || `Hoạt động ${i + 1}`}
              </p>
              <ul className="proposal-list">
                {items.map((it) => {
                  const checked = Boolean(selections[pid]?.[it.id]?.selected);
                  return (
                    <li key={it.id} className="proposal-item">
                      <label className="proposal-label">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => onToggle(pid, it.id)}
                        />
                        <span>
                          <b>{it.label}</b>
                          {it.duration_minutes ? (
                            <span className="muted small"> · ~{it.duration_minutes} phút</span>
                          ) : null}
                          {it.purpose ? <div className="muted small">{it.purpose}</div> : null}
                        </span>
                      </label>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </div>

      <aside className="editor-side">
        <div className="card sticky">
          <h3>Bước 3-4 / Chọn học liệu</h3>
          <p className="muted small">
            Đã chọn <b>{selectedCount}</b> học liệu. AI chỉ sinh những gì bạn chọn ở bước sau.
          </p>
          <div className="side-actions">
            <button className="btn block" onClick={onPropose} disabled={Boolean(busy)}>
              {busy === "propose" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {busy === "propose" ? "Đang đề xuất…" : "Tạo lại đề xuất"}
            </button>
            <button
              className="btn btn-primary block"
              onClick={onContinue}
              disabled={Boolean(busy) || selectedCount === 0}
            >
              {busy === "selections" ? <Icon name="clock" className="spin" /> : <Icon name="check" />}
              {busy === "selections" ? "Đang lưu…" : "Tiếp tục →"}
            </button>
          </div>
        </div>
      </aside>
    </div>
  );
}

// Bước 5 (flow): trường cấu hình nhanh theo loại học liệu. Loại không liệt kê -> không cấu hình.
const CONFIG_FIELDS = {
  phieu_hoc_tap: [
    { key: "so_nhiem_vu", label: "Số nhiệm vụ", type: "number", def: 3 },
    { key: "hinh_thuc", label: "Hình thức", type: "text", def: "Nhóm 4" },
    { key: "co_dap_an", label: "Có đáp án", type: "checkbox", def: true },
    { key: "phan_hoa", label: "Có phân hóa", type: "checkbox", def: false },
  ],
  quiz: [
    { key: "so_cau", label: "Số câu", type: "number", def: 5 },
    { key: "co_giai_thich", label: "Có giải thích", type: "checkbox", def: true },
  ],
  cau_hoi: [{ key: "so_cau", label: "Số câu", type: "number", def: 3 }],
  video: [
    { key: "link", label: "Liên kết video", type: "text", def: "" },
    { key: "thoi_luong", label: "Thời lượng dùng (phút)", type: "number", def: 2 },
  ],
};

// Helper: thu danh sách (hoạt động, đề xuất, config) đã chọn theo thứ tự hoạt động.
function collectSelected(draft, proposals, selections) {
  const out = [];
  (draft.procedure || []).forEach((step, i) => {
    const pid = step.phase_id || `hd${i + 1}`;
    const sel = selections[pid] || {};
    (proposals[pid] || []).forEach((prop) => {
      if (sel[prop.id]?.selected) {
        out.push({ step, pid, prop, config: sel[prop.id]?.config || {} });
      }
    });
  });
  return out;
}

// Bước 5-6 (flow): màn CẤU HÌNH nhanh từng học liệu đã chọn + sinh nội dung.
function ConfigureStage({ draft, proposals, selections, onSetConfig, onGenerate, busy }) {
  const selected = collectSelected(draft, proposals, selections);
  return (
    <div className="editor-layout">
      <div className="editor-main">
        <p className="banner ok-banner small">
          <Icon name="dashboard" />
          <span>
            Cấu hình nhanh từng học liệu đã chọn rồi bấm <b>“Sinh học liệu”</b>. AI chỉ sinh
            những thứ này.
          </span>
        </p>
        {selected.map(({ pid, prop, step, config }) => {
          const fields = CONFIG_FIELDS[prop.type] || [];
          return (
            <div key={prop.id} className="field-block card">
              <p className="field-label">
                <Icon name="file" /> {prop.label}
                <span className="muted small"> · {step.phase}</span>
              </p>
              {fields.length === 0 ? (
                <p className="muted small">Loại này không cần cấu hình thêm.</p>
              ) : (
                <div className="config-grid">
                  {fields.map((f) => (
                    <ConfigField
                      key={f.key}
                      f={f}
                      value={config[f.key] ?? f.def}
                      onChange={(v) => onSetConfig(pid, prop.id, f.key, v)}
                    />
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
      <aside className="editor-side">
        <div className="card sticky">
          <h3>Bước 5-6 / Sinh học liệu</h3>
          <p className="muted small">
            {selected.length} học liệu sẽ được sinh (bản học sinh + bản giáo viên).
          </p>
          <div className="side-actions">
            <button
              className="btn btn-primary block"
              onClick={onGenerate}
              disabled={Boolean(busy) || selected.length === 0}
            >
              {busy === "genmat" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {busy === "genmat" ? "Đang sinh…" : "Sinh học liệu"}
            </button>
          </div>
        </div>
      </aside>
    </div>
  );
}

function ConfigField({ f, value, onChange }) {
  if (f.type === "checkbox") {
    return (
      <label className="config-check">
        <input type="checkbox" checked={Boolean(value)} onChange={(e) => onChange(e.target.checked)} />
        <span>{f.label}</span>
      </label>
    );
  }
  return (
    <div className="config-item">
      <label className="small">{f.label}</label>
      <input
        type={f.type}
        value={value}
        onChange={(e) => onChange(f.type === "number" ? Number(e.target.value) : e.target.value)}
      />
    </div>
  );
}

// Bước 6-8 (flow): xem học liệu (bản HS + bản GV), duyệt/sinh lại từng cái, rồi đồng bộ.
function GeneratedView({ materials, busy, onApprove, onRegen, onRegenerateAll, onSync }) {
  const approvedCount = materials.filter((m) => m.approved).length;
  return (
    <div className="editor-layout">
      <div className="editor-main">
        <p className="banner ok-banner small">
          <Icon name="checkCircle" />
          <span>
            Đã sinh {materials.length} học liệu. Xem trước, <b>duyệt</b> từng cái (sửa được bằng
            yêu cầu), rồi <b>“Đồng bộ vào giáo án”</b>.
          </span>
        </p>
        {materials.map((m) => (
          <MaterialCard
            key={m.id}
            m={m}
            busy={busy}
            onApprove={onApprove}
            onRegen={onRegen}
          />
        ))}
      </div>
      <aside className="editor-side">
        <div className="card sticky">
          <h3>Bước 7-8 / Duyệt & đồng bộ</h3>
          <p className="muted small">
            Đã duyệt <b>{approvedCount}</b>/{materials.length} học liệu. Đồng bộ sẽ ghép học
            liệu đã duyệt vào mục II, mục III và phụ lục.
          </p>
          <div className="side-actions">
            <button
              className="btn btn-primary block"
              onClick={onSync}
              disabled={Boolean(busy) || approvedCount === 0}
            >
              {busy === "sync" ? <Icon name="clock" className="spin" /> : <Icon name="check" />}
              {busy === "sync" ? "Đang đồng bộ…" : "Đồng bộ vào giáo án →"}
            </button>
            <button className="btn block" onClick={onRegenerateAll} disabled={Boolean(busy)}>
              {busy === "genmat" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {busy === "genmat" ? "Đang sinh…" : "Sinh lại tất cả"}
            </button>
          </div>
        </div>
      </aside>
    </div>
  );
}

function MaterialCard({ m, busy, onApprove, onRegen }) {
  const [instruction, setInstruction] = useState("");
  const regenBusy = busy === `regen-${m.id}`;
  return (
    <div className={`field-block card${m.approved ? " material-approved" : ""}`}>
      <div className="material-head">
        <p className="field-label" style={{ margin: 0 }}>
          <Icon name="file" /> {m.title}
          <span className="muted small"> · {m.type}</span>
        </p>
        <label className="material-approve small">
          <input
            type="checkbox"
            checked={Boolean(m.approved)}
            onChange={(e) => onApprove(m.id, e.target.checked)}
          />
          <span>{m.approved ? "Đã duyệt" : "Duyệt"}</span>
        </label>
      </div>
      <div className="material-views">
        <div className="material-view">
          <h4 className="small">Bản học sinh</h4>
          <MaterialView view={m.student_view} />
        </div>
        <div className="material-view">
          <h4 className="small">Bản giáo viên</h4>
          <MaterialView view={m.teacher_view} />
        </div>
      </div>
      <div className="material-regen">
        <input
          type="text"
          placeholder="Yêu cầu sửa (vd: làm dễ hơn cho lớp 9)…"
          value={instruction}
          onChange={(e) => setInstruction(e.target.value)}
        />
        <button
          type="button"
          className="btn btn-sm btn-ghost"
          disabled={Boolean(busy)}
          onClick={() => onRegen(m.id, instruction)}
        >
          {regenBusy ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
          {regenBusy ? "Đang sinh…" : "Sinh lại"}
        </button>
      </div>
    </div>
  );
}

// Render linh hoạt 1 view (student_view / teacher_view): object -> các mục; mảng -> bullet.
function MaterialView({ view }) {
  const entries = Object.entries(view || {});
  if (entries.length === 0) return <p className="muted small">—</p>;
  return (
    <div className="mv">
      {entries.map(([k, v]) => (
        <div key={k} className="mv-block">
          <span className="mv-key small">{k}</span>
          <MaterialValue value={v} />
        </div>
      ))}
    </div>
  );
}

function MaterialValue({ value }) {
  if (Array.isArray(value)) {
    return (
      <ul className="mv-list">
        {value.map((item, i) => (
          <li key={i}>
            {item && typeof item === "object" ? (
              <span className="muted small">
                {Object.entries(item)
                  .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : v}`)
                  .join(" · ")}
              </span>
            ) : (
              String(item)
            )}
          </li>
        ))}
      </ul>
    );
  }
  if (value && typeof value === "object") {
    return <MaterialView view={value} />;
  }
  return <p className="mv-text">{String(value)}</p>;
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
