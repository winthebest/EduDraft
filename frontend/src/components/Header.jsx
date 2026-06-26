import Icon from "./Icon.jsx";

// Thanh header navy của trình soạn: trái là tên + thông tin bài, phải là các nút.
//  - tools: nút phụ (Hướng dẫn) dạng ghost trên nền navy;
//  - Lưu nháp: outline trắng;
//  - nav: cặp Quay lại / Tiếp theo để ĐIỀU HƯỚNG giữa các bước đã làm (không thực hiện hành
//    động) — việc xác nhận & tiến bước nằm ở nút riêng của từng bước phía dưới.
// Chuông + badge thông báo dùng chuông sẵn có trên app-topbar (Shell), không lặp ở đây.
export default function Header({ title, subtitle, tools, onSave, canSave, saving, nav }) {
  return (
    <header className="ed-header">
      <div className="ed-header-info">
        <h1 className="ed-header-title">{title}</h1>
        {subtitle && <p className="ed-header-sub">{subtitle}</p>}
      </div>
      <div className="ed-header-actions">
        {tools}
        {canSave && (
          <button type="button" className="ed-btn ed-btn-outline" onClick={onSave} disabled={saving}>
            {saving ? <Icon name="clock" className="spin" /> : <Icon name="save" />} Lưu nháp
          </button>
        )}
        {nav && (
          <div className="ed-nav">
            <button
              type="button"
              className="ed-btn ed-btn-ghost"
              onClick={nav.onBack}
              disabled={nav.backDisabled}
              title="Quay lại bước trước"
            >
              <Icon name="arrowLeft" /> Quay lại
            </button>
            <button
              type="button"
              className="ed-btn ed-btn-cta"
              onClick={nav.onNext}
              disabled={nav.nextDisabled}
              title="Tới bước tiếp theo (bước đã làm)"
            >
              Tiếp theo <Icon name="arrowRight" />
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
