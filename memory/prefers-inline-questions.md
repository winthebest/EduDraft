---
name: prefers-inline-questions
description: User prefers inline prose questions over the AskUserQuestion popup UI
metadata:
  type: feedback
---

User đã từ chối (reject/interrupt) tool AskUserQuestion 2 lần liên tiếp, mỗi lần thay bằng câu hỏi gõ thẳng vào chat.

**Why:** Có vẻ popup multiple-choice gây gián đoạn; user thích trao đổi hội thoại trực tiếp hơn.

**How to apply:** Mặc định hỏi làm rõ bằng văn xuôi inline (đưa lựa chọn dạng gạch đầu dòng + khuyến nghị) thay vì gọi AskUserQuestion. Chỉ dùng AskUserQuestion nếu user yêu cầu rõ.
