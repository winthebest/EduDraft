import { useEffect, useState } from "react";
import Icon from "./Icon.jsx";

// Tiến trình one-shot THẬT: backend (/generate/stream) phát sự kiện stage mỗi mốc pipeline
// (graph.py) -> hiện đúng bước thay vì đoán theo giờ. Mỗi giá trị stage = bước VỪA xong.
const STEPS = [
  { key: "retrieve", label: "Đọc & tra cứu nguồn SGK (RAG)" },
  { key: "core", label: "Sinh khung: mục tiêu · thiết bị · tiến trình" },
  { key: "extras", label: "Sinh học liệu & câu hỏi" },
  { key: "checklist", label: "Kiểm tra & hoàn thiện giáo án" },
];
const ORDER = STEPS.map((s) => s.key);

// stage: tên mốc vừa xong (retrieve|core|extras|checklist) | "regen" | null (chưa có).
// regenCount: số lần graph chỉnh lại theo checklist (>0 -> hiện nhắc).
export default function GenerateProgress({ stage = null, regenCount = 0 }) {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const t0 = Date.now();
    const id = setInterval(() => setElapsed(Math.floor((Date.now() - t0) / 1000)), 250);
    return () => clearInterval(id);
  }, []);

  const refining = stage === "regen";
  // Số bước đã hoàn tất = vị trí stage vừa xong + 1 (retrieve bị bỏ qua khi không có nguồn ->
  // sự kiện đầu là "core", index 1 -> vẫn coi 2 bước đầu xong, hợp lý vì retrieve không chạy).
  const idx = stage && ORDER.includes(stage) ? ORDER.indexOf(stage) : -1;
  const done = refining ? STEPS.length : idx + 1; // regen xảy ra sau checklist -> coi như đã đi hết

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
          // Bước cuối khi đang regen -> "active" (đang chỉnh) thay vì "done".
          const isRefiningLast = refining && i === STEPS.length - 1;
          const state = isRefiningLast
            ? "active"
            : i < done
              ? "done"
              : i === done
                ? "active"
                : "pending";
          return (
            <li key={s.key} className={`gen-step ${state}`}>
              <span className="gen-step-mark">
                {state === "done" ? (
                  <Icon name="check" />
                ) : state === "active" ? (
                  <span className="gen-dot" />
                ) : (
                  <span className="gen-dot dim" />
                )}
              </span>
              <span className="gen-step-label">
                {s.label}
                {isRefiningLast && regenCount > 0 ? ` — đang chỉnh lại (lần ${regenCount})` : ""}
              </span>
            </li>
          );
        })}
      </ol>

      <p className="gen-progress-foot muted small">
        <Icon name="info" /> Tiến trình cập nhật theo từng bước AI hoàn tất — bước đang chạy có
        thể chờ thêm khi LLM phản hồi chậm.
      </p>
    </div>
  );
}
