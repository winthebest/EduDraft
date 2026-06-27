import { useState } from "react";
import Icon from "./Icon.jsx";

// Overlay "vui lòng chờ" hiện khi USER bấm qua bước tiếp theo (duyệt khung -> đề xuất,
// sinh học liệu, đồng bộ…). Chặn thao tác trong lúc AI/parser đang xử lý.
//  - Nút "−" (thu nhỏ): ẩn overlay xuống 1 pill nhỏ, AI VẪN chạy nền, mở lại được.
//  - Nút "×" (huỷ): gọi onCancel -> abort request đang chạy, mở khoá UI.
export default function StepWaiting({ label, onCancel }) {
  const [min, setMin] = useState(false);
  const title = (label || "Đang xử lý").replace(/[….]+$/, "");

  // Thu nhỏ: 1 pill ở góc — AI vẫn chạy, không chặn màn hình.
  if (min) {
    return (
      <div className="step-wait-pill" role="status" aria-live="polite">
        <span className="step-wait-pill-orb" aria-hidden="true" />
        <span className="step-wait-pill-label">{title}…</span>
        <button
          type="button"
          className="step-wait-pill-btn"
          onClick={() => setMin(false)}
          title="Mở lại"
          aria-label="Mở lại"
        >
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor"
               strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M4 14v4h4M20 10V6h-4M4 18l5-5M20 6l-5 5" />
          </svg>
        </button>
        {onCancel && (
          <button
            type="button"
            className="step-wait-pill-btn danger"
            onClick={onCancel}
            title="Huỷ thao tác"
            aria-label="Huỷ"
          >
            <Icon name="x" />
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="step-wait-overlay" role="alertdialog" aria-busy="true" aria-live="polite">
      <div className="step-wait-card">
        <div className="step-wait-tools">
          <button
            type="button"
            className="step-wait-tool"
            onClick={() => setMin(true)}
            title="Thu nhỏ (AI vẫn chạy nền)"
            aria-label="Thu nhỏ"
          >
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor"
                 strokeWidth="2.4" strokeLinecap="round">
              <path d="M6 12h12" />
            </svg>
          </button>
          {onCancel && (
            <button
              type="button"
              className="step-wait-tool danger"
              onClick={onCancel}
              title="Huỷ thao tác"
              aria-label="Huỷ"
            >
              <Icon name="x" />
            </button>
          )}
        </div>

        <div className="aiwait-orb" aria-hidden="true">
          <span className="aiwait-ring" />
          <span className="aiwait-ring" />
          <span className="aiwait-core">
            <Icon name="sparkles" />
          </span>
        </div>

        <h3 className="aiwait-title">
          <span>{title}</span>
          <span className="aiwait-pen" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none">
              {/* cây bút đang "viết" — lắc nhẹ theo nhịp */}
              <path
                className="aiwait-pen-body"
                d="M4 20l1-4L16.5 4.5a2.1 2.1 0 0 1 3 3L8 19l-4 1Z"
                fill="#fbbf24"
                stroke="#b45309"
                strokeWidth="1.3"
                strokeLinejoin="round"
              />
              <path d="M14.5 6.5l3 3" stroke="#b45309" strokeWidth="1.3" strokeLinecap="round" />
              {/* tia lấp lánh nhỏ cạnh đầu bút */}
              <g className="aiwait-pen-spark" stroke="#f97316" strokeWidth="1.3" strokeLinecap="round">
                <path d="M20 13v2.4M18.8 14.2h2.4" />
              </g>
            </svg>
          </span>
        </h3>
        <p className="muted">AI đang soạn nội dung cho bạn — vui lòng đừng đóng trang.</p>
      </div>
    </div>
  );
}
