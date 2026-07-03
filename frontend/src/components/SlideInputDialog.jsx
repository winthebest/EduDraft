import { useState } from "react";
import { createPortal } from "react-dom";
import Icon from "./Icon.jsx";

// Hộp thoại "Tạo slide bằng AI": sinh input dán-được (Markdown outline + Prompt) cho các AI
// tạo slide ngoài (Gamma/MagicSlides/Plus AI/SlidesAI).
// Luồng 1-chạm: bấm vào một app = tự sao chép đúng loại input của app đó + mở app trong tab mới.
export default function SlideInputDialog({ data, onClose, onRegenerate, regenerating }) {
  const [copied, setCopied] = useState(""); // key của khối/app vừa chép (cho trạng thái nút)
  const [note, setNote] = useState(""); // dòng báo "đã chép — dán vào …"

  const copy = async (text) => {
    try {
      await navigator.clipboard.writeText(text || "");
      return true;
    } catch {
      return false; // clipboard bị chặn -> user vẫn bôi đen copy tay được
    }
  };

  const copyBlock = async (text, which) => {
    if (await copy(text)) {
      setCopied(which);
      setTimeout(() => setCopied((c) => (c === which ? "" : c)), 1800);
    }
  };

  // Bấm app: mở app trước (giữ user-activation cho popup) rồi chép input đúng loại của app.
  const openApp = async (app) => {
    window.open(app.url, "_blank", "noopener,noreferrer");
    const wantsPrompt = app.input === "prompt";
    const text = wantsPrompt ? data.prompt : data.markdown;
    const ok = await copy(text);
    const kind = wantsPrompt ? "Prompt" : "Markdown";
    setNote(
      ok
        ? `Đã chép ${kind} — dán (Ctrl/⌘+V) vào ${app.name}.`
        : `Chưa chép tự động được — hãy sao chép ${kind} thủ công rồi dán vào ${app.name}.`,
    );
    setCopied(`app:${app.name}`);
    setTimeout(() => setCopied((c) => (c === `app:${app.name}` ? "" : c)), 1800);
  };

  return createPortal(
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal slide-input-modal"
        role="dialog"
        aria-modal="true"
        onClick={(e) => e.stopPropagation()}
      >
        <h3>
          <Icon name="sparkles" /> Tạo slide bằng AI
        </h3>
        <p className="muted small">
          Bấm một app bên dưới — nội dung sẽ <b>tự sao chép</b> và app <b>mở sẵn</b>, bạn chỉ cần
          dán (Ctrl/⌘+V) để có bộ slide đẹp.{" "}
          {onRegenerate && <>Nội dung dùng lại từ lần trước — bấm <b>Tạo lại bằng AI</b> nếu vừa sửa giáo án.</>}
        </p>

        {/* Luồng 1-chạm: chọn app = tự chép input đúng loại + mở app */}
        <div className="si-apps si-apps-primary">
          {(data.apps || []).map((a) => (
            <button
              key={a.name}
              type="button"
              className="si-app-btn"
              onClick={() => openApp(a)}
              title={`${a.mode} — bấm để chép & mở ${a.name}`}
            >
              <Icon name={copied === `app:${a.name}` ? "check" : "upload"} />
              <span className="si-app-name">{a.name}</span>
              <span className="muted small si-app-mode">{a.mode}</span>
            </button>
          ))}
        </div>
        {note && (
          <p className="banner small si-note" role="status">
            <Icon name="check" /> {note}
          </p>
        )}

        <details className="si-advanced">
          <summary className="muted small">Xem / sao chép thủ công nội dung</summary>

          {/* Markdown outline */}
          <div className="si-block">
            <div className="si-block-head">
              <span><Icon name="file" /> Markdown (Dán / Import — Gamma, MagicSlides, Plus AI)</span>
              <button type="button" className="btn small" onClick={() => copyBlock(data.markdown, "md")}>
                <Icon name={copied === "md" ? "check" : "clip"} /> {copied === "md" ? "Đã chép" : "Sao chép"}
              </button>
            </div>
            <textarea className="si-text" readOnly rows={10} value={data.markdown} />
          </div>

          {/* Prompt */}
          <div className="si-block">
            <div className="si-block-head">
              <span><Icon name="sparkles" /> Prompt (chế độ mô tả / Generate — SlidesAI)</span>
              <button type="button" className="btn small" onClick={() => copyBlock(data.prompt, "pr")}>
                <Icon name={copied === "pr" ? "check" : "clip"} /> {copied === "pr" ? "Đã chép" : "Sao chép"}
              </button>
            </div>
            <textarea className="si-text" readOnly rows={4} value={data.prompt} />
          </div>
        </details>

        <div className="modal-actions">
          {onRegenerate && (
            <button type="button" className="btn btn-ghost" onClick={onRegenerate} disabled={regenerating}>
              {regenerating ? <Icon name="clock" className="spin" /> : <Icon name="sparkles" />}{" "}
              {regenerating ? "Đang tạo lại…" : "Tạo lại bằng AI"}
            </button>
          )}
          <button type="button" className="btn" onClick={onClose}>Đóng</button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
