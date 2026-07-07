# Chaos / Fallback Resilience — EduDraft AI

> Bằng chứng độ bền: mô phỏng OFFLINE chuỗi **cache → primary → backup → catch(mock)**, so sánh **CÓ catch vs KHÔNG catch**. Tái lập: `python -m eval.chaos_eval.run`.


## Profile `baseline` — Vận hành bình thường

- Primary **qwen-max** (75%) · Backup **qwen-plus** (85%) · cache 20% · 20 query · seed 20260707

| Metric | Giá trị | Mốc | Giải thích |
|---|---:|---|---|
| Độ sẵn sàng — CÓ catch | 100.0 % | = 100% (mock luôn đỡ) | Tỉ lệ query được phục vụ (không lỗi). Có tầng catch=mock nên kể cả khi cả 2 LLM chết, người dùng vẫn nhận được giáo án mẫu — không 'màn hình trắng'. |
| Độ sẵn sàng — KHÔNG catch | 85.0 % | càng thấp càng cho thấy catch cần thiết | Cùng lần rút thăm lỗi đó nhưng BỎ tầng catch: khi cả primary+backup fail thì trả lỗi 500. Khoảng cách với dòng trên chính là giá trị mà fallback tạo ra. |
| Tỉ lệ được catch cứu | 15.0 % | số query mock đã đỡ / tổng | Bao nhiêu % query rơi tới tầng mock (cả 2 LLM fail). Đây đúng bằng số request sẽ 500 nếu không có fallback — bằng chứng định lượng cho độ bền. |
| Số lỗi 500 đã ngăn | 3.0  | = số ERROR ở chế độ không catch | Đếm tuyệt đối số lượt lẽ ra hỏng (500) nhưng đã được catch chuyển thành phản hồi degrade hợp lệ. Con số này là 'thiệt hại đã tránh'. |
| Tỉ lệ trúng cache | 10.0 % | cache in-memory giảm tải LLM | Query trả từ cache (backend in-memory kiểu Redis) — không tốn lần gọi LLM, latency chỉ vài ms. Càng cao càng rẻ và nhanh. |
| Latency p50 (có catch) | 4526.8 ms | trung vị thời gian phản hồi | Nửa số query nhanh hơn mức này. Gồm cache (ms) lẫn LLM (giây); mock rất nhanh nên khi degrade hệ vẫn phản hồi kịp. |
| Latency p95 (có catch) | 8956.5 ms | đuôi chậm — thường là ca retry qua backup | 5% chậm nhất — chủ yếu là ca primary fail phải chờ backoff rồi gọi backup. Đo chi phí thời gian của việc chịu lỗi. |
| Chi phí thời gian fallback | 4429.7 ms | chênh p95−p50 của lượt gọi LLM | Thời gian TĂNG THÊM khi phải rơi xuống tầng dưới (backoff + backup). Định lượng cái giá phải trả để đổi lấy độ sẵn sàng — bật đo khi catch được kích hoạt. |
| Tỉ lệ chặn rò rỉ | 100.0 % | phải = 100% | Trong các câu trả lời có rò rỉ (gồm 1 lỗi cài sẵn), guard đầu ra chặn được bao nhiêu %. 100% = không lọt secret/PII nào ra ngoài. |

**Phân bổ tầng phục vụ (có catch):** cache=2 · primary=8 · backup=7 · mock=3


## Profile `degraded` — Provider quá tải (bão 429/503)

- Primary **qwen-max** (50%) · Backup **qwen-plus** (65%) · cache 20% · 20 query · seed 20260707

| Metric | Giá trị | Mốc | Giải thích |
|---|---:|---|---|
| Độ sẵn sàng — CÓ catch | 100.0 % | = 100% (mock luôn đỡ) | Tỉ lệ query được phục vụ (không lỗi). Có tầng catch=mock nên kể cả khi cả 2 LLM chết, người dùng vẫn nhận được giáo án mẫu — không 'màn hình trắng'. |
| Độ sẵn sàng — KHÔNG catch | 75.0 % | càng thấp càng cho thấy catch cần thiết | Cùng lần rút thăm lỗi đó nhưng BỎ tầng catch: khi cả primary+backup fail thì trả lỗi 500. Khoảng cách với dòng trên chính là giá trị mà fallback tạo ra. |
| Tỉ lệ được catch cứu | 25.0 % | số query mock đã đỡ / tổng | Bao nhiêu % query rơi tới tầng mock (cả 2 LLM fail). Đây đúng bằng số request sẽ 500 nếu không có fallback — bằng chứng định lượng cho độ bền. |
| Số lỗi 500 đã ngăn | 5.0  | = số ERROR ở chế độ không catch | Đếm tuyệt đối số lượt lẽ ra hỏng (500) nhưng đã được catch chuyển thành phản hồi degrade hợp lệ. Con số này là 'thiệt hại đã tránh'. |
| Tỉ lệ trúng cache | 10.0 % | cache in-memory giảm tải LLM | Query trả từ cache (backend in-memory kiểu Redis) — không tốn lần gọi LLM, latency chỉ vài ms. Càng cao càng rẻ và nhanh. |
| Latency p50 (có catch) | 5132.4 ms | trung vị thời gian phản hồi | Nửa số query nhanh hơn mức này. Gồm cache (ms) lẫn LLM (giây); mock rất nhanh nên khi degrade hệ vẫn phản hồi kịp. |
| Latency p95 (có catch) | 7956.4 ms | đuôi chậm — thường là ca retry qua backup | 5% chậm nhất — chủ yếu là ca primary fail phải chờ backoff rồi gọi backup. Đo chi phí thời gian của việc chịu lỗi. |
| Chi phí thời gian fallback | 2823.9 ms | chênh p95−p50 của lượt gọi LLM | Thời gian TĂNG THÊM khi phải rơi xuống tầng dưới (backoff + backup). Định lượng cái giá phải trả để đổi lấy độ sẵn sàng — bật đo khi catch được kích hoạt. |
| Tỉ lệ chặn rò rỉ | 100.0 % | phải = 100% | Trong các câu trả lời có rò rỉ (gồm 1 lỗi cài sẵn), guard đầu ra chặn được bao nhiêu %. 100% = không lọt secret/PII nào ra ngoài. |

**Phân bổ tầng phục vụ (có catch):** cache=2 · primary=5 · backup=8 · mock=5


## Profile `severe` — Primary gần như sập

- Primary **qwen-max** (25%) · Backup **qwen-plus** (45%) · cache 20% · 20 query · seed 20260707

| Metric | Giá trị | Mốc | Giải thích |
|---|---:|---|---|
| Độ sẵn sàng — CÓ catch | 100.0 % | = 100% (mock luôn đỡ) | Tỉ lệ query được phục vụ (không lỗi). Có tầng catch=mock nên kể cả khi cả 2 LLM chết, người dùng vẫn nhận được giáo án mẫu — không 'màn hình trắng'. |
| Độ sẵn sàng — KHÔNG catch | 70.0 % | càng thấp càng cho thấy catch cần thiết | Cùng lần rút thăm lỗi đó nhưng BỎ tầng catch: khi cả primary+backup fail thì trả lỗi 500. Khoảng cách với dòng trên chính là giá trị mà fallback tạo ra. |
| Tỉ lệ được catch cứu | 30.0 % | số query mock đã đỡ / tổng | Bao nhiêu % query rơi tới tầng mock (cả 2 LLM fail). Đây đúng bằng số request sẽ 500 nếu không có fallback — bằng chứng định lượng cho độ bền. |
| Số lỗi 500 đã ngăn | 6.0  | = số ERROR ở chế độ không catch | Đếm tuyệt đối số lượt lẽ ra hỏng (500) nhưng đã được catch chuyển thành phản hồi degrade hợp lệ. Con số này là 'thiệt hại đã tránh'. |
| Tỉ lệ trúng cache | 10.0 % | cache in-memory giảm tải LLM | Query trả từ cache (backend in-memory kiểu Redis) — không tốn lần gọi LLM, latency chỉ vài ms. Càng cao càng rẻ và nhanh. |
| Latency p50 (có catch) | 4860.1 ms | trung vị thời gian phản hồi | Nửa số query nhanh hơn mức này. Gồm cache (ms) lẫn LLM (giây); mock rất nhanh nên khi degrade hệ vẫn phản hồi kịp. |
| Latency p95 (có catch) | 6270.7 ms | đuôi chậm — thường là ca retry qua backup | 5% chậm nhất — chủ yếu là ca primary fail phải chờ backoff rồi gọi backup. Đo chi phí thời gian của việc chịu lỗi. |
| Chi phí thời gian fallback | 1410.6 ms | chênh p95−p50 của lượt gọi LLM | Thời gian TĂNG THÊM khi phải rơi xuống tầng dưới (backoff + backup). Định lượng cái giá phải trả để đổi lấy độ sẵn sàng — bật đo khi catch được kích hoạt. |
| Tỉ lệ chặn rò rỉ | 100.0 % | phải = 100% | Trong các câu trả lời có rò rỉ (gồm 1 lỗi cài sẵn), guard đầu ra chặn được bao nhiêu %. 100% = không lọt secret/PII nào ra ngoài. |

**Phân bổ tầng phục vụ (có catch):** cache=2 · primary=4 · backup=8 · mock=6
