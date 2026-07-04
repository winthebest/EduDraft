// Progressive onboarding: coach-mark 1 lần / bước. Lần đầu vào mỗi giai đoạn flow sẽ
// highlight các ô/nút quan trọng kèm chú thích; đã xem thì KHÔNG lặp lại (nhớ ở localStorage).
// Có nút "?" để xem lại bất cứ lúc nào. Dùng driver.js cho phần spotlight/định vị.
import { driver } from "driver.js";
import "driver.js/dist/driver.css";

// Đổi version khi sửa UI lớn -> reset state cũ, người dùng thấy lại hướng dẫn từ đầu.
// v3: hướng dẫn BẬT MẶC ĐỊNH (bỏ bước hỏi welcome) + viết lại nội dung.
const KEY = "c2.onboarding.v3";

function read() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || { seen: {} };
  } catch {
    return { seen: {} };
  }
}
function write(state) {
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    /* localStorage có thể bị chặn -> bỏ qua, tour vẫn chạy theo phiên */
  }
}
export function hasSeenTour(stage) {
  return Boolean(read().seen[stage]);
}
function markSeen(stage) {
  const s = read();
  s.seen[stage] = true;
  write(s);
}
// Nhớ theo TỪNG MỤC (vd "stepper", "preview") để đã giới thiệu rồi thì bước sau không lặp lại.
export function hasSeenStep(id) {
  const s = read();
  return Boolean(s.seenSteps && s.seenSteps[id]);
}
function markStepSeen(id) {
  const s = read();
  s.seenSteps = s.seenSteps || {};
  s.seenSteps[id] = true;
  write(s);
}
// USER bấm "Bỏ hướng dẫn" -> tắt hẳn auto-tour (vẫn xem lại được qua nút "Hướng dẫn").
export function isSkipAll() {
  return Boolean(read().skipAll);
}
export function setSkipAll(v) {
  const s = read();
  s.skipAll = v;
  write(s);
}
// Đã hỏi "có muốn nhận hướng dẫn?" chưa — chỉ hỏi 1 lần sau khi nhập thông tin xong.
export function hasWelcomed() {
  return Boolean(read().welcomed);
}
export function setWelcomed() {
  const s = read();
  s.welcomed = true;
  write(s);
}
export function resetOnboarding() {
  write({ seen: {}, seenSteps: {}, skipAll: false, welcomed: false });
}

// Bước dùng lại nhiều nơi (nhắm theo class/attr có sẵn trong UI). Có `id` -> chỉ giới thiệu
// MỘT LẦN trong cả flow; bước sau đã thấy rồi thì tự bỏ qua.
const STEP_STEPPER = {
  id: "stepper",
  element: ".stepper",
  popover: {
    title: "Thanh tiến trình",
    description:
      "Cho biết bạn đang ở bước nào và đã đi tới đâu. Bấm vào bước đã xong (có dấu ✓) để quay lại xem hoặc sửa — nội dung giữ nguyên, không phải làm lại.",
  },
};
const STEP_PREVIEW = {
  id: "preview",
  element: ".preview-toggle",
  popover: {
    title: "Xem trước bản in",
    description:
      "Bật để xem giáo án khi in ra (đúng khổ A4). Bản xem tự cập nhật ngay theo từng chỉnh sửa của bạn.",
  },
};
const STEP_PRIMARY = (title, description) => ({
  element: '[data-tour="primary-action"]',
  popover: { title, description },
});

// Tour theo từng giai đoạn. Nhắm phần lớn vào class có sẵn để ít phải sửa markup.
const TOURS = {
  skeleton: [
    STEP_STEPPER,
    {
      element: ".editor-main",
      popover: {
        title: "Khung giáo án (bước 2)",
        description:
          "Đây là phần KHUNG sườn: mục tiêu, thiết bị và tiến trình các hoạt động — mỗi dòng một ý. Soát cho đúng trọng tâm bài; học liệu chi tiết (phiếu, quiz, video) sẽ thêm ở các bước sau.",
      },
    },
    STEP_PRIMARY(
      "Bấm “Duyệt khung”",
      "Rà khung xong thì bấm nút này. AI sẽ dựa trên khung để đề xuất học liệu phù hợp cho từng hoạt động.",
    ),
    STEP_PREVIEW,
  ],
  proposed: [
    {
      element: ".proposal-list",
      popover: {
        title: "Chọn học liệu (bước 3)",
        description:
          "AI gợi ý LOẠI học liệu cho mỗi hoạt động — chưa tạo nội dung. Tích chọn những thứ bạn muốn dùng; bỏ tích cái không cần.",
      },
    },
    STEP_PRIMARY(
      "Bấm “Tạo học liệu”",
      "Chọn xong bấm đây để AI tạo nội dung. Cần tinh chỉnh (số câu hỏi, số nhiệm vụ…) thì chỉnh ngay dưới mỗi mục trước khi bấm.",
    ),
  ],
  generated: [
    {
      element: ".editor-main",
      popover: {
        title: "Duyệt học liệu (bước 4)",
        description:
          "AI đã tạo nội dung. Xem qua bản Học sinh / bản Giáo viên, bấm “Sửa” để chỉnh tay chỗ chưa ưng, rồi tích “Duyệt” cho từng mục.",
      },
    },
    STEP_PRIMARY(
      "Bấm “Đồng bộ vào giáo án”",
      "Duyệt xong, bấm đây để ghép các học liệu vào mục II, mục III và phụ lục của giáo án.",
    ),
  ],
  synced: [
    STEP_STEPPER,
    {
      element: ".editor-main",
      popover: {
        title: "Soạn & rà chi tiết (bước 5)",
        description:
          "Toàn bộ giáo án đã ghép lại. Đọc soát từng mục; bấm “Sửa” để chỉnh trực tiếp, hoặc “Tạo lại” ở từng cột để AI viết lại đúng phần đó.",
      },
    },
    {
      element: ".xp-panel",
      popover: {
        title: "Xuất & chia sẻ",
        description:
          "Tải Word / PDF, sao chép liên kết chia sẻ, hoặc xuất trọn bộ (ZIP) ngay trong khung này.",
      },
    },
    STEP_PREVIEW,
  ],
  checked: [
    STEP_STEPPER,
    {
      element: ".editor-main",
      popover: {
        title: "Kiểm tra & Xuất (bước 6)",
        description:
          "Bạn đã có thể xuất file sau khi đồng bộ. Chạy rà soát nhanh để AI nhắc các chỗ nên xem lại như cấu trúc CV 5512, đáp án, phương trình và an toàn.",
      },
    },
    STEP_PRIMARY(
      "Rà soát & Xuất",
      "Tải Word / PDF hoặc xuất trọn bộ (ZIP) ở khung bên phải. “Đánh dấu đã rà soát” chỉ dùng để chốt trạng thái bản này.",
    ),
  ],
};

// Đang có 1 tour chạy -> không mở chồng (effect có thể bắn lại khi state đổi).
let tourActive = false;
// Giữ tham chiếu driver đang chạy để dọn khi rời trang (driver gắn vào <body>, không theo
// vòng đời React). Không dọn -> tourActive kẹt true -> mọi hướng dẫn sau bị chặn.
let activeDriver = null;
let skipSeenOnDestroy = false;

// Dừng tour đang chạy (gọi khi Editor unmount / đổi trang). KHÔNG đánh dấu "đã xem" để lần
// sau quay lại bước đó vẫn hiện hướng dẫn. An toàn khi không có tour nào (tự reset cờ).
export function stopTour() {
  if (activeDriver) {
    skipSeenOnDestroy = true;
    try {
      activeDriver.destroy();
    } catch {
      /* ignore */
    }
  }
  tourActive = false;
  activeDriver = null;
}

// Chạy tour cho 1 stage. force=true để xem lại (bỏ mọi bộ nhớ/skip). Lọc bỏ:
//  - bước có element không tồn tại trên DOM (vd preview đang mở -> nút sidebar biến mất);
//  - mục đã giới thiệu rồi (có id & đã thấy) -> KHÔNG lặp lại ở bước sau.
export function runTour(stage, { force = false, onSkipAll } = {}) {
  if (tourActive) return;
  if (!force && (isSkipAll() || hasSeenTour(stage))) return;

  // Lọc bước đã giới thiệu (theo id) trước. Hết bước MỚI -> đánh dấu đã xem & dừng hẳn.
  const candidates = (TOURS[stage] || []).filter(
    (s) => force || !s.id || !hasSeenStep(s.id),
  );
  if (candidates.length === 0) {
    if (!force) markSeen(stage);
    return;
  }
  // Chỉ giữ bước có element đã render. Nếu CHƯA element nào sẵn sàng (DOM của bước tải bất
  // đồng bộ chưa kịp render: chọn/sinh học liệu, đồng bộ) thì KHÔNG đánh dấu đã xem -> để
  // effect gọi lại khi UI sẵn sàng. Tránh lỗi "vào step lần đầu chưa thấy hướng dẫn".
  const shown = candidates.filter(
    (s) => !s.element || document.querySelector(s.element),
  );
  if (shown.length === 0) return;

  tourActive = true;
  let d;
  d = driver({
    showProgress: shown.length > 1,
    allowClose: true,
    overlayOpacity: 0.55,
    popoverClass: "c2-coach",
    nextBtnText: "Tiếp →",
    prevBtnText: "← Quay lại",
    doneBtnText: "Đã hiểu",
    progressText: "{{current}}/{{total}}",
    steps: shown.map((s) => ({ element: s.element, popover: s.popover })),
    // Chèn nút "Bỏ hướng dẫn" (góc trái footer) để USER không cần thì tắt hẳn.
    onPopoverRender: (popover) => {
      const footer = popover.wrapper.querySelector(".driver-popover-footer");
      if (!footer || footer.querySelector(".driver-skip-btn")) return;
      const skip = document.createElement("button");
      skip.type = "button";
      skip.className = "driver-skip-btn";
      skip.textContent = "Bỏ hướng dẫn";
      skip.addEventListener("click", () => {
        setSkipAll(true);
        // Báo cho React (Editor) ẩn NGAY các hướng dẫn luôn-hiển-thị (StepGuide/chip),
        // không chỉ dừng coach-mark. Từ giờ mọi bước im lặng cho tới khi bấm "Hướng dẫn".
        onSkipAll?.();
        d.destroy();
      });
      footer.insertBefore(skip, footer.firstChild);
    },
    onDestroyed: () => {
      tourActive = false;
      activeDriver = null;
      // Dọn do điều hướng (stopTour) -> bỏ qua đánh dấu để quay lại vẫn còn hướng dẫn.
      if (skipSeenOnDestroy) {
        skipSeenOnDestroy = false;
        return;
      }
      markSeen(stage);
      shown.forEach((s) => s.id && markStepSeen(s.id));
    },
  });
  activeDriver = d;
  d.drive();
}

// Có tour cho stage này không (để hiện/ẩn nút "?").
export function hasTour(stage) {
  return Array.isArray(TOURS[stage]) && TOURS[stage].length > 0;
}
