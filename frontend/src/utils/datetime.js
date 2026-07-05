// Định dạng ngày giờ theo GIỜ VIỆT NAM (Asia/Ho_Chi_Minh), cố định bất kể máy người xem
// đặt timezone nào. Backend lưu naive UTC và serialize KHÔNG kèm hậu tố timezone (vd
// "2026-07-05T03:00:00") -> new Date(...) mặc định hiểu là giờ LOCAL của trình duyệt, lệch
// đúng 7 tiếng. toUtcDate() gắn 'Z' để ép hiểu là UTC trước khi format về giờ VN.

const VN_TZ = "Asia/Ho_Chi_Minh";

// Parse chuỗi thời gian từ backend thành Date UTC chuẩn.
// - Có sẵn timezone (Z / +hh:mm) hoặc là chuỗi ISO do FE tự tạo (toISOString) -> giữ nguyên.
// - Chuỗi có phần GIỜ nhưng THIẾU timezone (naive UTC của backend) -> gắn 'Z'.
// - Chuỗi chỉ có NGÀY ("2026-07-05") -> để nguyên (JS parse là UTC midnight sẵn).
export function toUtcDate(value) {
  if (value == null || value === "") return null;
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;
  let s = String(value).trim();
  const hasTz = /[zZ]$|[+-]\d{2}:?\d{2}$/.test(s);
  const hasTime = s.includes(":");
  if (hasTime && !hasTz) {
    s = s.replace(" ", "T") + "Z"; // space->T cho Safari/iOS; +Z = coi là UTC
  }
  const d = new Date(s);
  return Number.isNaN(d.getTime()) ? null : d;
}

// "05/07/2026 10:30:00" — ngày + giờ đầy đủ theo giờ VN (24h).
export function formatDateTime(value, opts = {}) {
  const d = toUtcDate(value);
  if (!d) return "";
  return d.toLocaleString("vi-VN", { hour12: false, timeZone: VN_TZ, ...opts });
}

// "05/07/2026" — chỉ ngày theo giờ VN.
export function formatDate(value, opts = {}) {
  const d = toUtcDate(value);
  if (!d) return "";
  return d.toLocaleDateString("vi-VN", { timeZone: VN_TZ, ...opts });
}

// "10:30 · 05/07/2026" — giờ trước, gọn (bỏ giây) theo giờ VN. Dùng ở khung chat nhóm.
export function formatMsgTime(value) {
  const d = toUtcDate(value);
  if (!d) return "";
  const p = new Intl.DateTimeFormat("vi-VN", {
    timeZone: VN_TZ,
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  })
    .formatToParts(d)
    .reduce((acc, part) => ((acc[part.type] = part.value), acc), {});
  return `${p.hour}:${p.minute} · ${p.day}/${p.month}/${p.year}`;
}
