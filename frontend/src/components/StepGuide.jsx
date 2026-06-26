import Icon from "./Icon.jsx";

// Hướng dẫn ngắn LUÔN hiển thị cho từng bước của flow soạn giáo án.
// Khác coach-mark (driver.js) vốn chỉ hiện 1 lần rồi nhớ localStorage — banner này
// luôn nhắc GV cần làm gì ở bước hiện tại. Nội dung bám sát các nút/hành động thực.
const CHON_HOC_LIEU = {
  step: "Bước 3",
  title: "Chọn học liệu",
  desc: "AI gợi ý loại học liệu cho mỗi hoạt động (chưa sinh nội dung). Tích chọn cái cần dùng, chỉnh số câu hỏi / số nhiệm vụ nếu muốn, rồi bấm “Sinh học liệu”.",
};
const KIEM_TRA_XUAT = {
  step: "Bước 6",
  title: "Kiểm tra & Xuất",
  desc: "Bấm “Kiểm tra chất lượng” (cấu trúc CV 5512, đáp án, phương trình). Hết lỗi đỏ thì bấm “Hoàn tất” để mở khóa tải Word / PDF hoặc xuất trọn bộ (ZIP).",
};
const GUIDE = {
  skeleton: {
    step: "Bước 2",
    title: "Rà khung giáo án",
    desc: "Đây là KHUNG sườn: mục tiêu, thiết bị, tiến trình các hoạt động (mỗi dòng một ý). Soát cho đúng ý, rồi bấm “Duyệt khung” để AI đề xuất học liệu cho từng hoạt động.",
  },
  proposed: CHON_HOC_LIEU,
  configured: CHON_HOC_LIEU,
  generated: {
    step: "Bước 4",
    title: "Duyệt học liệu",
    desc: "AI đã sinh nội dung. Xem bản Học sinh / Giáo viên, bấm “Sửa” để chỉnh tay chỗ chưa ưng, tích “Duyệt” từng mục, rồi bấm “Đồng bộ vào giáo án”.",
  },
  synced: {
    step: "Bước 5",
    title: "Soạn & rà chi tiết",
    desc: "Toàn bộ giáo án đã ghép lại. Bấm “Sửa” ở mỗi mục để chỉnh trực tiếp; mỗi cột có nút “Sinh lại” riêng. Ổn rồi chuyển sang “Kiểm tra & Xuất”.",
  },
  checked: KIEM_TRA_XUAT,
  exported: KIEM_TRA_XUAT,
};

export default function StepGuide({ stage }) {
  const g = GUIDE[stage];
  if (!g) return null;
  return (
    <div className="step-guide" role="note">
      <span className="step-guide-ic" aria-hidden="true">
        <Icon name="bulb" />
      </span>
      <p className="step-guide-text">
        <b>
          {g.step} — {g.title}:
        </b>{" "}
        {g.desc}
      </p>
    </div>
  );
}
