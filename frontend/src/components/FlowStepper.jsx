import Icon from "./Icon.jsx";

// 8 giai đoạn của flow tạo giáo án (khớp STAGE_ORDER ở backend). Hiển thị GV đang ở đâu,
// đã xong tới đâu; bấm bước ĐÃ QUA để quay lại xem/sửa (không nhảy tới bước chưa làm).
const STEPS = [
  { key: "info", label: "Thông tin" },
  { key: "skeleton", label: "Khung" },
  { key: "proposed", label: "Chọn học liệu" },
  { key: "generated", label: "Sinh học liệu" },
  { key: "synced", label: "Đồng bộ" },
  { key: "checked", label: "Kiểm tra & Xuất" },
];

// Bước backend "exported" gộp hiển thị chung mục cuối "checked" (Kiểm tra & Xuất) — như cách
// "configured" gộp về "proposed". Backend vẫn giữ 2 stage riêng.
const normKey = (s) => (s === "exported" ? "checked" : s || "info");

export default function FlowStepper({ stage, reached, exported, onJump }) {
  const cur = Math.max(0, STEPS.findIndex((s) => s.key === normKey(stage)));
  // Mốc xa nhất đã đạt (mặc định = bước hiện tại nếu không truyền). Cho phép quay lại XEM
  // bất kỳ bước nào đã đi qua — kể cả nhảy tiến tới bước đã đạt — mà không phải làm lại.
  const reachedIdx = Math.max(
    cur,
    STEPS.findIndex((s) => s.key === normKey(reached || stage)),
  );
  return (
    <ol className="stepper" aria-label="Tiến trình tạo giáo án">
      {STEPS.map((s, i) => {
        // Đã xuất file -> bước cuối "Kiểm tra & Xuất" chuyển tích xanh (done) để báo trọn
        // flow đã hoàn tất; nếu không nó luôn ở "active" (vì là bước cuối, không có bước sau).
        const isLast = i === STEPS.length - 1;
        const state =
          exported && isLast
            ? "done"
            : i === cur
              ? "active"
              : i <= reachedIdx
                ? "done"
                : "pending";
        // Bỏ qua bước "info" (màn tạo dự án, không có gì để xem trong editor).
        const clickable = i !== cur && i <= reachedIdx && i > 0 && onJump;
        return (
          <li key={s.key} className={`stepper-item ${state}${clickable ? " clickable" : ""}`}>
            <button
              type="button"
              className="stepper-btn"
              disabled={!clickable}
              onClick={clickable ? () => onJump(s.key) : undefined}
              title={clickable ? `Xem lại bước: ${s.label}` : s.label}
            >
              <span className="stepper-dot">
                {state === "done" ? <Icon name="check" /> : i + 1}
              </span>
              <span className="stepper-label">{s.label}</span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}
