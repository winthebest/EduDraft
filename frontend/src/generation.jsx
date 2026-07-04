import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

// Trạng thái "đang sinh bài" TOÀN CỤC: sống qua điều hướng (rời Editor không mất).
// gen = { projectId, label } | null. minimized = đã thu nhỏ overlay -> hiện pill.
const GenerationContext = createContext(null);

// Khoá "đang sinh bài" được LƯU vào localStorage để sống qua RELOAD và chia sẻ GIỮA CÁC TAB.
// Vì sao: state React chỉ nằm trong bộ nhớ 1 tab -> reload/tab khác là mất khoá, người dùng
// tưởng không có gì đang chạy nên tạo bài thứ 2. Trên Render free (1 worker) 2 lần sinh nặng
// song song dễ gây 502/OOM. Marker có mốc thời gian + TTL để tự hết hạn nếu tab chủ bị đóng
// giữa chừng (không kịp gọi endGen) -> tránh khoá kẹt vĩnh viễn.
const GEN_LS_KEY = "c2.gen.active";
const GEN_TTL_MS = 3 * 60 * 1000; // 3 phút — dài hơn 1 lần sinh (LLM ~40s + xếp hàng tối đa 90s)

function readGenMarker() {
  try {
    const raw = localStorage.getItem(GEN_LS_KEY);
    if (!raw) return null;
    const m = JSON.parse(raw);
    if (!m || !m.projectId || !m.ts || Date.now() - m.ts > GEN_TTL_MS) {
      localStorage.removeItem(GEN_LS_KEY);
      return null;
    }
    return { projectId: String(m.projectId), label: m.label || "Đang tạo bài…" };
  } catch {
    return null;
  }
}

function writeGenMarker(projectId, label) {
  try {
    localStorage.setItem(
      GEN_LS_KEY,
      JSON.stringify({ projectId: String(projectId), label: label || "", ts: Date.now() }),
    );
  } catch {
    /* localStorage đầy / bị chặn -> vẫn chạy được, chỉ mất khoá qua-tab */
  }
}

function clearGenMarker(projectId) {
  try {
    if (!projectId) {
      localStorage.removeItem(GEN_LS_KEY);
      return;
    }
    const cur = readGenMarker();
    // Chỉ xoá nếu đúng bài đang giữ khoá (tránh xoá nhầm khoá của lần sinh khác).
    if (!cur || cur.projectId === String(projectId)) localStorage.removeItem(GEN_LS_KEY);
  } catch {
    /* bỏ qua */
  }
}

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
  // Khởi tạo từ marker đã lưu -> reload lúc đang sinh vẫn thấy "đang soạn bài" + giữ khoá.
  const [gen, setGen] = useState(() => readGenMarker());
  const [minimized, setMinimized] = useState(false);
  // Thông báo "đã sinh xong" phía client (hiện ở chuông góc trên phải). doneUnread = số chưa xem.
  const [doneNotifs, setDoneNotifs] = useState([]);
  const [doneUnread, setDoneUnread] = useState(0);
  // Hàm huỷ (abort request) do instance KHỞI TẠO lần sinh đăng ký. Giữ ở đây để khi rời
  // Editor rồi quay lại (instance mới), nút Huỷ vẫn abort được fetch của instance cũ.
  const cancelRef = useRef(null);
  const seqRef = useRef(0);

  const startGen = useCallback((projectId, label, cancelFn) => {
    const lbl = label || "Đang tạo bài…";
    setGen({ projectId: String(projectId), label: lbl });
    setMinimized(false);
    cancelRef.current = typeof cancelFn === "function" ? cancelFn : null;
    writeGenMarker(projectId, lbl); // lưu khoá -> sống qua reload / các tab khác
  }, []);

  // Chỉ xoá nếu đúng project đang chạy (tránh xoá nhầm khi đã bắt đầu bài khác).
  const endGen = useCallback((projectId) => {
    cancelRef.current = null;
    setGen((g) => (g && (!projectId || g.projectId === String(projectId)) ? null : g));
    clearGenMarker(projectId);
  }, []);

  // Đồng bộ khoá GIỮA CÁC TAB + tự hết hạn theo TTL: nghe sự kiện 'storage' (tab khác đổi
  // marker) và soát định kỳ để nhả khoá khi marker cũ/đã xoá. Không đụng tới lần sinh mà
  // CHÍNH tab này đang chạy (cancelRef còn) — nó tự gọi endGen khi xong.
  useEffect(() => {
    const sync = () => {
      const marker = readGenMarker();
      setGen((g) => {
        if (cancelRef.current) return g; // tab này đang chủ động sinh -> giữ nguyên
        if (!marker) return g ? null : g;
        if (g && g.projectId === marker.projectId && g.label === marker.label) return g;
        return marker;
      });
    };
    const onStorage = (e) => {
      if (!e || e.key === GEN_LS_KEY || e.key === null) sync();
    };
    window.addEventListener("storage", onStorage);
    const iv = setInterval(sync, 15000); // soát TTL/marker mỗi 15s
    return () => {
      window.removeEventListener("storage", onStorage);
      clearInterval(iv);
    };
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
      label: label || "Đã tạo xong",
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
    <button type="button" className="gen-pill" onClick={open} title={gen.label || "Mở bài đang tạo"}>
      <span className="gen-pill-orb" aria-hidden="true" />
      <span className="gen-pill-label">Đang soạn bài…</span>
    </button>
  );
}
