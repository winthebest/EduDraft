import { useEffect, useRef, useState } from "react";
import { EditorContent, useEditor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import { Color, TextStyle } from "@tiptap/extension-text-style";
import Highlight from "@tiptap/extension-highlight";
import Subscript from "@tiptap/extension-subscript";
import Superscript from "@tiptap/extension-superscript";
import { escapeHtml, isRichText, plainToHtml, sanitizeRich } from "../richtext.js";

// Ô soạn thảo RICH TEXT cho Editor (Bước 6) — thay textarea ở các ô văn bản lớn.
//
// - Mount-on-focus: bình thường chỉ render HTML tĩnh (nhẹ, hàng chục ô không sao);
//   bấm vào mới dựng Tiptap. Blur ra ngoài khung -> đóng editor + trả kết quả.
// - Toolbar KHÓA theo chuẩn 5512: đậm/nghiêng/gạch chân/gạch ngang, màu chữ, tô nền,
//   x₂/x², danh sách, link. KHÔNG font/cỡ chữ/canh lề/bảng — trình bày do export quyết.
// - Giá trị: text thuần (draft cũ / LLM sinh) giữ nguyên cho tới khi GV sửa trong ô;
//   sau đó giá trị thành HTML subset (backend sanitize lại lần nữa khi lưu).

// Bảng màu CỐ ĐỊNH — hex vào thẳng span style="color:#..." (export map đúng màu).
const COLORS = [
  { hex: "", label: "Mặc định" },
  { hex: "#dc2626", label: "Đỏ" },
  { hex: "#ea580c", label: "Cam" },
  { hex: "#ca8a04", label: "Vàng đậm" },
  { hex: "#16a34a", label: "Xanh lá" },
  { hex: "#2563eb", label: "Xanh dương" },
  { hex: "#7c3aed", label: "Tím" },
];

function ToolBtn({ active, title, onClick, children, disabled }) {
  return (
    <button
      type="button"
      className={"rtc-btn" + (active ? " active" : "")}
      title={title}
      disabled={disabled}
      // preventDefault để KHÔNG cướp focus khỏi editor (giữ selection, không gây blur).
      onMouseDown={(e) => e.preventDefault()}
      onClick={onClick}
    >
      {children}
    </button>
  );
}

function RichTextEditorInner({ initialValue, placeholder, onDone, onLive }) {
  const wrapRef = useRef(null);
  const [colorOpen, setColorOpen] = useState(false);
  const [linkOpen, setLinkOpen] = useState(false);
  const [linkUrl, setLinkUrl] = useState("");

  // Cập nhật SONG SONG (live) ra ngoài NGAY khi đang gõ -> bản xem trước không phải đợi
  // Esc/blur mới cập nhật. Dùng ref cho callback (tránh closure cũ) + debounce nhẹ để
  // không đẩy state (và re-render preview) trên từng phím.
  const onLiveRef = useRef(onLive);
  onLiveRef.current = onLive;
  const liveTimer = useRef(null);

  const initialHtml = isRichText(initialValue)
    ? sanitizeRich(initialValue)
    : plainToHtml(initialValue ?? "");

  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        // Khóa subset 5512: không heading/code/blockquote/hr.
        heading: false,
        code: false,
        codeBlock: false,
        blockquote: false,
        horizontalRule: false,
        link: { openOnClick: false, autolink: true, defaultProtocol: "https" },
      }),
      TextStyle,
      Color,
      Highlight, // mặc định 1 màu -> <mark> (export tô vàng)
      Subscript,
      Superscript,
    ],
    content: initialHtml,
    autofocus: "end",
    // Editor nhỏ, cần isActive cập nhật theo con trỏ -> cho phép re-render mỗi transaction.
    shouldRerenderOnTransaction: true,
    onUpdate: ({ editor: ed }) => {
      if (!onLiveRef.current) return;
      if (liveTimer.current) clearTimeout(liveTimer.current);
      liveTimer.current = setTimeout(() => {
        onLiveRef.current?.(ed.isEmpty ? "" : sanitizeRich(ed.getHTML()));
      }, 150);
    },
  });

  // Dọn timer live khi tháo editor (blur/đóng) để không đẩy state sau khi đã unmount.
  useEffect(() => () => { if (liveTimer.current) clearTimeout(liveTimer.current); }, []);

  function commit() {
    if (!editor) return;
    if (liveTimer.current) clearTimeout(liveTimer.current); // huỷ live đang chờ -> commit chốt giá trị
    const html = editor.isEmpty ? "" : sanitizeRich(editor.getHTML());
    // Không đổi gì -> giữ NGUYÊN giá trị cũ (text thuần không bị ép thành HTML).
    onDone(html === initialHtml ? initialValue ?? "" : html);
  }

  function onBlur(e) {
    // Focus vẫn trong khung (toolbar/ô link) -> chưa đóng.
    if (wrapRef.current && e.relatedTarget && wrapRef.current.contains(e.relatedTarget)) return;
    commit();
  }

  function applyLink() {
    const url = linkUrl.trim();
    if (!editor) return;
    if (url) {
      const href = /^(https?:\/\/|mailto:)/i.test(url) ? url : `https://${url}`;
      editor.chain().focus().extendMarkRange("link").setLink({ href }).run();
    }
    setLinkOpen(false);
    setLinkUrl("");
  }

  if (!editor) return null;

  return (
    <div
      className="rtc-editor"
      ref={wrapRef}
      onBlur={onBlur}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          e.preventDefault();
          commit();
        }
      }}
    >
      <div className="rtc-toolbar" role="toolbar" aria-label="Định dạng văn bản">
        <ToolBtn title="Đậm (Ctrl+B)" active={editor.isActive("bold")} onClick={() => editor.chain().focus().toggleBold().run()}>
          <b>B</b>
        </ToolBtn>
        <ToolBtn title="Nghiêng (Ctrl+I)" active={editor.isActive("italic")} onClick={() => editor.chain().focus().toggleItalic().run()}>
          <i>I</i>
        </ToolBtn>
        <ToolBtn title="Gạch chân (Ctrl+U)" active={editor.isActive("underline")} onClick={() => editor.chain().focus().toggleUnderline().run()}>
          <u>U</u>
        </ToolBtn>
        <ToolBtn title="Gạch ngang" active={editor.isActive("strike")} onClick={() => editor.chain().focus().toggleStrike().run()}>
          <s>S</s>
        </ToolBtn>
        <span className="rtc-sep" />
        <span className="rtc-pop-wrap">
          <ToolBtn title="Màu chữ" active={editor.isActive("textStyle")} onClick={() => { setColorOpen((v) => !v); setLinkOpen(false); }}>
            <span className="rtc-color-ic">A</span>
          </ToolBtn>
          {colorOpen && (
            <span className="rtc-pop" onMouseDown={(e) => e.preventDefault()}>
              {COLORS.map((c) => (
                <button
                  type="button"
                  key={c.label}
                  className="rtc-swatch"
                  title={c.label}
                  style={c.hex ? { background: c.hex } : undefined}
                  onClick={() => {
                    const chain = editor.chain().focus();
                    (c.hex ? chain.setColor(c.hex) : chain.unsetColor()).run();
                    setColorOpen(false);
                  }}
                >
                  {c.hex ? "" : "✕"}
                </button>
              ))}
            </span>
          )}
        </span>
        <ToolBtn title="Tô nền (đánh dấu)" active={editor.isActive("highlight")} onClick={() => editor.chain().focus().toggleHighlight().run()}>
          <span className="rtc-hl">ab</span>
        </ToolBtn>
        <span className="rtc-sep" />
        <ToolBtn title="Chỉ số dưới (H₂O)" active={editor.isActive("subscript")} onClick={() => editor.chain().focus().toggleSubscript().run()}>
          x<sub>2</sub>
        </ToolBtn>
        <ToolBtn title="Chỉ số trên (x²)" active={editor.isActive("superscript")} onClick={() => editor.chain().focus().toggleSuperscript().run()}>
          x<sup>2</sup>
        </ToolBtn>
        <span className="rtc-sep" />
        <ToolBtn title="Danh sách chấm" active={editor.isActive("bulletList")} onClick={() => editor.chain().focus().toggleBulletList().run()}>
          ≔
        </ToolBtn>
        <ToolBtn title="Danh sách số" active={editor.isActive("orderedList")} onClick={() => editor.chain().focus().toggleOrderedList().run()}>
          1.
        </ToolBtn>
        <span className="rtc-sep" />
        <span className="rtc-pop-wrap">
          <ToolBtn
            title="Gắn link"
            active={editor.isActive("link")}
            onClick={() => {
              if (editor.isActive("link")) {
                editor.chain().focus().unsetLink().run();
                return;
              }
              setLinkOpen((v) => !v);
              setColorOpen(false);
              setLinkUrl("");
            }}
          >
            ⛓
          </ToolBtn>
          {linkOpen && (
            <span className="rtc-pop rtc-pop-link">
              <input
                autoFocus
                type="url"
                value={linkUrl}
                placeholder="https://…"
                onChange={(e) => setLinkUrl(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    applyLink();
                  }
                }}
              />
              <button type="button" className="rtc-btn" onMouseDown={(e) => e.preventDefault()} onClick={applyLink}>
                Gắn
              </button>
            </span>
          )}
        </span>
        <ToolBtn title="Xóa định dạng" onClick={() => editor.chain().focus().unsetAllMarks().clearNodes().run()}>
          ⌫
        </ToolBtn>
        <span className="rtc-toolbar-hint">Esc / bấm ra ngoài để xong</span>
      </div>
      <EditorContent editor={editor} placeholder={placeholder} />
    </div>
  );
}

export default function RichTextCell({
  value,
  onChange,
  placeholder = "Bấm để soạn nội dung…",
  live = false, // true -> đẩy giá trị ra ngoài NGAY khi gõ (cho bản xem trước cập nhật song song)
}) {
  const [editing, setEditing] = useState(false);

  if (editing) {
    return (
      <RichTextEditorInner
        initialValue={value}
        placeholder={placeholder}
        onLive={live ? onChange : undefined}
        onDone={(next) => {
          setEditing(false);
          if (next !== (value ?? "")) onChange(next);
        }}
      />
    );
  }

  const hasContent = value != null && String(value).trim() !== "";
  const html = hasContent
    ? isRichText(value)
      ? sanitizeRich(value)
      : plainToHtml(value)
    : `<p class="rtc-ph">${escapeHtml(placeholder)}</p>`;
  return (
    <div
      className={"rtc-view" + (hasContent ? "" : " rtc-empty")}
      role="button"
      tabIndex={0}
      title="Bấm để chỉnh sửa"
      onClick={() => setEditing(true)}
      onFocus={() => setEditing(true)}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
