import { Component } from "react";
import { useLocation } from "react-router-dom";

// Lưới an toàn cuối cùng: nếu một trang throw LÚC RENDER (không phải lỗi API — lỗi API đã
// được api.js xử lý thành toast/thông báo), React sẽ gỡ toàn bộ cây và để lại MÀN TRẮNG.
// Boundary này bắt lỗi đó và hiện thông báo thân thiện thay vì trang trắng.
// KHÔNG lộ stack/thông điệp kỹ thuật cho người dùng — chỉ log ra console cho lập trình viên.
class ErrorBoundaryInner extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  // Đổi route (resetKey thay đổi) -> tự gỡ trạng thái lỗi để trang mới có cơ hội render lại,
  // người dùng không phải tải lại thủ công khi bấm sang mục khác.
  static getDerivedStateFromProps(props, state) {
    if (state.hasError && props.resetKey !== state.lastKey) {
      return { hasError: false, lastKey: props.resetKey };
    }
    if (props.resetKey !== state.lastKey) {
      return { lastKey: props.resetKey };
    }
    return null;
  }

  componentDidCatch(error, info) {
    // Chỉ để lập trình viên soi trong DevTools — không hiển thị cho người dùng.
    console.error("[ErrorBoundary] Lỗi render trang:", error, info?.componentStack);
  }

  render() {
    if (!this.state.hasError) return this.props.children;
    return (
      <div className="eb-fallback" role="alert">
        <div className="card eb-card">
          <div className="eb-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" strokeWidth="1.8">
              <circle cx="12" cy="12" r="9" />
              <path d="M12 8v5" />
              <path d="M12 16h.01" />
            </svg>
          </div>
          <h2 className="eb-title">Trang này vừa gặp trục trặc</h2>
          <p className="muted eb-desc">
            Đã có lỗi hiển thị ngoài dự kiến. Dữ liệu bài học của bạn vẫn được lưu — hãy thử
            tải lại trang hoặc quay về Trang chủ.
          </p>
          <div className="eb-actions">
            <button type="button" className="btn btn-primary" onClick={() => window.location.reload()}>
              Tải lại trang
            </button>
            <button type="button" className="btn" onClick={() => window.location.assign("/")}>
              Về Trang chủ
            </button>
          </div>
        </div>
      </div>
    );
  }
}

// Wrapper lấy pathname làm khoá reset: mỗi lần điều hướng sang route khác, boundary tự gỡ lỗi.
export default function ErrorBoundary({ children }) {
  const location = useLocation();
  return <ErrorBoundaryInner resetKey={location.pathname}>{children}</ErrorBoundaryInner>;
}
