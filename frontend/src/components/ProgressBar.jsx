// Thanh tiến trình ngang dùng chung: phần hoàn thành màu cam, phần còn lại xám nhạt,
// hiển thị % ở bên phải. value tính theo phần trăm (0–100).
export default function ProgressBar({ value = 0, showLabel = true }) {
  const pct = Math.max(0, Math.min(100, Math.round(value)));
  return (
    <div className="pbar-wrap">
      <div
        className="pbar"
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <span className="pbar-fill" style={{ width: `${pct}%` }} />
      </div>
      {showLabel && <span className="pbar-pct">{pct}%</span>}
    </div>
  );
}
