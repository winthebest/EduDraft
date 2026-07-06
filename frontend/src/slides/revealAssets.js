// Nạp mã nguồn reveal.js dạng CHUỖI (?raw) để INLINE vào file xuất offline.
// Module này CHỈ được import động (await import) trong luồng "Xuất HTML" -> reveal KHÔNG nằm
// trong bundle chính, chỉ tải khi GV thật sự bấm xuất/ trình chiếu.
import revealJs from "reveal.js/dist/reveal.js?raw";
import revealCss from "reveal.js/dist/reveal.css?raw";
import resetCss from "reveal.js/dist/reset.css?raw";
import themeCss from "reveal.js/dist/theme/white.css?raw";

// Bỏ @import (font bundled theo đường dẫn tương đối) để file offline không cố tải tài nguyên
// ngoài -> dùng font hệ thống. Cosmetic, không ảnh hưởng bố cục.
const stripImports = (css) => css.replace(/@import[^;]+;/g, "");

// Chống đóng sớm thẻ <script> khi inline (nếu mã reveal có chuỗi "</script>").
export const REVEAL_JS = revealJs.replace(/<\/script>/gi, "<\\/script>");
export const REVEAL_CSS = stripImports(resetCss) + "\n" + stripImports(revealCss) + "\n" + stripImports(themeCss);
