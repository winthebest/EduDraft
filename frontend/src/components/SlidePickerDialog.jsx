import { createPortal } from "react-dom";
import Icon from "./Icon.jsx";

// Hộp thoại chọn 1 bài học để tạo slide (dùng cho nút "Tạo slide" ở Dashboard — nơi chưa có
// bài cụ thể). Chọn xong -> gọi onPick(project) để sinh input slide.
export default function SlidePickerDialog({ projects, onPick, busyId, error, onClose }) {
  return createPortal(
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal slide-picker-modal"
        role="dialog"
        aria-modal="true"
        onClick={(e) => e.stopPropagation()}
      >
        <h3>
          <Icon name="sparkles" /> Tạo slide từ bài học
        </h3>
        <p className="muted small">Chọn một bài học đã soạn để tạo slide bài giảng.</p>

        {error && (
          <p className="banner warn-banner small" role="alert">
            <Icon name="warning" /> {error}
          </p>
        )}

        <div className="slide-picker-list">
          {projects.length === 0 ? (
            <p className="muted small">Chưa có bài học nào. Hãy tạo bài học trước.</p>
          ) : (
            projects.map((p) => (
              <button
                key={p.id}
                type="button"
                className="slide-picker-row"
                disabled={Boolean(busyId)}
                onClick={() => onPick(p)}
              >
                <span className="slide-picker-name">{p.title}</span>
                <span className="muted small">Lớp {p.grade_level}</span>
                {busyId === p.id ? (
                  <Icon name="clock" className="spin" />
                ) : (
                  <Icon name="chevronRight" />
                )}
              </button>
            ))
          )}
        </div>

        <div className="modal-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Đóng
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
