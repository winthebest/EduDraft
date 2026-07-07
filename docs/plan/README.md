# 📐 Plan & Spec — EduDraft AI

Tài liệu **PLAN/SPEC 2.0** cho từng feature chính (theo format PaperPulse). Mỗi feature: `_SPEC_2.0.md` (mục tiêu · kiến trúc · schema · API · guardrails · gaps) + `_PLAN_2.0.md` (tech stack · env · state/graph · phases · rủi ro · milestones).

| Feature | SPEC | PLAN | Code nguồn |
|---|---|---|---|
| **Lesson Generator** — LangGraph sinh giáo án (khung→học liệu→quiz→judge, safety gate, regen loop) | [SPEC](lesson-generator/lesson-generator_SPEC_2.0.md) | [PLAN](lesson-generator/lesson-generator_PLAN_2.0.md) | `src/agents/`, `services/generator.py` |
| **RAG Grounding** — chunk 5512 → embed DashScope v4 → Chroma bucket + citation | [SPEC](rag-grounding/rag-grounding_SPEC_2.0.md) | [PLAN](rag-grounding/rag-grounding_PLAN_2.0.md) | `src/rag/`, `services/citations.py` |
| **PDF OCR & Validation** — trích PDF (OCR vision/Azure, phát hiện garble) + kiểm nội dung | [SPEC](pdf-ocr-validation/pdf-ocr-validation_SPEC_2.0.md) | [PLAN](pdf-ocr-validation/pdf-ocr-validation_PLAN_2.0.md) | `services/ingest.py`, `content_check.py` |
| **Slide Studio** — sinh slide plan từ giáo án (Markdown/prompt) | [SPEC](slide-studio/slide-studio_SPEC_2.0.md) | [PLAN](slide-studio/slide-studio_PLAN_2.0.md) | `services/slides.py` |
| **Quality Evaluation** — checklist 13 tiêu chí + LLM judge + review_flags | [SPEC](quality-evaluation/quality-evaluation_SPEC_2.0.md) | [PLAN](quality-evaluation/quality-evaluation_PLAN_2.0.md) | `services/checklist.py`, `evaluator.py` |
