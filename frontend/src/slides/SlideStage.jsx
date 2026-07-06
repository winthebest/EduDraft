import { useEffect, useRef } from "react";
import { TEMPLATES, COVER_KEYS } from "./registry.js";
import { GROUP_DECOR } from "./renderStatic.js";

// Ô sửa tại chỗ: đặt nội dung 1 lần qua ref, KHÔNG setState mỗi phím (tránh nhảy con trỏ trong
// React). onInput ghi thẳng vào model (parent không re-render khi gõ); parent commit lúc blur.
function Editable({ value, editable, onInput, onCommit, tag = "div", className, style, placeholder }) {
  const ref = useRef(null);
  useEffect(() => {
    if (ref.current && ref.current.innerText !== (value || "")) ref.current.innerText = value || "";
  }, [value, editable]);
  const Tag = tag;
  return (
    <Tag
      ref={ref}
      className={className}
      style={style}
      data-ph={placeholder || ""}
      contentEditable={editable}
      suppressContentEditableWarning
      onInput={(e) => onInput(e.currentTarget.innerText)}
      onBlur={() => onCommit && onCommit()}
    />
  );
}

// Render 1 slide. Ở chế độ sửa: tiêu đề/bullet/đáp án… sửa tại chỗ; có nút thêm/xoá ý.
// Dùng chung cho khung soạn thảo và (read-only) chế độ trình chiếu.
export default function SlideStage({ slide, editable = false, showAnswers = false, onChange, onCommit }) {
  const t = TEMPLATES[slide.key] || {};
  const f = slide.fields;
  const cover = COVER_KEYS.has(slide.key);
  const isEmpty = !slide.filled && t.aiFill === false;
  const set = (k, v) => { f[k] = v; onChange && onChange(); };
  const commit = () => onCommit && onCommit();

  const bulletsBlock = (
    <>
      {f.bullets && f.bullets.length > 0 && (
        <ul>
          {f.bullets.map((b, i) => (
            <li key={i} className="ss-li">
              <Editable
                tag="span"
                className="ss-li-txt"
                editable={editable}
                value={b}
                onInput={(v) => { f.bullets[i] = v; onChange && onChange(); }}
                onCommit={commit}
              />
              {editable && (
                <button className="ss-li-del" title="Xoá ý" onClick={() => { f.bullets.splice(i, 1); commit(); }}>
                  ✕
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {editable && (
        <button className="ss-add-bullet" onClick={() => { (f.bullets ||= []).push("Ý mới"); commit(); }}>
          ＋ Thêm ý
        </button>
      )}
    </>
  );

  const group = t.group || "fixed";
  return (
    <div
      className={"ss-stage ss-g-" + group + (editable ? " ss-editing" : "") + (isEmpty ? " ss-scaffold" : "")}
      style={{ "--sl-decor": `url("${GROUP_DECOR[group]}")` }}
    >
      {isEmpty && <div className="ss-scaffold-tag">GV tự điền</div>}
      {cover ? (
        <div className="ss-cover">
          {(f.kicker || editable) && (
            <Editable tag="div" className="ss-kicker" editable={editable} value={f.kicker}
              onInput={(v) => set("kicker", v)} onCommit={commit} placeholder="Dòng phụ (môn · lớp)" />
          )}
          <Editable tag="h1" editable={editable} value={f.title} onInput={(v) => set("title", v)} onCommit={commit} />
          {(f.subtitle || editable) && (
            <Editable tag="div" className="ss-sub" editable={editable} value={f.subtitle}
              onInput={(v) => set("subtitle", v)} onCommit={commit} placeholder="Phụ đề" />
          )}
          {bulletsBlock}
        </div>
      ) : (
        <>
          <div className="ss-kicker">{t.name}</div>
          <Editable tag="h2" editable={editable} value={f.title} onInput={(v) => set("title", v)} onCommit={commit} />
          {(f.subtitle || editable) && (
            <Editable tag="div" className="ss-sub" editable={editable} value={f.subtitle}
              onInput={(v) => set("subtitle", v)} onCommit={commit} placeholder="Phụ đề (tuỳ chọn)" />
          )}
          {bulletsBlock}
          {(f.equation || editable) && (
            <Editable tag="div" className="ss-eq" editable={editable} value={f.equation}
              onInput={(v) => set("equation", v)} onCommit={commit} placeholder="Phương trình (tuỳ chọn)" />
          )}
          {f.answer && (
            <div className={"ss-answer" + (showAnswers ? "" : " ss-hide")}>
              <div className="ss-answer-lbl">Đáp án</div>
              <Editable tag="div" editable={editable} value={f.answer} style={{ whiteSpace: "pre-line" }}
                onInput={(v) => set("answer", v)} onCommit={commit} />
            </div>
          )}
          {(f.visual || editable) && (
            <Editable tag="div" className="ss-visual" editable={editable} value={f.visual}
              onInput={(v) => set("visual", v)} onCommit={commit} placeholder="Gợi ý hình/học liệu (tuỳ chọn)" />
          )}
        </>
      )}
    </div>
  );
}
