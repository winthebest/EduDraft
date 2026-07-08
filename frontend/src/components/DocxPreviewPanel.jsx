import { useEffect, useRef, useState } from "react";
import Icon from "./Icon.jsx";
import RichTextCell from "./RichTextCell.jsx";
import { isRichText, sanitizeRich } from "../richtext.js";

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
  video_url: "Liên kết video", video_link: "Liên kết video", video: "Liên kết video",
  huong_dan: "Hướng dẫn", huongdan: "Hướng dẫn", guide: "Hướng dẫn",
  // Định hướng đáp án bản GV (LLM hay sinh key không dấu -> tránh hiện "Dinh huong dap an")
  dinh_huong_dap_an: "Định hướng đáp án", dinh_huong_tra_loi: "Định hướng trả lời",
  dinh_huong: "Định hướng",
  // Phân hóa (key tiếng Anh do LLM sinh ra)
  for_struggling_students: "Học sinh cần hỗ trợ", struggling_students: "Học sinh cần hỗ trợ",
  struggling: "Học sinh cần hỗ trợ", basic: "Học sinh cần hỗ trợ", ho_tro: "Học sinh cần hỗ trợ",
  for_advanced_students: "Học sinh khá giỏi", advanced_students: "Học sinh khá giỏi",
  advanced: "Học sinh khá giỏi", mo_rong: "Học sinh khá giỏi",
  standard: "Học sinh đại trà", dat_yeu_cau: "Học sinh đại trà",
};
// Tên môn học hiển thị bằng tiếng Việt (dữ liệu cũ lưu "chemistry").
const SUBJECT_VI = { chemistry: "Hóa học", chemical: "Hóa học" };
const subjectVi = (s) => SUBJECT_VI[String(s || "").trim().toLowerCase()] || s || "Hóa học";

const isVideoLinkKey = (k) => k === "video_url" || k === "video_link" || k === "video";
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
        <li key={i}>
          {typeof it === "string" && isRichText(it) ? (
            <RichHtml value={it} mode="inline" />
          ) : (
            itemLine(it)
          )}
        </li>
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

// Khối rich text (RTE) đã sanitize — khớp render_rich() bên export_docx.
// mode="inline": block đầu nối cùng dòng với nhãn (như _labeled đổ docx).
function RichHtml({ value, mode }) {
  return (
    <div
      className={`gv-rich${mode === "inline" ? " gv-rich-inline" : ""}`}
      dangerouslySetInnerHTML={{ __html: sanitizeRich(value) }}
    />
  );
}

function Labeled({ label, value }) {
  if (isRichText(value)) {
    return (
      <div className="gv-p">
        <b>{label}: </b>
        <RichHtml value={value} mode="inline" />
      </div>
    );
  }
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
  if (isRichText(value)) return <RichHtml value={value} mode="inline" />;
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
        // Link video -> render thành liên kết bấm được (gắn vào giáo án).
        if (isVideoLinkKey(k) && typeof v === "string") {
          return (
            <div key={k} className="gv-block">
              <b>{vLabel(k)}:</b>{" "}
              <a href={v.trim()} target="_blank" rel="noreferrer">{v.trim()}</a>
            </div>
          );
        }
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

// Nút bút chì "Sửa <label>" cạnh tiêu đề mục — chỉ hiện khi truyền onEdit (màn Đồng bộ).
// Bấm -> nhảy về đúng bước flow để chỉnh. Không truyền (side preview/export) -> không hiện.
function EditMark({ onEdit, step, label }) {
  if (!onEdit) return null;
  return (
    <button
      type="button"
      className="sec-edit"
      onClick={() => onEdit(step)}
      title={`Sửa ở bước: ${label}`}
    >
      <Icon name="edit" /> Sửa {label}
    </button>
  );
}

// d) Tổ chức thực hiện theo CV 5512 = 4 bước cố định. Chuỗi AI sinh dạng "Bước N: <tiêu đề>\n<nội dung>".
const TC_STEPS = [
  { num: 1, title: "Chuyển giao nhiệm vụ" },
  { num: 2, title: "Thực hiện nhiệm vụ" },
  { num: 3, title: "Báo cáo, thảo luận" },
  { num: 4, title: "Kết luận, đánh giá" },
];

// Tách chuỗi to_chuc -> 4 phần nội dung (theo mốc "Bước N:"). Không khớp mốc -> dồn cả vào Bước 1.
function parseToChuc(text) {
  const bodies = ["", "", "", ""];
  const str = String(text || "").trim();
  if (!str) return bodies;
  let matched = false;
  str.split(/(?=B[ưu]ớc\s*[1-4]\s*[:.)\-])/i).forEach((part) => {
    const m = part.match(/^B[ưu]ớc\s*([1-4])\s*[:.)\-]\s*/i);
    if (!m) return;
    matched = true;
    const i = Number(m[1]) - 1;
    let body = part.slice(m[0].length).trim();
    const title = TC_STEPS[i].title;
    if (body.toLowerCase().startsWith(title.toLowerCase())) {
      body = body.slice(title.length).replace(/^[\s:.\-–]+/, "").trim();
    }
    bodies[i] = body;
  });
  if (!matched) bodies[0] = str;
  return bodies;
}

// Ghép 4 phần lại thành chuỗi to_chuc chuẩn (trả về backend/export như cũ — không đổi data model).
function joinToChuc(bodies) {
  return TC_STEPS.map((s, i) => `Bước ${s.num}: ${s.title}\n${(bodies[i] || "").trim()}`).join("\n");
}

// Modal khung LỚN để sửa d) Tổ chức thực hiện theo 4 bước — dễ nhìn, dễ gõ. Lưu LIVE vào giáo án.
function ToChucModal({ title, value, onChange, onClose }) {
  const [bodies, setBodies] = useState(() => parseToChuc(value));
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  function update(i, text) {
    const next = bodies.map((b, j) => (j === i ? text : b));
    setBodies(next);
    onChange(joinToChuc(next));
  }
  return (
    <div className="tc-modal-overlay" role="dialog" aria-modal="true" onClick={onClose}>
      <div className="tc-modal" onClick={(e) => e.stopPropagation()}>
        <div className="tc-modal-head">
          <div>
            <h3>Sửa Tổ chức thực hiện</h3>
            <p className="muted small">{title}</p>
          </div>
          <button type="button" className="btn btn-sm btn-ghost" onClick={onClose} title="Đóng">
            <Icon name="x" />
          </button>
        </div>
        <div className="tc-modal-body">
          {TC_STEPS.map((s, i) => (
            <div key={s.num} className="tc-step">
              <label className="tc-step-label">
                <span className="tc-step-no">{s.num}</span> {s.title}
              </label>
              <textarea
                className="tc-input"
                value={bodies[i]}
                onChange={(e) => update(i, e.target.value)}
                placeholder={`Mô tả GV làm gì / HS làm gì ở bước “${s.title}”…`}
              />
            </div>
          ))}
        </div>
        <div className="tc-modal-foot">
          <span className="muted small"><Icon name="info" /> Thay đổi tự lưu ngay vào bản giáo án.</span>
          <button type="button" className="btn btn-primary" onClick={onClose}>
            <Icon name="check" /> Xong
          </button>
        </div>
      </div>
    </div>
  );
}

// Ô sửa TẠI CHỖ trên bản in (Word-like): editable -> RichTextCell (bấm vào là sửa, blur là
// lưu); không editable -> render y hệt bản in cũ (giữ mirror build_docx cho preview thuần).
function InlineText({ editable, value, onChange, placeholder, className = "gv-p" }) {
  if (editable) {
    return <RichTextCell value={value || ""} onChange={onChange} placeholder={placeholder} />;
  }
  if (!value) return null;
  return isRichText(value) ? (
    <RichHtml value={value} />
  ) : (
    <p className={className}>{value}</p>
  );
}

// Nhãn a)/b)/c) + ô sửa tại chỗ. Không editable -> Labeled cũ (mirror).
function LabeledInline({ editable, label, value, onChange, placeholder, note }) {
  if (!editable) return value ? <Labeled label={label} value={value} /> : null;
  return (
    <div className="gv-inline-field">
      <p className="gv-p" style={{ margin: 0 }}><b>{label}:</b></p>
      <RichTextCell value={value || ""} onChange={onChange} placeholder={placeholder} />
      {note ? <p className="gv-p gv-muted small">{note}</p> : null}
    </div>
  );
}

// Bút chì mở modal sửa nhanh field CÓ CẤU TRÚC (mục tiêu, quiz…) ngay tại màn Đồng bộ.
function PencilBtn({ onClick }) {
  return (
    <button type="button" className="tc-edit-btn" onClick={onClick} title="Sửa mục này">
      <Icon name="edit" /> Sửa
    </button>
  );
}

// ===== Bản in GIÁO ÁN đầy đủ (mirror build_docx) =====
// onEditSection(step): hiện bút chì cạnh mục để quay về bước sửa (màn Đồng bộ read-only).
// editable + onField(key, value): SỬA TẠI CHỖ (Word-like) — Tổng quan, a/b/c/d, BTVN.
// onEditStructured(key): mở modal sửa nhanh field có cấu trúc (mục tiêu/thiết bị/quiz/…).
// onEditMaterial(m): mở modal sửa 1 học liệu ở phụ lục (giữ approved, rev++).
export function GiaoAnDoc({
  project, draft, checklist, materials, flashKey, show, onEditSection,
  editable = false, onField, onEditStructured, onEditMaterial,
}) {
  const showSec = show || new Set(ALL_SECTIONS);
  const d = draft || {};
  // Sửa 1 ô của hoạt động idx rồi đẩy cả mảng procedure lên onField.
  const setProcField = (idx, key, value) => {
    const proc = (d.procedure || []).map((s, i) => (i === idx ? { ...s, [key]: value } : s));
    onField?.("procedure", proc);
  };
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
        Môn học/Hoạt động giáo dục: {subjectVi(project?.subject)}; Lớp: {project?.grade_level || ""}
        <br />
        Thời gian thực hiện: {periods(project)} tiết
      </p>

      {showSec.has("overview") && (d.lesson_overview || editable) ? (
        <Sec id="lesson_overview" flashKey={flashKey}>
          <InlineText
            editable={editable}
            value={d.lesson_overview}
            onChange={(v) => onField?.("lesson_overview", v)}
            placeholder="Bấm để soạn tổng quan bài học…"
            className="gv-p gv-italic"
          />
        </Sec>
      ) : null}

      {showSec.has("objectives") ? (
      <Sec id="objectives" flashKey={flashKey}>
        <h2 className="gv-h1">
          I. MỤC TIÊU{" "}
          {editable && onEditStructured ? (
            <PencilBtn onClick={() => onEditStructured("objectives")} />
          ) : (
            <EditMark onEdit={onEditSection} step="skeleton" label="khung" />
          )}
        </h2>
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
        <h2 className="gv-h1">
          II. THIẾT BỊ DẠY HỌC VÀ HỌC LIỆU{" "}
          {editable && onEditStructured ? (
            <PencilBtn onClick={() => onEditStructured("materials")} />
          ) : (
            <EditMark onEdit={onEditSection} step="skeleton" label="khung" />
          )}
        </h2>
        {d.materials?.length ? <Bullets items={d.materials} /> : null}
      </Sec>
      ) : null}

      {showSec.has("procedure") ? (
      <Sec id="procedure" flashKey={flashKey}>
      <h2 className="gv-h1">
        III. TIẾN TRÌNH DẠY HỌC{" "}
        {editable ? null : <EditMark onEdit={onEditSection} step="skeleton" label="khung" />}
      </h2>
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
            <LabeledInline
              editable={editable}
              label="a) Mục tiêu"
              value={step.muc_tieu}
              onChange={(v) => setProcField(idx, "muc_tieu", v)}
              placeholder="Bấm để soạn mục tiêu hoạt động…"
            />
            <LabeledInline
              editable={editable}
              label="b) Nội dung"
              value={step.noi_dung}
              onChange={(v) => setProcField(idx, "noi_dung", v)}
              placeholder="Bấm để soạn nội dung hoạt động…"
            />
            {/* editable: sửa c) trên GIÁ TRỊ GỐC (không kèm dẫn chiếu phụ lục — dẫn chiếu
                hiển thị ở dòng ghi chú, khi in vẫn tự ghép như cũ). */}
            {editable ? (
              <LabeledInline
                editable
                label="c) Sản phẩm"
                value={step.san_pham}
                onChange={(v) => setProcField(idx, "san_pham", v)}
                placeholder="Bấm để soạn sản phẩm dự kiến…"
                note={refs.length ? `Khi in sẽ kèm: (đáp án/sản phẩm mẫu: ${refs.join(", ")})` : ""}
              />
            ) : step.san_pham || refs.length ? (
              <Labeled label="c) Sản phẩm" value={sp} />
            ) : null}
            {step.to_chuc_thuc_hien || step.san_pham || editable ? (
              <>
                <p className="gv-p" style={{ margin: 0 }}><b>d) Tổ chức thực hiện:</b></p>
                <table className="gv-table">
                  <thead>
                    <tr>
                      <th>Hoạt động của giáo viên và học sinh</th>
                      <th>Dự kiến sản phẩm</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      {/* editable: d) sửa RTE TỰ DO tại chỗ (quyết định 02/07 — bỏ modal 4 bước) */}
                      <td className={!editable && !isRichText(step.to_chuc_thuc_hien) ? "gv-pre" : undefined}>
                        {editable ? (
                          <RichTextCell
                            value={step.to_chuc_thuc_hien || ""}
                            onChange={(v) => setProcField(idx, "to_chuc_thuc_hien", v)}
                            placeholder="Bấm để soạn tổ chức thực hiện (4 bước CV 5512)…"
                          />
                        ) : isRichText(step.to_chuc_thuc_hien) ? (
                          <RichHtml value={step.to_chuc_thuc_hien} />
                        ) : (
                          step.to_chuc_thuc_hien || ""
                        )}
                      </td>
                      <td className={isRichText(step.san_pham) ? undefined : "gv-pre"}>
                        {isRichText(step.san_pham)
                          ? <RichHtml value={step.san_pham} />
                          : step.san_pham || ""}
                      </td>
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
            <h2 className="gv-h1">
              IV. ĐỊNH HƯỚNG PHÂN HÓA{" "}
              {editable && onEditStructured ? <PencilBtn onClick={() => onEditStructured("differentiation")} /> : null}
            </h2>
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
              <h3 className="gv-h2">
                Câu hỏi kiểm tra nhanh{" "}
                {editable && onEditStructured ? <PencilBtn onClick={() => onEditStructured("quiz")} /> : null}
              </h3>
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
              <h3 className="gv-h2">
                Gợi ý slide{" "}
                {editable && onEditStructured ? <PencilBtn onClick={() => onEditStructured("slide_outline")} /> : null}
              </h3>
              <Bullets items={d.slide_outline} />
            </Sec>
          ) : null}
          {d.homework || editable ? (
            <Sec id="homework" flashKey={flashKey}>
              <h3 className="gv-h2">Bài tập về nhà</h3>
              <InlineText
                editable={editable}
                value={d.homework}
                onChange={(v) => onField?.("homework", v)}
                placeholder="Bấm để soạn bài tập về nhà…"
                className="gv-p gv-pre"
              />
            </Sec>
          ) : null}
        </>
      ) : null}

      {showSec.has("appendix") && appendix.length ? (
        <>
          <h2 className="gv-h1">
            PHỤ LỤC — HỌC LIỆU{" "}
            {editable ? null : <EditMark onEdit={onEditSection} step="generated" label="học liệu" />}
          </h2>
          {appendix.map((m, i) => (
            <div key={m.id || i} className="gv-step">
              <h3 className="gv-h2">
                Phụ lục {m.appendix_no || i + 1} — {m.title || ""}{" "}
                {editable && onEditMaterial ? <PencilBtn onClick={() => onEditMaterial(m)} /> : null}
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
        <h3 className="gv-h2">{m.title || ""}</h3>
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
      {blocks.length ? blocks : <p className="gv-p gv-muted">(Chưa có học liệu nào được tạo.)</p>}
    </div>
  );
}

// Tab "Bản học sinh / Bản giáo viên" chỉ xuất hiện TỪ bước Đồng bộ trở đi (lúc đó mới
// tạo phiếu phát tay). Bước Sinh học liệu (generated) và các bước khung chỉ có tab "Giáo án".
const MATERIAL_STAGES = new Set(["synced", "checked", "exported"]);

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
  // Tự scale trang A4 vừa khít bề rộng panel (thay zoom cố định) — cập nhật khi resize.
  const [zoom, setZoom] = useState(0.62);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return undefined;
    const PAGE_PX = 793.7; // 21cm @ 96dpi
    const recompute = () => {
      const cs = getComputedStyle(el);
      const avail = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      if (avail > 0) setZoom(Math.max(0.35, Math.min(1, avail / PAGE_PX)));
    };
    recompute();
    const ro = new ResizeObserver(recompute);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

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

      <div className="preview-scroll" ref={scrollRef}>
        <div className="gv-page" style={{ zoom }}>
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
