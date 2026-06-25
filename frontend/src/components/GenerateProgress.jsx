import { useEffect, useState } from "react";
import Icon from "./Icon.jsx";

// Các bước theo đúng thứ tự pipeline one-shot (graph.py): retrieve -> core ->
// extras -> checklist. One-shot là 1 request không streaming nên tiến trình là
// DỰ KIẾN theo thời gian, bước cuối giữ nguyên tới khi có kết quả.
const STEPS = [
  { label: "Đọc & tra cứu nguồn SGK (RAG)", at: 0 },
  { label: "Sinh khung: mục tiêu · thiết bị · tiến trình", at: 6 },
  { label: "Sinh học liệu & câu hỏi", at: 18 },
  { label: "Kiểm tra & hoàn thiện giáo án", at: 32 },
];

export default function GenerateProgress() {
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const t0 = Date.now();
    const id = setInterval(() => setElapsed(Math.floor((Date.now() - t0) / 1000)), 250);
    return () => clearInterval(id);
  }, []);

  // Bước hiện tại = bước cuối có mốc thời gian <= elapsed.
  let current = 0;
  for (let i = 0; i < STEPS.length; i++) if (elapsed >= STEPS[i].at) current = i;

  return (
    <div className="gen-progress card">
      <div className="gen-progress-head">
        <span className="gen-spinner" aria-hidden="true" />
        <div>
          <h3>AI đang sinh giáo án…</h3>
          <p className="muted">
            Đã chờ {elapsed}s · thường mất 20–60s. Bạn không cần thao tác gì, đừng đóng trang.
          </p>
        </div>
      </div>

      <ol className="gen-steps">
        {STEPS.map((s, i) => {
          const state = i < current ? "done" : i === current ? "active" : "pending";
          return (
            <li key={s.label} className={`gen-step ${state}`}>
              <span className="gen-step-mark">
                {state === "done" ? (
                  <Icon name="check" />
                ) : state === "active" ? (
                  <span className="gen-dot" />
                ) : (
                  <span className="gen-dot dim" />
                )}
              </span>
              <span className="gen-step-label">{s.label}</span>
            </li>
          );
        })}
      </ol>

      <p className="gen-progress-foot muted small">
        <Icon name="info" /> Tiến trình là ước lượng theo thời gian — bước cuối có thể chờ
        thêm khi LLM phản hồi chậm.
      </p>
    </div>
  );
}
