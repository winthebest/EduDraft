import Icon from "./Icon.jsx";

// Layout hỏi 1 lần (sau khi nhập thông tin xong): có muốn nhận hướng dẫn từng bước không?
// 2 lựa chọn: "Hướng dẫn" (bật tour) hoặc "Bỏ qua" (tắt hẳn auto-tour).
export default function OnboardingWelcome({ onAccept, onSkip }) {
  return (
    <div className="ob-overlay" role="dialog" aria-modal="true" aria-labelledby="ob-title">
      <div className="ob-card">
        <span className="ob-ic">
          <Icon name="bulb" />
        </span>
        <h2 id="ob-title">Cần hướng dẫn nhanh không?</h2>
        <p className="ob-desc">
          Lần đầu vào, hệ thống có thể chỉ nhanh <b>từng ô và nút</b> ở mỗi bước soạn giáo án —
          chỉ hiện <b>một lần</b>, bạn tắt bất cứ lúc nào.
        </p>
        <div className="ob-actions">
          <button type="button" className="btn btn-primary" onClick={onAccept}>
            <Icon name="bulb" /> Hướng dẫn
          </button>
          <button type="button" className="btn" onClick={onSkip}>
            Bỏ qua
          </button>
        </div>
        <p className="ob-note muted small">Đổi ý sau? Bấm nút “Hướng dẫn” ở góc trên.</p>
      </div>
    </div>
  );
}
