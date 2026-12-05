"""Knowledge Assistant API endpoints - Phase 8: RAG Knowledge Assistant."""
import time

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.db.session import get_db
from app.models.knowledge_doc import KnowledgeDoc
from app.schemas.knowledge import (
    AskQuestionRequest,
    AskQuestionResponse,
    ExplainFlagRequest,
    ExplainFlagResponse,
    KnowledgeDocumentCreate,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentResponse,
    KnowledgeDocumentUpdate,
    KnowledgeStatsResponse,
    ReindexRequest,
    ReindexResponse,
)
from app.services.rag.service import rag_service

router = APIRouter()


@router.post("/ask", response_model=AskQuestionResponse, status_code=status.HTTP_200_OK)
async def ask_question(
    request: AskQuestionRequest,
):
    """
    Ask a question to the knowledge assistant.

    FR-KB-1: Term/procedure Q&A (retrieval-only from knowledge base)
    FR-KB-2: Citation for answers (source document/passage for every answer)
    FR-KB-3: Weak retrieval refusal ("I could not find this in the knowledge base")
    FR-KB-5: Bilingual Q&A (Urdu/English input → same language output)
    """
    start_time = time.time()

    try:
        result = await rag_service.ask_question(
            question=request.question,
            language=request.language,
            society=request.society,
        )

        processing_time = (time.time() - start_time) * 1000

        return AskQuestionResponse(
            answer=result["answer"],
            citations=result["citations"],
            confidence=result["confidence"],
            found=result["found"],
            language=request.language,
            processing_time_ms=round(processing_time, 2),
        )

    except Exception as e:
        logger.error(f"Knowledge question failed: {e}")
        raise HTTPException(status_code=500, detail=f"Question processing failed: {str(e)}")


@router.post("/explain-flag", response_model=ExplainFlagResponse)
async def explain_flag(
    request: ExplainFlagRequest,
):
    """
    Explain a specific flag using knowledge base.

    FR-KB-4: Flag explanations (link flags to glossary entries)
    FR-KB-5: Bilingual Q&A
    """
    try:
        result = rag_service.explain_flag(
            flag_title=request.flag_title,
            flag_description=request.flag_description,
            language=request.language,
        )

        # explain_flag is sync, but ask_question is async - need to handle
        if isinstance(result, dict):
            return ExplainFlagResponse(
                answer=result.get("answer", ""),
                citations=result.get("citations", []),
                confidence=result.get("confidence", 0.0),
                found=result.get("found", False),
                language=request.language,
            )
        else:
            # If it's awaitable
            raise HTTPException(status_code=500, detail="Explain flag returned unexpected type")

    except Exception as e:
        logger.error(f"Flag explanation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Flag explanation failed: {str(e)}")


# Admin KB Management Endpoints (FR-KB-6)

@router.post("/documents", response_model=KnowledgeDocumentResponse, status_code=status.HTTP_201_CREATED)
async def add_knowledge_document(
    request: KnowledgeDocumentCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Add a document to knowledge base (admin).

    FR-KB-6: Admin KB management (Add KB docs)
    """
    try:
        # Add to vector store
        kb_id = rag_service.add_knowledge_document(
            title=request.title,
            content=request.content,
            language=request.language,
            society=request.society,
            source=request.source,
            version=request.version,
        )

        # Store in database
        kb_doc = KnowledgeDoc(
            kb_id=kb_id,
            title=request.title,
            source=request.source,
            language=request.language,
            society=request.society,
            version=request.version,
            content=request.content,
            chunk_count=0,  # Will be updated after vector store adds
        )
        db.add(kb_doc)
        await db.commit()
        await db.refresh(kb_doc)

        return KnowledgeDocumentResponse(
            kb_id=kb_doc.kb_id,
            title=kb_doc.title,
            source=kb_doc.source,
            language=kb_doc.language,
            society=kb_doc.society,
            version=kb_doc.version,
            content=kb_doc.content,
            chunk_count=kb_doc.chunk_count,
            created_at=kb_doc.created_at,
            updated_at=kb_doc.updated_at,
        )

    except Exception as e:
        logger.error(f"Add knowledge document failed: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to add document: {str(e)}")


@router.get("/documents", response_model=KnowledgeDocumentListResponse)
async def list_knowledge_documents(
    language: str | None = Query(None, pattern="^(en|ur)$"),
    society: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """
    List knowledge base documents (admin).
    """
    query = select(KnowledgeDoc)

    if language:
        query = query.where(KnowledgeDoc.language == language)
    if society:
        query = query.where(KnowledgeDoc.society == society)

    query = query.order_by(KnowledgeDoc.created_at.desc()).offset(skip).limit(limit)

    result = await db.execute(query)
    documents = result.scalars().all()

    # Get total count
    count_query = select(func.count(KnowledgeDoc.kb_id))
    if language:
        count_query = count_query.where(KnowledgeDoc.language == language)
    if society:
        count_query = count_query.where(KnowledgeDoc.society == society)
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    return KnowledgeDocumentListResponse(
        documents=[
            KnowledgeDocumentResponse(
                kb_id=d.kb_id,
                title=d.title,
                source=d.source,
                language=d.language,
                society=d.society,
                version=d.version,
                content=d.content,
                chunk_count=d.chunk_count,
                created_at=d.created_at,
                updated_at=d.updated_at,
            )
            for d in documents
        ],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/documents/{kb_id}", response_model=KnowledgeDocumentResponse)
async def get_knowledge_document(
    kb_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a single knowledge document."""
    result = await db.execute(select(KnowledgeDoc).where(KnowledgeDoc.kb_id == kb_id))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Knowledge document not found")

    return KnowledgeDocumentResponse(
        kb_id=doc.kb_id,
        title=doc.title,
        source=doc.source,
        language=doc.language,
        society=doc.society,
        version=doc.version,
        content=doc.content,
        chunk_count=doc.chunk_count,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.patch("/documents/{kb_id}", response_model=KnowledgeDocumentResponse)
async def update_knowledge_document(
    kb_id: str,
    request: KnowledgeDocumentUpdate,
    db: AsyncSession = Depends(get_db),
):
    """
    Update a knowledge document (admin).

    FR-KB-6: Admin KB management (Update KB docs, re-index)
    """
    result = await db.execute(select(KnowledgeDoc).where(KnowledgeDoc.kb_id == kb_id))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Knowledge document not found")

    # Update fields
    update_data = request.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(doc, field, value)

    # Re-index in vector store if content changed
    if "content" in update_data:
        rag_service.vector_store.update_document(
            doc_id=kb_id,
            document=doc.content,
            metadata={
                "title": doc.title,
                "language": doc.language,
                "society": doc.society,
                "source": doc.source,
                "version": doc.version,
            },
        )

    await db.commit()
    await db.refresh(doc)

    return KnowledgeDocumentResponse(
        kb_id=doc.kb_id,
        title=doc.title,
        source=doc.source,
        language=doc.language,
        society=doc.society,
        version=doc.version,
        content=doc.content,
        chunk_count=doc.chunk_count,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.delete("/documents/{kb_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_knowledge_document(
    kb_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Delete a knowledge document (admin).

    FR-KB-6: Admin KB management (Remove KB docs)
    """
    result = await db.execute(select(KnowledgeDoc).where(KnowledgeDoc.kb_id == kb_id))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Knowledge document not found")

    # Delete from vector store
    rag_service.vector_store.delete_documents([kb_id])

    # Delete from database
    await db.delete(doc)
    await db.commit()


@router.get("/stats", response_model=KnowledgeStatsResponse)
async def get_knowledge_stats(
    db: AsyncSession = Depends(get_db),
):
    """Get knowledge base statistics."""
    # Get vector store stats
    vs_stats = rag_service.vector_store.get_collection_stats()

    # Get DB stats by language/society
    lang_result = await db.execute(
        select(KnowledgeDoc.language, func.count(KnowledgeDoc.kb_id))
        .group_by(KnowledgeDoc.language)
    )
    by_language = {row[0]: row[1] for row in lang_result.all()}

    society_result = await db.execute(
        select(KnowledgeDoc.society, func.count(KnowledgeDoc.kb_id))
        .group_by(KnowledgeDoc.society)
    )
    by_society = {row[0] or "general": row[1] for row in society_result.all()}

    return KnowledgeStatsResponse(
        total_documents=vs_stats["total_documents"],
        collection_name=vs_stats["collection_name"],
        embedding_model=vs_stats["embedding_model"],
        by_language=by_language,
        by_society=by_society,
    )


@router.post("/reindex", response_model=ReindexResponse)
async def reindex_knowledge_base(
    request: ReindexRequest,
):
    """
    Reindex entire knowledge base (admin).

    FR-KB-6: Admin KB management (re-index)
    """
    docs = [
        {
            "title": d.title,
            "content": d.content,
            "language": d.language,
            "society": d.society,
            "source": d.source,
            "version": d.version,
        }
        for d in request.documents
    ]

    count = rag_service.reindex_knowledge_base(docs)

    return ReindexResponse(
        reindexed_count=count,
        message=f"Successfully reindexed {count} documents",
    )
