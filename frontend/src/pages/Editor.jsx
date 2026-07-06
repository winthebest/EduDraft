import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import DocxPreviewPanel, { GiaoAnDoc } from "../components/DocxPreviewPanel.jsx";
import ExportPanel from "../components/ExportPanel.jsx";
import SlideInputDialog from "../components/SlideInputDialog.jsx";
import { FEATURE_SLIDES, FEATURE_SLIDE_STUDIO } from "../flags.js";
import FlowStepper from "../components/FlowStepper.jsx";
import Header from "../components/Header.jsx";
import Icon from "../components/Icon.jsx";
import QualityPanel from "../components/QualityPanel.jsx";
import InfoChip from "../components/InfoChip.jsx";
import StepGuide from "../components/StepGuide.jsx";
import StepWaiting from "../components/StepWaiting.jsx";
import Toast from "../components/Toast.jsx";
import { useGeneration } from "../generation.jsx";
import { hasSeenTour, hasTour, isSkipAll, runTour, setSkipAll, stopTour } from "../onboarding.js";
import RichTextCell from "../components/RichTextCell.jsx";
import AdvancedEditMenu from "../components/AdvancedEditMenu.jsx";
import { richToPlain, sigText } from "../richtext.js";

const linesToArr = (s) => s.split("\n").map((x) => x.trim()).filter(Boolean);
const arrToLines = (a) => (Array.isArray(a) ? a.join("\n") : "");

// Chữ ký phụ thuộc khung -> học liệu -> đồng bộ (CẢNH BÁO DÂY CHUYỀN). PHẢI khớp y hệt
// backend (src/api/lesson/flow.py: _skel_sig / _sync_sig) — chuỗi thường, không hash — để so
// chữ ký đã "đóng dấu" (draft._mat_skel_sig / draft._sync_mat_sig) với hiện tại.
// Ô rich text (RTE): sigText bỏ tag như _sig_text backend — đổi ĐỊNH DẠNG không kích
// hoạt banner "khung đổi", đổi NỘI DUNG thì vẫn.
function skelSig(draft) {
  return (draft?.procedure || [])
    .map((s) =>
      [
        s.phase_id || "",
        sigText(s.muc_tieu),
        sigText(s.noi_dung),
        sigText(s.san_pham),
      ].join("|"),
    )
    .join("§");
}
function syncSig(materials) {
  return (materials || [])
    .filter((m) => m.approved)
    .map((m) => `${m.id || ""}:${parseInt(m.rev, 10) || 0}`)
    .sort()
    .join(",");
}
// Giá trị (chuỗi/mảng/đối tượng lồng) có nội dung thực hay không — dùng để hỏi trước khi ghi đè.
function fieldNonEmpty(v) {
  if (v == null) return false;
  if (typeof v === "string") return v.trim().length > 0;
  if (Array.isArray(v)) return v.length > 0;
  if (typeof v === "object") return Object.values(v).some(fieldNonEmpty);
  return Boolean(v);
}

// Textarea "mỗi dòng 1 mục": GIỮ chuỗi gõ thô ở local state, chỉ đẩy MẢNG đã chuẩn hóa
// (trim + bỏ dòng rỗng) ra ngoài để lưu. Nếu controlled trực tiếp value={arrToLines(...)}
// thì vòng text→mảng→text sẽ NUỐT dấu cách cuối dòng (trim) và dòng trống (filter) ngay khi
// gõ -> không cách/không xuống dòng được. Đây là cách sửa.
function LinesTextarea({ value, onChange, ...rest }) {
  const [text, setText] = useState(() => arrToLines(value));
  // Đồng bộ lại khi value đổi TỪ NGOÀI (vd "Sinh lại"); so theo nội dung đã chuẩn hóa để
  // không ghi đè lúc đang gõ (trailing space / dòng trống chưa tạo phần tử mảng mới).
  useEffect(() => {
    if (arrToLines(linesToArr(text)) !== arrToLines(value)) setText(arrToLines(value));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);
  return (
    <textarea
      {...rest}
      value={text}
      onChange={(e) => {
        setText(e.target.value);
        onChange(linesToArr(e.target.value));
      }}
    />
  );
}

// Không còn field nào chỉnh bằng JSON thô — quiz/answer_key đã có QuizEditor thân thiện.
// Giữ mảng rỗng để cơ chế build/preview/regen vẫn an toàn nếu sau này thêm field JSON.
const JSON_FIELDS = [];

// Thứ tự giai đoạn flow (khớp STAGE_ORDER backend) — để tính mốc xa nhất đã đạt.
const STAGE_ORDER = [
  "info", "skeleton", "proposed", "configured", "generated", "synced", "checked", "exported",
];
const stageIdx = (s) => Math.max(0, STAGE_ORDER.indexOf(s));
// Bước "configured" (cấu hình) đã GỘP vào "proposed" (Chọn & cấu hình chung 1 màn) -> khi hiển
// thị quy về "proposed". Backend vẫn giữ stage configured (đi ngầm khi sinh học liệu).
const normStage = (s) => (s === "configured" ? "proposed" : s || "info");
// Các hành động "bấm qua bước tiếp theo" -> hiện overlay chờ. Map busy -> câu chờ.
// KHÔNG có "skeleton": bước khung hiện KhungLoading tại chỗ (streaming), không che modal.
// Bước đề xuất (duyet/propose/capnhat) vẫn có nhãn cho GIAI ĐOẠN kiểm tra khung; khi đã vào
// màn Chọn học liệu thì overlay tự tắt (proposePending) để nhường ProposeLoading.
const STEP_WAIT_LABELS = {
  duyet: "Đang kiểm tra khung…",
  propose: "Đang đề xuất học liệu…",
  genmat: "Đang tạo học liệu…",
  sync: "Đang đồng bộ học liệu vào giáo án…",
  capnhat: "Đang kiểm tra khung…",
};
// Nhãn + tông màu trạng thái giáo án cho header (thay chữ "draft" trơ trọi).
const STATUS_META = {
  draft: { label: "Bản nháp", cls: "draft" },
  reviewed: { label: "Đã duyệt", cls: "reviewed" },
  exported: { label: "Đã xuất", cls: "exported" },
};

export default function Editor() {
  const { id } = useParams();
  const navigate = useNavigate();
  const generateInFlight = useRef(false);
  const [project, setProject] = useState(null);
  const [draft, setDraft] = useState(null);
  const [checklist, setChecklist] = useState([]);
  const [sources, setSources] = useState([]);
  const [warnings, setWarnings] = useState([]);
  const [usedMock, setUsedMock] = useState(false);
  const [jsonText, setJsonText] = useState({});
  const [status, setStatus] = useState("draft");
  // Vị trí trong flow tạo giáo án theo giai đoạn (info -> skeleton -> proposed -> …).
  const [stage, setStage] = useState("info");
  // Mốc xa nhất đã đạt — cho phép quay lại XEM bước trước rồi tiến lại mà không làm lại.
  const [reached, setReached] = useState("info");
  // Panel xem trước bản in (DOCX) hiển thị song song bên phải ở mọi giai đoạn.
  const [previewOpen, setPreviewOpen] = useState(false);
  // Layout hỏi "có muốn nhận hướng dẫn?" — chỉ 1 lần sau khi nhập thông tin.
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
  // Bước Kiểm tra: kết quả chấm chất lượng (null = chưa chấm / đã bị huỷ do sửa).
  const [evaluation, setEvaluation] = useState(null);
  const [busy, setBusy] = useState("");
  const [detailsPending, setDetailsPending] = useState(false); // nấc 2 đợt 2: b/c đang điền -> shimmer
  const [genPending, setGenPending] = useState(0); // số học liệu còn đang sinh -> card shimmer
  const [proposePending, setProposePending] = useState(false); // đang AI đề xuất học liệu -> ProposeLoading
  const [msg, setMsg] = useState("");
  const [warn, setWarn] = useState(null); // toast cảnh báo { title, items? } (phút vượt / khung lỗi)
  const [aiIssues, setAiIssues] = useState([]); // cờ ngữ nghĩa từ LLM gác cổng khung (ca 3&4)
  const [error, setError] = useState("");
  // Hộp xác nhận dùng chung (bảo vệ nội dung GV đã sửa tay trước khi AI ghi đè).
  // { title, message, confirmLabel, danger, onConfirm }
  const [confirmBox, setConfirmBox] = useState(null);
  // Đã bấm "Giữ nguyên" cho banner cảnh báo lệch -> nhớ chữ ký lúc bỏ qua, đổi tiếp mới hiện lại.
  const [matStaleDismiss, setMatStaleDismiss] = useState(null);
  const [syncStaleDismiss, setSyncStaleDismiss] = useState(null);
  // Tool Tạo slide: { markdown, prompt, apps } khi mở dialog input cho AI tạo slide.
  const [slideInput, setSlideInput] = useState(null);
  // FR-10: cột đang sinh lại (rỗng = không có); citations lưu trong draft.
  const [regenBusy, setRegenBusy] = useState("");
  // Hoạt động đang sinh phiếu học tập (-1 = không có).
  const [phieuBusy, setPhieuBusy] = useState(-1);
  // Hoạt động đang sinh phân cấp 3 mức (-1 = không có).
  const [phanCapBusy, setPhanCapBusy] = useState(-1);
  // "Bản gốc" để KHÔI PHỤC: ảnh chụp draft do AI sinh, KHÔNG đổi khi GV sửa tay. Lưu localStorage
  // theo project (sống qua reload/lưu). Seed lần đầu tải; ghi đè khi sinh lại khung; cập nhật 1 ô
  // khi "Tạo lại mục này". Reset cả giáo án hoặc từng ô về đúng bản này.
  const [baseline, setBaseline] = useState(() => {
    try {
      const raw = localStorage.getItem(`lesson_baseline_${id}`);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });

  // Nút × trên box đợi: abort fetch của bước đang chạy -> action vào catch -> mở khoá UI.
  const abortRef = useRef(null);
  const freshSignal = () => {
    abortRef.current = new AbortController();
    return abortRef.current.signal;
  };
  const cancelWait = () => abortRef.current?.abort();
  // Lỗi từ action: AbortError (do user huỷ) -> báo nhẹ, không hiện banner đỏ.
  const showErr = (e) => {
    if (e?.name === "AbortError") setMsg("Đã huỷ thao tác.");
    else setError(e?.message || String(e));
  };

  // Thu gọn bảng bên phải (Rà soát / Chốt bản / Xuất) để giáo án rộng hơn. Nhớ qua localStorage.
  const [sideOpen, setSideOpen] = useState(() => localStorage.getItem("editor_side_open") !== "0");
  useEffect(() => {
    localStorage.setItem("editor_side_open", sideOpen ? "1" : "0");
  }, [sideOpen]);

  // Bố cục B: A4 ở CỘT GIỮA (màn Đồng bộ) tự scale lấp đầy bề rộng cột (thay zoom cố định).
  const syncRoRef = useRef(null);
  const [syncZoom, setSyncZoom] = useState(0.62);
  const syncPageRef = useCallback((el) => {
    if (syncRoRef.current) {
      syncRoRef.current.disconnect();
      syncRoRef.current = null;
    }
    if (!el) return;
    const PAGE_PX = 793.7; // 21cm @ 96dpi
    const recompute = () => {
      const w = el.clientWidth - 28; // trừ padding nền "mặt bàn"
      if (w > 0) setSyncZoom(Math.max(0.4, Math.min(1, w / PAGE_PX)));
    };
    recompute();
    const ro = new ResizeObserver(recompute);
    ro.observe(el);
    syncRoRef.current = ro;
  }, []);

  // User đã bấm "Bỏ hướng dẫn" -> tắt HẲN mọi hướng dẫn (coach-mark + banner StepGuide + chip)
  // ở MỌI bước. Chỉ bật lại khi bấm nút "Hướng dẫn". Khởi tạo theo localStorage (nhớ qua phiên).
  const [guideOff, setGuideOff] = useState(() => isSkipAll());

  // Gợi ý khi vào bước Khung: trỏ tới nút "Hướng dẫn". Hiện cho tới khi bấm tắt (nhớ localStorage).
  const [showGuideHint, setShowGuideHint] = useState(false);
  useEffect(() => {
    const seen = localStorage.getItem("guide_hint_skeleton") === "1";
    setShowGuideHint(stage === "skeleton" && hasTour("skeleton") && !seen && !isSkipAll());
  }, [stage]);
  const dismissGuideHint = () => {
    setShowGuideHint(false);
    localStorage.setItem("guide_hint_skeleton", "1");
  };

  // Trạng thái sinh bài TOÀN CỤC (sống qua điều hướng) — xem generation.jsx.
  const { gen, startGen, endGen, cancelGen, notifyDone } = useGeneration();
  const genActive = gen?.projectId === String(id);
  // Có 1 bài KHÁC đang sinh (kể cả ở tab khác / sau reload) -> chặn bắt đầu sinh bài này để
  // không chạy 2 lần sinh nặng song song trên Render free 1 worker (gây 502/OOM).
  const genBusyOther = Boolean(gen) && gen.projectId !== String(id);
  const startedHereRef = useRef(false); // instance này có TỰ bắt đầu lần sinh hiện tại không
  // Overlay "đang đợi" có đang che màn không (bước cục bộ HOẶC quay lại bài đang sinh).
  // Khi che thì hoãn coach-mark (kẻo nó mở sau lớp phủ rồi bị nuốt -> "mất hướng dẫn").
  // Đang đề xuất học liệu -> KHÔNG che modal, nhường ProposeLoading (shimmer tại chỗ).
  const showWaitOverlay =
    Boolean(waitLabel || (genActive && !startedHereRef.current)) && !proposePending;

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

  // Nạp lại draft từ backend (sau khi 1 lần sinh hoàn tất ở instance KHÁC — vd ta rời
  // trang lúc đang sinh rồi quay lại). Backend đã lưu kết quả; ta chỉ cần kéo về.
  const reloadDraft = useCallback(async () => {
    try {
      const d = await api.getDraft(id);
      setDraft(d.draft);
      captureBaseline(d.draft, { onlyIfEmpty: true }); // seed bản gốc nếu chưa có
      setChecklist(d.checklist);
      setSources(d.source_chunks);
      setStage(normStage(d.stage));
      setReached(normStage(d.stage));
      setProposals(d.draft.material_proposals || {});
      setSelections(d.draft.selections || {});
      setMaterials(d.draft.generated_materials || []);
      setEvaluation(d.draft.evaluation || null);
      syncJsonText(d.draft);
    } catch {
      /* chưa có draft / lỗi mạng -> giữ nguyên màn hiện tại */
    }
  }, [id, syncJsonText]);

  // Flow Bước 2: sinh khung giáo án theo 2 ĐỢT (streaming) — đợt 1 outline hiện khung NGAY,
  // đợt 2 điền b) nội dung + c) sản phẩm cho các hoạt động (b/c trống thì hiện shimmer).
  const genSkeleton = useCallback(async () => {
    if (generateInFlight.current) return;
    generateInFlight.current = true;
    setBusy("skeleton");
    setDetailsPending(true); // bật sớm -> ô b/c hiện shimmer ngay, không lóe ô rỗng
    startedHereRef.current = true;
    startGen(id, "Đang tạo khung giáo án…", cancelWait);
    setError("");
    setMsg("");
    try {
      // Đợt 1 — outline: khung nhẹ (cấu trúc + mục tiêu). setDraft -> rời KhungLoading, vào SkeletonStage.
      const out = await api.skeletonOutline(id, freshSignal());
      setDraft(out.draft);
      advanceStage(out.stage);
      markLocalDirty();
      syncJsonText(out.draft);
      // Demo/không key: outline đã đầy đủ (mock) -> bỏ qua đợt 2.
      const needDetails =
        !out.used_mock &&
        (out.draft.procedure || []).some((s) => !(s.muc_tieu && s.noi_dung && s.san_pham));
      if (needDetails) {
        const det = await api.skeletonDetails(id, freshSignal());
        setDraft(det.draft);
        syncJsonText(det.draft);
        setUsedMock(det.used_mock);
        captureBaseline(det.draft); // khung vừa sinh = bản gốc mới (ghi đè)
      } else {
        setDetailsPending(false);
        setUsedMock(out.used_mock);
        captureBaseline(out.draft); // mock/không key: outline đã đủ = bản gốc mới
      }
      setMsg(
        out.used_mock
          ? "Đã tạo khung giáo án (bản mẫu — AI tạm thời chưa sẵn sàng)."
          : "Đã tạo khung giáo án. Rà soát rồi bấm “Duyệt khung”.",
      );
      notifyDone(id, "Đã tạo xong khung giáo án");
    } catch (e) {
      showErr(e);
    } finally {
      setDetailsPending(false);
      generateInFlight.current = false;
      endGen(id);
      setBusy("");
    }
  }, [id, syncJsonText, advanceStage]);

  // Giáo án được chia sẻ (chỉ xem) -> chặn mọi thao tác ghi, hiện thông báo nhẹ.
  function blockReadOnly() {
    if (project && (project.access || "owner") !== "owner") {
      setError("Đây là giáo án được chia sẻ (chỉ xem) — bạn không thể chỉnh sửa.");
      return true;
    }
    return false;
  }

  function markLocalDirty() {
    setStatus((s) => (s === "reviewed" || s === "exported" ? "draft" : s));
  }

  // Click 1 dòng lỗi trong toast -> cuộn tới đúng ô + focus + nháy viền cho dễ thấy.
  function scrollToField(target) {
    const el = document.getElementById(target);
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    if (typeof el.focus === "function") el.focus({ preventScroll: true });
    el.classList.add("field-flash");
    setTimeout(() => el.classList.remove("field-flash"), 1400);
  }

  // "Duyệt khung": lưu khung (skeleton -> proposed) RỒI gọi AI đề xuất học liệu luôn,
  // để vào thẳng màn đề xuất đã có sẵn danh sách (bỏ bước bấm "AI đề xuất học liệu").
  async function duyetKhung() {
    if (blockReadOnly()) return;
    // Chặn duyệt khung khi còn trống nội dung / thời lượng vượt mức — danh sách lỗi chi tiết
    // hiện trong panel của card "Bước 2 / Tạo khung" (touched -> SkeletonStage tự render).
    const issues = skeletonIssues(draft, Number(project?.duration_minutes) || 45);
    if (issues.length) return;
    setWarn(null); // khung hợp lệ -> tắt toast cảnh báo cũ (nếu còn)
    setAiIssues([]);
    setBusy("duyet");
    startedHereRef.current = true;
    startGen(id, "Đang kiểm tra khung…", cancelWait);
    setError("");
    setMsg("");
    try {
      // Lưu khung hiện tại (chưa đổi stage) để LLM gác cổng đọc đúng nội dung đang sửa.
      const saved = await api.updateDraft(id, { draft: buildDraftPayload(), recompute_checklist: false });
      setStatus(saved.status);
      // Ca 3&4 (lạc đề / vô nghĩa / thô tục): LLM kiểm trước khi cho qua đề xuất học liệu.
      const review = await api.reviewSkeleton(id, freshSignal());
      if (!review.ok) {
        setAiIssues(review.issues?.length ? review.issues : ["Khung có nội dung không phù hợp."]);
        return; // chặn — không sang bước đề xuất
      }
      // Khung qua cổng -> vào THẲNG màn Chọn học liệu + shimmer từng hoạt động (như KhungLoading),
      // đề xuất về thì đổ nội dung vào. Bỏ overlay che (proposePending tắt showWaitOverlay).
      setProposePending(true);
      advanceStage("proposed");
      const res = await api.proposeMaterials(id, freshSignal());
      setProposals(res.proposals || {});
      advanceStage(res.stage);
      markLocalDirty();
      setUsedMock(res.used_mock);
      setMsg(
        res.used_mock
          ? "Đã duyệt khung & đề xuất học liệu (bản mẫu — AI tạm thời chưa sẵn sàng). Chọn rồi bấm “Tạo học liệu”."
          : "Đã duyệt khung. AI đã đề xuất học liệu cho từng hoạt động — chọn rồi bấm “Tạo học liệu”.",
      );
      notifyDone(id, "Đã đề xuất xong học liệu");
    } catch (e) {
      showErr(e);
    } finally {
      setProposePending(false);
      setWaitLabel(""); // tránh overlay lóe 600ms sau khi shimmer đã đổ nội dung
      endGen(id);
      setBusy("");
    }
  }

  // Quay lại bước Khung TỪ màn Đồng bộ để sửa: lưu khung vào draft hiện tại (VẪN qua cổng LLM
  // gác ngữ nghĩa) nhưng KHÔNG đề xuất lại học liệu, rồi tự quay về màn Đồng bộ. Học liệu đã sinh
  // giữ nguyên; nếu khung lệch nhiều thì banner cảnh báo dây chuyền sẽ nhắc sinh lại học liệu.
  async function capNhatKhung() {
    if (blockReadOnly()) return;
    const issues = skeletonIssues(draft, Number(project?.duration_minutes) || 45);
    if (issues.length) return; // còn lỗi hình thức -> SkeletonStage tự lộ inline lỗi (touched)
    setWarn(null);
    setAiIssues([]);
    setBusy("capnhat");
    startedHereRef.current = true;
    startGen(id, "Đang kiểm tra khung…", cancelWait);
    setError("");
    setMsg("");
    try {
      const saved = await api.updateDraft(id, { draft: buildDraftPayload(), recompute_checklist: false });
      setStatus(saved.status);
      // Vẫn chạy cổng LLM gác ngữ nghĩa (lạc đề / vô nghĩa / thô tục) — giữ chất lượng khi sửa.
      const review = await api.reviewSkeleton(id, freshSignal());
      if (!review.ok) {
        setAiIssues(review.issues?.length ? review.issues : ["Khung có nội dung không phù hợp."]);
        return; // chặn — ở lại bước khung để sửa
      }
      if (stageIdx(reached) <= stageIdx("configured") && materials.length === 0) {
        // Vào thẳng màn Chọn học liệu + shimmer trong lúc đề xuất lại (như đường "Duyệt khung").
        setProposePending(true);
        advanceStage("proposed");
        const res = await api.proposeMaterials(id, freshSignal());
        setProposals(res.proposals || {});
        setSelections({});
        advanceStage(res.stage);
        markLocalDirty();
        setMsg("Đã cập nhật khung và làm mới đề xuất học liệu. Hãy chọn lại học liệu cần tạo.");
        return;
      }
      // KHÔNG proposeMaterials khi đã có học liệu. Quay về MỐC XA NHẤT đã đạt (màn Đồng bộ nếu đã
      // đồng bộ, hoặc bước học liệu nếu chưa) — không nhảy tới bước chưa đạt. Học liệu giữ nguyên.
      setStage(reached);
      markLocalDirty();
      setMsg("Đã cập nhật khung. Học liệu giữ nguyên — xem cảnh báo phía trên nếu cần tạo lại / đồng bộ lại.");
    } catch (e) {
      showErr(e);
    } finally {
      setProposePending(false);
      setWaitLabel("");
      endGen(id);
      setBusy("");
    }
  }

  // Bước 3: gọi AI đề xuất loại học liệu cho từng hoạt động.
  async function propose() {
    if (blockReadOnly()) return;
    setBusy("propose");
    setProposePending(true); // vào màn Chọn học liệu + shimmer ngay (không có cổng kiểm tra khung)
    startedHereRef.current = true;
    startGen(id, "Đang đề xuất học liệu…", cancelWait);
    setError("");
    setMsg("");
    try {
      advanceStage("proposed");
      const res = await api.proposeMaterials(id, freshSignal());
      setProposals(res.proposals || {});
      advanceStage(res.stage);
      markLocalDirty();
      setUsedMock(res.used_mock);
      setMsg(
        res.used_mock
          ? "Đã đề xuất học liệu (bản mẫu — AI tạm thời chưa sẵn sàng). Chọn rồi bấm “Tiếp tục”."
          : "Đã đề xuất học liệu cho từng hoạt động. Chọn rồi bấm “Tiếp tục”.",
      );
      notifyDone(id, "Đã đề xuất xong học liệu");
    } catch (e) {
      showErr(e);
    } finally {
      setProposePending(false);
      setWaitLabel("");
      endGen(id);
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

  // Bước 4: chọn/bỏ TẤT CẢ đề xuất (giữ nguyên config đã nhập). Chưa chọn hết -> chọn hết;
  // đã chọn hết -> bỏ hết. Dựa trên `proposals` hiện tại để duyệt đúng các mục đang hiển thị.
  const toggleSelectAll = () =>
    setSelections((sel) => {
      let total = 0;
      let selected = 0;
      Object.entries(proposals || {}).forEach(([pid, items]) =>
        (items || []).forEach((it) => {
          total += 1;
          if (sel[pid]?.[it.id]?.selected) selected += 1;
        }),
      );
      const selectAll = selected < total; // false khi đã chọn hết -> chuyển sang bỏ hết
      const next = { ...sel };
      Object.entries(proposals || {}).forEach(([pid, items]) => {
        const phase = { ...(next[pid] || {}) };
        (items || []).forEach((it) => {
          phase[it.id] = { ...(phase[it.id] || {}), selected: selectAll };
        });
        next[pid] = phase;
      });
      return next;
    });

  // Bước 4 -> 6: sau khi đề xuất & chọn, SINH HỌC LIỆU thẳng (bỏ bước cấu hình thủ công —
  // dùng cấu hình mặc định). Phải đi NGẦM qua "configured" vì backend chỉ cho tiến 1 bước.
  // Vẫn vào được màn cấu hình qua stepper nếu muốn tinh chỉnh rồi sinh lại.
  async function generateFromProposals() {
    if (blockReadOnly()) return;
    setBusy("genmat");
    startedHereRef.current = true;
    startGen(id, "Đang tạo học liệu…", cancelWait);
    setError("");
    setMsg("");
    try {
      await api.updateSelections(id, { selections, stage: "configured" });
      // Danh sách học liệu đã chọn theo THỨ TỰ hoạt động (khớp backend).
      const chosen = [];
      for (const step of draft.procedure || []) {
        const pid = step.phase_id;
        for (const prop of proposals[pid] || []) {
          if (selections[pid]?.[prop.id]?.selected)
            chosen.push({ phase_id: pid, proposal_id: prop.id, type: prop.type, title: prop.label || "" });
        }
      }
      if (!chosen.length) {
        setError("Chưa chọn học liệu nào để sinh. Hãy chọn ở bước đề xuất.");
        return;
      }
      // KHUNG TRƯỚC: hiện SẴN N card (tên + loại đã biết lúc chọn), thân shimmer; điền nội dung
      // khi mỗi học liệu về (per-item, token-neutral).
      const frames = chosen.map((c) => ({
        id: c.proposal_id, phase_id: c.phase_id, type: c.type, title: c.title,
        student_view: {}, teacher_view: {}, approved: false, rev: 0, pending: true,
      }));
      setMaterials(frames);
      setGenPending(chosen.length);
      advanceStage("generated"); // chuyển sang màn học liệu NGAY để thấy khung + điền dần
      let last = null;
      for (const c of chosen) {
        last = await api.generateMaterial(
          id, { phase_id: c.phase_id, proposal_id: c.proposal_id }, freshSignal(),
        );
        const done = last.materials || [];
        // Thay khung đã có nội dung bằng bản thật; khung chưa tới vẫn giữ shimmer.
        setMaterials(frames.map((f) => {
          const real = done.find((r) => r.id === f.id);
          return real ? { ...real, pending: false } : f;
        }));
        setGenPending((n) => Math.max(0, n - 1));
      }
      setDraft((d) => ({ ...d, _mat_skel_sig: skelSig(d) }));
      setMatStaleDismiss(null);
      if (last) {
        advanceStage(last.stage);
        setUsedMock(last.used_mock);
      }
      markLocalDirty();
      setMsg(
        last?.used_mock
          ? `Đã tạo ${chosen.length} học liệu (bản mẫu — AI tạm thời chưa sẵn sàng).`
          : `Đã tạo ${chosen.length} học liệu. Xem trước và duyệt.`,
      );
      notifyDone(id, "Đã tạo xong học liệu");
    } catch (e) {
      showErr(e);
    } finally {
      setGenPending(0);
      endGen(id);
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

  // Bước 7: duyệt / bỏ duyệt 1 học liệu. Cập nhật LẠC QUAN (optimistic): đổi trạng thái
  // checkbox ngay tức thì (không chờ round-trip mạng) -> hết giật/lag; API chạy ngầm,
  // lỗi thì hoàn lại trạng thái cũ.
  async function approveMat(materialId, approved) {
    if (blockReadOnly()) return;
    setError("");
    setMaterials((ms) => ms.map((m) => (m.id === materialId ? { ...m, approved } : m)));
    markLocalDirty();
    try {
      const res = await api.approveMaterial(id, materialId, approved);
      setMaterials((ms) => ms.map((m) => (m.id === materialId ? res.material : m)));
    } catch (e) {
      setMaterials((ms) => ms.map((m) => (m.id === materialId ? { ...m, approved: !approved } : m)));
      showErr(e);
    }
  }

  // Bước 7: duyệt/bỏ duyệt TẤT CẢ học liệu. Chạy TUẦN TỰ (không dội request lên Render free);
  // approveMat đã optimistic nên UI vẫn mượt. Còn duyệt sót -> duyệt hết; đã hết -> bỏ hết.
  async function approveAllMats() {
    if (blockReadOnly()) return;
    const approveAll = materials.some((m) => !m.approved);
    for (const m of materials) {
      if (Boolean(m.approved) !== approveAll) {
        // eslint-disable-next-line no-await-in-loop
        await approveMat(m.id, approveAll);
      }
    }
  }

  // Bước 7: GV sửa TAY 1 học liệu (bản HS + bản GV). Lưu xong reset approved -> duyệt lại.
  async function saveMatEdit(materialId, views) {
    if (blockReadOnly()) return false;
    setBusy(`save-${materialId}`);
    setError("");
    setMsg("");
    try {
      const res = await api.updateMaterial(id, materialId, views);
      setMaterials((ms) => ms.map((m) => (m.id === materialId ? res.material : m)));
      markLocalDirty();
      setMsg("Đã lưu chỉnh sửa học liệu. Hãy duyệt lại.");
      return true;
    } catch (e) {
      showErr(e);
      return false;
    } finally {
      setBusy("");
    }
  }

  // Bước 8: đồng bộ học liệu đã duyệt vào giáo án -> stage synced (về editor đầy đủ).
  async function syncGiaoAn() {
    if (blockReadOnly()) return;
    setBusy("sync");
    startedHereRef.current = true;
    startGen(id, "Đang đồng bộ học liệu vào giáo án…", cancelWait);
    setError("");
    setMsg("");
    try {
      const res = await api.syncGiaoAn(id, freshSignal());
      setDraft(res.draft);
      advanceStage(res.stage);
      markLocalDirty();
      syncJsonText(res.draft);
      setMsg("Đã đồng bộ học liệu vào giáo án (mục II, mục III và phụ lục).");
      notifyDone(id, "Đã đồng bộ xong giáo án");
    } catch (e) {
      showErr(e);
    } finally {
      endGen(id);
      setBusy("");
    }
  }

  // Sửa inline ô "d) Tổ chức thực hiện" của 1 hoạt động ở màn Đồng bộ read-only.
  // ---- SỬA TẠI CHỖ trên bản in (màn Đồng bộ — Word-like, TIEN_DO_SUA_TAI_CHO.md) ----
  const draftRef = useRef(null);
  useEffect(() => {
    draftRef.current = draft;
  }, [draft]);
  // Field CÓ CẤU TRÚC đang sửa qua modal nhanh (objectives/materials/quiz/slide/differentiation).
  const [editStruct, setEditStruct] = useState(null);
  // Học liệu ở phụ lục đang sửa: { material, student_view, teacher_view }.
  const [editMat, setEditMat] = useState(null);

  // Sửa 1 field ngay trên bản in -> cập nhật state + LƯU NGAY (sanitize ở backend).
  function editInPlace(key, value) {
    setField(key, value);
    const next = { ...(draftRef.current || {}), [key]: value };
    api
      .updateDraft(id, { draft: next, recompute_checklist: false })
      .then((saved) => setStatus(saved.status))
      .catch((e) => showErr(e));
  }

  // Modal field cấu trúc sửa live qua setField -> đóng là lưu 1 lần.
  function closeStructModal() {
    setEditStruct(null);
    api
      .updateDraft(id, { draft: { ...(draftRef.current || {}) }, recompute_checklist: false })
      .then((saved) => setStatus(saved.status))
      .catch((e) => showErr(e));
  }

  // Lưu học liệu sửa từ PHỤ LỤC: giữ approved (không rơi khỏi phụ lục), rev++ ->
  // chip "đồng bộ lại" tự hiện; đồng bộ lại chỉ viết lại d) của hoạt động này (backend B2).
  async function saveEditMat() {
    if (!editMat) return;
    try {
      const res = await api.updateMaterial(id, editMat.material.id, {
        student_view: editMat.student_view,
        teacher_view: editMat.teacher_view,
        keep_approved: true,
      });
      const updated = res.material;
      setMaterials((ms) => ms.map((m) => (m.id === updated.id ? updated : m)));
      setDraft((d) => ({
        ...d,
        generated_materials: (d.generated_materials || []).map((m) =>
          m.id === updated.id ? updated : m,
        ),
      }));
      setEditMat(null);
      setMsg("Đã lưu học liệu. Nên Đồng bộ lại để mục d) của hoạt động này bám nội dung mới.");
    } catch (e) {
      showErr(e);
    }
  }

  useEffect(() => {
    (async () => {
      try {
        const p = await api.getProject(id);
        setProject(p);
        setStatus(p.status);
        setStage(normStage(p.stage));
        setReached(normStage(p.stage));
        try {
          const d = await api.getDraft(id);
          setDraft(d.draft);
          captureBaseline(d.draft, { onlyIfEmpty: true }); // seed bản gốc AI nếu chưa có
          setChecklist(d.checklist);
          setSources(d.source_chunks);
          setStage(normStage(d.stage || p.stage));
          setReached(normStage(d.stage || p.stage));
          setProposals(d.draft.material_proposals || {});
          setSelections(d.draft.selections || {});
          setMaterials(d.draft.generated_materials || []);
          setEvaluation(d.draft.evaluation || null);
          syncJsonText(d.draft);
        } catch {
          /* Chưa có draft -> hiện màn chọn "Soạn theo từng bước". */
        }
      } catch (e) {
        showErr(e);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  // Instance QUAY LẠI bài đang sinh: lần sinh được khởi tạo ở instance đã đóng nên kết quả
  // không vào state ở đây. Khi gen toàn cục cho bài này kết thúc (genActive true -> false) mà
  // KHÔNG phải do instance này tự chạy, nạp lại draft để thấy nội dung mới.
  const prevGenActiveRef = useRef(false);
  useEffect(() => {
    if (prevGenActiveRef.current && !genActive && !startedHereRef.current) {
      reloadDraft();
    }
    prevGenActiveRef.current = genActive;
  }, [genActive, reloadDraft]);

  // Lần sinh do TAB KHÁC / khôi phục sau RELOAD giữ (khoá trong localStorage, không có fetch
  // ở tab này để tự gọi endGen). Soát draft định kỳ: khi backend đã ghi khung xong (có draft
  // + đã qua bước 'info') thì nhả khoá + nạp nội dung — tránh overlay treo tới khi hết TTL.
  useEffect(() => {
    if (!(genActive && !startedHereRef.current)) return undefined;
    let alive = true;
    const iv = setInterval(async () => {
      try {
        const d = await api.getDraft(id);
        if (!alive) return;
        if (d && d.draft && normStage(d.stage) !== "info") {
          endGen(String(id)); // xoá khoá localStorage + tắt overlay
          reloadDraft();
        }
      } catch {
        /* 404: chưa có draft -> vẫn đang sinh khung, chờ nhịp sau */
      }
    }, 4000);
    return () => {
      alive = false;
      clearInterval(iv);
    };
  }, [genActive, id, endGen, reloadDraft]);

  // Hướng dẫn BẬT MẶC ĐỊNH: mỗi lần vào một bước, coach-mark tự mở để nhắc cần làm gì
  // (chỉ 1 lần/bước, đã xem thì thôi). Người dùng có thể tắt hẳn bằng "Bỏ hướng dẫn"
  // trong popover -> khi đó isSkipAll()=true và không tự mở nữa; vẫn xem lại qua nút "Hướng dẫn".
  useEffect(() => {
    if (!draft || previewOpen || showWaitOverlay) return undefined;
    if (isSkipAll()) return undefined;
    // Giáo án chỉ xem (được chia sẻ) -> không chạy hướng dẫn thao tác chỉnh sửa.
    if (project && (project.access || "owner") !== "owner") return undefined;
    // Các bước tải bất đồng bộ (chọn/sinh học liệu, đồng bộ) có thể chưa render xong ngay khi
    // stage đổi -> thử lại vài nhịp cho tới khi mở được hướng dẫn (hoặc hết lượt).
    let tries = 0;
    const iv = setInterval(() => {
      tries += 1;
      runTour(stage, { onSkipAll: () => setGuideOff(true) });
      if (isSkipAll() || hasSeenTour(stage) || tries >= 12) clearInterval(iv);
    }, 400);
    return () => clearInterval(iv);
  }, [stage, draft, busy, previewOpen, showWaitOverlay]);

  // Rời Editor (đổi trang / unmount) -> dọn coach-mark đang mở để driver không kẹt trong
  // <body> và tourActive không treo true (kẻo lần sau hướng dẫn bị chặn). Chạy 1 lần.
  useEffect(() => () => stopTour(), []);

  // Màn Đồng bộ (Flow, stage >= synced) đã hiện full giáo án ở cột chính -> tự tắt panel
  // preview cho khỏi trùng. Đặt cùng cụm hook trên (trước mọi early-return) để hook order
  // không đổi giữa các render.
  useEffect(() => {
    const flow = Object.keys(proposals || {}).length > 0 || materials.length > 0;
    if (flow && stageIdx(stage) >= stageIdx("synced")) setPreviewOpen(false);
  }, [stage, proposals, materials]);

  // Các bước không dùng preview -> đóng panel khi bước vào, để không carry-over trạng thái mở.
  useEffect(() => {
    if (stage === "proposed" || stage === "configured" || stage === "generated") {
      setPreviewOpen(false);
    }
  }, [stage]);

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

  const setField = (k, v) => {
    setDraft((d) => ({ ...d, [k]: v }));
    flagEdited(k);
    setEvaluation(null); // sửa nội dung -> kết quả chấm cũ không còn đúng, buộc kiểm tra lại
    setAiIssues((prev) => (prev.length ? [] : prev)); // sửa khung -> cờ AI cũ hết hiệu lực
  };

  // ——— KHÔI PHỤC BẢN GỐC (reset) ———
  const cloneVal = (x) => (x == null ? x : JSON.parse(JSON.stringify(x)));
  // Chụp ảnh gốc. onlyIfEmpty=true -> chỉ seed khi CHƯA có (giữ bản AI cũ qua các lần tải/lưu);
  // false -> ghi đè (khi vừa sinh lại khung = bản gốc mới).
  const captureBaseline = useCallback(
    (d, { onlyIfEmpty = false } = {}) => {
      if (!d) return;
      if (onlyIfEmpty && localStorage.getItem(`lesson_baseline_${id}`)) return;
      const snap = cloneVal(d);
      setBaseline(snap);
      try {
        localStorage.setItem(`lesson_baseline_${id}`, JSON.stringify(snap));
      } catch {
        /* quota/serialize lỗi -> bỏ qua (reset chỉ không sống sót reload) */
      }
    },
    [id],
  );
  // Cập nhật 1 ô của bản gốc (sau khi "Tạo lại mục này" = ô đó có bản AI mới). Chỉ khi đã có
  // ảnh gốc đầy đủ -> không tạo bản gốc khuyết (tránh reset-all làm mất field khác).
  const updateBaselineField = useCallback(
    (key, value) => {
      setBaseline((b) => {
        if (!b) return b;
        const next = { ...b, [key]: cloneVal(value) };
        try {
          localStorage.setItem(`lesson_baseline_${id}`, JSON.stringify(next));
        } catch {
          /* bỏ qua */
        }
        return next;
      });
    },
    [id],
  );
  // Ô hiện tại có KHÁC bản gốc không -> quyết định hiện nút "Bản gốc" của ô đó.
  const baselineHasDiff = (key) =>
    Boolean(baseline) &&
    key in baseline &&
    JSON.stringify(baseline[key]) !== JSON.stringify(draft?.[key]);

  // Reset 1 ô về bản gốc AI (deliberate -> không cần hỏi, có thông báo để hoàn tác nhầm bằng sửa lại).
  const resetFieldToBaseline = (key, label) => {
    if (!baseline || !(key in baseline)) return;
    setDraft((d) => ({ ...d, [key]: cloneVal(baseline[key]) }));
    flagEdited(key);
    markLocalDirty();
    setEvaluation(null);
    setAiIssues((prev) => (prev.length ? [] : prev));
    setMsg(`Đã khôi phục “${label}” về bản gốc AI.`);
  };

  // Reset TOÀN BỘ giáo án về bản gốc AI — huỷ mọi sửa tay chưa lưu -> hỏi xác nhận trước.
  const resetAllToBaseline = () => {
    if (!baseline) return;
    setConfirmBox({
      title: "Khôi phục toàn bộ về bản gốc AI?",
      message:
        "Mọi chỉnh sửa tay trên giáo án sẽ được thay bằng nội dung AI đã sinh ban đầu. Thao tác này không hoàn tác được.",
      confirmLabel: "Khôi phục bản gốc",
      danger: true,
      onConfirm: () => {
        setConfirmBox(null);
        const snap = cloneVal(baseline);
        setDraft(snap);
        syncJsonText(snap);
        markLocalDirty();
        setEvaluation(null);
        setAiIssues((prev) => (prev.length ? [] : prev));
        flagEdited("__all__");
        setMsg("Đã khôi phục giáo án về bản gốc AI.");
      },
    });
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
  // Gõ dần giá trị (string) vào 1 ô của draft khi sinh lại; mảng/đối tượng -> set thẳng.
  function typeIntoField(fieldKey, value, citation) {
    const withCitation = (d) => ({
      ...d,
      citations: { ...(d.citations || {}), [fieldKey]: citation || "" },
    });
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    if (typeof value !== "string" || !value || reduce) {
      setDraft((d) => ({ ...withCitation(d), [fieldKey]: value }));
      return;
    }
    const per = Math.max(2, Math.ceil(value.length / 45));
    let i = 0;
    const iv = setInterval(() => {
      i += per;
      if (i >= value.length) {
        clearInterval(iv);
        setDraft((d) => ({ ...withCitation(d), [fieldKey]: value }));
      } else {
        const partial = value.slice(0, i);
        setDraft((d) => ({ ...d, [fieldKey]: partial }));
      }
    }, 22);
  }

  async function regenField(fieldKey, label) {
    setError("");
    setMsg("");
    let curDraft;
    try {
      curDraft = buildDraftPayload();
    } catch (e) {
      showErr(e);
      return;
    }
    setRegenBusy(fieldKey);
    try {
      const res = await api.regenerateField(id, { field: fieldKey, draft: curDraft });
      typeIntoField(fieldKey, res.value, res.citation); // gõ chữ khi vừa sinh lại
      updateBaselineField(fieldKey, res.value); // ô này có bản AI mới -> reset về đúng bản mới
      if (JSON_FIELDS.includes(fieldKey)) {
        setJsonText((t) => ({ ...t, [fieldKey]: JSON.stringify(res.value ?? [], null, 2) }));
      }
      setMsg(
        res.used_mock
          ? `Đã tạo lại “${label}” (bản mẫu — AI tạm thời chưa sẵn sàng).`
          : `Đã tạo lại “${label}”.`,
      );
    } catch (e) {
      showErr(e);
    } finally {
      setRegenBusy("");
    }
  }

  // Ô đang CÓ nội dung (chuỗi/mảng/đối tượng) -> có thể là phần GV sửa tay, hỏi trước khi đè.
  function fieldHasContent(key) {
    const v = draft?.[key];
    if (v == null) return false;
    if (typeof v === "string") return v.trim().length > 0;
    if (Array.isArray(v)) return v.length > 0;
    if (typeof v === "object") return Object.values(v).some((x) => fieldNonEmpty(x));
    return Boolean(v);
  }

  // Bảo vệ sửa tay (priority 2): ô có nội dung -> xác nhận trước khi AI sinh lại ghi đè.
  function requestRegenField(fieldKey, label) {
    if (!fieldHasContent(fieldKey)) {
      regenField(fieldKey, label);
      return;
    }
    setConfirmBox({
      title: `Tạo lại "${label}"?`,
      message: `Ô "${label}" đang có nội dung — nếu bạn đã chỉnh tay, bản AI mới sẽ THAY THẾ phần đó (không hoàn tác được). Tiếp tục?`,
      confirmLabel: "Tạo lại, thay nội dung",
      onConfirm: () => {
        setConfirmBox(null);
        regenField(fieldKey, label);
      },
    });
  }

  // Sinh phiếu học tập cho 1 hoạt động (gọi AI), ghép vào procedure[i] để GV sửa tiếp.
  async function genPhieu(i, step) {
    if (blockReadOnly()) return;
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
          ? "Đã tạo phiếu học tập (bản mẫu — AI tạm thời chưa sẵn sàng)."
          : "Đã tạo phiếu học tập.",
      );
    } catch (e) {
      showErr(e);
    } finally {
      setPhieuBusy(-1);
    }
  }

  // Sinh phân cấp 3 mức cho hoạt động Luyện tập (gọi AI), ghép vào procedure[i].phan_cap.
  async function genPhanCap(i, step) {
    if (blockReadOnly()) return;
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
          ? "Đã tạo phân cấp bài tập (bản mẫu — AI tạm thời chưa sẵn sàng)."
          : "Đã tạo phân cấp bài tập 3 mức.",
      );
    } catch (e) {
      showErr(e);
    } finally {
      setPhanCapBusy(-1);
    }
  }

  async function save(newStatus) {
    if (blockReadOnly()) return;
    setBusy("save");
    setError("");
    setMsg("");
    try {
      const payload = { draft: buildDraftPayload(), recompute_checklist: true };
      if (newStatus) payload.status = newStatus;
      const res = await api.updateDraft(id, payload);
      setChecklist(res.checklist);
      setStatus(res.status);
      setMsg("Đã lưu draft.");
    } catch (e) {
      showErr(e);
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
      showErr(e);
    } finally {
      setBusy("");
    }
  }

  // Tool Tạo slide bằng AI: sinh slide plan -> mở dialog input (Markdown + Prompt) để dán vào
  // AI tạo slide ngoài (Gamma/MagicSlides…) theo luồng 1-chạm.
  async function generateSlides() {
    setBusy("slides");
    setError("");
    setMsg("");
    try {
      // force=false: tái dùng plan đã lưu -> mở dialog tức thì (chỉ lần đầu mới gọi LLM).
      const res = await api.generateSlidePlan(id);
      setSlideInput({ markdown: res.markdown, prompt: res.prompt, apps: res.apps });
    } catch (e) {
      showErr(e);
    } finally {
      setBusy("");
    }
  }

  // Nút "Tạo lại bằng AI" trong dialog: ép sinh lại plan bằng LLM (sau khi sửa giáo án).
  async function regenerateSlides() {
    setBusy("slides-regen");
    try {
      const res = await api.generateSlidePlan(id, true);
      setSlideInput({ markdown: res.markdown, prompt: res.prompt, apps: res.apps });
    } catch (e) {
      showErr(e);
    } finally {
      setBusy("");
    }
  }

  // Bước Rà soát: rule checks + "Cần rà soát" (đều tất định, KHÔNG LLM) chỉ nhắc chỗ cần
  // chú ý, không khóa xuất file.
  async function runEvaluate() {
    setBusy("evaluate");
    setError("");
    setMsg("");
    try {
      const res = await api.evaluate(id);
      setEvaluation(res);
      const fails = res.checks.filter((c) => c.status === "fail").length;
      setMsg(res.ready ? "Đã kiểm tra: đạt yêu cầu cơ bản." : `Đã kiểm tra: còn ${fails} lỗi cần sửa.`);
    } catch (e) {
      showErr(e);
    } finally {
      setBusy("");
    }
  }

  // "Cần rà soát": GV đánh dấu 1 flag -> cập nhật lạc quan rồi lưu (giữ khi tải lại + gom nhãn).
  async function handleFlagFeedback(flagId, status) {
    setEvaluation((ev) => {
      if (!ev) return ev;
      const fb = { ...(ev.feedback || {}) };
      if (status === "reset") delete fb[flagId];
      else fb[flagId] = status;
      return { ...ev, feedback: fb };
    });
    try {
      await api.flagFeedback(id, flagId, status);
    } catch {
      /* lỗi lưu -> bỏ qua, trạng thái cục bộ vẫn đúng cho phiên này */
    }
  }

  // Nút phụ bước Rà soát: đánh dấu bản này đã được GV rà soát, không phải điều kiện để xuất file.
  async function finalize() {
    if (blockReadOnly()) return;
    setBusy("finalize");
    setError("");
    setMsg("");
    try {
      const res = await api.updateDraft(id, {
        draft: buildDraftPayload(),
        recompute_checklist: true,
        status: "reviewed",
        stage: "checked", // lưu bước Kiểm tra xuống backend (synced→checked, +1 hợp lệ)
      });
      setChecklist(res.checklist);
      setStatus(res.status || "reviewed");
      advanceStage(res.stage || "checked");
      setMsg("Đã đánh dấu bản này là đã rà soát.");
    } catch (e) {
      showErr(e);
    } finally {
      setBusy("");
    }
  }

  // Nút "Chia sẻ": ưu tiên Web Share API (mobile mở sheet chia sẻ native), fallback sao chép
  // liên kết vào clipboard. Lưu ý: link vẫn yêu cầu đăng nhập mới xem được (chưa có trang công khai).
  async function shareLink() {
    setError("");
    const url = window.location.href;
    if (navigator.share) {
      try {
        await navigator.share({ title: project?.title || "Giáo án", text: `Giáo án: ${project?.title || ""}`, url });
        return;
      } catch (e) {
        if (e?.name === "AbortError") return; // người dùng đóng sheet -> không báo lỗi
        // các lỗi khác -> rơi xuống copy clipboard
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      setMsg("Đã sao chép liên kết giáo án.");
    } catch {
      setMsg("Không sao chép được — hãy copy thủ công từ thanh địa chỉ.");
    }
  }

  // Nút "Xuất PDF": in bản giáo án (khớp bản xem trước A4) qua hộp thoại in của trình duyệt —
  // GV chọn "Lưu thành PDF". Không gọi server, không thêm thư viện. Đặt tên file theo tiêu đề
  // giáo án (trình duyệt lấy document.title làm tên file mặc định), khôi phục sau khi in.
  function exportPdf() {
    const prevTitle = document.title;
    const safe = (project?.title || `giao_an_${id}`).replace(/[\\/:*?"<>|]+/g, " ").trim();
    document.title = safe || `giao_an_${id}`;
    const restore = () => {
      document.title = prevTitle;
      window.removeEventListener("afterprint", restore);
    };
    window.addEventListener("afterprint", restore);
    setMsg('Mở hộp thoại in — chọn "Lưu thành PDF / Save as PDF" để xuất PDF.');
    window.print();
    setTimeout(restore, 1000); // phòng trình duyệt không bắn afterprint
    // Lạc quan: coi như đã xuất ngay khi mở hộp thoại in (window.print không cho biết
    // người dùng đã lưu hay hủy) -> bước cuối tích xanh + lưu status/stage xuống backend
    // để giữ qua tải lại. Word/ZIP tự set 'exported' server-side; PDF in ở client nên cần
    // gọi endpoint riêng. Lỗi mạng chỉ bỏ qua (UI đã cập nhật lạc quan).
    setStatus("exported");
    advanceStage("exported");
    api.markExported(id).catch(() => {});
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
      showErr(e);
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

  // CẢNH BÁO DÂY CHUYỀN (priority 1): so chữ ký đã đóng dấu với hiện tại.
  // - Học liệu LỆCH KHUNG: đã sinh học liệu rồi GV sửa khung (a/b/c) -> học liệu cũ có thể không khớp.
  // - Giáo án LỆCH HỌC LIỆU: đã đồng bộ rồi học liệu đổi (duyệt thêm/bớt/sửa) -> cần đồng bộ lại.
  const curSkelSig = skelSig(draft || {});
  const staleMaterials =
    materials.length > 0 &&
    draft?._mat_skel_sig != null &&
    draft._mat_skel_sig !== curSkelSig;
  const showMatStale = staleMaterials && matStaleDismiss !== curSkelSig;
  const curSyncSig = syncSig(materials);
  const staleSync =
    stageIdx(reached) >= stageIdx("synced") &&
    draft?._sync_mat_sig != null &&
    draft._sync_mat_sig !== curSyncSig;
  const showSyncStale = staleSync && syncStaleDismiss !== curSyncSig;
  // QUAY LẠI SỬA khung: đã đi xa hơn bước khung (đã đề xuất/sinh học liệu) -> nút chính ở bước
  // khung đổi thành "Cập nhật khung" (lưu + về Đồng bộ, KHÔNG đề xuất lại) thay vì "Duyệt khung".
  const returningToSkeleton = stageIdx(reached) >= stageIdx("proposed");
  // Luồng Flow quản lý phiếu học tập như HỌC LIỆU (ra Phụ lục) -> ẩn ô phiếu inline rỗng
  // ở mục III cho đỡ rối/tránh trùng.
  const isFlowDraft = hasProposals || materials.length > 0;
  // Màn Đồng bộ (Flow, từ stage synced trở đi) đã hiện full giáo án read-only ở cột chính
  // -> ẩn nút "Xem trước" và panel preview cho khỏi trùng.
  const inSyncReview = isFlowDraft && stageIdx(stage) >= stageIdx("synced");
  // Các bước Đề xuất / Chọn-cấu hình / Sinh học liệu không dùng panel xem trước: nội dung đã
  // hiện inline ở cột trái, còn bản in đầy đủ để dành màn Đồng bộ -> tắt preview cho gọn.
  const previewDisabled =
    inSyncReview || stage === "proposed" || stage === "configured" || stage === "generated";
  // Cặp nút Quay lại / Tiếp theo ở header chỉ ĐIỀU HƯỚNG giữa các bước (khớp FlowStepper):
  // tiến chỉ tới mốc đã đạt (reached), lùi bỏ qua "info". Việc tiến bước thật (làm hành động)
  // nằm ở nút riêng của mỗi bước phía dưới.
  const STEP_KEYS = ["info", "skeleton", "proposed", "generated", "synced", "checked"];
  // "configured" gộp về "proposed"; "exported" gộp về "checked" (mục cuối "Kiểm tra & Xuất").
  const navKey = (s) => (s === "configured" ? "proposed" : s === "exported" ? "checked" : s || "info");
  const curIdx = Math.max(0, STEP_KEYS.indexOf(navKey(stage)));
  const navReachedIdx = Math.max(curIdx, STEP_KEYS.indexOf(navKey(reached)));
  const prevKey = curIdx > 1 ? STEP_KEYS[curIdx - 1] : null; // >1: bỏ qua "info"
  const nextKey = curIdx < navReachedIdx ? STEP_KEYS[curIdx + 1] : null;
  // "Lưu nháp" chỉ có nghĩa ở màn có ô nhập tay (khung + editor đầy đủ); các bước đề xuất/sinh
  // học liệu không sửa draft trực tiếp nên ẩn đi.
  // Giáo án được chia sẻ cho mình (chỉ xem) -> ẩn các nút ghi.
  const readOnly = Boolean(project && (project.access || "owner") !== "owner");
  const canSaveDraft =
    !readOnly &&
    draft && stage !== "proposed" && stage !== "configured" && stage !== "generated";
  // Đã "Hoàn tất" (chốt giáo án) -> mở khoá Xuất PDF / Word. Trạng thái reviewed hoặc exported.
  const finalized = status === "reviewed" || status === "exported";
  const canExport = Boolean(draft) && stageIdx(reached) >= stageIdx("synced");
  const canFinalize = !readOnly && !finalized && canExport;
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
          {returningToSkeleton ? (
            <button className="btn btn-sm btn-primary" onClick={capNhatKhung} disabled={Boolean(busy)}>
              {busy === "capnhat" ? spin : <Icon name="check" />} {busy === "capnhat" ? "Đang cập nhật…" : "Cập nhật khung"}
            </button>
          ) : (
            <button className="btn btn-sm btn-primary" onClick={duyetKhung} disabled={Boolean(busy)}>
              {busy === "duyet" ? spin : <Icon name="check" />} {busy === "duyet" ? "Đang đề xuất học liệu…" : "Duyệt khung →"}
            </button>
          )}
          {barToggle}
        </>
      );
    if (stage === "proposed")
      return hasProposals ? (
        <>
          <button className="btn btn-sm btn-primary" onClick={generateFromProposals} disabled={Boolean(busy) || selectedCount === 0}>
            {busy === "genmat" ? spin : <Icon name="sparkles" />} {busy === "genmat" ? "Đang tạo…" : "Tạo học liệu"}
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
    if (stage === "generated")
      return (
        <>
          <button className="btn btn-sm btn-primary" onClick={syncGiaoAn} disabled={Boolean(busy) || approvedCount === 0}>
            {busy === "sync" ? spin : <Icon name="check" />} {busy === "sync" ? "Đang đồng bộ…" : "Đồng bộ →"}
          </button>
          {barToggle}
        </>
      );
    // Màn editor đầy đủ (synced/checked/exported): xuất file luôn mở sau khi đã đồng bộ.
    // "Đánh dấu đã rà soát" chỉ đổi trạng thái reviewed để GV biết bản này đã được chốt.
    return (
      <>
        <button
          className="btn btn-sm btn-primary"
          onClick={finalize}
          disabled={busy === "finalize" || finalized || !canFinalize}
          title={!canExport ? "Cần đồng bộ giáo án trước" : undefined}
        >
          {busy === "finalize" ? spin : <Icon name="check" />} {finalized ? "Đã lưu" : "Lưu giáo án"}
        </button>
        {/* Giáo án Flow (synced trở đi) sửa tại chỗ tự lưu ngay -> ẩn "Lưu bản nháp" (thừa).
            Giáo án kiểu cũ (không học liệu) vẫn dùng ô setField không autosave -> giữ nút. */}
        {!inSyncReview && (
          <button className="btn btn-sm" onClick={() => save()} disabled={busy === "save"}>
            {busy === "save" ? spin : <Icon name="save" />} Lưu bản nháp
          </button>
        )}
        {canExport && (
          <button className="btn btn-sm btn-cta" onClick={exportDocx} disabled={busy === "export"}>
            {busy === "export" ? spin : <Icon name="download" />} Xuất Word
          </button>
        )}
        {barToggle}
      </>
    );
  }
  // Props chung cho footer mỗi cột: nút sinh lại + nguồn đối chiếu + citation + khôi phục bản gốc.
  const fp = (key) => ({
    fieldKey: key,
    onRegen: requestRegenField,
    regenBusy,
    sources,
    citation: citations[key],
    onReset: (label) => resetFieldToBaseline(key, label),
    canReset: baselineHasDiff(key),
  });

  return (
    <div>
      <Header
        title={project.title}
        subtitle={
          <span className="ed-meta">
            <span className="ed-chip">Lớp {project.grade_level}</span>
            {project.unit_topic && <span className="ed-chip">{project.unit_topic}</span>}
            <span className={`ed-status ${STATUS_META[status]?.cls || "draft"}`}>
              <span className="ed-status-dot" aria-hidden="true" />
              {STATUS_META[status]?.label || status}
            </span>
          </span>
        }
        canSave={canSaveDraft && stageIdx(stage) < stageIdx("synced")}
        saving={busy === "save"}
        onSave={() => save()}
        nav={
          draft
            ? {
                onBack: prevKey ? () => setStage(prevKey) : undefined,
                backDisabled: !prevKey,
                onNext: nextKey ? () => setStage(nextKey) : undefined,
                nextDisabled: !nextKey,
              }
            : null
        }
        tools={
          <>
            {draft && hasTour(stage) && (
              <div className="guide-hint-wrap">
                <button
                  type="button"
                  className="ed-btn ed-btn-ghost"
                  onClick={() => {
                    // Bấm "Hướng dẫn" -> BẬT LẠI hướng dẫn (banner + coach-mark tự mở lại ở
                    // các bước sau), rồi mở tour bước hiện tại ngay.
                    setSkipAll(false);
                    setGuideOff(false);
                    dismissGuideHint();
                    runTour(stage, { force: true, onSkipAll: () => setGuideOff(true) });
                  }}
                  title="Xem lại hướng dẫn bước này"
                >
                  <Icon name="bulb" /> Hướng dẫn
                </button>
                {showGuideHint && !guideOff && (
                  <div className="guide-hint" role="status">
                    <span>
                      Bạn có thể xem hướng dẫn ở các bước làm như thế nào bằng cách nhấn vào đây
                    </span>
                    <button
                      type="button"
                      className="guide-hint-close"
                      onClick={dismissGuideHint}
                      aria-label="Đóng gợi ý"
                    >
                      <Icon name="x" />
                    </button>
                  </div>
                )}
              </div>
            )}
          </>
        }
      />

      {readOnly && (
        <p className="banner share-readonly-banner" role="status">
          <Icon name="eye" /> Bạn đang xem giáo án được chia sẻ
          {project?.owner_name ? ` từ ${project.owner_name}` : ""} — chế độ <b>chỉ xem</b>, không
          thể chỉnh sửa.
        </p>
      )}

      {draft && (
        <FlowStepper
          stage={stage}
          reached={reached}
          exported={status === "exported"}
          onJump={(key) => key !== "info" && setStage(key)}
        />
      )}

      {/* Hướng dẫn ngắn cho bước hiện tại. Ẩn khi user đã "Bỏ hướng dẫn" (guideOff) — chỉ
          hiện lại khi bấm nút "Hướng dẫn". */}
      {draft && !guideOff && <StepGuide stage={stage} />}

      {/* Cảnh báo "luôn cần" thu gọn thành chip — bấm mới bung, không chiếm cả dòng. */}
      <div className="notice-chips">
        <InfoChip icon="shield" label="Lưu ý an toàn" tone="warn">
          Nội dung thí nghiệm, hóa chất, phương trình và đáp án do AI tạo — giáo viên cần
          kiểm tra trước khi dùng.
        </InfoChip>
        {usedMock && (
          <InfoChip icon="warning" label="Bản mẫu" tone="warn">
            Một phần nội dung là <b>bản mẫu</b> (AI tạm thời chưa sẵn sàng).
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

      {/* CẢNH BÁO DÂY CHUYỀN — hạ thành CHIP gợi ý không chặn (quyết định 02/07):
          sửa tại chỗ trên bản in là thao tác thường xuyên, không nên nhảy banner to. */}
      {(showMatStale || showSyncStale) && !readOnly && (
        <div className="stale-chips" role="status">
          {showMatStale && (
            <div className="stale-chip">
              <Icon name="info" className="stale-chip-ic" />
              <div className="stale-chip-text">
                <b>Khung vừa thay đổi</b>
                <span>Học liệu đang theo khung cũ, một số chỗ có thể chưa khớp.</span>
              </div>
              <div className="stale-chip-actions">
                <button
                  type="button"
                  disabled={Boolean(busy)}
                  onClick={() => { setMatStaleDismiss(curSkelSig); setStage("proposed"); propose(); }}
                >
                  Xem lựa chọn
                </button>
                <button
                  type="button"
                  disabled={Boolean(busy) || selectedCount === 0}
                  onClick={() =>
                    setConfirmBox({
                      title: "Tạo lại học liệu?",
                      message:
                        "AI sẽ tạo lại học liệu theo phần khung mới và thay thế học liệu hiện có, bao gồm cả nội dung bạn đã sửa tay hoặc đã duyệt.",
                      confirmLabel: "Tạo lại học liệu",
                      onConfirm: () => { setConfirmBox(null); setMatStaleDismiss(curSkelSig); setStage("proposed"); generateFromProposals(); },
                    })
                  }
                >
                  Tạo lại
                </button>
                <button type="button" onClick={() => setMatStaleDismiss(curSkelSig)}>Bỏ qua</button>
              </div>
            </div>
          )}
          {showSyncStale && (
            <div className="stale-chip">
              <Icon name="info" className="stale-chip-ic" />
              <div className="stale-chip-text">
                <b>Bản giáo án chưa cập nhật</b>
                <span>Học liệu bạn vừa sửa chưa được đưa vào bản giáo án in.</span>
              </div>
              <div className="stale-chip-actions">
                <button
                  type="button"
                  className="chip-primary"
                  disabled={Boolean(busy) || approvedCount === 0}
                  onClick={() => { setSyncStaleDismiss(curSyncSig); syncGiaoAn(); }}
                >
                  Đồng bộ lại
                </button>
                <button type="button" onClick={() => setSyncStaleDismiss(curSyncSig)}>Để sau</button>
              </div>
            </div>
          )}
        </div>
      )}

      <div className={`work-area${previewOpen && draft && !previewDisabled ? " with-preview" : ""}`}>
        <div className="work-col">
      {previewOpen && draft && !previewDisabled && (
        <div className="stage-actionbar">{renderActionBar()}</div>
      )}
      {!draft ? (
        // Đang sinh khung (chưa có draft) -> hiện bộ khung rỗng + shimmer. Dùng cả gen toàn cục
        // để sống sót khi GV rời trang giữa lúc sinh rồi quay lại (busy local đã reset).
        busy === "skeleton" || (Boolean(gen) && gen.projectId === String(id)) ? (
          <KhungLoading />
        ) : (
        <div className="path-choose">
          <div className="path-head">
            <h2>Bắt đầu soạn giáo án</h2>
            <p className="muted">
              AI dựng khung trước, bạn duyệt và chọn học liệu từng bước — luôn chỉnh sửa lại được sau đó.
            </p>
          </div>
          <div className="path-grid">
            <div className="path-card recommended">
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
                  <Icon name="check" /> Tạo khung: mục tiêu · thiết bị · tiến trình
                </li>
                <li>
                  <Icon name="check" /> Duyệt &amp; chọn học liệu từng hoạt động
                </li>
                <li>
                  <Icon name="check" /> Tạo nội dung · kiểm tra · xuất file
                </li>
              </ul>
              <button
                className="btn btn-primary block"
                onClick={genSkeleton}
                disabled={Boolean(busy) || genBusyOther}
                title={genBusyOther ? "Đang soạn một bài khác — vui lòng đợi tạo xong rồi hãy tạo khung bài này" : undefined}
              >
                {busy === "skeleton" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
                {busy === "skeleton" ? "Đang tạo khung…" : "Tạo khung giáo án"}
              </button>
              {genBusyOther && (
                <p className="muted small" style={{ marginTop: 8, textAlign: "center" }}>
                  Đang soạn một bài khác — vui lòng đợi tạo xong rồi hãy tạo khung bài này.
                </p>
              )}
            </div>
          </div>
        </div>
        )
      ) : stage === "skeleton" ? (
        <SkeletonStage
          draft={draft}
          setField={setField}
          onDuyet={duyetKhung}
          onUpdate={capNhatKhung}
          returning={returningToSkeleton}
          busy={busy}
          detailsPending={detailsPending}
          previewBtn={previewBtn}
          lessonTotal={Number(project?.duration_minutes) || 45}
          onWarn={(title) => setWarn({ title })}
          onJump={scrollToField}
          aiIssues={aiIssues}
          hasBaseline={Boolean(baseline)}
          baselineDiff={baselineHasDiff}
          onResetField={resetFieldToBaseline}
          onResetAll={resetAllToBaseline}
        />
      ) : stage === "proposed" || stage === "configured" ? (
        // Đang AI đề xuất -> ProposeLoading (shimmer từng hoạt động, biết trước tên từ khung),
        // đề xuất về thì đổ vào ProposeStage. Giống KhungLoading -> SkeletonStage ở bước khung.
        proposePending ? (
          <ProposeLoading procedure={draft.procedure} />
        ) : (
        <ProposeStage
          draft={draft}
          proposals={proposals}
          selections={selections}
          onPropose={propose}
          onToggle={toggleSelect}
          onSelectAll={toggleSelectAll}
          onSetConfig={setConfig}
          onGenerate={generateFromProposals}
          busy={busy}
        />
        )
      ) : stage === "generated" ? (
        <GeneratedView
          materials={materials}
          busy={busy}
          genPending={genPending}
          onApprove={approveMat}
          onApproveAll={approveAllMats}
          onSaveEdit={saveMatEdit}
          onSync={syncGiaoAn}
        />
      ) : (
        <div className={`editor-layout${sideOpen ? "" : " side-collapsed"}`}>
          <div className="editor-main">
            {isFlowDraft ? (
            <div className="sync-review" ref={syncPageRef}>
              {!readOnly && (
                <div className="a4-toolbar" style={{ width: `calc(21cm * ${syncZoom})` }}>
                  <span className="a4-toolbar-hint">
                    <Icon name="edit" /> Bấm để sửa trực tiếp như Word
                  </span>
                  {baseline && (
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost"
                      onClick={resetAllToBaseline}
                      disabled={Boolean(busy)}
                      title="Thay mọi sửa tay bằng nội dung AI đã sinh ban đầu"
                    >
                      <Icon name="refresh" /> Khôi phục bản gốc AI
                    </button>
                  )}
                  <AdvancedEditMenu
                    disabled={Boolean(busy)}
                    items={[
                      { label: "Sửa khung giáo án", onClick: () => setStage("skeleton") },
                      { label: "Chọn lại học liệu", onClick: () => setStage("proposed") },
                      { label: "Sửa nội dung học liệu", onClick: () => setStage("generated") },
                    ]}
                  />
                </div>
              )}
              <div className="gv-page" style={{ zoom: syncZoom }}>
                <GiaoAnDoc
                  project={project}
                  draft={previewDraftPayload()}
                  checklist={checklist}
                  materials={materials}
                  onEditSection={(step) => setStage(step)}
                  editable={!readOnly}
                  onField={editInPlace}
                  onEditStructured={setEditStruct}
                  onEditMaterial={(m) =>
                    setEditMat({
                      material: m,
                      student_view: { ...(m.student_view || {}) },
                      teacher_view: { ...(m.teacher_view || {}) },
                    })
                  }
                />
              </div>
            </div>
            ) : (
            <>
            <EditorSection num="I" title="Mục tiêu bài học" hint="Tổng quan và mục tiêu theo CV 5512.">
              <Field icon="file" label="Tổng quan" {...fp("lesson_overview")}>
                <RichTextCell
                  value={draft.lesson_overview || ""}
                  onChange={(v) => setField("lesson_overview", v)}
                  placeholder="Bấm để soạn tổng quan bài học…"
                />
              </Field>

              <Field icon="check" label="Mục tiêu (CV 5512 — mỗi dòng 1)" {...fp("objectives")}>
                <ObjectivesEditor value={draft.objectives} onChange={(v) => setField("objectives", v)} />
              </Field>
            </EditorSection>

            <EditorSection num="II" title="Thiết bị dạy học & học liệu" hint="AI đề xuất, bạn sửa được — mỗi dòng một mục.">
              <Field icon="dashboard" label="Thiết bị & học liệu" {...fp("materials")}>
                <LinesTextarea rows={3} value={draft.materials} onChange={(v) => setField("materials", v)} />
              </Field>

              <Field icon="shield" label="Lưu ý an toàn (mỗi dòng 1)" {...fp("safety_notes")}>
                <LinesTextarea rows={3} value={draft.safety_notes} onChange={(v) => setField("safety_notes", v)} />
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

              <Field icon="list" label="Câu hỏi trắc nghiệm">
                <p className="muted small field-hint">
                  <Icon name="info" /> Mỗi câu: nội dung, các lựa chọn, đáp án đúng (chấm tròn) và giải thích.
                </p>
                <QuizEditor
                  quiz={draft.quiz || []}
                  answerKey={draft.answer_key || []}
                  onQuizChange={(v) => setField("quiz", v)}
                  onAnswerKeyChange={(v) => setField("answer_key", v)}
                />
              </Field>
            </EditorSection>

            <EditorSection title="Học liệu bổ trợ" hint="Dàn ý slide và bài tập về nhà.">
              <Field icon="dashboard" label="Slide outline (mỗi dòng 1)" {...fp("slide_outline")}>
                <LinesTextarea rows={4} value={draft.slide_outline} onChange={(v) => setField("slide_outline", v)} />
              </Field>

              <Field icon="file" label="Bài tập về nhà" {...fp("homework")}>
                <RichTextCell
                  value={draft.homework || ""}
                  onChange={(v) => setField("homework", v)}
                  placeholder="Bấm để soạn bài tập về nhà…"
                />
              </Field>
            </EditorSection>
            </>
            )}
          </div>

          {sideOpen ? (
          <aside className="editor-side editor-side-follow">
            <QualityPanel
              evaluation={evaluation}
              onRun={runEvaluate}
              running={busy === "evaluate"}
              onCollapse={() => setSideOpen(false)}
              onFlagFeedback={handleFlagFeedback}
            />

            {/* Bước Rà soát: chốt trạng thái là tùy chọn; xuất file mở ngay khi đã đồng bộ. */}
            <div className="card">
              <h3>{finalized ? "Đã rà soát" : "Chốt bản này"}</h3>
              <p className="muted small">
                {finalized
                  ? "Bản này đã được đánh dấu là đã rà soát. Bạn vẫn có thể sửa và xuất lại khi cần."
                  : canExport
                    ? "Bạn có thể xuất file ngay. Nếu đã xem qua các điểm cần chú ý, hãy đánh dấu bản này đã rà soát."
                    : "Đồng bộ học liệu vào giáo án trước khi xuất file."}
              </p>
              <div className="side-actions">
                <button
                  className="btn btn-primary block"
                  onClick={finalize}
                  disabled={busy === "finalize" || finalized || !canFinalize}
                >
                  {busy === "finalize" ? spin : <Icon name="check" />}
                  {finalized ? "Đã lưu giáo án" : "Lưu giáo án"}
                </button>
                {/* Flow (synced trở đi) sửa tại chỗ tự lưu -> ẩn "Lưu bản nháp"; giáo án kiểu
                    cũ (không học liệu, dùng setField không autosave) vẫn giữ nút để lưu. */}
                {!inSyncReview && (
                  <button className="btn block" onClick={() => save()} disabled={busy === "save"}>
                    {busy === "save" ? spin : <Icon name="save" />} Lưu bản nháp
                  </button>
                )}
              </div>
            </div>

            <ExportPanel
              canExport={canExport}
              onExportPdf={exportPdf}
              onExportWord={exportDocx}
              exporting={busy === "export"}
              onShare={shareLink}
              onBundle={exportBundle}
              bundling={busy === "bundle"}
              onSlides={FEATURE_SLIDES ? generateSlides : undefined}
              slidesBusy={busy === "slides"}
              onTogglePreview={inSyncReview ? undefined : () => setPreviewOpen((v) => !v)}
              previewOpen={previewOpen}
            />

            {FEATURE_SLIDE_STUDIO && (
              <button
                className="btn block"
                style={{ marginTop: 10 }}
                onClick={() => navigate(`/projects/${id}/slides`)}
                title="Sinh bộ slide bài giảng từ giáo án — sửa, thêm slide, trình chiếu, xuất HTML"
              >
                <Icon name="dashboard" /> Slide Studio
              </button>
            )}

          </aside>
          ) : (
            <button
              type="button"
              className="editor-side-rail"
              onClick={() => setSideOpen(true)}
              title="Mở bảng kiểm tra chất lượng"
              aria-label="Mở bảng kiểm tra chất lượng"
            >
              <svg className="editor-side-rail-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M15 6l-6 6 6 6" /></svg>
            </button>
          )}
        </div>
      )}
        </div>
        {previewOpen && draft && !previewDisabled && (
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

      {/* Container in PDF: render ra THẲNG body (portal) để khi @media print chỉ cần ẩn #root,
          không bị trang trắng thừa do layout editor. Luôn là bản giáo án ĐẦY ĐỦ (mọi mục). */}
      {draft &&
        createPortal(
          <div className="print-doc" aria-hidden="true">
            <div className="gv-page">
              <GiaoAnDoc
                project={project}
                draft={previewDraftPayload()}
                checklist={checklist}
                materials={materials}
              />
            </div>
          </div>,
          document.body,
        )}

      {/* Modal sửa nhanh field CÓ CẤU TRÚC ngay tại màn Đồng bộ (bút chì trên bản in). */}
      {editStruct && draft ? (
        <div className="modal-backdrop" onClick={closeStructModal}>
          <div className="modal struct-modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
            <h3>
              <Icon name="edit" />{" "}
              {{
                objectives: "Sửa mục tiêu (CV 5512)",
                materials: "Sửa thiết bị & học liệu",
                quiz: "Sửa câu hỏi trắc nghiệm",
                slide_outline: "Sửa gợi ý slide",
                differentiation: "Sửa định hướng phân hóa",
              }[editStruct] || "Sửa nội dung"}
            </h3>
            <div className="struct-modal-body">
              {editStruct === "objectives" && (
                <ObjectivesEditor value={draft.objectives} onChange={(v) => setField("objectives", v)} />
              )}
              {editStruct === "materials" && (
                <LinesTextarea rows={5} value={draft.materials} onChange={(v) => setField("materials", v)} />
              )}
              {editStruct === "quiz" && (
                <QuizEditor
                  quiz={draft.quiz || []}
                  answerKey={draft.answer_key || []}
                  onQuizChange={(v) => setField("quiz", v)}
                  onAnswerKeyChange={(v) => setField("answer_key", v)}
                />
              )}
              {editStruct === "slide_outline" && (
                <LinesTextarea rows={5} value={draft.slide_outline} onChange={(v) => setField("slide_outline", v)} />
              )}
              {editStruct === "differentiation" && (
                <DiffEditor value={draft.differentiation || {}} onChange={(v) => setField("differentiation", v)} />
              )}
            </div>
            <div className="modal-actions">
              <button type="button" className="btn btn-primary" onClick={closeStructModal}>
                Xong
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {/* Modal sửa 1 học liệu từ PHỤ LỤC (giữ approved, rev++ -> chip gợi ý đồng bộ lại). */}
      {editMat ? (
        <div className="modal-backdrop" onClick={() => setEditMat(null)}>
          <div className="modal struct-modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
            <h3>
              <Icon name="edit" /> Sửa học liệu — {editMat.material.title || ""}
            </h3>
            <div className="struct-modal-body">
              <p className="struct-view-label">Bản học sinh</p>
              <EditableView
                view={editMat.student_view}
                onChange={(v) => setEditMat((s) => ({ ...s, student_view: v }))}
              />
              <p className="struct-view-label">Bản giáo viên</p>
              <EditableView
                view={editMat.teacher_view}
                onChange={(v) => setEditMat((s) => ({ ...s, teacher_view: v }))}
              />
            </div>
            <div className="modal-actions">
              <button type="button" className="btn btn-ghost" onClick={() => setEditMat(null)}>
                Hủy
              </button>
              <button type="button" className="btn btn-primary" onClick={saveEditMat}>
                Lưu học liệu
              </button>
            </div>
          </div>
        </div>
      ) : null}

      <ConfirmDialog
        open={Boolean(confirmBox)}
        title={confirmBox?.title}
        message={confirmBox?.message}
        confirmLabel={confirmBox?.confirmLabel || "Xác nhận"}
        danger={confirmBox?.danger}
        onConfirm={confirmBox?.onConfirm}
        onCancel={() => setConfirmBox(null)}
      />

      <Toast message={msg} onClose={() => setMsg("")} />
      <Toast
        message={warn?.title}
        items={warn?.items}
        type="warn"
        duration={warn?.items?.length ? 0 : 4000}
        onItemClick={scrollToField}
        onClose={() => setWarn(null)}
      />
      {slideInput && (
        <SlideInputDialog
          data={slideInput}
          onRegenerate={regenerateSlides}
          regenerating={busy === "slides-regen"}
          onClose={() => setSlideInput(null)}
        />
      )}
      {/* Overlay chờ: ưu tiên nhãn bước cục bộ (instance đang chạy). Nếu instance này KHÔNG
          tự chạy nhưng gen toàn cục đang sinh cho đúng bài (ta vừa quay lại) -> vẫn hiện
          để báo "đang đợi". Chỉ instance tự chạy mới có nút Huỷ (abort) thật. */}
      {showWaitOverlay && (
        <StepWaiting
          label={waitLabel || gen.label}
          onCancel={startedHereRef.current ? cancelWait : cancelGen}
        />
      )}
    </div>
  );
}

// Bước 2 (flow): màn KHUNG giáo án — chỉ mục tiêu + thiết bị dự kiến + tiến trình
// (mục tiêu/nội dung/sản phẩm). CHƯA có phiếu/video/quiz (chọn ở bước sau).
// Số ký tự tối thiểu cho ô nội dung khung (chặn ghi quá ngắn / cẩu thả).
// Tổng quan + a/b/c + từng mục mục tiêu (kiến thức/năng lực/phẩm chất) yêu cầu ≥ 50 ký tự.
const SKEL_MIN = { phase: 3, abc: 50, overview: 50, obj: 50, line: 3 };

// Kiểm 1 đoạn text về mặt HÌNH THỨC (không xét ngữ nghĩa): đủ dài + có chữ thật + không
// spam ký tự / không full số / không lặp từ-dòng. Trả lý do lỗi (chuỗi ngắn) hoặc null.
// (Lạc đề / nội dung tầm bậy là lỗi NGỮ NGHĨA -> luật này không bắt được, để GV duyệt / LLM lo.)
function badText(value, min) {
  const t = String(value || "").trim();
  if (!t) return "để trống";
  if (t.length < min) return `quá ngắn (cần ≥ ${min} ký tự)`;
  // 1) Spam ký tự: 1 ký tự lặp ≥7 lần liên tiếp (aaaaaaa, !!!!!!!).
  if (/(.)\1{6,}/u.test(t)) return "ký tự lặp bất thường (spam)";
  // 2) Full số / toàn ký hiệu: cần có chữ, và chữ phải chiếm tỉ lệ tối thiểu.
  const letters = (t.match(/\p{L}/gu) || []).length;
  if (letters < 3) return "thiếu chữ — không nhận toàn số/ký tự đặc biệt";
  const nonSpace = t.replace(/\s/g, "").length;
  if (letters / Math.max(1, nonSpace) < 0.25) return "quá nhiều số/ký tự đặc biệt";
  // 5a) Dòng trùng lặp trong cùng ô (dán đi dán lại 1 dòng).
  const lines = t.split(/\n+/).map((l) => l.trim().toLowerCase()).filter(Boolean);
  if (lines.length >= 2 && new Set(lines).size < lines.length) return "có dòng trùng lặp";
  // 1b) Lặp từ: nhiều từ nhưng quá ít từ KHÁC NHAU (test test test test…).
  const words = t.toLowerCase().split(/\s+/).filter(Boolean);
  if (words.length >= 6 && new Set(words).size / words.length < 0.4)
    return "lặp từ quá nhiều (spam)";
  return null;
}

// Ngưỡng "gần giống" giữa 2 ô:
//  - JACCARD ≥ ngưỡng: bắt khi cả 2 ô bị sửa nhẹ THEO 2 HƯỚNG khác nhau.
//  - OVERLAP (hệ số chứa) ≥ ngưỡng: bắt khi 1 ô là "bản con" của ô kia (copy rồi XÓA/THÊM
//    vài dòng) — Jaccard đối xứng không bắt được ca này.
// NỚI LỎNG (2026-07): khung do AI sinh từ SGK có a/b/c cùng hoạt động dùng chung nhiều từ
// chuyên môn -> hay bị báo "gần giống" nhầm. Nâng ngưỡng + min-words để chỉ báo khi thực sự
// copy-paste, giảm báo nhầm. (exact match vẫn giữ — 2 ô y hệt là lỗi thật.)
const SKEL_DUP_JACCARD = 0.85;
const SKEL_DUP_OVERLAP = 0.95;
const SKEL_DUP_MIN_WORDS = 8; // tối thiểu số TỪ KHÁC NHAU để xét (tránh báo nhầm cụm/ô ngắn)
// Chuẩn hóa để SO TRÙNG giữa các ô: thường hóa, bỏ dấu câu, gộp khoảng trắng.
function normForDup(s) {
  return String(s || "")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}
// So 2 đoạn -> { exact, jaccard, overlap, minWords } hoặc null nếu có ô trống.
//  jaccard = |giao| / |hợp|        (đối xứng — sửa nhẹ 2 phía)
//  overlap = |giao| / |tập nhỏ|    (=1 khi 1 bên là tập con của bên kia — bớt/thêm dòng)
function dupStats(a, b) {
  const na = normForDup(a);
  const nb = normForDup(b);
  if (!na || !nb) return null;
  if (na === nb) return { exact: true, jaccard: 1, overlap: 1, minWords: Infinity };
  const sa = new Set(na.split(" "));
  const sb = new Set(nb.split(" "));
  let inter = 0;
  sa.forEach((w) => { if (sb.has(w)) inter += 1; });
  const union = sa.size + sb.size - inter;
  return {
    exact: false,
    jaccard: inter / union,
    overlap: inter / Math.min(sa.size, sb.size),
    minWords: Math.min(sa.size, sb.size),
  };
}

// Lỗi theo TỪNG ô của khung (null = hợp lệ) — nguồn chung cho cả inline lẫn toast.
function skeletonFieldErrors(draft, lessonTotal) {
  // 1 mục dạng danh sách dòng (mục tiêu con / thiết bị): bắt trùng dòng rồi soi cả mục như 1 đoạn.
  const blockErr = (xs, min) => {
    // Mục tiêu giờ có thể là rich text -> strip HTML để đếm độ dài/so trùng không dính thẻ.
    const arr = (Array.isArray(xs) ? xs : []).map((x) => richToPlain(x).trim()).filter(Boolean);
    if (arr.length === 0) return "đang trống";
    // 5b) Các dòng trùng nhau trong cùng mục (vd 3 dòng mục tiêu y hệt).
    if (new Set(arr.map((l) => l.toLowerCase())).size < arr.length) return "có dòng trùng lặp";
    return badText(arr.join(" "), min);
  };
  const obj = draft.objectives || {};
  const o = Array.isArray(obj) ? { kien_thuc: obj, nang_luc: [], pham_chat: [] } : obj;
  // Ô khung giờ có thể là rich text (RTE) -> validate/so-trùng trên PLAIN TEXT để độ dài
  // và jaccard không bị nhiễu bởi tag HTML. richToPlain giữ nguyên chuỗi thuần.
  const plainOverview = richToPlain(draft.lesson_overview);
  const proc = (draft.procedure || []).map((s) => ({
    ...s,
    muc_tieu: richToPlain(s.muc_tieu),
    noi_dung: richToPlain(s.noi_dung),
    san_pham: richToPlain(s.san_pham),
  }));
  const total = proc.reduce((sum, s) => sum + (Number(s.duration_minutes) || 0), 0);
  const fe = {
    overview: badText(plainOverview, SKEL_MIN.overview),
    objectives: {
      kien_thuc: blockErr(o.kien_thuc, SKEL_MIN.obj),
      nang_luc: blockErr(o.nang_luc, SKEL_MIN.obj),
      pham_chat: blockErr(o.pham_chat, SKEL_MIN.obj),
    },
    materials: blockErr(draft.materials, SKEL_MIN.line),
    empty: proc.length === 0 ? "Tiến trình (mục III) chưa có hoạt động nào" : null,
    procedure: proc.map((s) => ({
      phase: badText(s.phase, SKEL_MIN.phase),
      muc_tieu: badText(s.muc_tieu, SKEL_MIN.abc),
      noi_dung: badText(s.noi_dung, SKEL_MIN.abc),
      san_pham: badText(s.san_pham, SKEL_MIN.abc),
      duration: (Number(s.duration_minutes) || 0) > lessonTotal ? `> ${lessonTotal} phút` : null,
    })),
    total:
      total > lessonTotal
        ? `Tổng thời lượng ${total} phút vượt quá ${lessonTotal} phút của bài`
        : null,
  };

  // 5c) TRÙNG / GẦN GIỐNG GIỮA CÁC Ô (copy-paste 1 nội dung vào nhiều ô) — luật trong-ô ở
  // trên không bắt được. So mọi cặp ô có nội dung thực; gắn lỗi vào ô ĐỨNG SAU để mỗi cặp
  // chỉ báo 1 lần, và KHÔNG đè lên lỗi sẵn có (trống/quá ngắn/rác) của ô đó.
  const cells = [];
  const add = (text, label, get, set) => cells.push({ text, label, get, set });
  add(plainOverview, "Tổng quan", () => fe.overview, (m) => { fe.overview = m; });
  add((o.kien_thuc || []).join(" "), "Mục tiêu — Về kiến thức",
    () => fe.objectives.kien_thuc, (m) => { fe.objectives.kien_thuc = m; });
  add((o.nang_luc || []).join(" "), "Mục tiêu — Về năng lực",
    () => fe.objectives.nang_luc, (m) => { fe.objectives.nang_luc = m; });
  add((o.pham_chat || []).join(" "), "Mục tiêu — Về phẩm chất",
    () => fe.objectives.pham_chat, (m) => { fe.objectives.pham_chat = m; });
  add((Array.isArray(draft.materials) ? draft.materials : []).join(" "), "Thiết bị & học liệu",
    () => fe.materials, (m) => { fe.materials = m; });
  proc.forEach((s, i) => {
    add(s.muc_tieu, `Hoạt động ${i + 1} — a) Mục tiêu`,
      () => fe.procedure[i].muc_tieu, (m) => { fe.procedure[i].muc_tieu = m; });
    add(s.noi_dung, `Hoạt động ${i + 1} — b) Nội dung`,
      () => fe.procedure[i].noi_dung, (m) => { fe.procedure[i].noi_dung = m; });
    add(s.san_pham, `Hoạt động ${i + 1} — c) Sản phẩm`,
      () => fe.procedure[i].san_pham, (m) => { fe.procedure[i].san_pham = m; });
  });
  for (let i = 0; i < cells.length; i += 1) {
    for (let j = i + 1; j < cells.length; j += 1) {
      const a = cells[i];
      const b = cells[j];
      if (b.get()) continue; // ô sau đã có lỗi khác -> giữ nguyên
      const st = dupStats(a.text, b.text);
      if (!st) continue; // có ô trống
      if (st.exact) {
        b.set(`trùng nội dung với "${a.label}"`);
        continue;
      }
      // "gần giống" chỉ xét khi 2 ô đủ dài (tránh báo nhầm cụm ngắn). Bắt CẢ 2 ca:
      // sửa nhẹ 2 phía (jaccard) HOẶC 1 ô là bản con của ô kia (overlap — bớt/thêm dòng).
      if (st.minWords < SKEL_DUP_MIN_WORDS) continue;
      if (st.jaccard >= SKEL_DUP_JACCARD || st.overlap >= SKEL_DUP_OVERLAP) {
        b.set(`gần giống "${a.label}"`);
      }
    }
  }
  return fe;
}

// Danh sách lỗi CHI TIẾT (mỗi lỗi 1 dòng, kèm lý do) để hiện toast khi bấm "Duyệt khung".
function skeletonIssues(draft, lessonTotal) {
  const fe = skeletonFieldErrors(draft, lessonTotal);
  const issues = [];
  // target = id của ô để click vào lỗi là cuộn + focus tới đúng chỗ (xem scrollToField).
  if (fe.overview) issues.push({ text: `Tổng quan: ${fe.overview}`, target: "skel-overview" });
  const OBJ = {
    kien_thuc: "Mục tiêu — Về kiến thức",
    nang_luc: "Mục tiêu — Về năng lực",
    pham_chat: "Mục tiêu — Về phẩm chất",
  };
  Object.keys(OBJ).forEach((k) => {
    if (fe.objectives[k]) issues.push({ text: `${OBJ[k]}: ${fe.objectives[k]}`, target: `skel-obj-${k}` });
  });
  if (fe.materials)
    issues.push({ text: `Thiết bị & học liệu (mục II): ${fe.materials}`, target: "skel-materials" });
  if (fe.empty) issues.push({ text: fe.empty, target: "skel-proc" });
  const LBL = {
    phase: "Tên hoạt động",
    muc_tieu: "a) Mục tiêu",
    noi_dung: "b) Nội dung",
    san_pham: "c) Sản phẩm",
  };
  fe.procedure.forEach((e, i) => {
    // Tham chiếu theo VỊ TRÍ (Hoạt động mấy), KHÔNG lấy nội dung GV gõ làm tên.
    const name = `Hoạt động ${i + 1}`;
    // Mỗi ô sai -> 1 dòng riêng kèm lý do cụ thể (trống / quá ngắn / ký tự rác).
    Object.keys(LBL).forEach((k) => {
      if (e[k]) issues.push({ text: `${name} — ${LBL[k]}: ${e[k]}`, target: `skel-proc-${i}-${k}` });
    });
    if (e.duration)
      issues.push({ text: `${name} — thời lượng ${e.duration}`, target: `skel-proc-${i}-duration` });
  });
  if (fe.total) issues.push({ text: fe.total, target: "skel-proc" });
  return issues;
}

function SkeletonStage({ draft, setField, onDuyet, onUpdate, returning = false, busy, detailsPending = false, previewBtn, lessonTotal, onWarn, onJump, aiIssues = [], hasBaseline = false, baselineDiff = () => false, onResetField, onResetAll }) {
  const [touched, setTouched] = useState(false); // bấm "Duyệt khung" rồi -> lộ inline error
  const procedure = draft.procedure || [];
  const total = procedure.reduce((sum, s) => sum + (Number(s.duration_minutes) || 0), 0);
  const over = total > lessonTotal;
  const fe = skeletonFieldErrors(draft, lessonTotal);
  const issues = skeletonIssues(draft, lessonTotal);

  // Toast cảnh báo khi VỪA vượt tổng thời lượng (chỉ bắn lúc đổi trạng thái -> không spam mỗi lần gõ).
  useEffect(() => {
    if (over) onWarn?.(`Tổng thời lượng ${total} phút vượt quá ${lessonTotal} phút của bài.`);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [over]);

  const handleDuyet = () => {
    setTouched(true); // lộ inline error trên các ô sai + panel lỗi trong card; chặn do duyetKhung lo
    onDuyet();
  };
  // Quay lại sửa: "Cập nhật khung" — cũng lộ inline lỗi rồi để capNhatKhung lo phần chặn/lưu.
  const handleUpdate = () => {
    setTouched(true);
    onUpdate?.();
  };

  return (
    <div className="editor-layout">
      <div className="editor-main">
        <Field
          id="skel-overview-field"
          icon="file"
          label="Tổng quan"
          onReset={onResetField ? (label) => onResetField("lesson_overview", label) : undefined}
          canReset={baselineDiff("lesson_overview")}
        >
          {/* RTE (đồng nhất với sửa tại chỗ ở màn Đồng bộ) — prompt backend tự strip HTML. */}
          <div id="skel-overview" className={touched && fe.overview ? "rtc-err" : undefined}>
            <RichTextCell
              value={draft.lesson_overview || ""}
              onChange={(v) => setField("lesson_overview", v)}
              placeholder="Bấm để soạn tổng quan bài học…"
              live
            />
          </div>
          {touched && fe.overview && <p className="field-err">{fe.overview}</p>}
        </Field>

        <Field
          id="skel-objectives"
          icon="check"
          label="Mục tiêu (CV 5512 — mỗi dòng 1)"
          onReset={onResetField ? (label) => onResetField("objectives", label) : undefined}
          canReset={baselineDiff("objectives")}
        >
          <ObjectivesEditor
            value={draft.objectives}
            onChange={(v) => setField("objectives", v)}
            errors={touched ? fe.objectives : null}
            idPrefix="skel-obj"
          />
        </Field>

        <Field
          icon="dashboard"
          label="Thiết bị & học liệu dự kiến — mục II (mỗi dòng 1)"
          onReset={onResetField ? (label) => onResetField("materials", label) : undefined}
          canReset={baselineDiff("materials")}
        >
          <LinesTextarea
            id="skel-materials"
            rows={3}
            value={draft.materials}
            onChange={(v) => setField("materials", v)}
            className={touched && fe.materials ? "in-err" : undefined}
          />
          {touched && fe.materials && <p className="field-err">{fe.materials}</p>}
        </Field>

        <Field
          id="skel-proc"
          icon="clock"
          label={`Tiến trình — khung (tổng ${total}/${lessonTotal} phút)`}
          onReset={onResetField ? (label) => onResetField("procedure", label) : undefined}
          canReset={baselineDiff("procedure")}
        >
          <SkeletonProcedureEditor
            value={procedure}
            onChange={(v) => setField("procedure", v)}
            max={lessonTotal}
            errors={touched ? fe.procedure : null}
            detailsPending={detailsPending}
            typing={busy === "skeleton"}
          />
          {touched && fe.empty && <p className="field-err">{fe.empty}</p>}
          {over && <p className="field-err">{fe.total} — hãy chỉnh lại trước khi duyệt khung.</p>}
        </Field>
      </div>

      <aside className="editor-side editor-side-follow">
        <div className="card">
          <h3>{returning ? "Sửa khung giáo án" : "Bước 2 / Tạo khung giáo án"}</h3>
          <p className="muted small">
            {returning
              ? "Cập nhật khung sẽ lưu thay đổi rồi quay lại màn Đồng bộ. Học liệu đã tạo được GIỮ NGUYÊN (không đề xuất lại) — nếu khung đổi nhiều, dùng cảnh báo phía trên để tạo lại / đồng bộ lại học liệu."
              : "Khung gồm mục tiêu, thiết bị dự kiến và tiến trình các hoạt động. Duyệt xong sẽ sang bước đề xuất học liệu."}
          </p>
          {draft.khung_sources?.length > 0 && (
            <div className="skel-khung-src">
              <SourceCite sources={draft.khung_sources} label="Nguồn của khung" />
              <p className="muted small">
                Các đoạn tài liệu (SGK/PDF) đã đưa vào để AI sinh khung. Mỗi hoạt động phía trái
                có thể có chip <b>Nguồn</b> riêng chỉ ra đoạn bám nhất.
              </p>
            </div>
          )}
          <div className="side-actions">
            {returning ? (
              <button className="btn btn-primary block" data-tour="primary-action" onClick={handleUpdate} disabled={Boolean(busy)}>
                {busy === "capnhat" ? <Icon name="clock" className="spin" /> : <Icon name="check" />}
                {busy === "capnhat" ? "Đang cập nhật…" : "Cập nhật khung"}
              </button>
            ) : (
              <button className="btn btn-primary block" data-tour="primary-action" onClick={handleDuyet} disabled={Boolean(busy)}>
                {busy === "duyet" ? <Icon name="clock" className="spin" /> : <Icon name="check" />}
                {busy === "duyet" ? "Đang đề xuất học liệu…" : "Duyệt khung →"}
              </button>
            )}
            {previewBtn}
            {hasBaseline && (
              <button
                className="btn btn-ghost block"
                onClick={onResetAll}
                disabled={Boolean(busy)}
                title="Thay mọi sửa tay bằng khung AI đã sinh ban đầu"
              >
                <Icon name="refresh" /> Khôi phục bản gốc AI
              </button>
            )}
          </div>
          {((touched && issues.length > 0) || aiIssues.length > 0) && (
            <div className="skel-errs">
              {touched && issues.length > 0 && (
                <>
                  <p className="skel-errs-head">
                    <Icon name="warning" /> Cần sửa {issues.length} lỗi (bấm để tới ô):
                  </p>
                  <ul className="skel-errs-list">
                    {issues.map((it, i) => (
                      <li key={i}>
                        <button type="button" className="toast-err" onClick={() => onJump?.(it.target)}>
                          <span className="toast-err-dot" />
                          <span className="toast-err-text">{it.text}</span>
                          <Icon name="chevronRight" />
                        </button>
                      </li>
                    ))}
                  </ul>
                </>
              )}
              {aiIssues.length > 0 && (
                <>
                  <p className="skel-errs-head">
                    <Icon name="warning" /> AI phát hiện nội dung không hợp lệ:
                  </p>
                  <ul className="skel-errs-list">
                    {aiIssues.map((t, i) => (
                      <li key={i}>
                        <span className="toast-err is-static">
                          <span className="toast-err-dot" />
                          <span className="toast-err-text">{t}</span>
                        </span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}

// Nấc 2 (hiệu ứng C): "gõ chữ" client-side khi text vừa từ AI về. Chạy 1 LẦN lúc xuất hiện
// trong quá trình sinh (typing=true); xong -> render ô sửa thật MÃI (dù value đổi do GV gõ).
// GV quay lại sửa (typing=false) hiện thẳng, không gõ lại. Không SSE, không token thêm.
//
// QUAN TRỌNG: chốt chuỗi lúc mount (captured) và dùng cờ `done` để quyết định — KHÔNG so
// shown với plain.length hiện tại. Nếu so theo value hiện tại thì khi GV gõ thêm (value dài
// ra) component sẽ tưởng "chưa gõ xong" -> văng khỏi ô sửa, xoá chữ, nhấp nháy caret.
function Typewriter({ value, typing, children }) {
  const captured = useRef(null); // chuỗi plain chốt lúc mount, không đổi theo prop sau đó
  if (captured.current === null) captured.current = String(value || "").replace(/<[^>]*>/g, "");
  const full = captured.current;
  const reduce =
    typeof window !== "undefined" &&
    window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
  const animate = typing && !!full && !reduce;
  const [done, setDone] = useState(!animate); // không cần gõ -> xong ngay
  const [shown, setShown] = useState(animate ? 0 : full.length);
  useEffect(() => {
    if (!animate) return;
    const perTick = Math.max(2, Math.ceil(full.length / 45)); // ~45 nhịp -> gõ nhanh (~1s)
    let i = 0;
    const iv = setInterval(() => {
      i += perTick;
      if (i >= full.length) {
        setShown(full.length);
        setDone(true);
        clearInterval(iv);
      } else {
        setShown(i);
      }
    }, 22);
    return () => clearInterval(iv);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  if (done) return children; // đã gõ xong (hoặc không cần gõ) -> luôn là ô sửa thật
  return (
    <div className="rtc-view typing" aria-hidden="true">
      {full.slice(0, shown)}
      <span className="type-caret" />
    </div>
  );
}

// Tiến trình ở bước khung: chỉ a) Mục tiêu, b) Nội dung, c) Sản phẩm — chưa tổ chức
// thực hiện / phiếu (để bước sinh học liệu). Không thêm/xóa hoạt động ở đây để giữ phase_id.
// Citation khung — chip "Nguồn (n)" mở ra popover các đoạn SGK đã góp phần sinh nội dung.
// "Độ liên quan" định tính (ẩn % kỹ thuật): ưu tiên phán định của model (verdict), fallback điểm.
const RELEVANCE = {
  cao: { cls: "ok", label: "Cao" },
  tb: { cls: "warn", label: "Trung bình" },
  thap: { cls: "low", label: "Thấp" },
};
function citeRelevance(c) {
  if (c.verdict === "supported") return RELEVANCE.cao;
  if (c.verdict === "partial") return RELEVANCE.tb;
  if (c.verdict === "unrelated") return RELEVANCE.thap;
  const s = typeof c.score === "number" ? c.score : 0; // fallback khi chưa chấm căn cứ
  if (s >= 0.8) return RELEVANCE.cao;
  if (s >= 0.65) return RELEVANCE.tb;
  return RELEVANCE.thap;
}
// Dòng vị trí: "Nguồn N · <tên tài liệu> · Trang X · Đoạn Y" (bỏ phần thiếu dữ liệu).
function citeLocation(c, ordinal) {
  const bits = [`Nguồn ${ordinal}`];
  bits.push((c.filename || "Tài liệu").replace(/\.(pdf|md|docx?|txt)$/i, ""));
  if (c.page) bits.push(`Trang ${c.page}`);
  if (c.doan) bits.push(`Đoạn ${c.doan}`);
  else if (c.heading) bits.push(c.heading);
  return bits.join(" · ");
}

// 1 đoạn trích: dòng vị trí + NGUYÊN đoạn dài (tô đậm câu được dùng) + "Độ liên quan".
function CitePassage({ c, ordinal }) {
  const parts =
    Array.isArray(c.parts) && c.parts.length
      ? c.parts
      : [{ text: (c.text || "").trim(), hit: false }]; // draft cũ chưa có parts -> hiện phẳng
  const rel = citeRelevance(c);
  return (
    <div className="src-cite-item">
      <div className="src-cite-locrow">
        <Icon name="bookmark" className="src-cite-loc-ic" />
        <span className="src-cite-loc-text">{citeLocation(c, ordinal)}</span>
      </div>
      <blockquote className="src-cite-quote">
        {parts.map((p, i) =>
          p.hit ? (
            <mark key={i} className="src-cite-hit">{p.text}</mark>
          ) : (
            <span key={i}>{p.text}</span>
          ),
        )}
      </blockquote>
      <div className="src-cite-foot">
        <span className="src-cite-rel-label">Độ liên quan:</span>
        <span className={`src-cite-rel-tag ${rel.cls}`}>{rel.label}</span>
      </div>
    </div>
  );
}

// Citation của 1 ô — chip "Nguồn (n)" mở ra danh sách nguồn (đánh số, có vị trí trang/đoạn).
function SourceCite({ sources, label = "Nguồn" }) {
  const list = sources || [];
  if (list.length === 0) return null;
  return (
    <details className="src-cite">
      <summary className="src-cite-chip" title="Các đoạn tài liệu góp phần sinh nội dung này">
        <Icon name="book" className="src-cite-chip-ic" />
        <span className="src-cite-chip-label">{label}</span>
        <span className="src-cite-chip-count">{list.length}</span>
        <Icon name="chevronDown" className="src-cite-caret" />
      </summary>
      <div className="src-cite-groups">
        <p className="src-cite-hint">
          Đoạn trích từ tài liệu của bạn; <mark className="src-cite-hit">phần in đậm</mark> là
          nội dung khớp nhất với ô này.
        </p>
        {list.map((c, i) => (
          <CitePassage key={i} c={c} ordinal={i + 1} />
        ))}
      </div>
    </details>
  );
}

function SkeletonProcedureEditor({ value, onChange, max, errors, detailsPending = false, typing = false }) {
  const update = (i, k, v) => onChange(value.map((s, idx) => (idx === i ? { ...s, [k]: v } : s)));
  // Số phút mỗi hoạt động không vượt quá thời lượng bài (clamp khi nhập).
  const setDur = (i, raw) =>
    update(i, "duration_minutes", Math.max(0, Math.min(Number(raw) || 0, max || Infinity)));
  const parts = PROC_PARTS.slice(0, 3); // muc_tieu / noi_dung / san_pham
  return (
    <div className="proc">
      {value.map((s, i) => {
        const err = (errors && errors[i]) || {};
        return (
          <div key={s.phase_id || i} className="proc-row">
            <div className="proc-head">
              <input
                id={`skel-proc-${i}-phase`}
                className={`proc-phase${err.phase ? " in-err" : ""}`}
                value={s.phase || ""}
                placeholder="Tên hoạt động"
                onChange={(ev) => update(i, "phase", ev.target.value)}
              />
              <div className="proc-dur-box">
                <input
                  id={`skel-proc-${i}-duration`}
                  className={`proc-dur${err.duration ? " in-err" : ""}`}
                  type="number"
                  min="0"
                  max={max || undefined}
                  value={s.duration_minutes || 0}
                  onChange={(ev) => setDur(i, ev.target.value)}
                  aria-label="Số phút"
                />
                <span className="proc-unit">phút</span>
              </div>
            </div>
            {err.phase && <p className="field-err">Tên hoạt động: {err.phase}</p>}
            {parts.map(([k, label]) => (
              <div key={k} className="proc-field">
                <label className="small">{label}</label>
                {/* Nấc 2: b) nội dung + c) sản phẩm còn trống trong lúc đợt 2 điền -> shimmer. */}
                {detailsPending && !s[k] ? (
                  <div id={`skel-proc-${i}-${k}`} className="proc-field-loading" aria-busy="true">
                    <div className="shimmer-bar" style={{ width: "94%" }} />
                    <div className="shimmer-bar" style={{ width: "80%" }} />
                  </div>
                ) : (
                  <>
                    {/* Gõ chữ khi vừa sinh (typing); xong -> RTE sửa thật (giữ định dạng khi quay lại). */}
                    <Typewriter value={s[k]} typing={typing}>
                      <div id={`skel-proc-${i}-${k}`} className={err[k] ? "rtc-err" : undefined}>
                        <RichTextCell
                          value={s[k] || ""}
                          onChange={(v) => update(i, k, v)}
                          placeholder={`Bấm để soạn ${label}…`}
                          live
                        />
                      </div>
                    </Typewriter>
                    {err[k] && <p className="field-err">{label}: {err[k]}</p>}
                  </>
                )}
                {/* Citation (Method B): nguồn RIÊNG cho từng ô a/b/c. */}
                <SourceCite sources={s.sources_by_field?.[k]} />
              </div>
            ))}
          </div>
        );
      })}
    </div>
  );
}

// Bước 3-4 (flow): màn ĐỀ XUẤT học liệu theo hoạt động + GV chọn nhanh, rồi sinh thẳng.
function ProposeStage({ draft, proposals, selections, onPropose, onToggle, onSelectAll, onSetConfig, onGenerate, busy }) {
  const procedure = draft.procedure || [];
  const hasProposals = Object.keys(proposals || {}).length > 0;
  const selectedCount = Object.values(selections || {}).reduce(
    (n, phase) => n + Object.values(phase || {}).filter((x) => x?.selected).length,
    0,
  );
  const totalProposals = Object.values(proposals || {}).reduce(
    (n, items) => n + (items?.length || 0),
    0,
  );
  const allSelected = totalProposals > 0 && selectedCount === totalProposals;

  if (!hasProposals) {
    return (
      <div className="card empty">
        <Icon name="sparkles" style={{ width: "2rem", height: "2rem" }} />
        <p>
          Khung đã duyệt. Bước này AI <b>gợi ý loại học liệu</b> cho từng hoạt động — chưa
          tạo nội dung. Bạn sẽ chọn cái cần dùng.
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
                  const cfgFields = CONFIG_FIELDS[it.type] || [];
                  const cfg = selections[pid]?.[it.id]?.config || {};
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
                      {/* Đã tick + loại có tham số -> chỉnh ngay tại chỗ (gộp từ bước cấu hình cũ). */}
                      {checked && cfgFields.length > 0 && (
                        <div className="proposal-config config-grid">
                          {cfgFields.map((f) => (
                            <ConfigField
                              key={f.key}
                              f={f}
                              value={cfg[f.key] ?? f.def}
                              onChange={(v) => onSetConfig(pid, it.id, f.key, v)}
                            />
                          ))}
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </div>

      <aside className="editor-side editor-side-follow">
        <div className="card">
          <h3>Chọn &amp; cấu hình học liệu</h3>
          <p className="muted small">
            Đã chọn <b>{selectedCount}</b>/{totalProposals} học liệu. AI chỉ tạo những gì bạn chọn.
            Tick xong có thể chỉnh nhanh (số câu, số nhiệm vụ…) ngay dưới mỗi mục đã chọn.
          </p>
          <div className="side-actions">
            <button
              className="btn block"
              onClick={onSelectAll}
              disabled={Boolean(busy) || totalProposals === 0}
            >
              <Icon name={allSelected ? "x" : "check"} />
              {allSelected ? "Bỏ chọn tất cả" : "Chọn tất cả"}
            </button>
            <button
              className="btn btn-primary block"
              data-tour="primary-action"
              onClick={onGenerate}
              disabled={Boolean(busy) || selectedCount === 0}
            >
              {busy === "genmat" ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {busy === "genmat" ? "Đang tạo…" : "Tạo học liệu"}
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
    { key: "so_nhiem_vu", label: "Số nhiệm vụ", type: "number", def: 3, min: 1, max: 10 },
    { key: "hinh_thuc", label: "Hình thức", type: "text", def: "Nhóm 4" },
    { key: "co_dap_an", label: "Có đáp án", type: "checkbox", def: true },
    { key: "phan_hoa", label: "Có phân hóa", type: "checkbox", def: false },
  ],
  quiz: [
    { key: "so_cau", label: "Số câu", type: "number", def: 5, min: 1, max: 10 },
    { key: "co_giai_thich", label: "Có giải thích", type: "checkbox", def: true },
  ],
  cau_hoi: [{ key: "so_cau", label: "Số câu", type: "number", def: 3, min: 1, max: 10 }],
  video: [{ key: "thoi_luong", label: "Thời lượng dùng (phút)", type: "number", def: 2, min: 1, max: 30 }],
};

function ConfigField({ f, value, onChange }) {
  if (f.type === "checkbox") {
    return (
      <label className="config-check">
        <input type="checkbox" checked={Boolean(value)} onChange={(e) => onChange(e.target.checked)} />
        <span>{f.label}</span>
      </label>
    );
  }
  if (f.type === "number") {
    // Chặn giá trị vô lý (âm/0/thập phân/vượt trần): kẹp về [min, max] ngay khi gõ — vì
    // thuộc tính min/max của HTML chỉ chặn nút mũi tên, KHÔNG chặn gõ tay "-1".
    const min = f.min ?? 1;
    const clampNum = (raw) => {
      let n = Math.round(Number(raw));
      if (!Number.isFinite(n) || n < min) n = min;
      if (f.max != null && n > f.max) n = f.max;
      return n;
    };
    return (
      <div className="config-item">
        <label className="small">{f.label}</label>
        <input
          type="number"
          min={min}
          max={f.max}
          step={1}
          value={value}
          onChange={(e) => onChange(clampNum(e.target.value))}
        />
      </div>
    );
  }
  return (
    <div className="config-item">
      <label className="small">{f.label}</label>
      <input type={f.type} value={value} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}

// Bước 6-8 (flow): xem học liệu (bản HS + bản GV), duyệt/sinh lại từng cái, rồi đồng bộ.
function GeneratedView({ materials, busy, genPending = 0, onApprove, onApproveAll, onSaveEdit, onSync }) {
  const approvedCount = materials.filter((m) => m.approved).length;
  const allApproved = materials.length > 0 && approvedCount === materials.length;
  // Số hoạt động có ít nhất 1 học liệu đã duyệt -> AI sẽ viết lại mục d) cho bấy nhiêu hoạt động.
  const phasesWithApproved = new Set(
    materials.filter((m) => m.approved).map((m) => m.phase_id || ""),
  ).size;
  return (
    <div className="editor-layout">
      <div className="editor-main">
        {materials.map((m) => (
          <MaterialCard
            key={m.id}
            m={m}
            busy={busy}
            onApprove={onApprove}
            onSaveEdit={onSaveEdit}
          />
        ))}
      </div>
      <aside className="editor-side editor-side-follow">
        <div className="card">
          <h3>Bước 7-8 / Duyệt & đồng bộ</h3>
          <p className="muted small">
            <b>Duyệt</b> = xác nhận học liệu đạt, được đưa vào giáo án. <b>Đồng bộ</b> = ghi học
            liệu đã duyệt vào giáo án tổng hợp (không tạo nội dung mới).
          </p>
          <p className="muted small">
            Đã duyệt <b>{approvedCount}</b>/{materials.length} học liệu.
          </p>
          <div className="side-actions">
            <button
              className="btn block"
              onClick={onApproveAll}
              disabled={Boolean(busy) || materials.length === 0}
            >
              <Icon name={allApproved ? "x" : "checkCircle"} />
              {allApproved ? "Bỏ duyệt tất cả" : "Duyệt tất cả"}
            </button>
          </div>
          {/* Preview TRUNG THỰC: phụ lục đánh số là tất định; mục d) do AI viết lại (không hứa trước). */}
          {approvedCount > 0 && (
            <div className="sync-preview">
              <p className="sync-preview-head small">Khi đồng bộ sẽ:</p>
              <ul className="sync-preview-list small">
                <li>
                  Thêm {approvedCount} học liệu vào <b>Phụ lục</b> (PL1–PL{approvedCount}) và liệt
                  kê ở <b>mục II</b> kèm số phụ lục.
                </li>
                <li>
                  AI <b>viết lại mục d) Tổ chức thực hiện</b> cho {phasesWithApproved} hoạt động có
                  học liệu (mục a/b/c của khung giữ nguyên).
                </li>
              </ul>
            </div>
          )}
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
          </div>
        </div>
      </aside>
    </div>
  );
}

// Nhãn tiếng Việt cho LOẠI học liệu (khớp MATERIAL_TYPES ở backend) — tránh hiện key thô
// như "cau_hoi"/"tinh_huong". Loại lạ -> humanize (bỏ _, viết hoa đầu).
const MATERIAL_TYPE_LABELS = {
  image: "Hình ảnh tình huống",
  video: "Video minh họa",
  phieu_hoc_tap: "Phiếu học tập",
  so_do: "Sơ đồ / hình chưa hoàn chỉnh",
  cau_hoi: "Bộ câu hỏi",
  quiz: "Câu hỏi trắc nghiệm",
  tinh_huong: "Tình huống vận dụng",
  bang_kiem: "Bảng kiểm đánh giá",
  tro_choi: "Trò chơi củng cố",
};

function materialTypeLabel(t) {
  return (
    MATERIAL_TYPE_LABELS[t] ||
    String(t || "").replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase())
  );
}

function MaterialCard({ m, busy, onApprove, onSaveEdit }) {
  // Chế độ sửa tay: giữ bản nháp 2 view, lưu mới ghi DB; Hủy bỏ thay đổi.
  const [editing, setEditing] = useState(false);
  const [edit, setEdit] = useState(null);
  // Học liệu video: ô GẮN LINK ngay trên thẻ (không cần vào chế độ Sửa).
  const savedLink = typeof m.student_view?.video_url === "string" ? m.student_view.video_url : "";
  const [videoLink, setVideoLink] = useState(savedLink);
  const saveBusy = busy === `save-${m.id}`;
  const isVideo = m.type === "video";
  const linkValid = /^https?:\/\//i.test(videoLink.trim());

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
  // Lưu riêng link video (gộp vào student_view, giữ nguyên các phần khác).
  function saveVideoLink() {
    onSaveEdit(m.id, {
      student_view: { ...(m.student_view || {}), video_url: videoLink.trim() },
      teacher_view: m.teacher_view || {},
    });
  }

  return (
    <div className={`field-block card${m.approved ? " material-approved" : ""}${editing ? " material-editing" : ""}`}>
      <div className="material-head">
        <div className="material-head-info">
          <p className="field-label" style={{ margin: 0 }}>
            <Icon name="file" /> {m.title}
          </p>
          <span className="material-type">{materialTypeLabel(m.type)}</span>
        </div>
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
            <button type="button" className="btn btn-sm" disabled={Boolean(busy)} onClick={startEdit}>
              <Icon name="edit" /> Sửa
            </button>
            <label className="material-approve small">
              <input
                type="checkbox"
                checked={Boolean(m.approved)}
                onChange={(e) => onApprove(m.id, e.target.checked)}
              />
              <span>Duyệt</span>
            </label>
          </div>
        )}
      </div>
      {m.pending ? (
        <div className="material-views mat-card-loading" aria-busy="true">
          <p className="khung-loading-status" role="status">
            <Icon name="sparkles" /> Đang sinh nội dung…
          </p>
          <div className="shimmer-bar" style={{ width: "95%" }} />
          <div className="shimmer-bar" style={{ width: "88%" }} />
          <div className="shimmer-bar" style={{ width: "72%" }} />
        </div>
      ) : !editing && isQuizMaterial(m) ? (
        <QuizPairedView studentView={m.student_view} teacherView={m.teacher_view} />
      ) : (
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
      )}
      {!editing && isVideo && (
        <div className="material-videolink">
          <label className="small">
            <Icon name="file" /> Liên kết video — sẽ được gắn vào giáo án khi đồng bộ
          </label>
          <div className="videolink-row">
            <input
              type="url"
              inputMode="url"
              placeholder="Dán link video (vd https://youtu.be/...)"
              value={videoLink}
              onChange={(e) => setVideoLink(e.target.value)}
            />
            <button
              type="button"
              className="btn btn-sm btn-primary"
              disabled={Boolean(busy) || videoLink.trim() === savedLink}
              onClick={saveVideoLink}
            >
              {saveBusy ? <Icon name="clock" className="spin" /> : <Icon name="check" />}
              {saveBusy ? "Đang lưu…" : "Lưu link"}
            </button>
          </div>
          {linkValid && (
            <a className="mv-link-prev" href={videoLink.trim()} target="_blank" rel="noreferrer">
              <Icon name="eye" /> Mở thử liên kết
            </a>
          )}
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
  video_url: "Liên kết video", video_link: "Liên kết video", video: "Liên kết video",
  huong_dan: "Hướng dẫn", huongdan: "Hướng dẫn", guide: "Hướng dẫn",
  // Phân hóa (key tiếng Anh do LLM sinh ra)
  for_struggling_students: "Học sinh cần hỗ trợ", struggling_students: "Học sinh cần hỗ trợ",
  struggling: "Học sinh cần hỗ trợ", basic: "Học sinh cần hỗ trợ", ho_tro: "Học sinh cần hỗ trợ",
  for_advanced_students: "Học sinh khá giỏi", advanced_students: "Học sinh khá giỏi",
  advanced: "Học sinh khá giỏi", mo_rong: "Học sinh khá giỏi",
  standard: "Học sinh đại trà", dat_yeu_cau: "Học sinh đại trà",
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

// Khóa dành cho ẢNH (kể cả khi đang trống) -> editor hiện ô tải/dán ảnh thay vì textarea base64.
const isImageKey = (k) => k === "image_url" || k === "image";
// Khóa dành cho LINK VIDEO -> editor hiện ô nhập đường dẫn (dán link) thay vì textarea.
const isVideoKey = (k) => k === "video_url" || k === "video_link" || k === "video";

// Thu nhỏ ảnh client-side: cạnh dài ≤ 1200px, nén JPEG -> tránh phình draft/DOCX. Trả data URI.
function shrinkImage(blob) {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      const MAX = 1200;
      const scale = Math.min(1, MAX / Math.max(img.width, img.height));
      const w = Math.max(1, Math.round(img.width * scale));
      const h = Math.max(1, Math.round(img.height * scale));
      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#fff"; // nền trắng cho ảnh PNG trong suốt khỏi thành đen khi nén JPEG
      ctx.fillRect(0, 0, w, h);
      ctx.drawImage(img, 0, 0, w, h);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL("image/jpeg", 0.85));
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      resolve(null);
    };
    img.src = url;
  });
}

// Học liệu quiz: student_view có mảng `quiz`, teacher_view có mảng `answer_key`.
function isQuizMaterial(m) {
  return Array.isArray(m?.student_view?.quiz) && Array.isArray(m?.teacher_view?.answer_key);
}

// Render quiz dạng LƯỚI GHÉP CẶP: mỗi hàng = câu hỏi (trái) + đáp án tương ứng (phải),
// căn cùng chiều cao để "Câu số N" hai bên luôn ngang hàng. Ghép theo id, thiếu thì theo thứ tự.
function QuizPairedView({ studentView, teacherView }) {
  const quiz = Array.isArray(studentView?.quiz) ? studentView.quiz : [];
  const keys = Array.isArray(teacherView?.answer_key) ? teacherView.answer_key : [];
  const ansById = new Map(keys.filter((a) => a && a.id != null).map((a) => [a.id, a]));
  const n = Math.max(quiz.length, keys.length);
  const rows = [];
  for (let i = 0; i < n; i += 1) {
    const q = quiz[i] || null;
    const a = (q && ansById.get(q.id)) || keys[i] || null;
    rows.push({ q, a, i });
  }
  return (
    <div className="quiz-paired">
      <h4 className="small quiz-head">Bản học sinh</h4>
      <h4 className="small quiz-head">Bản giáo viên</h4>
      <span className="mv-key quiz-sub">Câu hỏi trắc nghiệm</span>
      <span className="mv-key quiz-sub">Đáp án</span>
      {rows.map(({ q, a, i }) => (
        <Fragment key={i}>
          <div className="quiz-cell">
            {q ? <MaterialView view={q} /> : <p className="muted small">—</p>}
          </div>
          <div className="quiz-cell">
            {a ? <MaterialView view={a} /> : <p className="muted small">—</p>}
          </div>
        </Fragment>
      ))}
    </div>
  );
}

// Render linh hoạt 1 view (student_view / teacher_view): object -> các mục có nhãn; mảng -> bullet.
function MaterialView({ view }) {
  const entries = Object.entries(view || {});
  if (entries.length === 0) return <p className="muted small">—</p>;
  return (
    <div className="mv">
      {entries.map(([k, v]) => {
        // Số thứ tự câu (key "id") -> hiển thị "Câu số N" gọn trên 1 dòng, không tách nhãn/giá trị.
        if (k === "id" && (typeof v === "string" || typeof v === "number")) {
          return (
            <div key={k} className="mv-block">
              <span className="mv-num">Câu số {String(v)}</span>
            </div>
          );
        }
        return (
          <div key={k} className="mv-block">
            <span className="mv-key">{mvLabel(k)}</span>
            {isImageValue(k, v) ? (
              <img className="mv-img" src={v} alt={mvLabel(k)} />
            ) : (
              <MaterialValue value={v} />
            )}
          </div>
        );
      })}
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
  // Link video không sửa ở đây — đã có ô "Gắn link video" riêng trên thẻ học liệu.
  const entries = Object.entries(view || {}).filter(([k]) => !isVideoKey(k));
  if (entries.length === 0) return <p className="muted small">Không có nội dung để sửa.</p>;
  return (
    <div className="mv mv-edit">
      {entries.map(([k, v]) => (
        <div key={k} className="mv-block">
          <span className="mv-key">{mvLabel(k)}</span>
          {isImageKey(k) ? (
            <ImageEditField value={v} onChange={(nv) => onChange({ ...view, [k]: nv })} />
          ) : (
            <EditableValue value={v} onChange={(nv) => onChange({ ...view, [k]: nv })} />
          )}
        </div>
      ))}
    </div>
  );
}

// Ô ẢNH cho học liệu: GV tự DÁN (Ctrl+V), KÉO-THẢ hoặc TẢI ẢNH lên. Ảnh được thu nhỏ rồi
// nhúng base64 thẳng vào view (thay ảnh AI sinh). value = data URI / URL ảnh, rỗng = chưa có.
function ImageEditField({ value, onChange }) {
  const fileRef = useRef(null);
  const [busy, setBusy] = useState(false);
  const hasImg =
    typeof value === "string" &&
    value !== "" &&
    (value.startsWith("data:image") || /^https?:\/\//.test(value));

  async function setFromBlob(blob) {
    if (!blob) return;
    setBusy(true);
    const uri = await shrinkImage(blob);
    setBusy(false);
    if (uri) onChange(uri);
  }
  function onPaste(e) {
    const item = [...(e.clipboardData?.items || [])].find((it) => it.type.startsWith("image/"));
    if (item) {
      e.preventDefault();
      setFromBlob(item.getAsFile());
    }
  }
  function onDrop(e) {
    const file = [...(e.dataTransfer?.files || [])].find((f) => f.type.startsWith("image/"));
    if (file) {
      e.preventDefault();
      setFromBlob(file);
    }
  }
  return (
    <div
      className="mv-img-edit img-drop"
      tabIndex={0}
      onPaste={onPaste}
      onDrop={onDrop}
      onDragOver={(e) => e.preventDefault()}
    >
      {hasImg ? (
        <img className="mv-img" src={value} alt="Ảnh học liệu" />
      ) : (
        <div className="img-drop-empty">
          <Icon name="clip" /> Chưa có ảnh
        </div>
      )}
      <p className="muted small">
        Bấm vào khung rồi <b>dán ảnh (Ctrl+V)</b>, hoặc kéo-thả / tải ảnh lên. Ảnh sẽ nhúng vào học liệu.
      </p>
      <div className="img-drop-actions">
        <input
          ref={fileRef}
          type="file"
          accept="image/*"
          hidden
          onChange={(e) => {
            setFromBlob(e.target.files?.[0]);
            e.target.value = ""; // cho phép chọn lại cùng 1 file
          }}
        />
        <button type="button" className="btn btn-sm" disabled={busy} onClick={() => fileRef.current?.click()}>
          {busy ? <Icon name="clock" className="spin" /> : <Icon name="upload" />}
          {busy ? "Đang xử lý…" : hasImg ? "Đổi ảnh" : "Tải ảnh lên"}
        </button>
        {hasImg && (
          <button type="button" className="btn btn-sm btn-danger" disabled={busy} onClick={() => onChange("")}>
            <Icon name="trash" /> Xóa ảnh
          </button>
        )}
      </div>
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

// Nấc 1 streaming: bấm "Tạo khung" -> hiện NGAY bộ khung rỗng (mục tiêu/thiết bị/tiến trình)
// với shimmer thay vì kẹt ở card giới thiệu suốt ~30-40s. Chưa điền dữ liệu thật (nấc sau).
// Bước Chọn học liệu — loading tại chỗ (không che modal): mỗi hoạt động 1 thẻ, TÊN hoạt động
// lấy sẵn từ khung (đã biết), phần đề xuất là shimmer cho tới khi AI trả về. Song hành với
// KhungLoading của bước khung -> 2 lần chuyển bước cùng một cảm giác "trang tự dựng".
function ProposeLoading({ procedure = [] }) {
  const Bar = ({ w }) => <div className="shimmer-bar" style={{ width: w }} />;
  const acts = procedure.length ? procedure : [{}, {}, {}];
  return (
    <div className="editor-layout">
      <div className="editor-main">
        <p className="khung-loading-status" role="status">
          <Icon name="sparkles" /> Đang đề xuất học liệu cho từng hoạt động…{" "}
          <span className="muted">(thường ~15–25 giây)</span>
        </p>
        {acts.map((step, i) => (
          <div key={step.phase_id || i} className="field-block card">
            <p className="field-label">
              <Icon name="clock" /> {step.phase || `Hoạt động ${i + 1}`}
            </p>
            <div className="propose-loading-list">
              {[0, 1].map((j) => (
                <div key={j} className="propose-loading-item" aria-busy="true">
                  <span className="shimmer-bar propose-loading-box" />
                  <div className="propose-loading-lines">
                    <Bar w={j === 0 ? "64%" : "52%"} />
                    <Bar w={j === 0 ? "90%" : "82%"} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
      <aside className="editor-side editor-side-follow">
        <div className="card">
          <h3>Chọn &amp; cấu hình học liệu</h3>
          <p className="muted small">AI đang gợi ý loại học liệu cho từng hoạt động…</p>
          <div className="propose-loading-side">
            <Bar w="100%" />
            <Bar w="100%" />
          </div>
        </div>
      </aside>
    </div>
  );
}

function KhungLoading() {
  const Bar = ({ w }) => <div className="shimmer-bar" style={{ width: w }} />;
  return (
    <div className="khung-loading" aria-busy="true">
      <p className="khung-loading-status" role="status">
        <Icon name="sparkles" /> Đang dựng khung giáo án…{" "}
        <span className="muted">(thường ~30–40 giây)</span>
      </p>
      <EditorSection num="I" title="Mục tiêu bài học" hint="Tổng quan và mục tiêu theo CV 5512.">
        <Bar w="92%" />
        <Bar w="83%" />
        <Bar w="88%" />
      </EditorSection>
      <EditorSection num="II" title="Thiết bị dạy học & học liệu" hint="AI đề xuất, bạn sửa được sau.">
        <Bar w="70%" />
        <Bar w="58%" />
      </EditorSection>
      <EditorSection num="III" title="Tiến trình dạy học" hint="Các hoạt động và thời lượng.">
        {[0, 1, 2].map((i) => (
          <div key={i} className="khung-loading-act">
            <Bar w="38%" />
            <Bar w="95%" />
            <Bar w="86%" />
          </div>
        ))}
      </EditorSection>
    </div>
  );
}

function Field({ id, icon, label, children, fieldKey, onRegen, regenBusy, sources, citation, onReset, canReset }) {
  return (
    <div className="field-block card" id={id}>
      <div className="field-head">
        <p className="field-label">
          <Icon name={icon} /> {label}
        </p>
        {onReset && canReset && (
          <button
            type="button"
            className="btn btn-xs btn-ghost field-reset"
            title="Khôi phục ô này về bản gốc AI"
            onClick={() => onReset(label)}
          >
            <Icon name="refresh" /> Bản gốc
          </button>
        )}
      </div>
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
          {busy ? "Đang tạo…" : "Tạo lại mục này"}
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

// Mỗi dòng mục tiêu = 1 ô rich text (đậm/nghiêng/x₂… như các ô khác). Vẫn giữ cấu trúc 3 nhóm ×
// danh sách dòng: mỗi phần tử mảng là 1 chuỗi HTML. Thêm/xóa dòng bằng nút (không còn textarea \n).
function ObjectivesEditor({ value, onChange, errors, idPrefix }) {
  const obj = Array.isArray(value)
    ? { kien_thuc: value, nang_luc: [], pham_chat: [] }
    : value || {};
  const linesOf = (k) => (Array.isArray(obj[k]) ? obj[k] : obj[k] ? [obj[k]] : []);
  const setLines = (k, arr) => onChange({ ...obj, [k]: arr });
  const updateLine = (k, i, v) => setLines(k, linesOf(k).map((l, idx) => (idx === i ? v : l)));
  const addLine = (k) => setLines(k, [...linesOf(k), ""]);
  const removeLine = (k, i) => setLines(k, linesOf(k).filter((_, idx) => idx !== i));
  return (
    <div className="obj-editor">
      {OBJ_PARTS.map(([k, label]) => {
        const err = errors && errors[k];
        const arr = linesOf(k);
        return (
          <div key={k} className="obj-group">
            <label className="small">{label}</label>
            {arr.map((line, i) => (
              <div key={i} className="obj-line">
                <div
                  id={idPrefix ? `${idPrefix}-${k}-${i}` : undefined}
                  className={`obj-line-rte${err ? " rtc-err" : ""}`}
                >
                  <RichTextCell
                    value={line}
                    onChange={(v) => updateLine(k, i, v)}
                    placeholder="Nhập một mục tiêu…"
                    live
                  />
                </div>
                <button
                  type="button"
                  className="obj-line-del"
                  title="Xóa dòng"
                  aria-label="Xóa dòng mục tiêu"
                  onClick={() => removeLine(k, i)}
                >
                  <Icon name="x" />
                </button>
              </div>
            ))}
            <button type="button" className="linklike obj-add" onClick={() => addLine(k)}>
              + Thêm dòng
            </button>
            {err && <p className="field-err">{err}</p>}
          </div>
        );
      })}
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
            <div className="proc-dur-box">
              <input className="proc-dur" type="number" min="0" value={s.duration_minutes || 0} onChange={(e) => update(i, "duration_minutes", Number(e.target.value))} aria-label="Số phút" />
              <span className="proc-unit">phút</span>
            </div>
            {!isFlow && (
              <button type="button" className="btn btn-sm btn-danger" onClick={() => remove(i)} aria-label="Xóa hoạt động">
                <Icon name="trash" />
              </button>
            )}
          </div>
          {PROC_PARTS.map(([k, label]) => (
            <div key={k} className="proc-field">
              <label className="small">{label}</label>
              {/* RTE: GV định dạng được đậm/màu/danh sách…; export DOCX giữ nguyên. */}
              <RichTextCell
                value={s[k] || ""}
                onChange={(v) => update(i, k, v)}
                placeholder={`Bấm để soạn ${label}…`}
              />
              {/* Citation (Method B): nguồn RIÊNG cho từng ô a/b/c. */}
              <SourceCite sources={s.sources_by_field?.[k]} />
            </div>
          ))}
          {!isWarmupPhase(s.phase) && (!isFlow || s.phieu_hoc_tap?.length > 0) && (
            <div className="proc-field">
              <label className="small">Phiếu học tập (mỗi dòng 1 câu/nhiệm vụ)</label>
              <LinesTextarea
                rows={2}
                placeholder="Để trống nếu hoạt động không dùng phiếu"
                value={s.phieu_hoc_tap}
                onChange={(v) => update(i, "phieu_hoc_tap", v)}
                aria-label="Phiếu học tập"
              />
              <button
                type="button"
                className="btn btn-sm btn-ghost"
                disabled={phieuBusy === i}
                onClick={() => onGenPhieu(i, s)}
              >
                {phieuBusy === i ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
                {phieuBusy === i ? "Đang tạo…" : "Tạo phiếu học tập"}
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
                {phanCapBusy === i ? "Đang tạo…" : "AI tạo phân cấp 3 mức"}
              </button>
            </div>
          )}
        </div>
      ))}
      {isFlow ? (
        <p className="muted small">
          Cấu trúc hoạt động được giữ cố định theo <b>Khung</b> đã tạo, để không gãy liên kết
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

// Chữ cái lựa chọn theo vị trí: 0 -> A, 1 -> B…
const optLetter = (i) => String.fromCharCode(65 + i);

// Editor thân thiện cho trắc nghiệm (thay textarea JSON thô): gộp quiz + answer_key theo
// id, hiện câu hỏi · lựa chọn · đáp án đúng (chấm tròn) · giải thích. Khi lưu vẫn tách lại
// đúng schema quiz[{id,question,options,type}] + answer_key[{id,answer,explanation}].
function QuizEditor({ quiz, answerKey, onQuizChange, onAnswerKeyChange }) {
  const items = quiz || [];
  const ak = answerKey || [];
  const akById = new Map(ak.map((a) => [a.id, a]));

  const updateQuiz = (idx, patch) =>
    onQuizChange(items.map((q, i) => (i === idx ? { ...q, ...patch } : q)));

  const updateAk = (qid, patch) =>
    onAnswerKeyChange(
      akById.has(qid)
        ? ak.map((a) => (a.id === qid ? { ...a, ...patch } : a))
        : [...ak, { id: qid, answer: "", explanation: "", ...patch }],
    );

  const addQuestion = () => {
    const nextId = items.reduce((m, q) => Math.max(m, q.id || 0), 0) + 1;
    onQuizChange([
      ...items,
      { id: nextId, question: "", options: ["A. ", "B. ", "C. ", "D. "], type: "multiple_choice" },
    ]);
    onAnswerKeyChange([...ak, { id: nextId, answer: "A", explanation: "" }]);
  };

  const removeQuestion = (idx) => {
    const q = items[idx];
    onQuizChange(items.filter((_, i) => i !== idx));
    if (q) onAnswerKeyChange(ak.filter((a) => a.id !== q.id));
  };

  const setOption = (qIdx, oIdx, text) =>
    updateQuiz(qIdx, {
      options: (items[qIdx].options || []).map((o, i) => (i === oIdx ? text : o)),
    });

  const addOption = (qIdx) => {
    const opts = [...(items[qIdx].options || [])];
    updateQuiz(qIdx, { options: [...opts, `${optLetter(opts.length)}. `] });
  };

  const removeOption = (qIdx, oIdx) =>
    updateQuiz(qIdx, { options: (items[qIdx].options || []).filter((_, i) => i !== oIdx) });

  return (
    <div className="quiz-editor">
      {items.length === 0 && <p className="muted small">Chưa có câu hỏi trắc nghiệm.</p>}

      {items.map((q, qIdx) => {
        const answer = (akById.get(q.id)?.answer || "").trim().toUpperCase();
        return (
          <div key={q.id ?? qIdx} className="quiz-item card">
            <div className="quiz-item-head">
              <span className="quiz-num">Câu {qIdx + 1}</span>
              <button
                type="button"
                className="btn btn-sm btn-ghost"
                onClick={() => removeQuestion(qIdx)}
              >
                <Icon name="trash" /> Xóa câu
              </button>
            </div>

            <textarea
              rows={2}
              placeholder="Nội dung câu hỏi"
              value={q.question || ""}
              onChange={(e) => updateQuiz(qIdx, { question: e.target.value })}
            />

            <div className="quiz-options">
              {(q.options || []).map((opt, oIdx) => {
                const letter = optLetter(oIdx);
                return (
                  <div key={oIdx} className="quiz-opt">
                    <label className="quiz-opt-radio" title="Chọn làm đáp án đúng">
                      <input
                        type="radio"
                        name={`ans-${q.id ?? qIdx}`}
                        checked={answer === letter}
                        onChange={() => updateAk(q.id, { answer: letter })}
                      />
                    </label>
                    <input
                      type="text"
                      value={opt}
                      placeholder={`Lựa chọn ${letter}`}
                      onChange={(e) => setOption(qIdx, oIdx, e.target.value)}
                    />
                    {(q.options || []).length > 2 && (
                      <button
                        type="button"
                        className="btn btn-sm btn-ghost"
                        title="Xóa lựa chọn"
                        onClick={() => removeOption(qIdx, oIdx)}
                      >
                        ×
                      </button>
                    )}
                  </div>
                );
              })}
              <button type="button" className="btn btn-sm btn-ghost" onClick={() => addOption(qIdx)}>
                <Icon name="plus" /> Thêm lựa chọn
              </button>
            </div>

            <label className="small">Giải thích đáp án</label>
            <textarea
              rows={2}
              placeholder="Vì sao đáp án này đúng (tùy chọn)"
              value={akById.get(q.id)?.explanation || ""}
              onChange={(e) => updateAk(q.id, { explanation: e.target.value })}
            />
          </div>
        );
      })}

      <button type="button" className="btn btn-sm btn-ghost" onClick={addQuestion}>
        <Icon name="plus" /> Thêm câu hỏi
      </button>
    </div>
  );
}
