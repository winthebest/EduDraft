// Progressive onboarding: coach-mark 1 lần / bước. Lần đầu vào mỗi giai đoạn flow sẽ
// highlight các ô/nút quan trọng kèm chú thích; đã xem thì KHÔNG lặp lại (nhớ ở localStorage).
// Có nút "?" để xem lại bất cứ lúc nào. Dùng driver.js cho phần spotlight/định vị.
import { driver } from "driver.js";
import "driver.js/dist/driver.css";

// Đổi version khi sửa UI lớn -> reset state cũ, người dùng thấy lại từ đầu (gồm bước hỏi welcome).
const KEY = "c2.onboarding.v2";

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
      "Theo dõi bạn đang ở bước nào. Bấm vào bước đã qua (có dấu ✓) để xem lại — nội dung được giữ nguyên, không phải làm lại.",
  },
};
const STEP_PREVIEW = {
  id: "preview",
  element: ".preview-toggle",
  popover: {
    title: "Xem trước bản in",
    description:
      "Bật để xem giáo án sẽ in ra trông thế nào (khổ A4). Bản xem cập nhật ngay khi bạn sửa.",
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
        title: "Khung giáo án",
        description:
          "Đây mới là KHUNG: mục tiêu, thiết bị, tiến trình (mỗi dòng 1 ý). Học liệu (phiếu, video, quiz) sẽ thêm ở các bước sau.",
      },
    },
    STEP_PRIMARY("Duyệt khung", "Rà xong bấm đây — AI sẽ đề xuất học liệu ngay cho từng hoạt động."),
    STEP_PREVIEW,
  ],
  proposed: [
    {
      element: ".proposal-list",
      popover: {
        title: "Chọn học liệu",
        description:
          "AI gợi ý loại học liệu cho từng hoạt động — chưa sinh nội dung. Tích chọn cái bạn cần dùng.",
      },
    },
    STEP_PRIMARY(
      "Sinh học liệu",
      "Chọn xong bấm đây để AI sinh ngay (dùng cấu hình mặc định). Muốn tinh chỉnh thì mở bước “Chọn & cấu hình” trên thanh tiến trình.",
    ),
  ],
  configured: [
    {
      element: ".editor-main",
      popover: {
        title: "Cấu hình nhanh",
        description: "Chỉnh số câu / số nhiệm vụ… cho từng học liệu. Bỏ qua được nếu dùng mặc định.",
      },
    },
    STEP_PRIMARY("Sinh học liệu", "Bấm để AI sinh nội dung các học liệu đã chọn (bản HS + bản GV)."),
  ],
  generated: [
    {
      element: ".editor-main",
      popover: {
        title: "Duyệt học liệu",
        description:
          "Xem bản học sinh / bản giáo viên. Sửa tay hoặc bấm “AI sinh lại” cho từng cái, rồi tích Duyệt.",
      },
    },
    STEP_PRIMARY("Đồng bộ vào giáo án", "Ghép các học liệu đã duyệt vào mục II, mục III và phụ lục."),
  ],
  synced: [
    STEP_STEPPER,
    {
      element: ".editor-main",
      popover: {
        title: "Soạn chi tiết",
        description: "Chỉnh trực tiếp từng mục. Mỗi cột có nút “Sinh lại” riêng để AI viết lại đúng phần đó.",
      },
    },
    STEP_PRIMARY("Lưu & xuất", "Lưu draft, sau đó Export DOCX hoặc xuất trọn bộ (ZIP) ở cột bên phải."),
    STEP_PREVIEW,
  ],
};

// Đang có 1 tour chạy -> không mở chồng (effect có thể bắn lại khi state đổi).
let tourActive = false;

// Chạy tour cho 1 stage. force=true để xem lại (bỏ mọi bộ nhớ/skip). Lọc bỏ:
//  - bước có element không tồn tại trên DOM (vd preview đang mở -> nút sidebar biến mất);
//  - mục đã giới thiệu rồi (có id & đã thấy) -> KHÔNG lặp lại ở bước sau.
export function runTour(stage, { force = false } = {}) {
  if (tourActive) return;
  if (!force && (isSkipAll() || hasSeenTour(stage))) return;

  const shown = (TOURS[stage] || []).filter(
    (s) =>
      (!s.element || document.querySelector(s.element)) &&
      (force || !s.id || !hasSeenStep(s.id)),
  );
  if (shown.length === 0) {
    if (!force) markSeen(stage);
    return;
  }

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
        d.destroy();
      });
      footer.insertBefore(skip, footer.firstChild);
    },
    onDestroyed: () => {
      tourActive = false;
      markSeen(stage);
      shown.forEach((s) => s.id && markStepSeen(s.id));
    },
  });
  d.drive();
}

// Có tour cho stage này không (để hiện/ẩn nút "?").
export function hasTour(stage) {
  return Array.isArray(TOURS[stage]) && TOURS[stage].length > 0;
}
