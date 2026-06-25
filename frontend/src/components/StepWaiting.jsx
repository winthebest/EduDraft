import { useEffect, useState } from "react";
import Icon from "./Icon.jsx";

// Overlay "vui lòng chờ" hiện khi USER bấm qua bước tiếp theo (duyệt khung -> đề xuất,
// sinh học liệu, đồng bộ…). Chặn thao tác trong lúc AI/parser đang xử lý.
export default function StepWaiting({ label }) {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const t0 = Date.now();
    const id = setInterval(() => setElapsed(Math.floor((Date.now() - t0) / 1000)), 250);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="step-wait-overlay" role="alertdialog" aria-busy="true" aria-live="polite">
      <div className="step-wait-card">
        <span className="gen-spinner" aria-hidden="true" />
        <h3>{label || "Đang xử lý…"}</h3>
        <p className="muted">Vui lòng chờ trong giây lát — đã {elapsed}s. Đừng đóng trang.</p>
        <div className="step-wait-bar" aria-hidden="true">
          <span />
        </div>
        <p className="step-wait-foot muted small">
          <Icon name="info" /> AI đang làm việc, thời gian tùy độ phức tạp của bài.
        </p>
      </div>
    </div>
  );
}
