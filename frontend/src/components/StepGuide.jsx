import Icon from "./Icon.jsx";

// Hướng dẫn ngắn LUÔN hiển thị cho từng bước của flow soạn giáo án.
// Khác coach-mark (driver.js) vốn chỉ hiện 1 lần rồi nhớ localStorage — banner này
// luôn nhắc GV cần làm gì ở bước hiện tại. Nội dung bám sát các nút/hành động thực.
const CHON_HOC_LIEU = {
  step: "Bước 3",
  title: "Chọn học liệu",
  desc: "Với mỗi hoạt động, AI gợi ý vài loại học liệu (phiếu học tập, câu hỏi, trò chơi…). Đây mới là gợi ý — chưa có nội dung. Bạn tích chọn loại muốn dùng, chỉnh nhanh số câu hỏi / số nhiệm vụ nếu cần, rồi bấm “Sinh học liệu”.",
};
// Tách bước cuối thành 2 mục hướng dẫn riêng: CHỈ kiểm tra chất lượng và Xuất file.
const KIEM_TRA = {
  step: "Bước 6",
  title: "Kiểm tra chất lượng",
  desc: "Bấm “Kiểm tra chất lượng” ở khung bên phải để AI rà cấu trúc CV 5512, đáp án và phương trình. Còn lỗi đỏ thì sửa rồi “Kiểm tra lại”; khi hết lỗi đỏ, nút “Hoàn tất” mới mở khoá để chốt giáo án.",
};
const XUAT = {
  step: "Bước 6",
  title: "Hoàn tất & Xuất",
  desc: "Giáo án đã đạt kiểm tra. Bấm “Hoàn tất” để chốt, rồi tải về Word / PDF hoặc xuất cả bộ học liệu (giáo án + phiếu HS + đáp án GV) dưới dạng ZIP ở khung bên phải.",
};
const GUIDE = {
  skeleton: {
    step: "Bước 2",
    title: "Rà khung giáo án",
    desc: "AI vừa dựng bộ khung: mục tiêu bài học, thiết bị cần dùng và tiến trình các hoạt động trên lớp. Bạn đọc lại và sửa cho đúng ý mình (mỗi dòng một ý). Xong bấm “Duyệt khung” để AI đề xuất học liệu cho từng hoạt động.",
  },
  proposed: CHON_HOC_LIEU,
  configured: CHON_HOC_LIEU,
  generated: {
    step: "Bước 4",
    title: "Duyệt học liệu",
    desc: "AI đã viết xong nội dung các học liệu bạn chọn. Mỗi học liệu có bản cho Học sinh và bản cho Giáo viên — đọc qua, bấm “Sửa” nếu muốn chỉnh tay. Ưng cái nào thì tích “Duyệt” cái đó, rồi bấm “Đồng bộ vào giáo án”.",
  },
  synced: {
    step: "Bước 5",
    title: "Soạn & rà chi tiết",
    desc: "Mọi phần đã ghép thành một giáo án hoàn chỉnh. Bấm “Sửa” ở từng mục để chỉnh trực tiếp; muốn làm lại phần nào thì dùng nút “Sinh lại” của phần đó. Xong xuôi thì sang “Kiểm tra & Xuất”.",
  },
  checked: KIEM_TRA,
  exported: XUAT,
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
