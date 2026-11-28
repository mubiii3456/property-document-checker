"""ChromaDB vector store for RAG knowledge base."""
import uuid
from pathlib import Path
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer

from app.config.settings import settings
from app.core.logging import logger


class VectorStore:
    """ChromaDB vector store for knowledge base embeddings."""

    def __init__(self):
        self._client: Optional[chromadb.Client] = None
        self._collection = None
        self._embedding_model: Optional[SentenceTransformer] = None
        self._initialized = False

    def _init_client(self):
        """Initialize ChromaDB client."""
        if self._initialized:
            return

        persist_path = Path(settings.rag.vector_store_path)
        persist_path.mkdir(parents=True, exist_ok=True)

        self._client = chromadb.PersistentClient(
            path=str(persist_path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )

        self._collection = self._client.get_or_create_collection(
            name=settings.rag.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

        # Initialize embedding model
        self._embedding_model = SentenceTransformer(
            settings.rag.embedding_model,
            device=settings.rag.embedding_device,
        )

        self._initialized = True
        logger.info(f"Vector store initialized at {persist_path}")

    @property
    def client(self) -> chromadb.Client:
        if not self._initialized:
            self._init_client()
        return self._client

    @property
    def collection(self):
        if not self._initialized:
            self._init_client()
        return self._collection

    @property
    def embedding_model(self) -> SentenceTransformer:
        if not self._initialized:
            self._init_client()
        return self._embedding_model

    def _get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for texts."""
        embeddings = self.embedding_model.encode(texts, convert_to_tensor=False)
        return embeddings.tolist()

    def add_documents(
        self,
        documents: List[str],
        metadatas: List[Dict[str, Any]],
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        """Add documents to vector store."""
        if not self._initialized:
            self._init_client()

        if ids is None:
            ids = [str(uuid.uuid4()) for _ in documents]

        embeddings = self._get_embeddings(documents)

        self.collection.add(
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids,
        )

        logger.info(f"Added {len(documents)} documents to vector store")
        return ids

    def query(
        self,
        query_text: str,
        top_k: Optional[int] = None,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Query vector store for similar documents."""
        if not self._initialized:
            self._init_client()

        top_k = top_k or settings.rag.top_k
        query_embedding = self._get_embeddings([query_text])[0]

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=filter_metadata,
            include=["documents", "metadatas", "distances"],
        )

        return {
            "documents": results["documents"][0] if results["documents"] else [],
            "metadatas": results["metadatas"][0] if results["metadatas"] else [],
            "distances": results["distances"][0] if results["distances"] else [],
            "ids": results["ids"][0] if results["ids"] else [],
        }

    def delete_documents(self, ids: List[str]) -> None:
        """Delete documents by IDs."""
        if not self._initialized:
            self._init_client()

        self.collection.delete(ids=ids)
        logger.info(f"Deleted {len(ids)} documents from vector store")

    def update_document(
        self,
        doc_id: str,
        document: str,
        metadata: Dict[str, Any],
    ) -> None:
        """Update a document in vector store."""
        if not self._initialized:
            self._init_client()

        embedding = self._get_embeddings([document])[0]

        self.collection.update(
            ids=[doc_id],
            documents=[document],
            embeddings=[embedding],
            metadatas=[metadata],
        )

    def get_collection_stats(self) -> Dict[str, Any]:
        """Get collection statistics."""
        if not self._initialized:
            self._init_client()

        count = self.collection.count()
        return {
            "total_documents": count,
            "collection_name": settings.rag.collection_name,
            "embedding_model": settings.rag.embedding_model,
        }

    def reset_collection(self) -> None:
        """Reset (delete all) collection - for reindexing."""
        if not self._initialized:
            self._init_client()

        self._client.delete_collection(name=settings.rag.collection_name)
        self._collection = self._client.create_collection(
            name=settings.rag.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("Vector store collection reset")


# Global vector store instance
vector_store = VectorStore()