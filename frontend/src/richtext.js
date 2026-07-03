// Tiện ích rich text (RTE) dùng chung Editor / DocxPreviewPanel / RichTextCell.
// Quy ước khớp backend (src/services/rich_text.py): chuỗi bắt đầu bằng tag block
// của bộ RTE (<p>/<ul>/<ol>) là rich text; mọi chuỗi khác là text thuần (nhánh cũ).
import DOMPurify from "dompurify";

export const RICH_RE = /^\s*<(p|ul|ol)[\s>]/i;
export const isRichText = (v) => typeof v === "string" && RICH_RE.test(v);

const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
export const escapeHtml = (s) => String(s).replace(/[&<>"']/g, (c) => ESC[c]);

// Text thuần -> HTML nạp vào Tiptap: mỗi dòng 1 <p> (khớp cách export tách "\n").
export function plainToHtml(text) {
  const s = String(text ?? "");
  if (!s) return "";
  return s
    .split("\n")
    .map((line) => (line.trim() ? `<p>${escapeHtml(line)}</p>` : "<p></p>"))
    .join("");
}

// Whitelist khớp _ALLOWED_TAGS backend — hàng rào thứ 2 phía client khi RENDER
// (nguồn draft có thể tới từ server/chia sẻ, không chỉ do chính user gõ).
const SANITIZE_CFG = {
  ALLOWED_TAGS: [
    "p", "br", "strong", "b", "em", "i", "u", "s", "strike", "del",
    "mark", "sub", "sup", "ul", "ol", "li", "a", "span",
  ],
  ALLOWED_ATTR: ["href", "style", "rel", "target"],
  ALLOW_DATA_ATTR: false,
};

export function sanitizeRich(html) {
  return DOMPurify.sanitize(String(html ?? ""), SANITIZE_CFG);
}

// Text để TÍNH CHỮ KÝ khung (cảnh báo dây chuyền) — PHẢI khớp Y HỆT _sig_text
// backend (src/api/lesson/flow.py): bỏ tag + 6 entity + gộp khoảng trắng, chỉ áp
// cho chuỗi rich. Đổi ĐỊNH DẠNG không kích hoạt "khung đổi", đổi NỘI DUNG thì có.
export function sigText(v) {
  let s = v == null ? "" : String(v);
  if (RICH_RE.test(s)) {
    s = s
      .replace(/<[^>]*>/g, " ")
      .replace(/&nbsp;/g, " ")
      .replace(/&lt;/g, "<")
      .replace(/&gt;/g, ">")
      .replace(/&quot;/g, '"')
      .replace(/&#39;/g, "'")
      .replace(/&amp;/g, "&")
      .replace(/\s+/g, " ");
  }
  return s.trim();
}

// Hạ rich text về text thuần (hiển thị rút gọn, đếm ký tự…).
export function richToPlain(v) {
  if (!isRichText(v)) return v == null ? "" : String(v);
  return sigText(v);
}
