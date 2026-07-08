import { useEffect, useId, useMemo, useRef, useState } from "react";
import Icon from "./Icon.jsx";

// Bỏ dấu tiếng Việt để lọc gợi ý không phân biệt dấu ("nguyen tu" khớp "nguyên tử").
function fold(s) {
  return (s || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/đ/g, "d");
}

// Combobox chọn tên bài: CHỌN bài trong SGK hoặc TỰ NHẬP tên tùy chỉnh.
// - Gõ -> lọc danh sách bài; bấm ô/mũi tên -> mở danh sách để chọn.
// - Chọn 1 bài -> "đã chọn từ SGK" (title chuẩn). Gõ tên khác không có trong SGK ->
//   "tên bài tự nhập" (custom_title), hệ thống bám tài liệu tải lên làm nguồn chính.
export default function LessonCombobox({ id, value, onChange, options, placeholder, disabled }) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1); // index đang highlight (bàn phím)
  const wrapRef = useRef(null);
  const listRef = useRef(null);
  const listId = useId();

  // Đã chọn đúng 1 bài (value khớp 1 mục) -> title chuẩn từ SGK.
  const isExact = options.includes(value);
  // Có chữ nhưng KHÔNG khớp bài nào -> tên bài tự nhập (custom).
  const hasCustom = Boolean((value || "").trim()) && !isExact;

  const filtered = useMemo(() => {
    const q = fold(value).trim();
    // Trống hoặc đã chốt -> hiện đầy đủ (để xem/đổi bài); đang gõ -> lọc.
    if (!q || isExact) return options;
    return options.filter((o) => fold(o).includes(q));
  }, [value, options, isExact]);

  // Đóng khi bấm ra ngoài.
  useEffect(() => {
    if (!open) return;
    const onDocClick = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [open]);

  // Cuộn item highlight vào tầm nhìn.
  useEffect(() => {
    if (!open || active < 0 || !listRef.current) return;
    listRef.current.querySelector(`[data-i="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active, open]);

  function pick(name) {
    onChange(name); // chọn bài SGK -> title chuẩn
    setOpen(false);
    setActive(-1);
  }
  function keepCustom() {
    // Giữ nguyên chữ đang gõ làm tên bài tự nhập, chỉ đóng danh sách.
    setOpen(false);
    setActive(-1);
  }

  function onKeyDown(e) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!open) setOpen(true);
      setActive((i) => Math.min(i + 1, filtered.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter" && open) {
      if (active >= 0 && filtered[active]) {
        e.preventDefault();
        pick(filtered[active]);
      } else if (hasCustom) {
        e.preventDefault();
        keepCustom();
      }
    } else if (e.key === "Escape") {
      setOpen(false);
      setActive(-1);
    }
  }

  return (
    <div className="combo" ref={wrapRef}>
      <div className="combo-control">
        <input
          id={id}
          className="combo-input"
          value={value}
          disabled={disabled}
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          autoComplete="off"
          placeholder={placeholder}
          onChange={(e) => {
            onChange(e.target.value);
            setOpen(true);
            setActive(-1);
          }}
          // Bấm vào ô -> mở danh sách (kể cả khi đã chọn, để đổi bài dễ dàng).
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
        />
        <button
          type="button"
          className={`combo-toggle${open ? " open" : ""}`}
          aria-label={open ? "Đóng danh sách" : "Chọn hoặc nhập tên bài"}
          title={open ? "Đóng danh sách" : "Chọn hoặc nhập tên bài"}
          tabIndex={-1}
          disabled={disabled}
          onClick={() => {
            setOpen((o) => !o);
            // Mở để đổi bài -> cuộn/đánh dấu tới bài đang chọn.
            setActive(isExact ? options.indexOf(value) : -1);
          }}
        >
          <Icon name="chevronDown" />
        </button>
      </div>

      {open && !disabled && (
        <div className="combo-pop">
          <p className="combo-pop-head">Bài trong SGK</p>
          <ul className="combo-list" id={listId} role="listbox" ref={listRef}>
            {filtered.length === 0 ? (
              <li className="combo-empty">Không có bài khớp trong SGK.</li>
            ) : (
              filtered.map((name, i) => (
                <li key={name}>
                  <button
                    type="button"
                    data-i={i}
                    role="option"
                    aria-selected={name === value}
                    className={`combo-opt${i === active ? " active" : ""}${name === value ? " selected" : ""}`}
                    onMouseEnter={() => setActive(i)}
                    onClick={() => pick(name)}
                  >
                    {name === value && <Icon name="check" className="combo-tick" />}
                    <span>{name}</span>
                  </button>
                </li>
              ))
            )}
          </ul>
          {hasCustom && (
            <div className="combo-custom">
              <p className="combo-custom-q">Không thấy bài cần tìm?</p>
              <button type="button" className="combo-custom-btn" onClick={keepCustom}>
                <Icon name="plus" />
                <span>
                  Dùng tên bài tự nhập: <b>“{(value || "").trim()}”</b>
                </span>
              </button>
            </div>
          )}
        </div>
      )}

      {/* Trạng thái sau khi chốt: đã chọn bài SGK, hoặc đang dùng tên tự nhập. */}
      {!open && isExact && (
        <p className="combo-status ok">
          <Icon name="check" /> Đã chọn từ danh sách SGK
        </p>
      )}
      {!open && hasCustom && (
        <p className="combo-status custom">
          <span className="combo-chip">
            <Icon name="edit" /> Tên bài tự nhập
          </span>
          <span className="combo-status-note">
            Hệ thống sẽ dùng tài liệu bạn tải lên làm nguồn chính.
          </span>
        </p>
      )}
    </div>
  );
}
