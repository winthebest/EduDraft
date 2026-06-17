"""RAG package for semantic retrieval.

This package is intentionally separate from `src.services.retrieval` so the
LangGraph node can keep its current adapter while the retrieval backend moves
from keyword matching to ChromaDB + SentenceTransformer.
"""

