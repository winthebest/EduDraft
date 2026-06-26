// Huy hiệu trạng thái hạn mức tháng (GĐ5). state: normal|warning|danger|exceeded.
export const QUOTA_STATE = {
  normal: { label: "Bình thường", cls: "approved" },
  warning: { label: "Cảnh báo", cls: "draft" },
  danger: { label: "Nguy cơ", cls: "exported" },
  exceeded: { label: "Đã vượt", cls: "exported" },
};

export default function QuotaBadge({ state = "normal", pct = 0 }) {
  const s = QUOTA_STATE[state] || QUOTA_STATE.normal;
  // Không có hạn mức nào được đặt (pct=0 & normal) -> hiển thị gọn "—".
  if (state === "normal" && !pct) return <span className="muted small">—</span>;
  return (
    <span className={`badge ${s.cls}`} title={`${pct}% hạn mức`}>
      {s.label} · {Math.round(pct)}%
    </span>
  );
}
