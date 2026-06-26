import Icon from "./Icon.jsx";

// Overlay "vui lòng chờ" hiện khi USER bấm qua bước tiếp theo (duyệt khung -> đề xuất,
// sinh học liệu, đồng bộ…). Chặn thao tác trong lúc AI/parser đang xử lý.
// Không hiển thị thời gian đã trôi — chỉ trấn an bằng hiệu ứng "đang chạy".
export default function StepWaiting({ label }) {
  const title = (label || "Đang xử lý").replace(/[….]+$/, "");

  return (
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

        <p className="step-wait-foot muted small">
          <Icon name="info" /> Thời gian tùy độ phức tạp của bài.
        </p>
      </div>
    </div>
  );
}
