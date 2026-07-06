// Xuất bộ slide ra 1 file .html TỰ CHỨA, chạy bằng reveal.js INLINE (offline hoàn toàn: không
// tải tài nguyên ngoài). Cùng renderer tĩnh với chế độ trình chiếu trong app -> nhìn giống nhau.
// Viewer nhúng: điều hướng reveal, A = đáp án, S = ghi chú GV, timer, in ra PDF (?print-pdf/Ctrl+P).
// reveal (mã nguồn) nạp ĐỘNG từ revealAssets.js -> không phình bundle chính.

import { brandbarHtml, deckSectionsHtml, esc, PRESENT_CSS } from "./renderStatic.js";

const VIEWER_SCRIPT = `
(function(){
  var deck=new Reveal({controls:true,progress:true,slideNumber:'c/t',hash:false,transition:'slide',width:1024,height:576,margin:0.06});
  deck.initialize().then(function(){
    var ansOn=false,notesOn=false,tId=null,left=0,timer=0;
    var ansBtn=document.getElementById('rvAns'),notesBtn=document.getElementById('rvNotes'),
        tBtn=document.getElementById('rvTimer'),np=document.getElementById('rvNotesPanel'),
        root=document.querySelector('.reveal');
    function fmt(s){s=Math.max(0,s);return String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0');}
    function paintT(){if(timer>0){tBtn.style.display='inline-flex';tBtn.textContent='⏱ '+fmt(left)+(tId?' ⏸':' ▶');}else tBtn.style.display='none';}
    function stopT(){if(tId){clearInterval(tId);tId=null;}}
    tBtn.onclick=function(){if(tId){stopT();paintT();return;}tId=setInterval(function(){left--;if(left<=0){left=0;stopT();}paintT();},1000);paintT();};
    function ans(){ansOn=!ansOn;root.classList.toggle('rv-show-answers',ansOn);}
    function notes(){notesOn=!notesOn;np.style.display=notesOn?'block':'none';}
    ansBtn.onclick=ans;notesBtn.onclick=notes;
    function refresh(){var sec=deck.getCurrentSlide();var n=sec?sec.getAttribute('data-notes')||'':'';
      timer=sec?parseInt(sec.getAttribute('data-timer')||'0',10):0;stopT();left=timer*60;paintT();
      np.textContent='';var b=document.createElement('b');b.textContent='📝 Ghi chú GV: ';np.appendChild(b);
      np.appendChild(document.createTextNode(n||'(chưa có)'));np.style.display=notesOn?'block':'none';}
    deck.on('slidechanged',refresh);refresh();
    deck.addKeyBinding({keyCode:65,key:'A'},ans);
    deck.addKeyBinding({keyCode:83,key:'S'},notes);
  });
})();`;

export async function buildExportHtml(deck, meta = {}) {
  const { REVEAL_JS, REVEAL_CSS } = await import("./revealAssets.js");
  const sections = deckSectionsHtml(deck);
  const title = meta.lessonName || "Bài giảng";

  return `<!doctype html>
<html lang="vi"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>${esc(title)}</title>
<style>${REVEAL_CSS}</style>
<style>
${PRESENT_CSS}
html,body{margin:0}
/* Chrome điều khiển: nút card sáng theo ngôn ngữ app (.btn), panel ghi chú nền navy thương hiệu */
.rv-topbar{position:fixed;top:10px;right:12px;z-index:60;display:flex;gap:6px}
.rv-topbar button{background:#fff;color:#25262d;border:1.5px solid #ddd0bd;border-radius:11px;padding:7px 13px;cursor:pointer;font-family:var(--sl-font);font-size:13px;font-weight:700;box-shadow:0 1px 2px rgba(74,52,28,.05),0 2px 6px rgba(74,52,28,.05);transition:border-color .2s,color .2s}
.rv-topbar button:hover{border-color:#ec6244;color:#d44e30}
.rv-notes{position:fixed;left:0;right:0;bottom:0;z-index:55;background:#1c1b22;color:#cbd6ee;padding:12px 20px;max-height:26vh;overflow:auto;display:none;font-size:15px;font-family:var(--sl-font)}
@media print{.rv-topbar,.rv-notes,.rv-brandbar{display:none!important}.reveal .rv-answer{display:block!important}}
</style></head>
<body>
<div class="reveal"><div class="slides">${sections}</div></div>
${brandbarHtml(meta)}
<div class="rv-topbar">
  <button id="rvTimer" style="display:none"></button>
  <button id="rvAns">👁 Đáp án (A)</button>
  <button id="rvNotes">📝 Ghi chú GV (S)</button>
  <button onclick="print()">🖨 In / PDF</button>
</div>
<div class="rv-notes" id="rvNotesPanel"></div>
<script>${REVEAL_JS}</script>
<script>${VIEWER_SCRIPT}</script>
</body></html>`;
}

export async function downloadDeckHtml(deck, meta = {}) {
  const html = await buildExportHtml(deck, meta);
  const blob = new Blob([html], { type: "text/html;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "slide-" + String(meta.lessonName || "bai-giang").replace(/\s+/g, "-").slice(0, 60) + ".html";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(a.href);
}
