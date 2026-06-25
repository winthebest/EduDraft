import { useEffect, useRef, useState } from "react";
import Icon from "./Icon.jsx";

// Live preview HTML thuần CLIENT — render từ state React, cập nhật tức thì khi GV gõ,
// không gọi server, không nháy. Bám cấu trúc build_docx() (CV 5512) để giống file .docx
// sẽ xuất ra; file thật vẫn do build_docx sinh nên có thể lệch nhỏ về trình bày.

const KINDS = [
  { key: "giao_an", label: "Giáo án" },
  { key: "student", label: "Bản học sinh" },
  { key: "teacher", label: "Bản giáo viên" },
];

// Nhãn tiếng Việt cho khóa view học liệu — khớp _MV_LABELS (export_docx) / MV_LABELS (Editor).
const VIEW_LABELS = {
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
const vLabel = (k) =>
  VIEW_LABELS[k] || String(k).replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

const isEmpty = (v) =>
  v == null || v === "" || (Array.isArray(v) && v.length === 0) ||
  (typeof v === "object" && !Array.isArray(v) && Object.keys(v).length === 0);

const isImg = (k, v) =>
  typeof v === "string" &&
  (v.startsWith("data:image") || ((k === "image_url" || k === "image") && /^https?:\/\//.test(v)));

// Số tiết: ưu tiên num_periods, nếu chưa có suy từ thời lượng (45'/tiết) — khớp _periods().
function periods(project) {
  if (project?.num_periods) return String(project.num_periods);
  const m = Number(project?.duration_minutes) || 45;
  return String(Math.max(1, Math.ceil(m / 45)));
}

// Chuẩn hóa objectives về 3 phần CV 5512 (chấp nhận shape cũ là list) — khớp _objectives_dict().
function objectivesDict(objs) {
  if (objs && typeof objs === "object" && !Array.isArray(objs)) {
    return {
      kien_thuc: objs.kien_thuc || [],
      nang_luc: objs.nang_luc || [],
      pham_chat: objs.pham_chat || [],
    };
  }
  return { kien_thuc: objs || [], nang_luc: [], pham_chat: [] };
}

function Bullets({ items }) {
  return (
    <ul className="gv-ul">
      {(items || []).map((it, i) => (
        <li key={i}>{itemLine(it)}</li>
      ))}
    </ul>
  );
}

// 1 object trong mảng -> 1 dòng "Nhãn: … — Nhãn: …" (khớp _dict_item_line()).
function itemLine(it) {
  if (it && typeof it === "object") {
    return Object.entries(it)
      .map(([k, v]) => [k, Array.isArray(v) ? v.join(", ") : String(v)])
      .filter(([, v]) => v !== "" && v !== "None")
      .map(([k, v]) => `${vLabel(k)}: ${v}`)
      .join(" — ");
  }
  return String(it);
}

function Labeled({ label, value }) {
  return (
    <p className="gv-p">
      <b>{label}: </b>
      <span className="gv-pre">{String(value)}</span>
    </p>
  );
}

// Render đệ quy 1 giá trị view (chuỗi/mảng/object) — khớp _render_value().
function ViewValue({ value }) {
  if (Array.isArray(value)) {
    if (value.length === 0) return <span className="gv-muted">—</span>;
    return (
      <ul className="gv-ul">
        {value.map((it, i) => (
          <li key={i}>{it && typeof it === "object" ? <View view={it} /> : String(it)}</li>
        ))}
      </ul>
    );
  }
  if (value && typeof value === "object") return <View view={value} />;
  return <span className="gv-pre">{String(value)}</span>;
}

// Render 1 view (student_view/teacher_view): mỗi khóa = mục in đậm + nội dung — khớp _render_view().
function View({ view }) {
  const entries = Object.entries(view || {});
  if (entries.length === 0) return <p className="gv-muted">—</p>;
  return (
    <>
      {entries.map(([k, v]) => {
        if (isImg(k, v)) return <img key={k} className="gv-img" src={v} alt={vLabel(k)} />;
        if (k === "image_url" || k === "image") return null;
        if (isEmpty(v)) return null;
        return (
          <div key={k} className="gv-block">
            <b>{vLabel(k)}:</b> <ViewValue value={v} />
          </div>
        );
      })}
    </>
  );
}

function genMaterials(draft, materials) {
  const gens = draft?.generated_materials;
  return (gens && gens.length ? gens : materials) || [];
}

// Bọc 1 khối preview: gắn data-sec để cuộn tới + class nhấp nháy khi đúng phần đang sửa.
function Sec({ id, flashKey, children }) {
  return (
    <section data-sec={id} className={`gv-sec${flashKey === id ? " sec-flash" : ""}`}>
      {children}
    </section>
  );
}

// Khối preview hiển thị theo bước flow — "ở bước nào hiện phần của bước đó thôi".
// id khối: overview / objectives / materials / procedure / differentiation /
// appendix2 (quiz, đáp án, slide, BTVN) / appendix (học liệu đã sinh) / checklist.
const ALL_SECTIONS = [
  "overview", "objectives", "materials", "procedure",
  "differentiation", "appendix2", "appendix", "checklist",
];
const KHUNG = ["overview", "objectives", "materials", "procedure"];
const SECTIONS_BY_STAGE = {
  info: KHUNG,
  skeleton: KHUNG,
  proposed: KHUNG,
  configured: KHUNG,
  generated: ["appendix"], // chỉ học liệu vừa sinh
  synced: ["overview", "objectives", "materials", "procedure", "differentiation", "appendix2", "appendix"],
  checked: ALL_SECTIONS,
  exported: ALL_SECTIONS,
};
const sectionsFor = (stage) => new Set(SECTIONS_BY_STAGE[stage] || ALL_SECTIONS);

// ===== Bản in GIÁO ÁN đầy đủ (mirror build_docx) =====
function GiaoAnDoc({ project, draft, checklist, materials, flashKey, show }) {
  const showSec = show || new Set(ALL_SECTIONS);
  const d = draft || {};
  const objs = objectivesDict(d.objectives);
  const gens = genMaterials(d, materials);

  const phuLucByPhase = {};
  gens.forEach((m) => {
    if (m.approved && m.appendix_no) {
      (phuLucByPhase[m.phase_id || ""] ||= []).push(`Phụ lục ${m.appendix_no}`);
    }
  });

  let appendix = gens.filter((m) => m.approved);
  if (appendix.length === 0) appendix = gens;
  appendix = [...appendix].sort((a, b) => (a.appendix_no || 0) - (b.appendix_no || 0));

  const hasAppendix2 = d.quiz?.length || d.answer_key?.length || d.slide_outline?.length || d.homework;

  return (
    <div className="gv-doc">
      <p className="gv-p">Trường: …………………………… Tổ: ……………………………</p>
      <p className="gv-p">Họ và tên giáo viên: ……………………………</p>

      <h1 className="gv-title">{project?.title || ""}</h1>
      <p className="gv-p gv-center">
        Môn học/Hoạt động giáo dục: {project?.subject || "Hóa học"}; Lớp: {project?.grade_level || ""}
        <br />
        Thời gian thực hiện: {periods(project)} tiết
      </p>

      <p className="gv-p gv-warn">
        ⚠ Bản nháp do AI tạo. Giáo viên cần kiểm tra phương trình, đáp án và an toàn thí nghiệm
        trước khi sử dụng.
      </p>

      {showSec.has("overview") && d.lesson_overview ? (
        <Sec id="lesson_overview" flashKey={flashKey}>
          <p className="gv-p gv-italic">{d.lesson_overview}</p>
        </Sec>
      ) : null}

      {showSec.has("objectives") ? (
      <Sec id="objectives" flashKey={flashKey}>
        <h2 className="gv-h1">I. MỤC TIÊU</h2>
        {[
          ["kien_thuc", "1. Về kiến thức"],
          ["nang_luc", "2. Về năng lực"],
          ["pham_chat", "3. Về phẩm chất"],
        ].map(([k, label]) => (
          <div key={k}>
            <h4 className="gv-h3">{label}</h4>
            {objs[k]?.length ? <Bullets items={objs[k]} /> : <p className="gv-p">……</p>}
          </div>
        ))}
      </Sec>
      ) : null}

      {showSec.has("materials") ? (
      <Sec id="materials" flashKey={flashKey}>
        <h2 className="gv-h1">II. THIẾT BỊ DẠY HỌC VÀ HỌC LIỆU</h2>
        {d.materials?.length ? <Bullets items={d.materials} /> : null}
      </Sec>
      ) : null}

      {showSec.has("procedure") ? (
      <Sec id="procedure" flashKey={flashKey}>
      <h2 className="gv-h1">III. TIẾN TRÌNH DẠY HỌC</h2>
      {(d.procedure || []).map((step, idx) => {
        const phase = step.phase || `Hoạt động ${idx + 1}`;
        const mins = step.duration_minutes;
        const refs = phuLucByPhase[step.phase_id || ""] || [];
        let sp = step.san_pham || "";
        if (refs.length) sp = (sp ? sp + " " : "") + `(đáp án/sản phẩm mẫu: ${refs.join(", ")})`;
        const pc = step.phan_cap || {};
        const hasPc = pc.ho_tro || pc.dat_yeu_cau || pc.mo_rong;
        return (
          <div key={step.phase_id || idx} className="gv-step">
            <h4 className="gv-h3">{mins !== "" && mins != null ? `${phase} (${mins} phút)` : phase}</h4>
            {step.muc_tieu ? <Labeled label="a) Mục tiêu" value={step.muc_tieu} /> : null}
            {step.noi_dung ? <Labeled label="b) Nội dung" value={step.noi_dung} /> : null}
            {step.san_pham || refs.length ? <Labeled label="c) Sản phẩm" value={sp} /> : null}
            {step.to_chuc_thuc_hien || step.san_pham ? (
              <>
                <p className="gv-p"><b>d) Tổ chức thực hiện:</b></p>
                <table className="gv-table">
                  <thead>
                    <tr>
                      <th>Hoạt động của giáo viên và học sinh</th>
                      <th>Dự kiến sản phẩm</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td className="gv-pre">{step.to_chuc_thuc_hien || ""}</td>
                      <td className="gv-pre">{step.san_pham || ""}</td>
                    </tr>
                  </tbody>
                </table>
              </>
            ) : null}
            {step.phieu_hoc_tap?.length ? (
              <>
                <p className="gv-p"><b>Phiếu học tập:</b></p>
                <Bullets items={step.phieu_hoc_tap} />
              </>
            ) : null}
            {hasPc ? (
              <>
                <p className="gv-p"><b>Phân hóa bài tập:</b></p>
                {pc.ho_tro ? <Labeled label="Mức hỗ trợ" value={pc.ho_tro} /> : null}
                {pc.dat_yeu_cau ? <Labeled label="Mức đạt yêu cầu" value={pc.dat_yeu_cau} /> : null}
                {pc.mo_rong ? <Labeled label="Mức mở rộng/thử thách" value={pc.mo_rong} /> : null}
              </>
            ) : null}
            {step.teacher_activity ? <Labeled label="Hoạt động GV" value={step.teacher_activity} /> : null}
            {step.student_activity ? <Labeled label="Hoạt động HS" value={step.student_activity} /> : null}
          </div>
        );
      })}
      </Sec>
      ) : null}

      {(() => {
        if (!showSec.has("differentiation")) return null;
        const diff = d.differentiation || {};
        if (!(diff.basic || diff.standard || diff.advanced)) return null;
        return (
          <Sec id="differentiation" flashKey={flashKey}>
            <h2 className="gv-h1">IV. ĐỊNH HƯỚNG PHÂN HÓA</h2>
            {diff.basic ? <Labeled label="Cơ bản" value={diff.basic} /> : null}
            {diff.standard ? <Labeled label="Trung bình" value={diff.standard} /> : null}
            {diff.advanced ? <Labeled label="Nâng cao" value={diff.advanced} /> : null}
          </Sec>
        );
      })()}

      {showSec.has("appendix2") && hasAppendix2 ? (
        <>
          <h2 className="gv-h1">PHỤ LỤC — HỌC LIỆU & ĐÁNH GIÁ</h2>
          {d.quiz?.length ? (
            <Sec id="quiz" flashKey={flashKey}>
              <h3 className="gv-h2">Câu hỏi kiểm tra nhanh</h3>
              {d.quiz.map((q, i) => (
                <div key={i}>
                  <p className="gv-p"><b>Câu {q.id ?? ""}: </b>{q.question || ""}</p>
                  <Bullets items={q.options || []} />
                </div>
              ))}
            </Sec>
          ) : null}
          {d.answer_key?.length ? (
            <Sec id="answer_key" flashKey={flashKey}>
              <h3 className="gv-h2">Đáp án / hướng dẫn chấm</h3>
              {d.answer_key.map((a, i) => (
                <p key={i} className="gv-p">
                  <b>Câu {a.id ?? ""}: {a.answer ?? ""}. </b>{a.explanation || ""}
                </p>
              ))}
            </Sec>
          ) : null}
          {d.slide_outline?.length ? (
            <Sec id="slide_outline" flashKey={flashKey}>
              <h3 className="gv-h2">Gợi ý slide</h3>
              <Bullets items={d.slide_outline} />
            </Sec>
          ) : null}
          {d.homework ? (
            <Sec id="homework" flashKey={flashKey}>
              <h3 className="gv-h2">Bài tập về nhà</h3>
              <p className="gv-p gv-pre">{d.homework}</p>
            </Sec>
          ) : null}
        </>
      ) : null}

      {showSec.has("appendix") && appendix.length ? (
        <>
          <h2 className="gv-h1">PHỤ LỤC — HỌC LIỆU</h2>
          {appendix.map((m, i) => (
            <div key={m.id || i} className="gv-step">
              <h3 className="gv-h2">
                Phụ lục {m.appendix_no || i + 1} — {m.title || ""} ({m.type || ""})
              </h3>
              {!isEmpty(m.student_view) ? (
                <>
                  <p className="gv-p"><b>Bản học sinh:</b></p>
                  <View view={m.student_view} />
                </>
              ) : null}
              {!isEmpty(m.teacher_view) ? (
                <>
                  <p className="gv-p"><b>Bản giáo viên:</b></p>
                  <View view={m.teacher_view} />
                </>
              ) : null}
            </div>
          ))}
        </>
      ) : null}

      {showSec.has("checklist") && checklist?.length ? (
        <>
          <h2 className="gv-h1">BẢNG KIỂM CHẤT LƯỢNG (EduDraft)</h2>
          <table className="gv-table">
            <thead>
              <tr><th>Tiêu chí</th><th>Kết quả</th><th>Ghi chú</th></tr>
            </thead>
            <tbody>
              {checklist.map((c, i) => (
                <tr key={i}>
                  <td>{c.label || ""}</td>
                  <td>{(c.status || "").toUpperCase()}</td>
                  <td>{c.suggestion || c.explanation || ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
    </div>
  );
}

// ===== Bản HS / Bản GV (mirror _materials_docx) =====
function MaterialsDoc({ project, draft, materials, viewKey, title }) {
  const d = draft || {};
  const gens = genMaterials(d, materials);
  const blocks = [];
  gens.forEach((m, i) => {
    blocks.push(
      <div key={`m-${m.id || i}`} className="gv-step">
        <h3 className="gv-h2">{m.title || ""} ({m.type || ""})</h3>
        <View view={m[viewKey] || {}} />
      </div>,
    );
  });
  if (viewKey === "student_view") {
    (d.procedure || []).forEach((step, idx) => {
      if (step.phieu_hoc_tap?.length) {
        blocks.push(
          <div key={`p-${idx}`} className="gv-step">
            <h3 className="gv-h2">Phiếu — {step.phase || `Hoạt động ${idx + 1}`}</h3>
            <Bullets items={step.phieu_hoc_tap} />
          </div>,
        );
      }
    });
  }
  return (
    <div className="gv-doc">
      <h1 className="gv-title">{title} — {project?.title || ""}</h1>
      {blocks.length ? blocks : <p className="gv-p gv-muted">(Chưa có học liệu nào được sinh.)</p>}
    </div>
  );
}

// Nhãn phần đang xem trước theo bước (để GV hiểu vì sao preview chỉ hiện một phần).
const STAGE_PREVIEW_NOTE = {
  info: "khung giáo án",
  skeleton: "khung giáo án (mục tiêu + tiến trình)",
  proposed: "khung giáo án (mục tiêu + tiến trình)",
  configured: "khung giáo án (mục tiêu + tiến trình)",
  generated: "học liệu vừa sinh",
  synced: "giáo án đã đồng bộ học liệu",
  checked: "giáo án đầy đủ + bảng kiểm",
  exported: "trọn bộ giáo án",
};

// Các bước đã CÓ học liệu -> mới hiện 2 tab "Bản học sinh / Bản giáo viên".
// Các bước khung (info..configured) chưa sinh học liệu nên chỉ còn tab "Giáo án".
const MATERIAL_STAGES = new Set(["generated", "synced", "checked", "exported"]);

export default function DocxPreviewPanel({ project, draft, checklist, materials, flash, stage, onClose }) {
  const [kind, setKind] = useState("giao_an");
  const show = sectionsFor(stage);
  const showViews = MATERIAL_STAGES.has(stage);
  // Nếu tab HS/GV bị ẩn (bước khung) thì luôn coi như đang ở tab Giáo án.
  const activeKind = showViews ? kind : "giao_an";
  const tabs = showViews ? KINDS : KINDS.filter((k) => k.key === "giao_an");
  // Khối đang được sửa -> highlight nhấp nháy. Giữ ~1.3s sau lần gõ cuối rồi tắt.
  const [flashKey, setFlashKey] = useState("");
  const scrollRef = useRef(null);

  useEffect(() => {
    if (!flash?.key) return undefined;
    setKind("giao_an"); // phần sửa nằm ở bản giáo án -> tự về tab đó cho thấy
    setFlashKey(flash.key);
    // Cuộn khối đang sửa vào tầm nhìn trong panel.
    const el = scrollRef.current?.querySelector(`[data-sec="${flash.key}"]`);
    if (el) el.scrollIntoView({ block: "nearest", behavior: "smooth" });
    const t = setTimeout(() => setFlashKey(""), 1300);
    return () => clearTimeout(t);
  }, [flash?.key, flash?.nonce]);

  return (
    <section className="preview-panel" aria-label="Bản xem trước khi in">
      <div className="preview-head">
        <div className="preview-title">
          <Icon name="eye" />
          <span>Bản xem trước</span>
        </div>
        <button type="button" className="btn btn-sm btn-ghost" onClick={onClose} title="Đóng xem trước">
          <Icon name="x" />
        </button>
      </div>

      {tabs.length > 1 ? (
        <div className="preview-tabs" role="tablist">
          {tabs.map((k) => (
            <button
              key={k.key}
              type="button"
              role="tab"
              aria-selected={activeKind === k.key}
              className={`preview-tab${activeKind === k.key ? " active" : ""}`}
              onClick={() => setKind(k.key)}
            >
              {k.label}
            </button>
          ))}
        </div>
      ) : null}

      <p className="muted small preview-msg">
        <Icon name="info" /> Mô phỏng bản in (A4, Times New Roman). Đang xem{" "}
        <b>{STAGE_PREVIEW_NOTE[stage] || "trọn bộ giáo án"}</b> của bước hiện tại — file xuất ra
        dùng đúng khung CV 5512 này.
      </p>

      <div className="preview-scroll" ref={scrollRef}>
        <div className="gv-page">
          {activeKind === "giao_an" ? (
            <GiaoAnDoc project={project} draft={draft} checklist={checklist} materials={materials} flashKey={flashKey} show={show} />
          ) : activeKind === "student" ? (
            <MaterialsDoc
              project={project}
              draft={draft}
              materials={materials}
              viewKey="student_view"
              title="HỌC LIỆU — BẢN HỌC SINH"
            />
          ) : (
            <MaterialsDoc
              project={project}
              draft={draft}
              materials={materials}
              viewKey="teacher_view"
              title="HỌC LIỆU — BẢN GIÁO VIÊN"
            />
          )}
        </div>
      </div>
    </section>
  );
}
