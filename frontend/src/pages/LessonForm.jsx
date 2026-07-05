import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { useGeneration } from "../generation.jsx";
import { useOcrDraft, MAX_UPLOAD_MB } from "../ocrDraft.jsx";
import Icon from "../components/Icon.jsx";
import LessonCombobox from "../components/LessonCombobox.jsx";
import SelectMenu from "../components/SelectMenu.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import { getLessonOptions } from "../data/lessonCatalog.js";

const SERIES_OPTIONS = [
  { value: "KNTT", label: "Kết nối tri thức" },
  { value: "CTST", label: "Chân trời sáng tạo" },
  { value: "CanhDieu", label: "Cánh diều" },
];
const GRADE_OPTIONS = [
  { value: "10", label: "Lớp 10" },
  { value: "11", label: "Lớp 11" },
  { value: "12", label: "Lớp 12" },
];

// MAX_UPLOAD_MB nhập từ ocrDraft.jsx (đặt chung với logic trích để khỏi lệch giới hạn 10 MB).

// Rút gọn tên khung để không tràn ô chọn: bỏ phần chú thích trong ngoặc.
// "Khung CV 5512 (Phụ lục IV - Bộ GD&ĐT)" -> "Khung CV 5512".
const shortTemplateName = (name) => (name || "").replace(/\s*\(.*\)\s*$/, "").trim();

// --- So SỐ BÀI (chỉ số bài, không so từ khóa) giữa tên GV gõ và bài phát hiện trong tài liệu.
//     Khớp tên mờ giờ do LLM lo (content_check.detected_lesson) + hiện nhãn cho GV tự soi;
//     ở đây chỉ giữ lưới nhanh: hai số bài khác nhau = up nhầm bài -> cảnh báo mềm. ---
const _stripAccents = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "");
// Số bài (vd "Bài 7" -> "7"). Hai số khác nhau là lệch chắc chắn.
const _baiNumber = (s) => {
  const m = _stripAccents(String(s).toLowerCase()).match(/\bbai\s*(\d{1,2})\b/);
  return m ? m[1] : null;
};
// Trích DÒNG TIÊU ĐỀ BÀI trong OCR (fallback khi LLM không trả detected_lesson).
const _ocrLessonTitle = (source) => {
  const m = _stripAccents(String(source).toLowerCase()).match(
    /\bbai\s*\d{1,2}\s*[:.\-–]?\s*[^\n]{0,120}/,
  );
  return m ? m[0] : "";
};

// Admin (xem panel debug OCR) xác định theo email allowlist — cấu hình qua
// VITE_ADMIN_EMAILS (phân tách bằng dấu phẩy); mặc định tài khoản demo.
const ADMIN_EMAILS = (import.meta.env.VITE_ADMIN_EMAILS || "demo@edudraft.ai")
  .split(",")
  .map((s) => s.trim().toLowerCase())
  .filter(Boolean);

// Tài liệu mẫu cho giáo viên CHƯA CÓ file nguồn — SGK Hóa 10 (Cánh Diều) đặt sẵn ở
// frontend/public/samples. Bấm 1 file -> điền sẵn tên bài/khối/bộ sách rồi trích như upload thường.
const SAMPLE_DOCS = [
  {
    file: "/samples/bai-2-thanh-phan-nguyen-tu.pdf",
    label: "Bài 2 · Thành phần của nguyên tử",
    title: "Bài 2: Thành phần của nguyên tử",
    grade_level: 10,
    textbook_series: "CanhDieu",
  },
  {
    file: "/samples/bai-4-mo-hinh-orbital-nguyen-tu.pdf",
    label: "Bài 4 · Mô hình & orbital nguyên tử",
    title: "Bài 4: Mô hình nguyên tử và orbital nguyên tử",
    grade_level: 10,
    textbook_series: "CanhDieu",
  },
  {
    file: "/samples/bai-7.pdf",
    label: "Bài 7 · Xu hướng biến đổi tính chất",
    title:
      "Bài 7: Xu hướng biến đổi một số tính chất của đơn chất, biến đổi thành phần và tính chất của hợp chất trong một chu kì và trong một nhóm",
    grade_level: 10,
    textbook_series: "CanhDieu",
  },
];

export default function LessonForm() {
  const navigate = useNavigate();
  const { user } = useAuth();
  // Đang có 1 bài khác generate chạy nền (sống qua reload/nhiều tab) -> khoá tạo bài mới:
  // Render free 1 worker, 2 lần sinh nặng chạy song song dễ gây 502/OOM. Xem generation.jsx.
  const { gen } = useGeneration();
  const isAdmin = Boolean(user && ADMIN_EMAILS.includes((user.email || "").toLowerCase()));
  const fileRef = useRef(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(""); // lỗi validation/tạo bài (khác lỗi trích ở context)
  const [templates, setTemplates] = useState([]);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [confirmMismatch, setConfirmMismatch] = useState(null); // {detected} | null — cảnh báo số bài
  const mismatchAckRef = useRef(false); // GV đã xác nhận "vẫn dùng" dù lệch số bài

  // Bản nháp form + trạng thái trích tài liệu nằm ở context TOÀN CỤC (ocrDraft.jsx): rời trang
  // giữa lúc trích (~30-40s) rồi quay lại vẫn nguyên trạng, có pill dẫn về, huỷ được request.
  const {
    draft: f,
    setDraft: setF,
    sourceName,
    extracting,
    lowConfidence,
    usedOcr,
    extractError,
    contentCheck,
    extractFile,
    cancelExtract,
    clearSource,
    resetDraft,
  } = useOcrDraft();

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  // Đổi Khối lớp / Bộ sách -> danh sách Tên bài đổi theo. Nếu title hiện tại là MỘT BÀI
  // ĐÃ CHỌN trong danh sách cũ mà không còn ở danh sách mới -> xóa để khỏi lệch lớp/bộ sách;
  // title người dùng TỰ GÕ (không thuộc danh sách cũ) thì giữ nguyên.
  const setCatalogKey = (k) => (e) => {
    const value = e.target.value;
    setF((prev) => {
      const next = { ...prev, [k]: value };
      const oldOpts = getLessonOptions(prev.textbook_series, prev.grade_level);
      const newOpts = getLessonOptions(next.textbook_series, next.grade_level);
      if (prev.title && oldOpts.includes(prev.title) && !newOpts.includes(prev.title)) {
        next.title = "";
      }
      return next;
    });
  };

  // Đã đính kèm tài liệu nguồn (đang trích hoặc đã trích xong) -> KHÓA thông tin bài học để
  // tránh lệch giữa file đã gửi và thông tin đã nhập. Bấm "Đổi file" (xóa nguồn) sẽ mở lại.
  const lockInfo = Boolean(sourceName) || extracting;

  // Gợi ý tên bài theo bộ sách + khối (vd: Hóa 10 Cánh Diều). Rỗng -> nhập tay.
  const lessonOptions = getLessonOptions(f.textbook_series, f.grade_level);

  // Sắc thái verdict kiểm nội dung: ok = đúng Hóa (chắc) · bad = không phải Hóa (chắc) ·
  // warn = chưa chắc / degraded (LLM lỗi). null = chưa có (chưa upload / txt-md).
  const ccTone = !contentCheck
    ? null
    : contentCheck.is_chemistry && !contentCheck.degraded
    ? "ok"
    : !contentCheck.is_chemistry && contentCheck.confidence === "high" && !contentCheck.degraded
    ? "bad"
    : "warn";

  // FR-16: nạp danh sách khung giáo án (mặc định CV 5512).
  useEffect(() => {
    api
      .listTemplates()
      .then((list) => setTemplates(list || []))
      .catch(() => setTemplates([]));
  }, []);

  // Chọn 1 tài liệu mẫu: điền sẵn thông tin bài (vì đính nguồn sẽ KHÓA mục thông tin)
  // rồi tải PDF từ public và đưa qua extractFile để trích như upload bình thường.
  async function pickSample(s) {
    if (extracting) return;
    setError("");
    setF((prev) => ({
      ...prev,
      title: s.title,
      grade_level: s.grade_level,
      textbook_series: s.textbook_series,
    }));
    try {
      const resp = await fetch(s.file);
      if (!resp.ok) throw new Error("Không tải được tài liệu mẫu.");
      const blob = await resp.blob();
      await extractFile(new File([blob], `${s.label}.pdf`, { type: "application/pdf" }));
    } catch (err) {
      setError(err.message || "Không tải được tài liệu mẫu.");
    }
  }

  // "Hủy" = BỎ hẳn bản nháp rồi về Dashboard (khác với chỉ rời trang — rời trang vẫn giữ nháp
  // để quay lại). Có nội dung/đang trích -> hỏi xác nhận tránh mất nhầm (OCR mất 30-40s).
  function handleCancel() {
    if (extracting || sourceName || f.title.trim()) {
      setConfirmCancel(true);
    } else {
      resetDraft();
      navigate("/app");
    }
  }
  function discardAndLeave() {
    setConfirmCancel(false);
    resetDraft(); // dừng trích (nếu đang) + xóa nháp + localStorage
    navigate("/app");
  }

  async function createProject() {
    setError("");
    // Chặn tạo bài mới khi còn 1 bài đang sinh (kể cả sau reload / tab khác) — tránh 2 lần
    // sinh nặng song song trên Render free 1 worker gây 502.
    if (gen) {
      setError("Đang soạn một bài khác — vui lòng đợi tạo xong rồi hãy tạo bài mới.");
      return;
    }
    const titleTrim = f.title.trim();
    if (!titleTrim) {
      setError("Vui lòng nhập tên bài học.");
      fileRef.current?.focus?.();
      return;
    }
    if (titleTrim.length < 10) {
      setError("Tên bài học quá ngắn — vui lòng nhập ít nhất 10 ký tự.");
      fileRef.current?.focus?.();
      return;
    }
    // BẮT BUỘC có tài liệu nguồn: giá trị cốt lõi của app là giáo án BÁM SÁT SGK qua RAG —
    // không có nguồn thì RAG trả rỗng, khung sinh ra không bám sách. Chặn tại đây (còn Đổi/xóa
    // file để thay). GV không có file dùng SAMPLE_DOCS bên dưới.
    if (!f.source_text.trim()) {
      setError(
        "Vui lòng đính kèm tài liệu nguồn (SGK) để giáo án bám sát sách. Tải file PDF/.txt/.md " +
          "hoặc chọn một tài liệu mẫu bên dưới.",
      );
      return;
    }
    // CHẶN CỨNG khi LLM khẳng định (chắc chắn, không degrade) tài liệu KHÔNG phải môn Hóa —
    // app chỉ hỗ trợ Hóa, nguồn lạc môn làm RAG bám sai. Chưa chắc/degraded thì KHÔNG chặn.
    if (ccTone === "bad") {
      setError(
        "Tài liệu nguồn không phải nội dung môn Hóa học nên chưa thể soạn bài. " +
          (contentCheck?.reason ? `${contentCheck.reason} ` : "") +
          'Hãy bấm "Đổi / xóa file" để chọn tài liệu Hóa học.',
      );
      return;
    }
    // Cảnh báo MỀM khi số bài lệch (gõ "Bài 7" nhưng tài liệu là "Bài 2") -> có thể up nhầm
    // bài. KHÔNG chặn cứng (khớp tên do LLM/nhãn lo) — hỏi xác nhận, GV vẫn tiếp tục được.
    const detectedLesson = contentCheck?.detected_lesson || _ocrLessonTitle(f.source_text);
    const baiTyped = _baiNumber(titleTrim);
    const baiDoc = _baiNumber(detectedLesson);
    if (baiTyped && baiDoc && baiTyped !== baiDoc && !mismatchAckRef.current) {
      setConfirmMismatch({ detected: detectedLesson });
      return;
    }
    setSaving(true);
    try {
      const numPeriods = Math.max(1, Number(f.num_periods) || 1);
      const title = titleTrim;
      const payload = {
        title,
        subject: "chemistry",
        grade_level: Number(f.grade_level),
        duration_minutes: numPeriods * 45, // 45 phút/tiết
        textbook_series: f.textbook_series,
        lesson_name: title,
        num_periods: numPeriods,
        template_id: f.template_id,
        lesson_type: f.lesson_type,
      };
      const project = await api.createProject(payload);
      if (f.source_text.trim()) {
        await api.addDocument(project.id, {
          filename: sourceName || "source.md",
          content: f.source_text,
        });
      }
      // Đã tạo xong -> dọn nháp toàn cục để lần sau vào form là trắng (state sống ở context
      // nên không tự mất khi rời trang như trước).
      resetDraft();
      // Vào thẳng Editor để giáo viên tạo khung theo flow từng bước (có duyệt giữa chừng).
      navigate(`/projects/${project.id}`);
    } catch (err) {
      setError(err.message);
      setSaving(false);
    }
  }

  return (
    <div className="lesson-form-page">
      <div className="lesson-hero">
        <span className="lesson-hero-ic" aria-hidden="true">
          <Icon name="sparkles" />
        </span>
        <div className="lesson-hero-text">
          <h1>Tạo bài học mới</h1>
          <p>
            Nhập thông tin bài học và <b>tài liệu nguồn (SGK)</b> để AI tạo nháp giáo án bám sát
            sách.
          </p>
        </div>
      </div>

      <form className="card form lesson-form" onSubmit={(e) => e.preventDefault()}>
        {/* ── Mục 1: Thông tin bài học ── */}
        <section className="form-section">
          <div className="section-head">
            <span className="section-ic">
              <Icon name="file" />
            </span>
            <div>
              <h3 className="section-title">Thông tin bài học</h3>
              <p className="section-sub">Bối cảnh cơ bản để AI tạo nháp đúng trọng tâm.</p>
            </div>
          </div>

          <div className="field">
            <label htmlFor="title">Tên bài *</label>
            {/* Tên bài là trường BẮT BUỘC và do GV tự nhập (không suy từ file) -> KHÔNG khóa
                theo nguồn như bộ sách/khối lớp; chỉ chặn trong lúc đang OCR. Nếu khóa theo
                lockInfo, ai upload PDF TRƯỚC khi nhập tên sẽ bị nhốt: tên rỗng mà không sửa
                được -> không "Soạn bài" được (phải Đổi file mới mở, nhưng thao tác đó xóa nguồn). */}
            {lessonOptions.length > 0 ? (
              <LessonCombobox
                id="title"
                value={f.title}
                onChange={(v) => setF((prev) => ({ ...prev, title: v }))}
                options={lessonOptions}
                placeholder="Chọn bài trong danh sách hoặc gõ tên bài"
                disabled={extracting}
              />
            ) : (
              <input
                id="title"
                value={f.title}
                onChange={set("title")}
                placeholder="VD: Phản ứng hóa học"
                disabled={extracting}
              />
            )}
          </div>

          <div className="row">
            <div className="col">
              <label>Bộ sách</label>
              <SelectMenu
                block
                value={f.textbook_series}
                options={SERIES_OPTIONS}
                disabled={lockInfo}
                ariaLabel="Bộ sách"
                onChange={(v) => setCatalogKey("textbook_series")({ target: { value: v } })}
              />
            </div>
            <div className="col col-narrow">
              <label htmlFor="nperiods">Số tiết</label>
              <input
                id="nperiods"
                type="number"
                min={1}
                value={f.num_periods}
                onChange={set("num_periods")}
                disabled={lockInfo}
              />
            </div>
          </div>

          <div className="row">
            <div className="col">
              <label>Khối lớp</label>
              <SelectMenu
                block
                value={String(f.grade_level)}
                options={GRADE_OPTIONS}
                disabled={lockInfo}
                ariaLabel="Khối lớp"
                onChange={(v) => setCatalogKey("grade_level")({ target: { value: v } })}
              />
            </div>
            <div className="col">
              <label>Khung giáo án</label>
              <SelectMenu
                block
                value={f.template_id}
                options={
                  templates.length
                    ? templates.map((t) => ({ value: t.id, label: shortTemplateName(t.name) }))
                    : [{ value: "cv5512", label: "Khung CV 5512" }]
                }
                disabled={lockInfo}
                ariaLabel="Khung giáo án"
                onChange={(v) => set("template_id")({ target: { value: v } })}
              />
            </div>
          </div>

        </section>

        <hr className="form-divider" />

        {/* ── Mục 2: Tài liệu nguồn ── */}
        <section className="form-section">
          <div className="section-head">
            <span className="section-ic">
              <Icon name="upload" />
            </span>
            <div>
              <h3 className="section-title">Tài liệu nguồn</h3>
            </div>
          </div>

          {/* 3 trạng thái: (1) đang trích -> box đợi; (2) đã upload -> thẻ thành công
              (thay ô kéo-thả); (3) chưa có -> ô kéo-thả. */}
          {extracting ? (
            <div className="status-card status-loading" role="status" aria-live="polite">
              <span className="status-chip">
                <Icon name="clock" className="spin" />
              </span>
              <div className="status-body">
                <p className="status-title">Đang xử lý file PDF…</p>
                <p className="status-sub">
                  Hệ thống đang trích xuất nội dung từ file PDF. Quá trình này có thể mất 30–40
                  giây. Bạn có thể rời trang, dữ liệu đã nhập vẫn được lưu.
                </p>
              </div>
              <button type="button" className="status-action" onClick={cancelExtract}>
                <Icon name="x" /> Huỷ
              </button>
              <span className="status-progress" aria-hidden="true" />
            </div>
          ) : sourceName ? (
            <div className="source-result">
              <div className="status-card status-success" role="status" aria-live="polite">
                <span className="status-chip">
                  <Icon name="checkCircle" />
                </span>
                <div className="status-body">
                  <p className="status-title">Đã tải lên thành công</p>
                  <p className="status-sub">
                    <b>{sourceName}</b>
                  </p>
                </div>
                <button type="button" className="status-action" onClick={clearSource}>
                  <Icon name="upload" /> Đổi / xóa file
                </button>
              </div>

              {/* Trạng thái kiểm nội dung (plan B): tiêu đề + dòng verdict + mô tả. */}
              {contentCheck && (
                <div className={`content-status ${ccTone}`}>
                  <p className="content-status-head">Trạng thái kiểm tra</p>
                  <p className={`content-status-line ${ccTone}`}>
                    {ccTone === "ok" ? (
                      <>
                        <Icon name="checkCircle" /> Phù hợp với môn Hóa học
                      </>
                    ) : ccTone === "bad" ? (
                      <>
                        <Icon name="warning" /> Không phải tài liệu môn Hóa học
                      </>
                    ) : (
                      <>
                        <Icon name="info" /> Chưa chắc chắn
                      </>
                    )}
                  </p>
                  <p className="content-status-desc">
                    {ccTone === "ok"
                      ? "EduDraft hiện chỉ hỗ trợ môn Hóa học. Tài liệu này có thể dùng làm nguồn để soạn bài."
                      : ccTone === "bad"
                      ? `EduDraft hiện chỉ hỗ trợ môn Hóa học nên chưa thể soạn bài với tài liệu này.${contentCheck.reason ? ` ${contentCheck.reason}` : ""} Hãy bấm “Đổi / xóa file” để chọn tài liệu Hóa học.`
                      : "Chưa xác định rõ đây có phải tài liệu Hóa học — nên kiểm tra lại. Vẫn dùng được để soạn bài."}
                  </p>
                </div>
              )}

              {lowConfidence && (
                <p className="banner warn-banner small">
                  <Icon name="warning" />
                  <span>
                    Một số trang PDF scan chưa trích được — giáo án vẫn tạo được, nên kiểm tra
                    lại khi rà giáo án.
                  </span>
                </p>
              )}

              {isAdmin && (
                <details className="admin-panel">
                  <summary>
                    <Icon name="dashboard" /> Admin · Debug OCR
                  </summary>
                  <div className="admin-panel-body">
                    <p className="small">
                      Ký tự trích: <b>{f.source_text.length.toLocaleString("vi-VN")}</b> · Dòng:{" "}
                      <b>{f.source_text ? f.source_text.split("\n").length : 0}</b> · Nguồn:{" "}
                      <b>{usedOcr ? "OCR scan" : "text-layer"}</b>
                      {lowConfidence ? " · ⚠ có trang lỗi" : ""}
                    </p>
                    <textarea
                      className="source-textarea"
                      value={f.source_text}
                      onChange={set("source_text")}
                      aria-label="Nội dung OCR (admin)"
                    />
                    <p className="muted small">
                      Nội dung này dùng cho RAG. Sửa ở đây nếu OCR sai trước khi tạo bài.
                    </p>
                  </div>
                </details>
              )}
            </div>
          ) : (
            /* <label> bọc input -> bấm bất kỳ đâu trong khung là mở hộp chọn file. */
            <>
              <label
                className="dropzone"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  extractFile(e.dataTransfer.files?.[0]);
                }}
              >
                <span className="dropzone-ic">
                  <Icon name="upload" />
                </span>
                <p>
                  Kéo-thả hoặc <b>bấm để chọn</b> file <code>.pdf</code> / <code>.txt</code> /{" "}
                  <code>.md</code>
                </p>
                <span className="dropzone-hint">
                  Tối đa {MAX_UPLOAD_MB} MB · giúp giáo án bám sát sách giáo khoa.
                </span>
                <input
                  ref={fileRef}
                  type="file"
                  accept=".pdf,.txt,.md"
                  onChange={(e) => extractFile(e.target.files?.[0])}
                  style={{ display: "none" }}
                />
              </label>

              {/* Chưa có tài liệu? Dùng thử SGK mẫu có sẵn. */}
              <div className="sample-docs">
                <p className="sample-docs-head">
                  Chưa có tài liệu? Dùng thử <b>SGK Hóa 10 (Cánh Diều)</b> có sẵn:
                </p>
                <div className="sample-docs-list">
                  {SAMPLE_DOCS.map((s) => (
                    <button
                      type="button"
                      key={s.file}
                      className="sample-doc-item"
                      onClick={() => pickSample(s)}
                      disabled={extracting}
                    >
                      <Icon name="file" />
                      <span>{s.label}</span>
                    </button>
                  ))}
                </div>
              </div>
            </>
          )}
        </section>

        {(error || extractError) && (
          <p className="banner warn-banner" role="alert">
            <Icon name="warning" /> {error || extractError}
          </p>
        )}

        {/* Lý do nút "Soạn bài" bị khóa khi đang soạn một bài khác (chỉ 1 bài/lần). */}
        {!saving && gen && (
          <p className="banner info-banner small" role="status">
            <Icon name="lock" />
            <span>
              Nút “Soạn bài” tạm khóa vì <b>đang soạn một bài khác</b> (mỗi lúc chỉ chạy 1 bài).{" "}
              <button type="button" className="linklike" onClick={() => navigate(`/projects/${gen.projectId}`)}>
                Mở bài đang chạy
              </button>{" "}
              — xong bài đó là tạo tiếp được.
            </span>
          </p>
        )}

        {/* Hành động */}
        <div className="form-actions">
          <button type="button" className="btn" onClick={handleCancel} disabled={saving}>
            <Icon name="arrowLeft" /> Hủy
          </button>
          <button
            type="button"
            className="btn btn-cta"
            onClick={createProject}
            disabled={saving || extracting || Boolean(gen) || ccTone === "bad"}
            title={
              gen
                ? "Đang soạn một bài khác — vui lòng đợi tạo xong rồi hãy tạo bài mới"
                : extracting
                ? "Đang trích tài liệu nguồn — đợi trích xong rồi soạn bài"
                : ccTone === "bad"
                ? "Tài liệu nguồn không phải môn Hóa học — hãy đổi file Hóa học để soạn bài"
                : undefined
            }
          >
            {saving ? <Icon name="clock" className="spin" /> : <Icon name="arrowRight" />}
            {saving ? "Đang tạo…" : "Soạn bài"}
          </button>
        </div>
      </form>

      {/* Đang tạo bài -> phủ toàn màn (che cả thanh bên) KHÔNG có nút thoát: chặn bấm ra
          Trang chủ giữa chừng (tránh lag/mất phiên như trước). Lỗi -> saving=false -> tự tắt. */}
      {saving && (
        <div className="step-wait-overlay" role="alertdialog" aria-busy="true" aria-live="polite">
          <div className="step-wait-card">
            <div className="aiwait-orb" aria-hidden="true">
              <span className="aiwait-ring" />
              <span className="aiwait-ring" />
              <span className="aiwait-core">
                <Icon name="sparkles" />
              </span>
            </div>
            <h3 className="aiwait-title">
              <span>Đang tạo bài học</span>
            </h3>
            <p className="muted">Đang khởi tạo bài học cho bạn — vui lòng đừng rời trang.</p>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={confirmCancel}
        title="Huỷ bài đang soạn?"
        message={
          extracting
            ? "Đang trích tài liệu — huỷ sẽ dừng trích và xoá thông tin đã nhập. Bạn sẽ về Trang chủ."
            : "Thông tin đã nhập và tài liệu đã đính kèm sẽ bị xoá. Bạn sẽ về Trang chủ."
        }
        confirmLabel="Huỷ bỏ bài"
        danger
        onCancel={() => setConfirmCancel(false)}
        onConfirm={discardAndLeave}
      />

      <ConfirmDialog
        open={Boolean(confirmMismatch)}
        title="Tài liệu có vẻ khác bài đang soạn"
        message={
          `Bạn đang soạn "${f.title.trim()}" nhưng tài liệu đính kèm có vẻ là ` +
          `"${confirmMismatch?.detected || ""}". Có thể bạn tải nhầm file. Vẫn tiếp tục?`
        }
        confirmLabel="Vẫn tiếp tục"
        onCancel={() => setConfirmMismatch(null)}
        onConfirm={() => {
          mismatchAckRef.current = true;
          setConfirmMismatch(null);
          createProject();
        }}
      />
    </div>
  );
}
