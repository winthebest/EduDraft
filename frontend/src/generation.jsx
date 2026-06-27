import { createContext, useCallback, useContext, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

// Trạng thái "đang sinh bài" TOÀN CỤC: sống qua điều hướng (rời Editor không mất).
// gen = { projectId, label } | null. minimized = đã thu nhỏ overlay -> hiện pill.
const GenerationContext = createContext(null);

// Tiếng "ting" báo sinh xong — tạo bằng WebAudio (2 nốt đi lên), không cần file âm thanh.
// AudioContext được mở khoá nhờ thao tác bấm của user (lúc bắt đầu sinh) nên phát được.
let _audioCtx = null;
function playTing() {
  try {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    _audioCtx = _audioCtx || new AC();
    if (_audioCtx.state === "suspended") _audioCtx.resume();
    const ctx = _audioCtx;
    const t = ctx.currentTime;
    [880, 1320].forEach((freq, i) => {
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.type = "sine";
      o.frequency.value = freq;
      const start = t + i * 0.13;
      g.gain.setValueAtTime(0.0001, start);
      g.gain.exponentialRampToValueAtTime(0.22, start + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, start + 0.42);
      o.connect(g).connect(ctx.destination);
      o.start(start);
      o.stop(start + 0.45);
    });
  } catch {
    /* trình duyệt chặn audio -> bỏ qua, vẫn có badge ở chuông */
  }
}

export function GenerationProvider({ children }) {
  const [gen, setGen] = useState(null);
  const [minimized, setMinimized] = useState(false);
  // Thông báo "đã sinh xong" phía client (hiện ở chuông góc trên phải). doneUnread = số chưa xem.
  const [doneNotifs, setDoneNotifs] = useState([]);
  const [doneUnread, setDoneUnread] = useState(0);
  // Hàm huỷ (abort request) do instance KHỞI TẠO lần sinh đăng ký. Giữ ở đây để khi rời
  // Editor rồi quay lại (instance mới), nút Huỷ vẫn abort được fetch của instance cũ.
  const cancelRef = useRef(null);
  const seqRef = useRef(0);

  const startGen = useCallback((projectId, label, cancelFn) => {
    setGen({ projectId: String(projectId), label: label || "Đang sinh bài…" });
    setMinimized(false);
    cancelRef.current = typeof cancelFn === "function" ? cancelFn : null;
  }, []);

  // Chỉ xoá nếu đúng project đang chạy (tránh xoá nhầm khi đã bắt đầu bài khác).
  const endGen = useCallback((projectId) => {
    cancelRef.current = null;
    setGen((g) => (g && (!projectId || g.projectId === String(projectId)) ? null : g));
  }, []);

  const cancelGen = useCallback(() => {
    cancelRef.current?.();
  }, []);

  // Báo "đã sinh xong": đẩy 1 thông báo lên chuông + tăng badge + phát tiếng ting.
  const notifyDone = useCallback((projectId, label) => {
    seqRef.current += 1;
    const item = {
      id: `gen-${seqRef.current}`,
      projectId: String(projectId),
      label: label || "Đã sinh xong",
      time: new Date().toISOString(),
    };
    setDoneNotifs((list) => [item, ...list].slice(0, 20));
    setDoneUnread((n) => n + 1);
    playTing();
  }, []);

  const clearDoneUnread = useCallback(() => setDoneUnread(0), []);

  return (
    <GenerationContext.Provider
      value={{
        gen, minimized, setMinimized, startGen, endGen, cancelGen,
        doneNotifs, doneUnread, notifyDone, clearDoneUnread,
      }}
    >
      {children}
    </GenerationContext.Provider>
  );
}

export function useGeneration() {
  return (
    useContext(GenerationContext) || {
      gen: null,
      minimized: false,
      setMinimized: () => {},
      startGen: () => {},
      endGen: () => {},
      cancelGen: () => {},
      doneNotifs: [],
      doneUnread: 0,
      notifyDone: () => {},
      clearDoneUnread: () => {},
    }
  );
}

// Pill toàn cục: hiện khi đang sinh bài mà KHÔNG ở màn overlay đầy đủ (đã rời trang
// hoặc đã thu nhỏ). Bấm -> quay lại bài đang sinh + mở lại overlay.
export function GenerationPill() {
  const { gen, minimized, setMinimized } = useGeneration();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  if (!gen) return null;

  const onEditor = pathname === `/projects/${gen.projectId}`;
  if (onEditor && !minimized) return null; // overlay đầy đủ đang hiện -> khỏi cần pill

  const open = () => {
    setMinimized(false);
    if (!onEditor) navigate(`/projects/${gen.projectId}`);
  };

  return (
    <button type="button" className="gen-pill" onClick={open} title={gen.label || "Mở bài đang sinh"}>
      <span className="gen-pill-orb" aria-hidden="true" />
      <span className="gen-pill-label">Đang soạn bài…</span>
    </button>
  );
}
