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

// Combobox chọn tên bài: gõ để lọc HOẶC mở danh sách bấm chọn; vẫn nhập tự do được.
export default function LessonCombobox({ id, value, onChange, options, placeholder, disabled }) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1); // index đang highlight (bàn phím)
  const wrapRef = useRef(null);
  const listRef = useRef(null);
  const listId = useId();

  // Đã chọn đúng 1 bài (value khớp 1 mục) -> coi là "đã chốt".
  const isExact = options.includes(value);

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
    onChange(name);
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
    } else if (e.key === "Enter" && open && active >= 0 && filtered[active]) {
      e.preventDefault();
      pick(filtered[active]);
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
          onFocus={() => {
            // Đã chốt 1 bài -> click vào ô KHÔNG tự bung (tránh phiền);
            // muốn đổi bài thì bấm nút mũi tên hoặc gõ sửa.
            if (!isExact) setOpen(true);
          }}
          onKeyDown={onKeyDown}
        />
        <button
          type="button"
          className={`combo-toggle${open ? " open" : ""}${isExact && !open ? " hint" : ""}`}
          aria-label={open ? "Đóng danh sách" : "Mở danh sách bài"}
          title={isExact ? "Chọn bài khác" : "Mở danh sách bài"}
          tabIndex={-1}
          disabled={disabled}
          onClick={() => {
            setOpen((o) => !o);
            // Mở để đổi bài -> cuộn/đánh dấu tới bài đang chọn.
            setActive(isExact ? options.indexOf(value) : -1);
          }}
        >
          <Icon name="chevronDown" />
          {isExact && !open && <span className="combo-tip">Chọn bài khác</span>}
        </button>
      </div>

      {open && !disabled && (
        <ul className="combo-pop" id={listId} role="listbox" ref={listRef}>
          {filtered.length === 0 ? (
            <li className="combo-empty">Không có bài khớp — bạn có thể gõ tên bài tự do.</li>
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
      )}
    </div>
  );
}
