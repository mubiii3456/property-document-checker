"""RAG Knowledge Assistant Service."""
import asyncio
import uuid
from typing import Any
from functools import wraps

import httpx

from app.config.settings import settings
from app.core.logging import logger
from app.services.rag.vector_store import vector_store


def retry_with_backoff(max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
    """Decorator for retrying async functions with exponential backoff."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        delay = min(base_delay * (2 ** attempt), max_delay)
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries} failed for {func.__name__}: {e}. "
                            f"Retrying in {delay:.1f}s..."
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(f"All {max_retries} attempts failed for {func.__name__}: {e}")
            raise last_exception
        return wrapper
    return decorator


class RAGService:
    """RAG service for property knowledge assistant."""

    def __init__(self):
        self.vector_store = vector_store

    def add_knowledge_document(
        self,
        title: str,
        content: str,
        language: str = "en",
        society: str | None = None,
        source: str | None = None,
        version: str | None = None,
    ) -> str:
        """Add a document to knowledge base with chunking."""
        # Simple chunking by paragraphs (can be improved)
        chunks = self._chunk_text(content)
        metadatas = [
            {
                "title": title,
                "language": language,
                "society": society,
                "source": source,
                "version": version,
                "chunk_index": i,
                "total_chunks": len(chunks),
            }
            for i in range(len(chunks))
        ]
        ids = [f"{uuid.uuid4()}" for _ in chunks]

        self.vector_store.add_documents(chunks, metadatas, ids)
        logger.info(f"Added knowledge document: {title} ({len(chunks)} chunks)")
        return ids[0]  # Return first chunk ID as document ID

    def _chunk_text(self, text: str, max_chunk_size: int = 500) -> list[str]:
        """Split text into chunks."""
        paragraphs = text.split("\n\n")
        chunks = []
        current_chunk = ""

        for para in paragraphs:
            if len(current_chunk) + len(para) > max_chunk_size and current_chunk:
                chunks.append(current_chunk.strip())
                current_chunk = para
            else:
                current_chunk += "\n\n" + para if current_chunk else para

        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks if chunks else [text]

    async def ask_question(
        self,
        question: str,
        language: str = "en",
        society: str | None = None,
    ) -> dict[str, Any]:
        """Answer question using RAG."""
        # Build filter
        filter_metadata = {"language": language}
        if society:
            filter_metadata["society"] = society

        # Retrieve relevant passages
        results = self.vector_store.query(
            query_text=question,
            top_k=settings.rag.top_k,
            filter_metadata=filter_metadata,
        )

        documents = results.get("documents", [])
        metadatas = results.get("metadatas", [])
        distances = results.get("distances", [])

        if not documents:
            return {
                "answer": "I could not find this in the knowledge base.",
                "citations": [],
                "confidence": 0.0,
                "found": False,
            }

        # Check similarity threshold
        relevant_docs = []
        relevant_meta = []
        for doc, meta, dist in zip(documents, metadatas, distances):
            similarity = 1 - dist  # Cosine similarity
            if similarity >= settings.rag.similarity_threshold:
                relevant_docs.append(doc)
                relevant_meta.append(meta)

        if not relevant_docs:
            return {
                "answer": "I could not find this in the knowledge base.",
                "citations": [],
                "confidence": 0.0,
                "found": False,
            }

        # Build context for LLM
        context = "\n\n".join([
            f"[Source: {meta.get('title', 'Unknown')}] {doc}"
            for doc, meta in zip(relevant_docs, relevant_meta)
        ])

        # Generate answer using LLM
        answer = await self._generate_answer(question, context, language)

        # Prepare citations
        citations = [
            {
                "title": meta.get("title", "Unknown"),
                "source": meta.get("source"),
                "language": meta.get("language"),
                "society": meta.get("society"),
                "chunk_index": meta.get("chunk_index"),
            }
            for meta in relevant_meta
        ]

        avg_similarity = sum(1 - d for d in distances[:len(relevant_docs)]) / len(relevant_docs)

        return {
            "answer": answer,
            "citations": citations,
            "confidence": avg_similarity,
            "found": True,
        }

    @retry_with_backoff(max_retries=3, base_delay=1.0)
    async def _call_llm_api(self, prompt: str, language: str) -> str:
        """Call LLM API with retry logic."""
        api_key = settings.rag.llm_api_key
        base_url = settings.rag.llm_base_url or "https://api.openai.com/v1"
        model = settings.rag.llm_model

        if not api_key:
            return "Knowledge base configured but LLM API key not set. Please configure RAG__LLM_API_KEY."

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "You are a helpful property document assistant."},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": 1000,
            "temperature": 0.2,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            result = response.json()
            return result["choices"][0]["message"]["content"].strip()

    async def _generate_answer(
        self,
        question: str,
        context: str,
        language: str,
    ) -> str:
        """Generate answer using LLM with retry."""
        # Language-specific prompt
        lang_instruction = "Answer in Urdu." if language == "ur" else "Answer in English."

        prompt = f"""You are a property document assistant. Answer the question using ONLY the provided context.

{lang_instruction}

Context:
{context}

Question: {question}

Instructions:
- Answer ONLY from the provided context
- If the context doesn't contain the answer, say "I could not find this in the knowledge base"
- Cite sources using [Source: title] format
- Use simple language, avoid legal jargon
- If explaining a flag, link to relevant glossary terms"""

        try:
            return await self._call_llm_api(prompt, language)
        except Exception as e:
            logger.error(f"LLM generation failed after retries: {e}")
            return f"Error generating answer: {str(e)}"

    def explain_flag(
        self,
        flag_title: str,
        flag_description: str,
        language: str = "en",
    ) -> dict[str, Any]:
        """Explain a specific flag using knowledge base."""
        question = f"Explain this property document flag: {flag_title}. {flag_description}"
        return self.ask_question(question, language)

    def reindex_knowledge_base(self, documents: list[dict[str, Any]]) -> int:
        """Reindex entire knowledge base."""
        self.vector_store.reset_collection()
        count = 0

        for doc in documents:
            self.add_knowledge_document(
                title=doc.get("title", "Untitled"),
                content=doc.get("content", ""),
                language=doc.get("language", "en"),
                society=doc.get("society"),
                source=doc.get("source"),
                version=doc.get("version"),
            )
            count += 1

        logger.info(f"Reindexed knowledge base with {count} documents")
        return count


# Global RAG service instance
rag_service = RAGService()
