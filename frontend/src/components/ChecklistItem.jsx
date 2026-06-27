import Icon from "./Icon.jsx";

// 1 dòng trong DANH SÁCH KIỂM TRA.
//  - bấm cả dòng -> chọn (active: nền xanh nhạt + viền trái cam);
//  - bấm vào ô tròn trạng thái -> đánh dấu hoàn thành/chưa (check xanh lá ↔ vòng tròn xám);
//  - chevron phải gợi ý đi tới mục.
export default function ChecklistItem({ label, done, active, onSelect, onToggle }) {
  return (
    <li className={`cli${active ? " active" : ""}${done ? " done" : ""}`}>
      <div
        className="cli-row"
        role="button"
        tabIndex={0}
        aria-pressed={active}
        onClick={onSelect}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            onSelect();
          }
        }}
      >
        {onToggle ? (
          <button
            type="button"
            className={`cli-status${done ? " done" : ""}`}
            aria-pressed={done}
            title={done ? "Bỏ đánh dấu hoàn thành" : "Đánh dấu hoàn thành"}
            onClick={(e) => {
              e.stopPropagation();
              onToggle();
            }}
          >
            {done && <Icon name="check" />}
          </button>
        ) : (
          <span className={`cli-status${done ? " done" : ""}`} aria-hidden="true">
            {done && <Icon name="check" />}
          </span>
        )}
        <span className="cli-label">{label}</span>
        <Icon name="chevronRight" className="cli-chevron" />
      </div>
    </li>
  );
}
