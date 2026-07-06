// Mô hình dữ liệu SLIDE cho studio (nguồn sự thật, lưu ở draft.content_json.slide_deck).
// Một slide = { id, key(template), fields{...}, source_ref, filled }.
// Studio dựng deck từ slide_plan mà backend trả về (/slide-plan, 7 type) rồi map sang 17 template.

import { TEMPLATES, DEFAULT_ORDER } from "./registry.js";

export const DECK_VERSION = 1;

let _seq = 0;
function uid() {
  _seq += 1;
  return "s" + Date.now().toString(36) + (_seq % 1000).toString(36) + Math.random().toString(36).slice(2, 5);
}

export function blankFields(key) {
  const f = {
    title: TEMPLATES[key]?.name || "Slide",
    kicker: "", subtitle: "", bullets: [], equation: "", visual: "", answer: "", notes: "", timer: 0,
  };
  if (key === "cover") f.visual = "[Ảnh bìa / hình minh hoạ bài học]";
  if (key === "example") f.visual = "[Chèn ví dụ minh hoạ — GV kiểm tra kỹ]";
  if (key === "worksheet") f.visual = "[Chèn / đính kèm phiếu học tập]";
  if (key === "materials") f.visual = "[Chèn ảnh · video · tệp học liệu vào đây]";
  return f;
}

export function newSlide(key) {
  return { id: uid(), key, fields: blankFields(key), source_ref: null, filled: false };
}

// Bộ khung rỗng 17 slide theo thứ tự mặc định (dùng khi chưa AI điền).
export function scaffoldDeck() {
  return { version: DECK_VERSION, slides: DEFAULT_ORDER.map(newSlide) };
}

function cut(text, n = 4) {
  return String(text || "")
    .replace(/\n/g, ". ")
    .split(". ")
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, n);
}

// Chuẩn hoá 1 slide của backend slide_plan -> fields của studio.
function fieldsFromPlan(ps) {
  return {
    title: ps.title || "",
    kicker: "",
    subtitle: ps.subtitle || "",
    bullets: Array.isArray(ps.bullets) ? ps.bullets.filter(Boolean) : [],
    equation: ps.equation || "",
    visual: ps.visual_hint || "",
    answer: "",
    notes: ps.notes || "",
    timer: 0,
  };
}

// Map type của slide_plan (title|objectives|content|activity|safety|quiz|closing) -> template studio.
// Nhiều slide "content"/"activity" -> content1 rồi content2, content2… (nhân bản).
function mapPlanType(type, contentSeen) {
  switch (type) {
    case "title": return "cover";
    case "objectives": return "objectives";
    case "safety": return "safety";
    case "quiz": return "practice";
    case "closing": return "homework";
    case "content":
    case "activity":
      return contentSeen === 0 ? "content1" : "content2";
    default:
      return "content2";
  }
}

// Dựng studio deck từ slide_plan của backend. Chèn thêm slide "Nội dung / lộ trình" (roadmap)
// suy ra từ các slide nội dung — thứ mà backend không sinh nhưng khung template cần.
export function buildDeckFromPlan(plan, meta = {}) {
  const planSlides = (plan && Array.isArray(plan.slides) ? plan.slides : []).filter(Boolean);
  const slides = [];
  let contentSeen = 0;

  // Bìa: dùng slide title nếu có, không thì tự dựng từ meta.
  const titleSlide = planSlides.find((s) => s.type === "title");
  const cover = newSlide("cover");
  cover.fields.title = (titleSlide && titleSlide.title) || meta.lessonName || "Bài học";
  cover.fields.kicker = meta.kicker || "";
  cover.fields.subtitle = (titleSlide && titleSlide.subtitle) || meta.subtitle || "";
  cover.fields.visual = "";
  cover.filled = true;
  slides.push(cover);

  // Mục tiêu.
  const objSlide = planSlides.find((s) => s.type === "objectives");
  if (objSlide) {
    const s = newSlide("objectives");
    s.fields = fieldsFromPlan(objSlide);
    s.filled = true;
    slides.push(s);
  }

  // Lộ trình bài học (suy ra từ tiêu đề các slide nội dung/hoạt động).
  const contentTitles = planSlides
    .filter((s) => s.type === "content" || s.type === "activity")
    .map((s) => s.title)
    .filter(Boolean);
  if (contentTitles.length) {
    const s = newSlide("roadmap");
    s.fields.title = "Nội dung bài học";
    s.fields.bullets = contentTitles.map((t, i) => `${i + 1}. ${t}`);
    s.filled = true;
    slides.push(s);
  }

  // Phần thân: các slide còn lại theo đúng thứ tự backend.
  for (const ps of planSlides) {
    if (ps.type === "title" || ps.type === "objectives") continue; // đã xử lý
    const key = mapPlanType(ps.type, contentSeen);
    if (ps.type === "content" || ps.type === "activity") contentSeen += 1;
    const s = newSlide(key);
    s.fields = fieldsFromPlan(ps);
    // Slide luyện tập/củng cố: nếu backend để câu hỏi trong bullets, giữ nguyên; đáp án GV thêm sau.
    s.filled = true;
    slides.push(s);
  }

  // Cảm ơn ở cuối (khung chuẩn).
  const thanks = newSlide("thanks");
  thanks.fields.title = "Cảm ơn các em!";
  slides.push(thanks);

  return { version: DECK_VERSION, slides };
}

// Chuẩn hoá deck đọc từ DB (phòng dữ liệu cũ / thiếu field).
export function normalizeDeck(raw) {
  if (!raw || !Array.isArray(raw.slides) || !raw.slides.length) return null;
  const slides = raw.slides
    .filter((s) => s && TEMPLATES[s.key])
    .map((s) => ({
      id: s.id || uid(),
      key: s.key,
      fields: { ...blankFields(s.key), ...(s.fields || {}) },
      source_ref: s.source_ref ?? null,
      filled: Boolean(s.filled),
    }));
  return slides.length ? { version: raw.version || DECK_VERSION, slides } : null;
}

// Bản gọn để lưu (không cần gì thêm — model đã là JSON thuần).
export function serializeDeck(deck) {
  return { version: deck.version || DECK_VERSION, slides: deck.slides };
}
