import Icon from "./Icon.jsx";

// Nút trong lưới XUẤT & CHIA SẺ: nền trắng, viền xám nhạt, bo góc 7px, icon trên nhãn dưới.
// tone quy định màu icon (pdf=đỏ, word=xanh, share=navy). Hỗ trợ loading + disabled.
export default function ExportButton({ label, icon, tone = "default", onClick, loading, disabled, tooltip }) {
  return (
    <button
      type="button"
      className={`xbtn xbtn-${tone}`}
      onClick={onClick}
      disabled={disabled || loading}
      title={tooltip || label}
      aria-busy={Boolean(loading)}
    >
      <span className="xbtn-ic">{loading ? <Icon name="clock" className="spin" /> : icon}</span>
      <span className="xbtn-label">{label}</span>
    </button>
  );
}
