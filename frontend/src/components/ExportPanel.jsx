import { useState } from "react";
import Icon from "./Icon.jsx";
import ExportButton from "./ExportButton.jsx";

// Icon tài liệu (PDF/Word) và icon chia sẻ — inline để tô màu theo tone.
const DocIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
    <path d="M14 2v6h6" />
  </svg>
);
const ShareIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="18" cy="5" r="3" />
    <circle cx="6" cy="12" r="3" />
    <circle cx="18" cy="19" r="3" />
    <path d="m8.6 13.5 6.8 4M15.4 6.5 8.6 10.5" />
  </svg>
);
const SlideIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <rect x="2" y="3" width="20" height="14" rx="2" />
    <path d="M12 17v4M8 21h8" />
  </svg>
);

// Khối XUẤT & CHIA SẺ (accordion). Lưới 2 cột: Xuất PDF / Xuất Word / Chia sẻ.
// Hai hành động phụ (trọn bộ ZIP, đánh dấu đã duyệt) + nút xem trước nằm ở hàng link dưới.
export default function ExportPanel({
  canExport = true,
  onExportPdf,
  onExportWord,
  exporting,
  onShare,
  onBundle,
  bundling,
  onSlides,
  slidesBusy,
  onTogglePreview,
  previewOpen,
  defaultOpen = true,
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <section className="panel xp-panel">
      <button
        type="button"
        className="panel-head"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        title={open ? "Thu gọn" : "Mở rộng"}
      >
        <span className="panel-title">Xuất &amp; chia sẻ</span>
        <Icon name="chevronDown" className={`panel-caret${open ? "" : " closed"}`} />
      </button>
      {open && (
        <div className="panel-body">
          {!canExport && (
            <p className="muted small xp-hint">
              <Icon name="info" /> Đồng bộ học liệu vào giáo án để mở xuất file (PDF, Word, ZIP).
            </p>
          )}
          <div className="xp-grid">
            <ExportButton
              tone="pdf"
              label="Xuất PDF"
              icon={DocIcon}
              onClick={onExportPdf}
              disabled={!canExport}
              tooltip={canExport ? "Lưu giáo án thành PDF (qua hộp thoại in của trình duyệt)" : "Cần đồng bộ giáo án trước khi xuất"}
            />
            <ExportButton
              tone="word"
              label="Xuất Word"
              icon={DocIcon}
              loading={exporting}
              onClick={onExportWord}
              disabled={!canExport}
              tooltip={canExport ? "Tải file .docx" : "Cần đồng bộ giáo án trước khi xuất"}
            />
            {onSlides && (
              <ExportButton
                tone="slide"
                label="Tạo slide bằng AI"
                icon={SlideIcon}
                loading={slidesBusy}
                onClick={onSlides}
                disabled={!canExport}
                tooltip={canExport ? "Tạo input dán-được cho AI tạo slide (Gamma, MagicSlides…)" : "Cần đồng bộ giáo án trước khi tạo slide"}
              />
            )}
            <ExportButton
              tone="share"
              label="Chia sẻ"
              icon={ShareIcon}
              onClick={onShare}
              tooltip="Sao chép liên kết giáo án"
            />
          </div>
          <div className="xp-more">
            {onTogglePreview && (
              <button type="button" className="xp-link" onClick={onTogglePreview} title="Xem trước bản in (A4)">
                <Icon name="eye" /> {previewOpen ? "Ẩn xem trước" : "Xem trước"}
              </button>
            )}
            <button
              type="button"
              className="xp-link"
              onClick={onBundle}
              disabled={!canExport || bundling}
              title={canExport ? "Tải giáo án + phiếu HS + đáp án GV (ZIP)" : "Cần đồng bộ giáo án trước khi xuất"}
            >
              {bundling ? <Icon name="clock" className="spin" /> : <Icon name="download" />} Xuất trọn bộ (ZIP)
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
