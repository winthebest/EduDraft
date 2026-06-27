# Benchmark sinh giáo án

Đo chất lượng **hệ thống sinh giáo án** (prompt/model) qua thời gian — KHÁC với cổng chất
lượng lúc chạy (chấm 1 giáo án cho giáo viên). Cùng dùng chung bộ chấm `src/services/evaluator.py`.

## Cách hoạt động
1. Sinh giáo án cho từng case trong `dataset.json` bằng `run_generator` (như nút "Sinh nhanh").
2. Chấm mỗi giáo án bằng `evaluator.evaluate` (rule checks + LLM judge).
3. Gom điểm, lưu vào `results/run_<thời gian>.json`, **so với lần chạy gần nhất**.

## Chạy
```bash
python -m benchmark.run                 # cả bộ, có LLM judge, so lần trước
python -m benchmark.run --limit 1       # 1 case (smoke test nhanh)
python -m benchmark.run --no-judge      # chỉ rule checks (nhanh, không tốn quota judge)
python -m benchmark.run --label "qwen-max + prompt v3"
```

## Quy trình đo regression
1. Chạy baseline trên prompt/model hiện tại → lưu lần chạy 1.
2. Sửa prompt hoặc đổi model.
3. Chạy lại → bảng tự so điểm trung bình AI + tỉ lệ đạt + tổng lỗi với lần trước (▲/▼).
4. Tệ đi thì hoàn tác; tốt hơn thì giữ.

## Lưu ý
- Cần **API key thật** thì điểm mới có nghĩa. Không có key → generator dùng mock, harness in cảnh báo.
- Sinh giáo án tốn thời gian/quota (~vài chục giây/case). Tăng dần `dataset.json` khi cần độ phủ.
- `results/*.json` là lịch sử để so sánh — có thể giữ trong repo hoặc bỏ qua tùy bạn.
```
