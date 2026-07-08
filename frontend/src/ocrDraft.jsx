import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api } from "./api.js";
import Icon from "./components/Icon.jsx";

// ── Bản nháp "Tạo bài học" + trạng thái trích tài liệu (OCR) TOÀN CỤC ──
// Vì sao ở đây chứ không nằm trong LessonForm: trích PDF mất ~30-40s. Nếu state nằm trong
// component, rời trang giữa chừng là component unmount -> mất sạch (form + phần đang trích),
// không quay lại được, request thành mồ côi. Đưa lên context sống ở gốc app -> rời Dashboard
// rồi quay lại vẫn nguyên trạng; có pill để quay về; huỷ được request bằng AbortController.
//
// Giới hạn CÓ CHỦ ĐÍCH (Nấc 1): fetch đang bay KHÔNG resume qua F5 -> chỉ giữ lại các trường
// GÕ TAY của form trong localStorage; nội dung OCR & file thì F5 mất, phải tải lại.

const DRAFT_LS_KEY = "c2.lessonDraft";

// Khớp MAX_PDF_BYTES backend (src/services/ingest.py = 10 MB) — chặn tại client cho báo liền.
export const MAX_UPLOAD_MB = 10;
const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;

// Route của trang Tạo bài học — pill dẫn về đây.
const FORM_PATH = "/projects/new";

function makeDefaultDraft() {
  let prefs = {};
  try {
    prefs = JSON.parse(localStorage.getItem("c2.prefs")) || {};
  } catch {
    prefs = {};
  }
  return {
    title: "",
    grade_level: prefs.grade_level || 10,
    // App chuẩn hóa 1 bộ sách: Kết nối tri thức (Hóa 10/11/12). Không còn chọn bộ sách.
    textbook_series: "KNTT",
    num_periods: 1,
    template_id: "cv5512",
    lesson_type: "ly_thuyet",
    source_text: "",
  };
}

function makeInitialDraft() {
  const base = makeDefaultDraft();
  try {
    const saved = JSON.parse(localStorage.getItem(DRAFT_LS_KEY));
    // Chỉ khôi phục các trường GÕ TAY (không phải source_text/sourceName — file không resume được).
    if (saved && typeof saved === "object") {
      // KHÔNG khôi phục textbook_series: app chỉ dùng KNTT (giữ nguyên mặc định trên).
      for (const k of ["title", "grade_level", "num_periods", "template_id", "lesson_type"]) {
        if (saved[k] !== undefined) base[k] = saved[k];
      }
    }
  } catch {
    /* bỏ qua */
  }
  return base;
}

const OcrDraftContext = createContext(null);

export function OcrDraftProvider({ children }) {
  const [draft, setDraft] = useState(makeInitialDraft);
  const [sourceName, setSourceName] = useState("");
  const [extracting, setExtracting] = useState(false);
  const [lowConfidence, setLowConfidence] = useState(false);
  const [usedOcr, setUsedOcr] = useState(false);
  const [extractError, setExtractError] = useState("");
  const [contentCheck, setContentCheck] = useState(null); // verdict LLM: đúng Hóa? là bài nào?
  const abortRef = useRef(null);

  // Lưu các trường gõ tay -> F5 giữ lại thông tin đã nhập (không giữ nội dung OCR).
  useEffect(() => {
    try {
      const { title, grade_level, textbook_series, num_periods, template_id, lesson_type } = draft;
      localStorage.setItem(
        DRAFT_LS_KEY,
        JSON.stringify({ title, grade_level, textbook_series, num_periods, template_id, lesson_type }),
      );
    } catch {
      /* localStorage đầy/bị chặn -> vẫn chạy được */
    }
  }, [draft]);

  const clearSource = useCallback(() => {
    setSourceName("");
    setLowConfidence(false);
    setUsedOcr(false);
    setExtractError("");
    setContentCheck(null);
    setDraft((prev) => ({ ...prev, source_text: "" }));
  }, []);

  const cancelExtract = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  // Trích 1 file (PDF -> backend OCR; .txt/.md -> đọc tại client). Chạy trong context nên
  // sống qua điều hướng. Trả về khi xong; caller không cần await để rời trang.
  const extractFile = useCallback(async (file) => {
    if (!file) return;
    setExtractError("");
    setLowConfidence(false);
    setUsedOcr(false);
    setContentCheck(null);

    if (file.size > MAX_UPLOAD_BYTES) {
      setExtractError(
        `File quá lớn (${(file.size / 1024 / 1024).toFixed(1)} MB) — tối đa ${MAX_UPLOAD_MB} MB. ` +
          "Vui lòng chọn file nhỏ hơn.",
      );
      return;
    }

    if (/\.pdf$/i.test(file.name)) {
      const controller = new AbortController();
      abortRef.current = controller;
      setExtracting(true);
      try {
        const res = await api.extractPdf(file, controller.signal);
        setDraft((prev) => ({ ...prev, source_text: res.text || "" }));
        setSourceName(file.name);
        setLowConfidence(Boolean(res.low_confidence));
        setUsedOcr(Boolean(res.used_ocr));
        setContentCheck(res.content_check || null);
        if (res.low_confidence) {
          setExtractError(
            "PDF scan có trang chưa trích được — thử file rõ hơn, hoặc kiểm tra lại ở bước rà giáo án.",
          );
        }
      } catch (err) {
        // Huỷ chủ động (rời trang / bấm Huỷ) -> im lặng, không phải lỗi.
        if (err?.name !== "AbortError") {
          setExtractError(err?.message || "Không trích được text từ PDF.");
        }
      } finally {
        setExtracting(false);
        abortRef.current = null;
      }
      return;
    }

    if (!/\.(txt|md)$/i.test(file.name)) {
      setExtractError("Chỉ hỗ trợ file .pdf, .txt hoặc .md.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      setDraft((prev) => ({ ...prev, source_text: String(reader.result || "") }));
      setSourceName(file.name);
    };
    reader.readAsText(file);
  }, []);

  // Sau khi tạo bài xong -> dọn sạch nháp để lần sau vào form là trắng.
  const resetDraft = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    try {
      localStorage.removeItem(DRAFT_LS_KEY);
    } catch {
      /* bỏ qua */
    }
    setDraft(makeDefaultDraft());
    setSourceName("");
    setExtracting(false);
    setLowConfidence(false);
    setUsedOcr(false);
    setExtractError("");
    setContentCheck(null);
  }, []);

  return (
    <OcrDraftContext.Provider
      value={{
        draft, setDraft,
        sourceName, extracting, lowConfidence, usedOcr, extractError, setExtractError,
        contentCheck,
        extractFile, cancelExtract, clearSource, resetDraft,
      }}
    >
      {children}
    </OcrDraftContext.Provider>
  );
}

export function useOcrDraft() {
  const ctx = useContext(OcrDraftContext);
  if (!ctx) throw new Error("useOcrDraft phải nằm trong <OcrDraftProvider>");
  return ctx;
}

// Pill toàn cục cho luồng Tạo bài học khi GV đã rời trang form:
//  - đang trích  -> "Đang trích tài liệu…" (spinner)
//  - trích xong  -> "Đã trích xong · Mở để soạn bài" (ở LẠI tới khi mở form) — trước đây pill
//    biến mất lúc xong nên GV không biết đã xong, phải tự bấm "Tạo bài học mới".
// Bấm -> về form, thấy đúng trạng thái + thông tin đã nhập. Ẩn khi đang ở form (đã thấy tại chỗ).
export function OcrPill() {
  const { extracting, sourceName } = useOcrDraft();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  if (pathname === FORM_PATH) return null;

  if (extracting) {
    return (
      <button
        type="button"
        className="gen-pill"
        onClick={() => navigate(FORM_PATH)}
        title="Quay lại bài đang trích tài liệu"
      >
        <span className="gen-pill-orb" aria-hidden="true" />
        <span className="gen-pill-label">Đang trích tài liệu…</span>
      </button>
    );
  }

  if (sourceName) {
    return (
      <button
        type="button"
        className="gen-pill gen-pill--done"
        onClick={() => navigate(FORM_PATH)}
        title="Đã trích xong tài liệu — mở để soạn bài"
      >
        <span className="gen-pill-check" aria-hidden="true">
          <Icon name="checkCircle" />
        </span>
        <span className="gen-pill-label">Đã trích xong · Mở để soạn bài</span>
      </button>
    );
  }

  return null;
}
