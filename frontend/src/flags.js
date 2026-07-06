// Cờ tính năng cho beta (quyết định 2026-07): ẨN tính năng phụ để giữ luồng lõi
// tạo -> sinh -> sửa -> xuất DOCX. Bật lại = đổi true (code giữ nguyên, không xóa).
//
// - FEATURE_SLIDES: tạo input slide AI (Gamma/MagicSlides…) — ẩn nút ở Editor + Dashboard.
//   Backend /slides vẫn sống (không ai gọi từ UI); sinh ảnh học liệu bằng AI đã gỡ hẳn ở
//   backend từ trước (ô ảnh cho GV tự dán vẫn giữ).
// - Chia sẻ giáo án GIỮ NGUYÊN theo quyết định beta.
export const FEATURE_SLIDES = false;

// - FEATURE_SLIDE_STUDIO: Slide Studio trong app (sinh bộ slide HTML từ giáo án, sửa/thêm/
//   trình chiếu/xuất offline). Trang riêng /projects/:id/slides. Khác hẳn FEATURE_SLIDES cũ
//   (chỉ tạo input dán sang Gamma). Bật để hiện nút "Slide Studio" ở Editor.
export const FEATURE_SLIDE_STUDIO = true;
