// Registry 17 template slide — NGUỒN CHUNG cho nút "AI tự điền" và picker "Thêm slide".
// Mỗi template khai báo: nhóm (fixed|activity|material), mức AI (tier), có nguồn để AI điền
// tự động không (aiFill). Thêm/bớt mẫu ở đây là cả 2 nơi (studio + picker) tự cập nhật.
//
// tier: green = AI transform thẳng từ giáo án · amber = AI gợi ý, GV rà · blue/gray = GV tự làm.

export const TEMPLATES = {
  welcome:    { name: "Chào mừng",           group: "fixed",    req: false, tier: "green", aiFill: true,  hint: "Câu chào mở đầu, tạo không khí lớp học." },
  cover:      { name: "Bìa bài học",         group: "fixed",    req: true,  tier: "green", aiFill: true,  hint: "Tên bài, môn, lớp, GV — lấy thẳng từ hồ sơ (không cần LLM)." },
  objectives: { name: "Mục tiêu bài học",    group: "fixed",    req: true,  tier: "green", aiFill: true,  hint: "Kiến thức · năng lực · phẩm chất, copy từ mục tiêu giáo án." },
  roadmap:    { name: "Nội dung / lộ trình", group: "fixed",    req: true,  tier: "green", aiFill: true,  hint: "Các phần chính, suy ra từ danh sách hoạt động." },
  warmup:     { name: "Khởi động",           group: "activity", req: true,  tier: "green", aiFill: true,  hint: "Gợi mở vấn đề / kết nối bài cũ." },
  warmup_q:   { name: "Câu hỏi khởi động",   group: "activity", req: false, tier: "amber", aiFill: false, hint: "Câu hỏi/trò chơi — AI gợi ý, GV rà lại." },
  guide:      { name: "Hướng dẫn hoạt động", group: "activity", req: false, tier: "green", aiFill: true,  hint: "Nhiệm vụ, hình thức, thời gian, sản phẩm cần đạt." },
  content1:   { name: "Nội dung chính 1",    group: "activity", req: true,  tier: "green", aiFill: true,  hint: "Kiến thức chính đầu tiên (hình thành kiến thức)." },
  example:    { name: "Ví dụ minh họa",      group: "material", req: false, tier: "amber", aiFill: false, hint: "⚠ Dễ bịa — chỉ tự điền khi giáo án có sẵn ví dụ." },
  content2:   { name: "Nội dung chính 2",    group: "activity", req: false, tier: "green", aiFill: true,  hint: "Phần kiến thức tiếp theo (nhân bản 3, 4…)." },
  safety:     { name: "An toàn thí nghiệm",  group: "activity", req: false, tier: "green", aiFill: true,  hint: "Lưu ý an toàn — lấy từ safety_notes của giáo án." },
  worksheet:  { name: "Phiếu học tập",       group: "material", req: false, tier: "amber", aiFill: false, hint: "Nội dung transform được, layout tương tác cần GV." },
  practice:   { name: "Luyện tập",           group: "activity", req: true,  tier: "green", aiFill: true,  hint: "Câu hỏi/bài tập; đáp án bật/tắt được." },
  apply:      { name: "Vận dụng",            group: "activity", req: true,  tier: "green", aiFill: true,  hint: "Áp dụng vào tình huống thực tế." },
  recap:      { name: "Em đã học",           group: "fixed",    req: true,  tier: "amber", aiFill: true,  hint: "Tóm tắt 3–5 ý — AI sinh, GV rà trọng tâm." },
  homework:   { name: "Hướng dẫn về nhà",    group: "fixed",    req: true,  tier: "green", aiFill: true,  hint: "BTVN, chuẩn bị bài sau." },
  thanks:     { name: "Cảm ơn",              group: "fixed",    req: false, tier: "gray",  aiFill: false, hint: "Slide kết — tĩnh, không cần AI." },
  materials:  { name: "Học liệu / phụ lục",  group: "material", req: false, tier: "blue",  aiFill: false, hint: "Ảnh/video/file — GV tự chèn, AI chỉ dựng ô trống." },
};

// Thứ tự các mẫu trong bộ khung mặc định (khi chưa có deck lưu / bấm "Dựng lại khung").
export const DEFAULT_ORDER = [
  "welcome", "cover", "objectives", "roadmap", "warmup", "warmup_q", "guide",
  "content1", "example", "content2", "practice", "apply", "recap", "homework", "thanks", "materials",
];

export const GROUP_LABEL = {
  fixed: "① Slide cố định — khung bài học",
  activity: "② Slide theo hoạt động — diễn biến tiết dạy",
  material: "③ Slide học liệu — tài nguyên",
};
export const GROUP_VI = { fixed: "Cố định", activity: "Hoạt động", material: "Học liệu" };
export const TIER_VI = { green: "AI tự điền", amber: "AI gợi ý · GV rà", blue: "GV tự làm", gray: "Tĩnh" };
export const TIER_SHORT = { green: "AI", amber: "AI·rà", blue: "GV", gray: "—" };

// Slide dạng "bìa" (căn giữa, ít chữ): bìa / chào mừng / cảm ơn.
export const COVER_KEYS = new Set(["cover", "welcome", "thanks"]);

export function tpl(key) {
  return TEMPLATES[key] || TEMPLATES.materials;
}
