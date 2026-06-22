import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api.js";
import Icon from "../components/Icon.jsx";

const linesToArr = (s) =>
  s
    .split("\n")
    .map((x) => x.trim())
    .filter(Boolean);

const STEPS = [
  { n: 1, label: "Thông tin bài học", icon: "file" },
  { n: 2, label: "Bối cảnh & an toàn", icon: "shield" },
  { n: 3, label: "Tài liệu nguồn", icon: "upload" },
];

export default function LessonForm() {
  const navigate = useNavigate();
  const fileRef = useRef(null);
  const [step, setStep] = useState(1);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [extracting, setExtracting] = useState(false);
  const [lowConfidence, setLowConfidence] = useState(false);
  const [usedOcr, setUsedOcr] = useState(false);
  // Khi OCR sạch, ẩn ô text thô (rà text dài vô nghĩa); cho phép mở khi cần sửa.
  const [showSource, setShowSource] = useState(false);
  const [templates, setTemplates] = useState([]);
  const [f, setF] = useState({
    title: "",
    grade_level: 10,
    duration_minutes: 45,
    textbook_series: "KNTT",
    num_periods: 1,
    template_id: "cv5512",
    lesson_type: "ly_thuyet",
    student_level: "mixed",
    class_size: "",
    equipment: "",
    chemicals_available: "",
    safety_constraints: "",
    available_materials: "",
    source_text: "",
  });

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  // FR-16: nạp danh sách khung giáo án (mặc định CV 5512).
  useEffect(() => {
    api
      .listTemplates()
      .then((list) => setTemplates(list || []))
      .catch(() => setTemplates([]));
  }, []);

  function next() {
    setError("");
    if (step === 1 && !f.title.trim()) {
      setError("Vui lòng nhập tên bài học.");
      return;
    }
    setStep((s) => Math.min(3, s + 1));
  }
  const back = () => {
    setError("");
    setStep((s) => Math.max(1, s - 1));
  };

  async function readFile(file) {
    if (!file) return;
    setError("");
    setLowConfidence(false);
    setUsedOcr(false);
    setShowSource(false);

    // PDF: gửi backend trích text (FR-02). Text đổ vào ô bên dưới để giáo viên rà.
    if (/\.pdf$/i.test(file.name)) {
      setExtracting(true);
      try {
        const res = await api.extractPdf(file);
        setF((prev) => ({ ...prev, source_text: res.text || "" }));
        setSourceName(file.name + (res.used_ocr ? " (OCR scan)" : ""));
        setLowConfidence(Boolean(res.low_confidence));
        setUsedOcr(Boolean(res.used_ocr));
        // Không bắt rà text thô nữa — đối chiếu nguồn diễn ra ở bước rà giáo án.
        // Ô sửa luôn ẩn; chỉ cảnh báo khi có trang OCR lỗi cần bổ sung.
        setShowSource(false);
        if (res.low_confidence) {
          setError(
            "PDF scan có trang chưa trích được — bấm “Xem / sửa nội dung trích” để bổ sung, hoặc kiểm tra lại ở bước rà giáo án.",
          );
        }
      } catch (err) {
        setError(err.message || "Không trích được text từ PDF.");
      } finally {
        setExtracting(false);
      }
      return;
    }

    // .txt / .md: đọc trực tiếp trong trình duyệt.
    if (!/\.(txt|md)$/i.test(file.name)) {
      setError("Chỉ hỗ trợ file .pdf, .txt hoặc .md.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      setF((prev) => ({ ...prev, source_text: String(reader.result || "") }));
      setSourceName(file.name);
    };
    reader.readAsText(file);
  }

  // Chỉ chạy khi bấm nút "Tạo & sinh nháp" ở bước 3 (type="button" -> không phụ
  // thuộc form submit, tránh bug nút morph type khi đổi bước).
  async function createProject() {
    setError("");
    if (!f.title.trim()) {
      setStep(1);
      setError("Vui lòng nhập tên bài học.");
      return;
    }
    setSaving(true);
    try {
      const numPeriods = Math.max(1, Number(f.num_periods) || 1);
      const title = f.title.trim();
      const payload = {
        title,
        subject: "chemistry",
        grade_level: Number(f.grade_level),
        duration_minutes: numPeriods * 45,
        textbook_series: f.textbook_series,
        lesson_name: f.title,
        num_periods: Number(f.num_periods),
        template_id: f.template_id,
        lesson_type: f.lesson_type,
        student_level: f.student_level,
        available_materials: linesToArr(f.available_materials),
        safety_constraints: f.safety_constraints,
        classroom_context: {
          class_size: f.class_size ? Number(f.class_size) : null,
          equipment: linesToArr(f.equipment),
          chemicals_available: linesToArr(f.chemicals_available),
          safety_constraints: f.safety_constraints,
        },
      };
      const project = await api.createProject(payload);
      if (f.source_text.trim()) {
        await api.addDocument(project.id, {
          filename: sourceName || "source.md",
          content: f.source_text,
        });
      }
      navigate(`/projects/${project.id}?generate=1`);
    } catch (err) {
      setError(err.message);
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Tạo bài học mới</h1>
          <p className="muted">Bước {step}/3 — nhập thông tin theo 3 bước để AI sinh nháp giáo án.</p>
        </div>
      </div>

      {/* Stepper */}
      <ol className="stepper" aria-label="Tiến trình tạo bài">
        {STEPS.map((s) => (
          <li
            key={s.n}
            className={`step ${step === s.n ? "active" : ""} ${step > s.n ? "done" : ""}`}
          >
            <span className="step-dot">{step > s.n ? <Icon name="check" /> : s.n}</span>
            <span className="step-label">{s.label}</span>
          </li>
        ))}
      </ol>

      <form className="card form" onSubmit={(e) => e.preventDefault()}>
        {/* Step 1 */}
        {step === 1 && (
          <div>
            <h3 className="section-title">
              <Icon name="file" /> Thông tin bài học
            </h3>
            <div className="row">
              <div className="col">
                <label htmlFor="title">Tên bài *</label>
                <input id="title" value={f.title} onChange={set("title")} placeholder="VD: Phản ứng hóa học" />
              </div>
            </div>
            <div className="row">
              <div className="col">
                <label htmlFor="series">Bộ sách</label>
                <select id="series" value={f.textbook_series} onChange={set("textbook_series")}>
                  <option value="KNTT">Kết nối tri thức</option>
                  <option value="CTST">Chân trời sáng tạo</option>
                  <option value="CanhDieu">Cánh diều</option>
                </select>
              </div>
              <div className="col">
                <label htmlFor="nperiods">Số tiết</label>
                <input id="nperiods" type="number" min={1} value={f.num_periods} onChange={set("num_periods")} />
              </div>
            </div>
            <div className="row">
              <div className="col">
                <label htmlFor="grade">Khối lớp</label>
                <select id="grade" value={f.grade_level} onChange={set("grade_level")}>
                  <option value={10}>Lớp 10</option>
                  <option value={11}>Lớp 11</option>
                  <option value={12}>Lớp 12</option>
                </select>
              </div>
              <div className="col">
                <label htmlFor="duration">Thời lượng (phút)</label>
                <input id="duration" type="number" value={f.duration_minutes} onChange={set("duration_minutes")} />
              </div>
              <div className="col">
                <label htmlFor="slevel">Trình độ HS</label>
                <select id="slevel" value={f.student_level} onChange={set("student_level")}>
                  <option value="basic">Basic</option>
                  <option value="mixed">Mixed</option>
                  <option value="advanced">Advanced</option>
                </select>
              </div>
            </div>
            <div className="row">
              <div className="col">
                <label htmlFor="template">Khung giáo án</label>
                <select id="template" value={f.template_id} onChange={set("template_id")}>
                  {templates.length === 0 && <option value="cv5512">Khung CV 5512</option>}
                  {templates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <p className="muted small">
              Thời lượng được tính theo 45 phút/tiết. Mục tiêu, kiến thức trọng tâm sẽ do AI tự sinh từ tên bài + tài liệu nguồn.
            </p>
          </div>
        )}

        {/* Step 2 */}
        {step === 2 && (
          <div>
            <h3 className="section-title">
              <Icon name="shield" /> Bối cảnh lớp học & an toàn
            </h3>
            <div className="row">
              <div className="col">
                <label htmlFor="csize">Sĩ số</label>
                <input id="csize" type="number" value={f.class_size} onChange={set("class_size")} />
              </div>
              <div className="col">
                <label htmlFor="equip">Thiết bị (mỗi dòng 1)</label>
                <textarea id="equip" rows={3} value={f.equipment} onChange={set("equipment")} />
              </div>
              <div className="col">
                <label htmlFor="chem">Hóa chất có sẵn (mỗi dòng 1)</label>
                <textarea id="chem" rows={3} value={f.chemicals_available} onChange={set("chemicals_available")} />
              </div>
            </div>
            <div className="row">
              <div className="col">
                <label htmlFor="safety">Giới hạn / lưu ý an toàn</label>
                <input id="safety" value={f.safety_constraints} onChange={set("safety_constraints")} placeholder="VD: chỉ dùng dung dịch loãng" />
              </div>
              <div className="col">
                <label htmlFor="mat">Học liệu / vật liệu sẵn có (gợi ý — mỗi dòng 1)</label>
                <textarea id="mat" rows={2} value={f.available_materials} onChange={set("available_materials")} placeholder="VD: Phiếu học tập, Slide bài giảng, Video thí nghiệm, SGK" />
              </div>
            </div>
            <p className="muted small">
              Thiết bị, hóa chất và học liệu ở đây là <b>gợi ý</b> để AI đề xuất <b>mục II —
              Thiết bị dạy học &amp; học liệu</b> sát với lớp bạn (ưu tiên đồ bạn đã có). AI
              sinh nháp mục này, bạn rà &amp; sửa lại ở bước soạn giáo án.
            </p>
          </div>
        )}

        {/* Step 3 */}
        {step === 3 && (
          <div>
            <h3 className="section-title">
              <Icon name="upload" /> Tài liệu nguồn (RAG, không bắt buộc)
            </h3>
            {/* <label> bọc input -> bấm bất kỳ đâu trong khung là mở hộp chọn file
                (native, không phụ thuộc JS .click()). */}
            <label
              className="dropzone"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                readFile(e.dataTransfer.files?.[0]);
              }}
            >
              <Icon name="upload" />
              <p>
                Kéo-thả hoặc <b>bấm để chọn</b> file <code>.pdf</code> / <code>.txt</code> / <code>.md</code>
              </p>
              {extracting && <p className="muted small">Đang trích text từ PDF…</p>}
              <input
                ref={fileRef}
                type="file"
                accept=".pdf,.txt,.md"
                onChange={(e) => readFile(e.target.files?.[0])}
                style={{ display: "none" }}
              />
            </label>
            <div className="source-review">
              <div className="source-review-head">
                <span className="source-review-title">
                  <Icon name="file" /> {sourceName ? "Nội dung trích từ nguồn" : "Nội dung nguồn"}
                </span>
                <span className="source-badges">
                  {sourceName && (
                    <span className={`src-badge ${lowConfidence ? "warn" : "ok"}`}>
                      <Icon name={lowConfidence ? "warning" : "check"} /> {sourceName}
                    </span>
                  )}
                  {lowConfidence ? (
                    <span className="src-badge warn">⚠ Có trang chưa trích được — cần bổ sung</span>
                  ) : (
                    usedOcr && <span className="src-badge warn">⚠ OCR scan — nên rà công thức</span>
                  )}
                </span>
              </div>

              {/* OCR sạch (text-layer): không bắt giáo viên đọc lại bức tường text;
                  chỉ tóm tắt + nút mở khi muốn xem/sửa. Scan/lỗi -> mở sẵn. */}
              {sourceName && !showSource ? (
                <div className="source-collapsed">
                  <p className="muted small source-hint">
                    Đã trích {f.source_text.length.toLocaleString("vi-VN")} ký tự. Nội dung sẽ
                    được đối chiếu lại khi rà giáo án — không cần đọc lại toàn bộ ở đây.
                  </p>
                  <button
                    type="button"
                    className="btn btn-sm btn-ghost"
                    onClick={() => setShowSource(true)}
                  >
                    <Icon name="file" /> Xem / sửa nội dung trích
                  </button>
                </div>
              ) : (
                <>
                  <p className="muted small source-hint">
                    {sourceName
                      ? "Chỉ nội dung này được dùng cho RAG — rà cho khớp SGK trước khi lưu. Dòng [Trang X: không trích được] sẽ tự bị bỏ khi index."
                      : "Dán nội dung SGK / mẫu giáo án (Markdown có heading càng tốt), hoặc upload file ở trên."}
                  </p>
                  <textarea
                    id="src"
                    className="source-textarea"
                    value={f.source_text}
                    onChange={set("source_text")}
                    placeholder={"# Tiêu đề\nNội dung..."}
                  />
                  <div className="source-meta">
                    {f.source_text.length.toLocaleString("vi-VN")} ký tự ·{" "}
                    {f.source_text ? f.source_text.split("\n").length : 0} dòng
                  </div>
                </>
              )}
            </div>
          </div>
        )}

        {error && (
          <p className="banner warn-banner" role="alert">
            <Icon name="warning" /> {error}
          </p>
        )}

        {/* Nav */}
        <div className="wizard-nav">
          <button type="button" className="btn" onClick={back} disabled={step === 1}>
            <Icon name="arrowLeft" /> Quay lại
          </button>
          {step < 3 ? (
            <button key="next" type="button" className="btn btn-primary" onClick={next}>
              Tiếp tục <Icon name="arrowRight" />
            </button>
          ) : (
            <button
              key="create"
              type="button"
              className="btn btn-cta"
              onClick={createProject}
              disabled={saving || extracting}
            >
              {saving ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}
              {saving
                ? "Đang tạo…"
                : f.source_text.trim()
                  ? "Tạo & sinh nháp"
                  : "Bỏ qua nguồn & sinh nháp"}
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
