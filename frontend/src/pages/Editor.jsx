import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import Checklist from "../components/Checklist.jsx";
import DocxPreviewPanel from "../components/DocxPreviewPanel.jsx";
import FlowStepper from "../components/FlowStepper.jsx";
import GenerateProgress from "../components/GenerateProgress.jsx";
import Icon from "../components/Icon.jsx";
import InfoChip from "../components/InfoChip.jsx";
import OnboardingWelcome from "../components/OnboardingWelcome.jsx";
import StepWaiting from "../components/StepWaiting.jsx";
import Toast from "../components/Toast.jsx";
import {
  hasTour,
  hasWelcomed,
  isSkipAll,
  runTour,
  setSkipAll,
  setWelcomed,
} from "../onboarding.js";

const linesToArr = (s) => s.split("\n").map((x) => x.trim()).filter(Boolean);
const arrToLines = (a) => (Array.isArray(a) ? a.join("\n") : "");

// Module phức tạp chỉnh qua JSON textarea (editor đơn giản — mục 6.7).
const JSON_FIELDS = ["quiz", "answer_key"];
// Nhãn tiếng Việt cho field JSON (tránh hiện key thô "quiz"/"answer_key" với GV).
const JSON_LABELS = {
  quiz: "Câu hỏi trắc nghiệm (nâng cao)",
  answer_key: "Đáp án trắc nghiệm (nâng cao)",
};

// Thứ tự giai đoạn flow (khớp STAGE_ORDER backend) — để tính mốc xa nhất đã đạt.
const STAGE_ORDER = [
  "info", "skeleton", "proposed", "configured", "generated", "synced", "checked", "exported",
];
const stageIdx = (s) => Math.max(0, STAGE_ORDER.indexOf(s));
// Nhãn giai đoạn (khớp STEPS của FlowStepper) — dùng cho banner "đang xem lại".
const STAGE_LABELS = {
  info: "Thông tin", skeleton: "Khung", proposed: "Đề xuất học liệu",
  configured: "Chọn & cấu hình", generated: "Sinh học liệu", synced: "Đồng bộ",
  checked: "Kiểm tra", exported: "Xuất file",
};

// Các hành động "bấm qua bước tiếp theo" -> hiện overlay chờ. Map busy -> câu chờ.
const STEP_WAIT_LABELS = {
  skeleton: "Đang tạo khung giáo án…",
  duyet: "Đang đề xuất học liệu cho từng hoạt động…",
  propose: "Đang đề xuất học liệu…",
  genmat: "Đang sinh học liệu…",
  sync: "Đang đồng bộ học liệu vào giáo án…",
  precheck: "Đang kiểm tra trước khi xuất…",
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
  const [jsonText, setJsonText] = useState({});
  const [jsonErr, setJsonErr] = useState({});
  const [status, setStatus] = useState("draft");
  // Vị trí trong flow tạo giáo án theo giai đoạn (info -> skeleton -> proposed -> …).
  const [stage, setStage] = useState("info");
  // Mốc xa nhất đã đạt — cho phép quay lại XEM bước trước rồi tiến lại mà không làm lại.
  const [reached, setReached] = useState("info");
  // Panel xem trước bản in (DOCX) hiển thị song song bên phải ở mọi giai đoạn.
  const [previewOpen, setPreviewOpen] = useState(false);
  // Layout hỏi "có muốn nhận hướng dẫn?" — chỉ 1 lần sau khi nhập thông tin.
  const [showWelcome, setShowWelcome] = useState(false);
  // Câu chờ đang hiện trên overlay (rỗng = ẩn). Giữ thêm chút sau khi xong cho đỡ chớp.
  const [waitLabel, setWaitLabel] = useState("");
  // Phần vừa sửa (key + nonce) -> panel xem trước nhấp nháy/cuộn tới đúng khối đó.
  const [lastEdited, setLastEdited] = useState(null);
  const flagEdited = (key) => setLastEdited({ key, nonce: Date.now() });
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
  // Hoạt động đang sinh phân cấp 3 mức (-1 = không có).
  const [phanCapBusy, setPhanCapBusy] = useState(-1);

  const syncJsonText = useCallback((d) => {
    const next = {};
    JSON_FIELDS.forEach((k) => (next[k] = JSON.stringify(d[k] ?? [], null, 2)));
    setJsonText(next);
  }, []);

  // Tiến tới giai đoạn s (do hành động thật) + nâng mốc "đã đạt". Khác với onJump của
  // stepper: jump chỉ đổi VIEW (setStage) chứ không nâng mốc, nên quay lại xem không mất tiến độ.
  const advanceStage = useCallback((s) => {
    setStage(s);
    setReached((r) => (stageIdx(s) > stageIdx(r) ? s : r));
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
      advanceStage("synced"); // one-shot sinh đủ -> nhảy thẳng synced
      syncJsonText(res.draft);
      setMsg(`Đã sinh nháp trong ${res.elapsed_seconds}s.`);
    } catch (e) {
      setError(e.message);
    } finally {
      generateInFlight.current = false;
      setBusy("");
    }
  }, [id, syncJsonText, advanceStage]);

  // Flow Bước 2: sinh CHỈ khung giáo án (mục tiêu + thiết bị dự kiến + tiến trình).
  const genSkeleton = useCallback(async () => {
    if (generateInFlight.current) return;
    generateInFlight.current = true;
    setBusy("skeleton");
    setError("");
    setMsg("");
    try {
      const res = await api.generateSkeleton(id);
      setDraft(res.draft);
      advanceStage(res.stage);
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
  }, [id, syncJsonText, advanceStage]);

  // "Duyệt khung": lưu khung (skeleton -> proposed) RỒI gọi AI đề xuất học liệu luôn,
  // để vào thẳng màn đề xuất đã có sẵn danh sách (bỏ bước bấm "AI đề xuất học liệu").
  async function duyetKhung() {
    setBusy("duyet");
    setError("");
    setMsg("");
    try {
      await api.updateDraft(id, {
        draft: buildDraftPayload(),
        recompute_checklist: false,
        stage: "proposed",
      });
      const res = await api.proposeMaterials(id);
      setProposals(res.proposals || {});
      advanceStage(res.stage);
      setUsedMock(res.used_mock);
      setMsg(
        res.used_mock
          ? "Đã duyệt khung & đề xuất học liệu (mock fallback — chưa có API key thật). Chọn rồi bấm “Sinh học liệu”."
          : "Đã duyệt khung. AI đã đề xuất học liệu cho từng hoạt động — chọn rồi bấm “Sinh học liệu”.",
      );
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
      advanceStage(res.stage);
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

  // Bước 4 -> 6: sau khi đề xuất & chọn, SINH HỌC LIỆU thẳng (bỏ bước cấu hình thủ công —
  // dùng cấu hình mặc định). Phải đi NGẦM qua "configured" vì backend chỉ cho tiến 1 bước.
  // Vẫn vào được màn cấu hình qua stepper nếu muốn tinh chỉnh rồi sinh lại.
  async function generateFromProposals() {
    setBusy("genmat");
    setError("");
    setMsg("");
    try {
      await api.updateSelections(id, { selections, stage: "configured" });
      const res = await api.generateMaterials(id);
      setMaterials(res.materials || []);
      advanceStage(res.stage);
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
      advanceStage(res.stage);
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

  // Bước 7: GV sửa TAY 1 học liệu (bản HS + bản GV). Lưu xong reset approved -> duyệt lại.
  async function saveMatEdit(materialId, views) {
    setBusy(`save-${materialId}`);
    setError("");
    setMsg("");
    try {
      const res = await api.updateMaterial(id, materialId, views);
      setMaterials((ms) => ms.map((m) => (m.id === materialId ? res.material : m)));
      setMsg("Đã lưu chỉnh sửa học liệu. Hãy duyệt lại.");
      return true;
    } catch (e) {
      setError(e.message);
      return false;
    } finally {
      setBusy("");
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
      advanceStage(res.stage);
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
      advanceStage(res.stage);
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
        setReached(p.stage || "info");
        try {
          const d = await api.getDraft(id);
          setDraft(d.draft);
          setChecklist(d.checklist);
          setSources(d.source_chunks);
          setStage(d.stage || p.stage || "info");
          setReached(d.stage || p.stage || "info");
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

  // Progressive onboarding: lần ĐẦU (sau khi nhập thông tin) hỏi có muốn hướng dẫn không;
  // đồng ý thì chạy coach-mark từng bước (đã xem/đã tắt thì tự bỏ qua).
  useEffect(() => {
    if (!draft || busy === "generate" || previewOpen) return undefined;
    // Chưa được hỏi -> luôn hiện layout welcome trước (ưu tiên hơn skipAll cũ).
    if (!hasWelcomed()) {
      setShowWelcome(true);
      return undefined;
    }
    if (isSkipAll()) return undefined;
    const t = setTimeout(() => runTour(stage), 450);
    return () => clearTimeout(t);
  }, [stage, draft, busy, previewOpen]);

  // Overlay chờ khi bấm qua bước tiếp theo: hiện ngay khi busy là hành động chuyển bước,
  // giữ thêm 600ms sau khi xong để không bị nhấp nháy (vd mock trả về tức thì).
  useEffect(() => {
    if (STEP_WAIT_LABELS[busy]) {
      setWaitLabel(STEP_WAIT_LABELS[busy]);
      return undefined;
    }
    const t = setTimeout(() => setWaitLabel(""), 600);
    return () => clearTimeout(t);
  }, [busy]);

  // Chọn "Hướng dẫn": ghi nhớ đã hỏi rồi chạy tour của bước hiện tại.
  function acceptOnboarding() {
    setWelcomed();
    setShowWelcome(false);
    setTimeout(() => runTour(stage), 300);
  }
  // Chọn "Bỏ qua": ghi nhớ đã hỏi + tắt hẳn auto-tour.
  function skipOnboarding() {
    setWelcomed();
    setSkipAll(true);
    setShowWelcome(false);
  }

  const setField = (k, v) => {
    setDraft((d) => ({ ...d, [k]: v }));
    flagEdited(k);
  };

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

  // Payload cho panel xem trước: như buildDraftPayload nhưng KHÔNG ném lỗi khi JSON dở —
  // bỏ qua field hỏng để vẫn render được phần còn lại trong lúc GV đang gõ.
  function previewDraftPayload() {
    const out = { ...(draft || {}) };
    for (const k of JSON_FIELDS) {
      try {
        out[k] = JSON.parse(jsonText[k] || "[]");
      } catch {
        /* giữ giá trị cũ trong draft */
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

  // Sinh phân cấp 3 mức cho hoạt động Luyện tập (gọi AI), ghép vào procedure[i].phan_cap.
  async function genPhanCap(i, step) {
    setError("");
    setMsg("");
    setPhanCapBusy(i);
    try {
      const res = await api.generatePhanCap(id, {
        phase: step.phase || "",
        muc_tieu: step.muc_tieu || "",
        noi_dung: step.noi_dung || "",
        san_pham: step.san_pham || "",
      });
      setDraft((d) => ({
        ...d,
        procedure: (d.procedure || []).map((s, idx) =>
          idx === i ? { ...s, phan_cap: res.phan_cap } : s,
        ),
      }));
      setMsg(
        res.used_mock
          ? "Đã sinh phân cấp bài tập (mock fallback — chưa có API key thật)."
          : "Đã sinh phân cấp bài tập 3 mức.",
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setPhanCapBusy(-1);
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
      advanceStage("exported");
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
  // Nút bật/tắt "Xem trước bản in" — đặt chung trong nhóm side-actions của từng bước.
  // Là nút PHỤ (toggle): mở thì tô nhạt active, không cướp sự chú ý của nút chính mỗi màn.
  const previewBtn = (
    <button
      type="button"
      className={`btn block preview-toggle${previewOpen ? " active" : ""}`}
      onClick={() => setPreviewOpen((v) => !v)}
    >
      <Icon name="eye" /> {previewOpen ? "Ẩn xem trước" : "Xem trước bản in"}
    </button>
  );

  // Khi mở xem trước, sidebar (chứa nút) bị ẩn nên gom NÚT CHÍNH của bước hiện tại vào
  // 1 thanh dính trên đỉnh cột trái — luôn thấy, không bị đẩy xuống đáy.
  const selectedCount = Object.values(selections || {}).reduce(
    (n, phase) => n + Object.values(phase || {}).filter((x) => x?.selected).length,
    0,
  );
  const approvedCount = materials.filter((m) => m.approved).length;
  const hasProposals = Object.keys(proposals || {}).length > 0;
  // Luồng Flow quản lý phiếu học tập như HỌC LIỆU (ra Phụ lục) -> ẩn ô phiếu inline rỗng
  // ở mục III cho đỡ rối/tránh trùng. Luồng "Sinh nhanh" (one-shot) không có học liệu/đề
  // xuất nên vẫn giữ ô phiếu inline như cũ.
  const isFlowDraft = hasProposals || materials.length > 0;
  const barToggle = (
    <button type="button" className="btn btn-sm preview-toggle active" onClick={() => setPreviewOpen(false)}>
      <Icon name="eye" /> Ẩn xem trước
    </button>
  );
  const spin = <Icon name="clock" className="spin" />;
  function renderActionBar() {
    if (stage === "skeleton")
      return (
        <>
          <button className="btn btn-sm btn-primary" onClick={duyetKhung} disabled={Boolean(busy)}>
            {busy === "duyet" ? spin : <Icon name="check" />} {busy === "duyet" ? "Đang đề xuất học liệu…" : "Duyệt khung →"}
          </button>
          {barToggle}
        </>
      );
    if (stage === "proposed")
      return hasProposals ? (
        <>
          <button className="btn btn-sm" onClick={propose} disabled={Boolean(busy)}>
            {busy === "propose" ? spin : <Icon name="sparkles" />} Tạo lại đề xuất
          </button>
          <button className="btn btn-sm btn-primary" onClick={generateFromProposals} disabled={Boolean(busy) || selectedCount === 0}>
            {busy === "genmat" ? spin : <Icon name="sparkles" />} {busy === "genmat" ? "Đang sinh…" : "Sinh học liệu"}
          </button>
          {barToggle}
        </>
      ) : (
        <>
          <button className="btn btn-sm btn-primary" onClick={propose} disabled={Boolean(busy)}>
            {busy === "propose" ? spin : <Icon name="sparkles" />} {busy === "propose" ? "Đang đề xuất…" : "AI đề xuất học liệu"}
          </button>
          {barToggle}
        </>
      );
    if (stage === "configured")
      return (
        <>
          <button className="btn btn-sm btn-primary" onClick={genMaterials} disabled={Boolean(busy)}>
            {busy === "genmat" ? spin : <Icon name="sparkles" />} {busy === "genmat" ? "Đang sinh…" : "Sinh học liệu"}
          </button>
          {barToggle}
        </>
      );
    if (stage === "generated")
      return (
        <>
          <button className="btn btn-sm" onClick={genMaterials} disabled={Boolean(busy)}>
            {busy === "genmat" ? spin : <Icon name="sparkles" />} Sinh lại tất cả
          </button>
          <button className="btn btn-sm btn-primary" onClick={syncGiaoAn} disabled={Boolean(busy) || approvedCount === 0}>
            {busy === "sync" ? spin : <Icon name="check" />} {busy === "sync" ? "Đang đồng bộ…" : "Đồng bộ →"}
          </button>
          {barToggle}
        </>
      );
    // Màn editor đầy đủ (synced/checked/exported): lưu + xuất file.
    return (
      <>
        <button className="btn btn-sm btn-primary" onClick={() => save()} disabled={busy === "save"}>
          {busy === "save" ? spin : <Icon name="save" />} Lưu draft
        </button>
        <button className="btn btn-sm btn-cta" onClick={exportDocx} disabled={busy === "export"}>
          {busy === "export" ? spin : <Icon name="download" />} Export DOCX
        </button>
        {barToggle}
      </>
    );
  }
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
          {draft && stage === "skeleton" && (
            <button className="btn" onClick={generate} disabled={Boolean(busy)} title="Bỏ qua flow, sinh đầy đủ giáo án + học liệu + quiz">
              <Icon name="zap" /> Sinh nhanh toàn bộ
            </button>
          )}
          {draft && busy !== "generate" && hasTour(stage) && (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => runTour(stage, { force: true })}
              title="Xem lại hướng dẫn bước này"
            >
              <Icon name="bulb" /> Hướng dẫn
            </button>
          )}
        </div>
      </div>

      {draft && busy !== "generate" && (
        <FlowStepper
          stage={stage}
          reached={reached}
          onJump={(key) => key !== "info" && setStage(key)}
        />
      )}

      {/* Đang xem lại một bước CŨ hơn tiến độ thực: nhắc rõ + nút tiện quay lại bước hiện tại. */}
      {draft && busy !== "generate" && stageIdx(stage) < stageIdx(reached) && (
        <div className="review-banner">
          <Icon name="eye" />
          <span>
            Bạn đang <b>xem lại</b> bước “{STAGE_LABELS[stage]}”. Nội dung vẫn được giữ nguyên —
            xem/sửa thoải mái rồi quay lại tiếp tục.
          </span>
          <button className="btn btn-sm btn-primary" onClick={() => setStage(reached)}>
            Trở lại “{STAGE_LABELS[reached]}” <Icon name="arrowRight" />
          </button>
        </div>
      )}

      {/* Cảnh báo "luôn cần" thu gọn thành chip — bấm mới bung, không chiếm cả dòng. */}
      <div className="notice-chips">
        <InfoChip icon="shield" label="Lưu ý an toàn" tone="warn">
          Nội dung thí nghiệm, hóa chất, phương trình và đáp án do AI tạo — giáo viên cần
          kiểm tra trước khi dùng.
        </InfoChip>
        {usedMock && (
          <InfoChip icon="warning" label="Dùng mock" tone="warn">
            Một phần nội dung dùng <b>mock fallback</b> (chưa có API key thật hoặc LLM lỗi).
          </InfoChip>
        )}
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          <Icon name="warning" /> {error}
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

      <div className={`work-area${previewOpen && draft ? " with-preview" : ""}`}>
        <div className="work-col">
      {previewOpen && draft && busy !== "generate" && (
        <div className="stage-actionbar">{renderActionBar()}</div>
      )}
      {busy === "generate" ? (
        <GenerateProgress />
      ) : !draft ? (
        <div className="path-choose">
          <div className="path-head">
            <h2>Bắt đầu soạn giáo án</h2>
            <p className="muted">
              Chọn cách bạn muốn AI hỗ trợ — bạn luôn chỉnh sửa lại được sau đó.
            </p>
          </div>
          <div className="path-grid">
            <div className="path-card recommended">
              <span className="path-badge">Khuyên dùng</span>
              <span className="path-ic">
                <Icon name="list" />
              </span>
              <h3>Soạn theo từng bước</h3>
              <p className="path-desc">
                AI dựng khung trước, gợi ý học liệu cho từng hoạt động để bạn duyệt và
                chọn. Kiểm soát từng phần, bám sát SGK.
              </p>
              <ul className="path-steps">
                <li>
                  <Icon name="check" /> Sinh khung: mục tiêu · thiết bị · tiến trình
                </li>
                <li>
                  <Icon name="check" /> Duyệt &amp; chọn học liệu từng hoạt động
                </li>
                <li>
                  <Icon name="check" /> Sinh nội dung · kiểm tra · xuất file
                </li>
              </ul>
              <button
                className="btn btn-primary block"
                onClick={genSkeleton}
                disabled={Boolean(busy)}
              >
                {busy === "skeleton" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
                {busy === "skeleton" ? "Đang tạo khung…" : "Tạo khung giáo án"}
              </button>
            </div>

            <div className="path-card">
              <span className="path-ic alt">
                <Icon name="zap" />
              </span>
              <h3>Sinh nhanh toàn bộ</h3>
              <p className="path-desc">
                Bỏ qua các bước duyệt — AI sinh đầy đủ giáo án, học liệu và câu hỏi
                trong một lần. Nhanh nhưng ít kiểm soát hơn.
              </p>
              <ul className="path-steps">
                <li>
                  <Icon name="check" /> Một lần bấm, có ngay bản nháp đầy đủ
                </li>
                <li>
                  <Icon name="check" /> Hợp khi cần xem nhanh hoặc demo
                </li>
                <li className="muted-step">
                  <Icon name="info" /> Vẫn sửa lại được trong trình soạn
                </li>
              </ul>
              <button className="btn block" onClick={generate} disabled={Boolean(busy)}>
                {busy === "generate" ? <Icon name="clock" className="spin" /> : <Icon name="zap" />}
                {busy === "generate" ? "Đang sinh…" : "Sinh nhanh toàn bộ"}
              </button>
            </div>
          </div>
        </div>
      ) : stage === "skeleton" ? (
        <SkeletonStage
          draft={draft}
          setField={setField}
          onDuyet={duyetKhung}
          busy={busy}
          previewBtn={previewBtn}
        />
      ) : stage === "proposed" ? (
        <ProposeStage
          draft={draft}
          proposals={proposals}
          selections={selections}
          onPropose={propose}
          onToggle={toggleSelect}
          onGenerate={generateFromProposals}
          busy={busy}
          previewBtn={previewBtn}
        />
      ) : stage === "configured" ? (
        <ConfigureStage
          draft={draft}
          proposals={proposals}
          selections={selections}
          onSetConfig={setConfig}
          onGenerate={genMaterials}
          busy={busy}
          previewBtn={previewBtn}
        />
      ) : stage === "generated" ? (
        <GeneratedView
          materials={materials}
          busy={busy}
          onApprove={approveMat}
          onRegen={regenMat}
          onSaveEdit={saveMatEdit}
          onRegenerateAll={genMaterials}
          onSync={syncGiaoAn}
          previewBtn={previewBtn}
        />
      ) : (
        <div className="editor-layout">
          <div className="editor-main">
            <EditorSection num="I" title="Mục tiêu bài học" hint="Tổng quan và mục tiêu theo CV 5512.">
              <Field icon="file" label="Tổng quan" {...fp("lesson_overview")}>
                <textarea rows={3} value={draft.lesson_overview || ""} onChange={(e) => setField("lesson_overview", e.target.value)} />
              </Field>

              <Field icon="check" label="Mục tiêu (CV 5512 — mỗi dòng 1)" {...fp("objectives")}>
                <ObjectivesEditor value={draft.objectives} onChange={(v) => setField("objectives", v)} />
              </Field>
            </EditorSection>

            <EditorSection num="II" title="Thiết bị dạy học & học liệu" hint="AI đề xuất, bạn sửa được — mỗi dòng một mục.">
              <Field icon="dashboard" label="Thiết bị & học liệu" {...fp("materials")}>
                <textarea rows={3} value={arrToLines(draft.materials)} onChange={(e) => setField("materials", linesToArr(e.target.value))} />
              </Field>

              <Field icon="shield" label="Lưu ý an toàn (mỗi dòng 1)" {...fp("safety_notes")}>
                <textarea rows={3} value={arrToLines(draft.safety_notes)} onChange={(e) => setField("safety_notes", linesToArr(e.target.value))} />
              </Field>
            </EditorSection>

            <EditorSection num="III" title="Tiến trình dạy học" hint="Các hoạt động và thời lượng (mục tiêu · nội dung · sản phẩm · tổ chức).">
              <Field icon="clock" label="Tiến trình (45 phút)" {...fp("procedure")}>
                <ProcedureEditor value={draft.procedure || []} onChange={(v) => setField("procedure", v)} onGenPhieu={genPhieu} phieuBusy={phieuBusy} onGenPhanCap={genPhanCap} phanCapBusy={phanCapBusy} isFlow={isFlowDraft} />
              </Field>
            </EditorSection>

            <EditorSection title="Phân hóa & câu hỏi đánh giá" hint="Phân hóa theo trình độ và bộ câu hỏi trắc nghiệm.">
              <Field icon="dashboard" label="Phân hóa" {...fp("differentiation")}>
                <DiffEditor value={draft.differentiation || {}} onChange={(v) => setField("differentiation", v)} />
              </Field>

              {JSON_FIELDS.map((k) => (
                <Field key={k} icon="file" label={JSON_LABELS[k] || k} {...fp(k)}>
                  <p className="muted small field-hint">
                    <Icon name="info" /> Định dạng nâng cao (JSON) — chỉnh khi cần; sai cú pháp sẽ báo đỏ.
                  </p>
                  <textarea
                    className={jsonErr[k] ? "json json-bad" : "json"}
                    rows={8}
                    value={jsonText[k] || ""}
                    onChange={(e) => {
                      setJsonText({ ...jsonText, [k]: e.target.value });
                      flagEdited(k);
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
            </EditorSection>

            <EditorSection title="Học liệu bổ trợ" hint="Dàn ý slide và bài tập về nhà.">
              <Field icon="dashboard" label="Slide outline (mỗi dòng 1)" {...fp("slide_outline")}>
                <textarea rows={4} value={arrToLines(draft.slide_outline)} onChange={(e) => setField("slide_outline", linesToArr(e.target.value))} />
              </Field>

              <Field icon="file" label="Bài tập về nhà" {...fp("homework")}>
                <textarea rows={2} value={draft.homework || ""} onChange={(e) => setField("homework", e.target.value)} />
              </Field>
            </EditorSection>
          </div>

          <aside className="editor-side">
            <div className="card sticky">
              <h3>Hành động</h3>
              <div className="side-actions">
                {previewBtn}
                <button className="btn btn-primary block" data-tour="primary-action" onClick={() => save()} disabled={busy === "save"}>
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
        {previewOpen && draft && (
          <DocxPreviewPanel
            project={project}
            draft={previewDraftPayload()}
            checklist={checklist}
            materials={materials}
            flash={lastEdited}
            stage={stage}
            onClose={() => setPreviewOpen(false)}
          />
        )}
      </div>

      <Toast message={msg} onClose={() => setMsg("")} />
      {showWelcome && (
        <OnboardingWelcome onAccept={acceptOnboarding} onSkip={skipOnboarding} />
      )}
      {waitLabel && <StepWaiting label={waitLabel} />}
    </div>
  );
}

// Bước 2 (flow): màn KHUNG giáo án — chỉ mục tiêu + thiết bị dự kiến + tiến trình
// (mục tiêu/nội dung/sản phẩm). CHƯA có phiếu/video/quiz (chọn ở bước sau).
function SkeletonStage({ draft, setField, onDuyet, busy, previewBtn }) {
  const procedure = draft.procedure || [];
  const total = procedure.reduce((sum, s) => sum + (Number(s.duration_minutes) || 0), 0);
  return (
    <div className="editor-layout">
      <div className="editor-main">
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
            <button className="btn btn-primary block" data-tour="primary-action" onClick={onDuyet} disabled={Boolean(busy)}>
              {busy === "duyet" ? <Icon name="clock" className="spin" /> : <Icon name="check" />}
              {busy === "duyet" ? "Đang đề xuất học liệu…" : "Duyệt khung →"}
            </button>
            {previewBtn}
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

// Bước 3-4 (flow): màn ĐỀ XUẤT học liệu theo hoạt động + GV chọn nhanh, rồi sinh thẳng.
function ProposeStage({ draft, proposals, selections, onPropose, onToggle, onGenerate, busy, previewBtn }) {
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
                    <li key={it.id} className={`proposal-item${checked ? " selected" : ""}`}>
                      <label className="proposal-label">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => onToggle(pid, it.id)}
                        />
                        <span className="proposal-body">
                          <span className="proposal-title">
                            <b>{it.label}</b>
                            {it.duration_minutes ? (
                              <span className="proposal-dur">~{it.duration_minutes} phút</span>
                            ) : null}
                          </span>
                          {it.purpose ? (
                            <span className="proposal-purpose muted small">{it.purpose}</span>
                          ) : null}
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
            Đã chọn <b>{selectedCount}</b> học liệu. AI chỉ sinh những gì bạn chọn. Muốn tinh
            chỉnh (số câu, số nhiệm vụ…) thì mở bước “Chọn &amp; cấu hình” trên thanh tiến trình.
          </p>
          <div className="side-actions">
            <button className="btn block" onClick={onPropose} disabled={Boolean(busy)}>
              {busy === "propose" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {busy === "propose" ? "Đang đề xuất…" : "Tạo lại đề xuất"}
            </button>
            <button
              className="btn btn-primary block"
              data-tour="primary-action"
              onClick={onGenerate}
              disabled={Boolean(busy) || selectedCount === 0}
            >
              {busy === "genmat" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {busy === "genmat" ? "Đang sinh…" : "Sinh học liệu"}
            </button>
            {previewBtn}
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
function ConfigureStage({ draft, proposals, selections, onSetConfig, onGenerate, busy, previewBtn }) {
  const selected = collectSelected(draft, proposals, selections);
  return (
    <div className="editor-layout">
      <div className="editor-main">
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
              data-tour="primary-action"
              onClick={onGenerate}
              disabled={Boolean(busy) || selected.length === 0}
            >
              {busy === "genmat" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {busy === "genmat" ? "Đang sinh…" : "Sinh học liệu"}
            </button>
            {previewBtn}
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
function GeneratedView({ materials, busy, onApprove, onRegen, onSaveEdit, onRegenerateAll, onSync, previewBtn }) {
  const approvedCount = materials.filter((m) => m.approved).length;
  return (
    <div className="editor-layout">
      <div className="editor-main">
        {materials.map((m) => (
          <MaterialCard
            key={m.id}
            m={m}
            busy={busy}
            onApprove={onApprove}
            onRegen={onRegen}
            onSaveEdit={onSaveEdit}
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
              data-tour="primary-action"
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
            {previewBtn}
          </div>
        </div>
      </aside>
    </div>
  );
}

function MaterialCard({ m, busy, onApprove, onRegen, onSaveEdit }) {
  const [instruction, setInstruction] = useState("");
  // Chế độ sửa tay: giữ bản nháp 2 view, lưu mới ghi DB; Hủy bỏ thay đổi.
  const [editing, setEditing] = useState(false);
  const [edit, setEdit] = useState(null);
  const regenBusy = busy === `regen-${m.id}`;
  const saveBusy = busy === `save-${m.id}`;

  function startEdit() {
    setEdit({
      student_view: JSON.parse(JSON.stringify(m.student_view || {})),
      teacher_view: JSON.parse(JSON.stringify(m.teacher_view || {})),
    });
    setEditing(true);
  }
  async function save() {
    const ok = await onSaveEdit(m.id, edit);
    if (ok) setEditing(false);
  }

  return (
    <div className={`field-block card${m.approved ? " material-approved" : ""}${editing ? " material-editing" : ""}`}>
      <div className="material-head">
        <p className="field-label" style={{ margin: 0 }}>
          <Icon name="file" /> {m.title}
          <span className="muted small"> · {m.type}</span>
        </p>
        {editing ? (
          <div className="material-edit-actions">
            <button type="button" className="btn btn-sm" disabled={Boolean(busy)} onClick={() => setEditing(false)}>
              Hủy
            </button>
            <button type="button" className="btn btn-sm btn-primary" disabled={Boolean(busy)} onClick={save}>
              {saveBusy ? <Icon name="clock" className="spin" /> : <Icon name="check" />}
              {saveBusy ? "Đang lưu…" : "Lưu"}
            </button>
          </div>
        ) : (
          <div className="material-head-right">
            <button type="button" className="btn btn-sm btn-ghost" disabled={Boolean(busy)} onClick={startEdit}>
              <Icon name="edit" /> Sửa
            </button>
            <label className="material-approve small">
              <input
                type="checkbox"
                checked={Boolean(m.approved)}
                onChange={(e) => onApprove(m.id, e.target.checked)}
              />
              <span>{m.approved ? "Đã duyệt" : "Duyệt"}</span>
            </label>
          </div>
        )}
      </div>
      <div className={`material-views${editing ? " editing" : ""}`}>
        <div className="material-view">
          <h4 className="small">Bản học sinh</h4>
          {editing ? (
            <EditableView
              view={edit.student_view}
              onChange={(v) => setEdit((e) => ({ ...e, student_view: v }))}
            />
          ) : (
            <MaterialView view={m.student_view} />
          )}
        </div>
        <div className="material-view">
          <h4 className="small">Bản giáo viên</h4>
          {editing ? (
            <EditableView
              view={edit.teacher_view}
              onChange={(v) => setEdit((e) => ({ ...e, teacher_view: v }))}
            />
          ) : (
            <MaterialView view={m.teacher_view} />
          )}
        </div>
      </div>
      {!editing && (
        <div className="material-regen">
          <input
            type="text"
            placeholder="Yêu cầu AI sửa (vd: làm dễ hơn cho lớp 9)…"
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
            {regenBusy ? "Đang sinh…" : "AI sinh lại"}
          </button>
        </div>
      )}
    </div>
  );
}

// Nhãn tiếng Việt cho các khóa JSON của học liệu (student_view/teacher_view) — tránh hiện
// key thô như "tasks"/"answers". Khóa lạ -> tự "humanize" (bỏ _, viết hoa đầu).
const MV_LABELS = {
  tasks: "Nhiệm vụ", questions: "Câu hỏi", question: "Câu hỏi", answers: "Đáp án",
  answer: "Đáp án", answer_key: "Đáp án", options: "Lựa chọn", explanation: "Giải thích",
  instructions: "Hướng dẫn tổ chức", differentiation: "Phân hóa", note: "Lưu ý",
  before: "Trước khi xem", during: "Khi xem", after: "Sau khi xem",
  offline_plan: "Phương án khi mất mạng", description: "Mô tả", blanks: "Ô cần điền",
  situation: "Tình huống", product: "Yêu cầu sản phẩm", checklist: "Tiêu chí đánh giá",
  guidance: "Gợi ý chấm", criteria: "Tiêu chí", rules: "Luật chơi", content: "Nội dung",
  setup: "Chuẩn bị", quiz: "Câu hỏi trắc nghiệm", tieu_chi: "Tiêu chí", id: "Số",
  image_url: "Hình minh họa", image: "Hình minh họa",
};

function mvLabel(k) {
  return MV_LABELS[k] || String(k).replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}

// Giá trị là ẢNH (data URI base64 do AI sinh, hoặc URL ảnh) -> render <img> thay vì chữ.
function isImageValue(k, v) {
  if (typeof v !== "string") return false;
  if (v.startsWith("data:image")) return true;
  return (k === "image_url" || k === "image") && /^https?:\/\//.test(v);
}

// Render linh hoạt 1 view (student_view / teacher_view): object -> các mục có nhãn; mảng -> bullet.
function MaterialView({ view }) {
  const entries = Object.entries(view || {});
  if (entries.length === 0) return <p className="muted small">—</p>;
  return (
    <div className="mv">
      {entries.map(([k, v]) => (
        <div key={k} className="mv-block">
          <span className="mv-key">{mvLabel(k)}</span>
          {isImageValue(k, v) ? (
            <img className="mv-img" src={v} alt={mvLabel(k)} />
          ) : (
            <MaterialValue value={v} />
          )}
        </div>
      ))}
    </div>
  );
}

function MaterialValue({ value }) {
  if (Array.isArray(value)) {
    if (value.length === 0) return <p className="mv-text muted small">—</p>;
    return (
      <ul className="mv-list">
        {value.map((item, i) =>
          item && typeof item === "object" ? (
            <li key={i} className="mv-obj">
              <MaterialView view={item} />
            </li>
          ) : (
            <li key={i}>{String(item)}</li>
          ),
        )}
      </ul>
    );
  }
  if (value && typeof value === "object") {
    return <MaterialView view={value} />;
  }
  return <p className="mv-text">{String(value)}</p>;
}

// Textarea tự giãn cao theo nội dung — gõ tới đâu cao tới đó, không phải kéo tay.
function AutoTextarea({ value, onChange }) {
  const ref = useRef(null);
  const resize = (el) => {
    if (el) {
      el.style.height = "auto";
      el.style.height = `${el.scrollHeight}px`;
    }
  };
  useEffect(() => resize(ref.current), [value]);
  return (
    <textarea
      ref={ref}
      className="mv-edit-input"
      rows={1}
      value={value}
      onChange={onChange}
      onInput={(e) => resize(e.target)}
    />
  );
}

// ---- Sửa tay học liệu (Bước 7): editor đệ quy theo đúng cấu trúc student_view/teacher_view.
// object -> mỗi khóa 1 ô; mảng -> danh sách ô (thêm/xóa dòng); scalar -> textarea. onChange
// trả về giá trị MỚI (immutable) để cha ghép lại — không sửa tại chỗ.
function EditableView({ view, onChange }) {
  const entries = Object.entries(view || {});
  if (entries.length === 0) return <p className="muted small">Không có nội dung để sửa.</p>;
  return (
    <div className="mv mv-edit">
      {entries.map(([k, v]) => (
        <div key={k} className="mv-block">
          <span className="mv-key">{mvLabel(k)}</span>
          {isImageValue(k, v) ? (
            <div className="mv-img-edit">
              <img className="mv-img" src={v} alt={mvLabel(k)} />
              <p className="muted small">Ảnh do AI sinh — bấm “AI sinh lại” để đổi, hoặc xóa.</p>
              <button
                type="button"
                className="btn btn-sm btn-danger"
                onClick={() => onChange({ ...view, [k]: "" })}
              >
                <Icon name="trash" /> Xóa ảnh
              </button>
            </div>
          ) : (
            <EditableValue value={v} onChange={(nv) => onChange({ ...view, [k]: nv })} />
          )}
        </div>
      ))}
    </div>
  );
}

function EditableValue({ value, onChange }) {
  if (Array.isArray(value)) {
    const replace = (i, nv) => onChange(value.map((x, j) => (j === i ? nv : x)));
    const remove = (i) => onChange(value.filter((_, j) => j !== i));
    // Thêm dòng cùng "kiểu" với phần tử hiện có (object -> {}, còn lại -> "").
    const add = () => onChange([...value, value.some((x) => x && typeof x === "object") ? {} : ""]);
    return (
      <div className="mv-edit-list">
        {value.map((item, i) =>
          item && typeof item === "object" ? (
            <div key={i} className="mv-edit-obj">
              <EditableView view={item} onChange={(nv) => replace(i, nv)} />
              <button type="button" className="mv-del" title="Xóa" onClick={() => remove(i)}>
                <Icon name="trash" />
              </button>
            </div>
          ) : (
            <div key={i} className="mv-edit-row">
              <AutoTextarea value={String(item ?? "")} onChange={(e) => replace(i, e.target.value)} />
              <button type="button" className="mv-del" title="Xóa dòng" onClick={() => remove(i)}>
                <Icon name="trash" />
              </button>
            </div>
          ),
        )}
        <button type="button" className="btn btn-sm mv-add" onClick={add}>
          <Icon name="plus" /> Thêm dòng
        </button>
      </div>
    );
  }
  if (value && typeof value === "object") {
    return <EditableView view={value} onChange={onChange} />;
  }
  // scalar: giữ kiểu số nếu gốc là số (vd id câu hỏi) để export không lệch.
  const isNum = typeof value === "number";
  return (
    <AutoTextarea
      value={String(value ?? "")}
      onChange={(e) =>
        onChange(
          isNum && e.target.value.trim() !== "" && !Number.isNaN(Number(e.target.value))
            ? Number(e.target.value)
            : e.target.value,
        )
      }
    />
  );
}

// Nhóm các field của editor đầy đủ theo mục giáo án CV 5512 (I/II/III + bổ trợ) để
// GV dễ định vị thay vì cuộn 1 danh sách phẳng. num rỗng = mục bổ trợ (không đánh số).
function EditorSection({ num, title, hint, children }) {
  return (
    <section className="ed-section">
      <header className="ed-section-head">
        {num ? <span className="ed-section-num">{num}</span> : <span className="ed-section-bullet" />}
        <div className="ed-section-heads">
          <h2 className="ed-section-title">{title}</h2>
          {hint && <p className="ed-section-hint">{hint}</p>}
        </div>
      </header>
      <div className="ed-section-body">{children}</div>
    </section>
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

// Chỉ hoạt động Luyện tập mới có phân cấp 3 mức bài tập.
const isLuyenTapPhase = (phase) => (phase || "").toLowerCase().includes("luyện tập");
const PHAN_CAP_PARTS = [
  ["ho_tro", "Mức hỗ trợ", "Câu hỏi cơ bản, có gợi ý, bảng điền khuyết hoặc ví dụ mẫu."],
  ["dat_yeu_cau", "Mức đạt yêu cầu", "Bài tập chuẩn phần lớn học sinh cần hoàn thành."],
  ["mo_rong", "Mức mở rộng/thử thách", "Giải thích sâu, liên hệ hoặc xử lý tình huống mới."],
];

function ProcedureEditor({ value, onChange, onGenPhieu, phieuBusy, onGenPhanCap, phanCapBusy, isFlow }) {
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
            {!isFlow && (
              <button type="button" className="btn btn-sm btn-danger" onClick={() => remove(i)} aria-label="Xóa hoạt động">
                <Icon name="trash" />
              </button>
            )}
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
          {!isWarmupPhase(s.phase) && (!isFlow || s.phieu_hoc_tap?.length > 0) && (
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
          {isLuyenTapPhase(s.phase) && (
            <div className="proc-field proc-phancap">
              <label className="small">Phân hóa bài tập — 3 mức</label>
              <div className="phancap-grid">
                {PHAN_CAP_PARTS.map(([k, label, hint]) => (
                  <div key={k} className="phancap-item">
                    <label className="small phancap-lvl">{label}</label>
                    <textarea
                      rows={2}
                      placeholder={hint}
                      value={(s.phan_cap || {})[k] || ""}
                      onChange={(e) => update(i, "phan_cap", { ...(s.phan_cap || {}), [k]: e.target.value })}
                      aria-label={label}
                    />
                  </div>
                ))}
              </div>
              <button
                type="button"
                className="btn btn-sm btn-ghost"
                disabled={phanCapBusy === i}
                onClick={() => onGenPhanCap(i, s)}
              >
                {phanCapBusy === i ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
                {phanCapBusy === i ? "Đang sinh…" : "AI sinh phân cấp 3 mức"}
              </button>
            </div>
          )}
        </div>
      ))}
      {isFlow ? (
        <p className="muted small">
          Cấu trúc hoạt động được giữ cố định theo <b>Khung</b> đã sinh, để không gãy liên kết
          với Phụ lục học liệu. Bạn vẫn sửa được nội dung từng hoạt động.
        </p>
      ) : (
        <button type="button" className="btn btn-sm" onClick={add}>
          <Icon name="plus" /> Thêm hoạt động
        </button>
      )}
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
