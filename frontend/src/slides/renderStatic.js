// Render TĨNH 1 slide -> HTML (dùng CHUNG cho reveal.js: chế độ trình chiếu trong app + file
// xuất offline). Không phụ thuộc React -> reveal tự quản DOM, tránh xung đột re-render.
// Ghi chú GV để ở data-notes, thời lượng ở data-timer (viewer đọc ra để hiện panel/đồng hồ).

import { TEMPLATES, COVER_KEYS } from "./registry.js";

export function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
}
function attr(s) {
  return esc(s).replace(/"/g, "&quot;").replace(/\n/g, "&#10;");
}

function bulletsHtml(f) {
  if (!f.bullets || !f.bullets.length) return "";
  return "<ul>" + f.bullets.map((b) => "<li>" + esc(b) + "</li>").join("") + "</ul>";
}

// Nội dung bên trong <section> (chưa gồm thẻ section).
export function slideInnerHtml(slide) {
  const t = TEMPLATES[slide.key] || {};
  const f = slide.fields;
  const cover = COVER_KEYS.has(slide.key);
  let h = "";
  if (cover) {
    if (f.kicker) h += '<div class="rv-kicker">' + esc(f.kicker) + "</div>";
    h += '<h1 class="rv-title">' + esc(f.title) + "</h1>";
    if (f.subtitle) h += '<div class="rv-sub">' + esc(f.subtitle) + "</div>";
    h += bulletsHtml(f);
  } else {
    h += '<div class="rv-kicker">' + esc(t.name || "") + "</div>";
    h += '<h2 class="rv-title">' + esc(f.title) + "</h2>";
    if (f.subtitle) h += '<div class="rv-sub">' + esc(f.subtitle) + "</div>";
    h += bulletsHtml(f);
    if (f.equation) h += '<div class="rv-eq">' + esc(f.equation) + "</div>";
    if (f.answer) {
      h += '<div class="rv-answer"><div class="rv-answer-lbl">Đáp án</div><div style="white-space:pre-line">' + esc(f.answer) + "</div></div>";
    }
    if (f.visual) h += '<div class="rv-visual">' + esc(f.visual) + "</div>";
  }
  return h;
}

/* ---------------------------------------------------------------------------------------------
   HOẠ TIẾT TRANG TRÍ THEO NHÓM — SVG data-URI inline (offline-safe), mỗi nhóm 1 bộ đồng nhất:
   · fixed (coral): vòng cung + nhẫn đồng tâm (mở đầu/khung bài, ấm) + arc "bình minh"
   · activity (xanh): lưới chấm vở bài tập + đường sóng nhịp hoạt động
   · material (tím): khung gạch đứt bo tròn (motif lp-shot landing) + chấm dashed
   Dùng ở 2 nơi: data-background-image của reveal (present + export, tự fade khi chuyển slide)
   và CSS var --sl-decor cho khung soạn thảo (SlideStage) -> 3 bề mặt giống hệt nhau.
   Khung 1600×900, hoạ tiết chỉ nằm sát mép góc (vùng nội dung 1024×576 giữa khung không bị đè).
   --------------------------------------------------------------------------------------------- */
function svgUri(body) {
  return (
    "data:image/svg+xml," +
    encodeURIComponent(
      "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1600 900' preserveAspectRatio='xMidYMid slice'>" +
        body +
        "</svg>"
    )
  );
}

export const GROUP_DECOR = {
  fixed: svgUri(
    "<g fill='none' stroke='#ec6244'>" +
      "<circle cx='1520' cy='85' r='185' stroke-opacity='.13' stroke-width='2.5'/>" +
      "<circle cx='1520' cy='85' r='132' stroke-opacity='.08' stroke-width='2'/>" +
      "</g>" +
      "<circle cx='1560' cy='45' r='72' fill='#f08a3c' fill-opacity='.12'/>" +
      "<path d='M28 872 Q 118 796 208 872' stroke='#ec6244' stroke-opacity='.16' stroke-width='3' fill='none' stroke-linecap='round'/>" +
      "<path d='M62 880 Q 128 826 194 880' stroke='#f59e0b' stroke-opacity='.2' stroke-width='3' fill='none' stroke-linecap='round'/>" +
      "<circle cx='240' cy='845' r='6' fill='#ec6244' fill-opacity='.3'/>"
  ),
  activity: svgUri(
    "<defs><pattern id='d' width='30' height='30' patternUnits='userSpaceOnUse'>" +
      "<circle cx='4' cy='4' r='4' fill='#1d5ed6' fill-opacity='.2'/></pattern></defs>" +
      "<rect x='1355' y='48' width='200' height='140' fill='url(#d)'/>" +
      "<circle cx='55' cy='875' r='155' fill='#3b82f6' fill-opacity='.08'/>" +
      "<path d='M1320 850 q 32 -28 64 0 t 64 0 t 64 0' stroke='#1d5ed6' stroke-opacity='.28' stroke-width='4' fill='none' stroke-linecap='round'/>" +
      "<circle cx='1560' cy='815' r='7' fill='#3b82f6' fill-opacity='.35'/>"
  ),
  material: svgUri(
    "<rect x='1325' y='45' width='222' height='140' rx='24' fill='none' stroke='#7c3aed' stroke-opacity='.2' stroke-width='2.5' stroke-dasharray='11 9'/>" +
      "<circle cx='1436' cy='115' r='28' fill='#8b5cf6' fill-opacity='.14'/>" +
      "<circle cx='62' cy='868' r='150' fill='#8b5cf6' fill-opacity='.07'/>" +
      "<circle cx='190' cy='795' r='32' fill='none' stroke='#7c3aed' stroke-opacity='.2' stroke-width='2.5' stroke-dasharray='8 8'/>" +
      "<circle cx='248' cy='848' r='7' fill='#8b5cf6' fill-opacity='.3'/>"
  ),
};

export function slideSectionHtml(slide) {
  const t = TEMPLATES[slide.key] || {};
  const cover = COVER_KEYS.has(slide.key);
  const f = slide.fields;
  const group = t.group || "fixed";
  const cls = (cover ? "rv-cover " : "") + "rv-g-" + group;
  return (
    '<section class="' + cls + '" data-background-image="' + GROUP_DECOR[group] +
    '" data-background-size="cover" data-notes="' + attr(f.notes || "") +
    '" data-timer="' + (f.timer || 0) + '">' + slideInnerHtml(slide) + "</section>"
  );
}

export function deckSectionsHtml(deck) {
  return deck.slides.map(slideSectionHtml).join("");
}

// Thanh brand góc dưới trái (present in-app + file xuất) — logo chữ như landing (.lp-logo).
export function brandbarHtml(meta = {}) {
  const lesson = meta.lessonName ? ' <span class="rv-brand-sep">·</span> ' + esc(meta.lessonName) : "";
  return '<div class="rv-brandbar"><span class="rv-brand-logo">Edu<b>Draft</b></span>' + lesson + "</div>";
}

/* =============================================================================================
   THEME SLIDE THƯƠNG HIỆU — kế thừa landing page (landing.css + styles.css), nguồn DUY NHẤT
   cho cả trình chiếu trong app lẫn file xuất offline (inline cùng chuỗi này).

   DNA kế thừa: nền kem #faf6f0 + 2 blob radial (đào #fce0cf / xanh #e8eefc), coral #ec6244,
   gradient chữ ký coral→#f08a3c→amber (.grad / lp-h1), kicker pill (lp-eyebrow/lp-kicker:
   nền #fdece6, viền #f2c3b2, Be Vietnam Pro nghiêng), card trắng bo lớn + bóng ấm
   rgba(74,52,28,…), placeholder gạch đứt #eabf9f + sọc chéo cam (lp-shot), heading 800
   letter-spacing âm, tick/pass xanh #15803d (lp-hero-ticks).

   Sáng tạo cho lớp học: accent đổi theo NHÓM slide qua CSS var --sl-ac (cố định=coral,
   hoạt động=xanh #1d5ed6, học liệu=tím #7c3aed — khớp pastel styles.css + chấm màu Studio);
   chữ đậm cỡ lớn nền sáng để chiếu xa vẫn đọc được (ink #25262d trên kem ≈ 13:1).
   Font: hệ thống (Segoe UI stack) — offline không fetch webfont; "Be Vietnam Pro" chỉ là
   ưu tiên khi có sẵn (trong app đã nạp), fallback êm.
   ============================================================================================= */
export const PRESENT_CSS = `
:root{--sl-font:-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans",Helvetica,Arial,sans-serif,"Apple Color Emoji","Segoe UI Emoji"}
.reveal-viewport{background:
  radial-gradient(1100px 540px at 88% -10%, #fce0cf 0%, transparent 55%),
  radial-gradient(900px 480px at -8% 108%, #e8eefc 0%, transparent 52%),
  #faf6f0}
.reveal{font-family:var(--sl-font);color:#25262d}
.reveal .controls{color:#ec6244}
.reveal .progress{color:#ec6244;background:rgba(236,98,68,.18)}
.reveal .slide-number{background:transparent;color:#837b70;font-family:var(--sl-font);font-size:15px;font-weight:700}

/* Accent theo nhóm slide (chấm màu Studio + pastel landing) */
.reveal .slides section{text-align:left;--sl-ac:#d44e30;--sl-ac-soft:#ec6244;--sl-ac-bg:#fdece6;--sl-ac-bd:#f2c3b2}
.reveal .slides section.rv-g-activity{--sl-ac:#1d5ed6;--sl-ac-soft:#3b82f6;--sl-ac-bg:#dbe7fb;--sl-ac-bd:#bfd3f6}
.reveal .slides section.rv-g-material{--sl-ac:#7c3aed;--sl-ac-soft:#8b5cf6;--sl-ac-bg:#ece1f8;--sl-ac-bd:#d9c6f2}

/* Kicker = eyebrow pill của landing (lp-kicker) */
.reveal .rv-kicker{display:inline-block;font-family:"Be Vietnam Pro",var(--sl-font);font-style:italic;font-weight:600;
  font-size:.4em;line-height:1.2;letter-spacing:0;text-transform:none;color:var(--sl-ac);
  background:var(--sl-ac-bg);border:1.5px solid var(--sl-ac-bd);padding:.22em 1em;border-radius:999px;
  box-shadow:0 1px 2px rgba(74,52,28,.05),0 2px 6px rgba(74,52,28,.05);margin-bottom:.55em}

/* Tiêu đề đậm 800 + thanh gradient chữ ký (lp-h1 .grad) */
.reveal .rv-title{font-family:var(--sl-font);font-weight:800;letter-spacing:-.02em;text-transform:none;
  color:#25262d;margin:0;line-height:1.12}
.reveal h1.rv-title{font-size:1.5em}
.reveal h2.rv-title{font-size:1.12em}
.reveal .rv-title::after{content:"";display:block;width:1.7em;height:.13em;margin-top:.22em;border-radius:999px;
  background:linear-gradient(92deg,#ec6244 10%,#f08a3c 70%,#f59e0b 130%)}
.reveal .rv-sub{font-size:.58em;color:#837b70;margin:.45em 0 .3em;line-height:1.45}

/* Bullet: chevron đậm màu accent (thay tick landing cho nhịp trình chiếu) */
.reveal ul{display:block;list-style:none;margin:.5em 0 0;padding:0}
.reveal li{position:relative;margin:.34em 0;padding-left:1.05em;font-size:.7em;line-height:1.5;color:#3c3b46}
.reveal li::before{content:"›";position:absolute;left:.1em;top:-.08em;color:var(--sl-ac-soft);font-weight:800;font-size:1.15em}

/* Phương trình: card trắng viền accent trái (nhịp card landing) */
.reveal .rv-eq{display:inline-block;margin-top:.55em;padding:.24em .65em;background:#fff;border:1px solid var(--sl-ac-bd);
  border-left:.16em solid var(--sl-ac-soft);border-radius:.26em;font-weight:700;font-size:.72em;color:#25262d;
  box-shadow:0 8px 22px rgba(74,52,28,.09)}

/* Đáp án: token pass của app (dcfce7/15803d) */
.reveal .rv-answer{margin-top:.55em;padding:.45em .7em;background:#dcfce7;border:1px solid #86efac;border-radius:.32em;font-size:.62em;color:#14532d}
.reveal .rv-answer .rv-answer-lbl{font-size:.72em;font-weight:800;color:#15803d;text-transform:uppercase;letter-spacing:.05em;margin-bottom:.2em}
.reveal:not(.rv-show-answers) .rv-answer{display:none}

/* Ô học liệu/hình = lp-shot: gạch đứt #eabf9f + sọc chéo cam nhạt */
.reveal .rv-visual{margin-top:.7em;padding:.6em .8em;border:2px dashed #eabf9f;border-radius:.4em;
  background:repeating-linear-gradient(45deg,rgba(240,138,60,.06) 0 12px,transparent 12px 24px),#f6efe5;
  color:#837b70;font-style:italic;font-size:.56em;line-height:1.5;text-align:center}

/* Slide bìa/chào/cảm ơn: hero căn giữa (lp-hero-inner.centered) */
.reveal .slides section.rv-cover{text-align:center}
.reveal .rv-cover .rv-title::after{margin-left:auto;margin-right:auto;width:2.2em}
.reveal .rv-cover h1.rv-title{font-size:1.62em}
.reveal .rv-cover .rv-sub{font-size:.62em}
.reveal .rv-cover li{text-align:center;padding-left:0}
.reveal .rv-cover li::before{content:"";display:none}
.reveal .rv-cover ul{margin-top:.7em}

/* Brandbar: logo chữ landing (lp-logo) góc dưới trái */
.rv-brandbar{position:fixed;left:20px;bottom:14px;z-index:30;font-family:var(--sl-font);
  font-size:13.5px;font-weight:600;color:#837b70;letter-spacing:-.01em;pointer-events:none}
.rv-brandbar .rv-brand-logo{font-weight:800;color:#25262d}
.rv-brandbar .rv-brand-logo b{color:#ec6244}
.rv-brand-sep{opacity:.6;margin:0 2px}
`;
