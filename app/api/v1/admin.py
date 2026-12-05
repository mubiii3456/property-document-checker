"""Admin API endpoints - Phase 9: Administration & Configuration."""
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.core.logging import logger
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.case import Case
from app.models.document import Document
from app.models.flag import Flag
from app.models.knowledge_doc import KnowledgeDoc
from app.models.rule_result import RuleResult
from app.schemas.admin import (
    AuditLogListResponse,
    AuditLogResponse,
    BusinessRuleUpdate,
    ConfigResponse,
    ConfigSection,
    ConfigUpdateRequest,
    FlagFeedbackRequest,
    FlagFeedbackResponse,
    FlagSeverityUpdate,
    MatchingConfigUpdate,
    OCRConfigUpdate,
    RAGConfigUpdate,
    SecurityConfigUpdate,
    StorageConfigUpdate,
    SystemStatsResponse,
    UnitConversionUpdate,
)
from app.services.rag.service import rag_service

router = APIRouter()


def _get_client_info(request: Request) -> tuple[str | None, str | None]:
    """Extract client IP and user agent from request."""
    ip = request.client.host if request.client else None
    # Check for forwarded headers (behind proxy)
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        ip = forwarded_for.split(",")[0].strip()
    user_agent = request.headers.get("User-Agent")
    return ip, user_agent


async def _log_action(
    db: AsyncSession,
    action: str,
    case_id: str | None = None,
    user_id: str | None = None,
    details: dict[str, Any] | None = None,
    request: Request | None = None,
) -> None:
    """Log an admin action to audit log."""
    ip, user_agent = (None, None)
    if request:
        ip, user_agent = _get_client_info(request)

    log = AuditLog(
        log_id=f"LOG-{__import__('uuid').uuid4().hex[:8].upper()}",
        action=action,
        case_id=case_id,
        user_id=user_id,
        details=details or {},
        ip_address=ip,
        user_agent=user_agent,
    )
    db.add(log)
    await db.flush()


@router.get("/config", response_model=ConfigResponse)
async def get_config():
    """
    Get current configuration.

    FR-AD-1: Rule/threshold config - view all configurable settings.
    """
    return ConfigResponse(
        matching={
            "name_fuzzy_threshold": settings.matching.name_fuzzy_threshold,
            "area_tolerance_percent": settings.matching.area_tolerance_percent,
            "encumbrance_check_enabled": settings.matching.encumbrance_check_enabled,
            "date_order_check_enabled": settings.matching.date_order_check_enabled,
        },
        ocr={
            "primary_backend": settings.ocr.primary_backend,
            "fallback_backends": settings.ocr.fallback_backends,
            "vision_llm_model": settings.ocr.vision_llm_model,
            "paddleocr_lang": settings.ocr.paddleocr_lang,
            "tesseract_lang": settings.ocr.tesseract_lang,
            "confidence_threshold": settings.ocr.confidence_threshold,
        },
        rag={
            "embedding_model": settings.rag.embedding_model,
            "embedding_device": settings.rag.embedding_device,
            "vector_store_path": settings.rag.vector_store_path,
            "collection_name": settings.rag.collection_name,
            "top_k": settings.rag.top_k,
            "similarity_threshold": settings.rag.similarity_threshold,
            "llm_model": settings.rag.llm_model,
        },
        storage={
            "upload_dir": settings.storage.upload_dir,
            "max_file_size_mb": settings.storage.max_file_size_mb,
            "max_files_per_case": settings.storage.max_files_per_case,
            "allowed_extensions": settings.storage.allowed_extensions,
            "encrypt_at_rest": settings.storage.encrypt_at_rest,
            "delete_after_session": settings.storage.delete_after_session,
            "session_timeout_hours": settings.storage.session_timeout_hours,
        },
        security={
            "algorithm": settings.security.algorithm,
            "access_token_expire_minutes": settings.security.access_token_expire_minutes,
            "cnic_mask_digits": settings.security.cnic_mask_digits,
        },
        unit_conversion=settings.unit_conversion,
        flag_severity=settings.flag_severity,
        business_rules=settings.business_rules,
    )


@router.patch("/config", response_model=ConfigResponse)
async def update_config(
    request: ConfigUpdateRequest,
    req: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Update configuration (rule thresholds, unit tables, etc.).

    FR-AD-1: Rule/threshold config - edit thresholds, severity, unit tables via UI.
    """
    # Update the appropriate section
    if request.section == ConfigSection.MATCHING:
        update = MatchingConfigUpdate(**request.data)
        if update.name_fuzzy_threshold is not None:
            settings.matching.name_fuzzy_threshold = update.name_fuzzy_threshold
        if update.area_tolerance_percent is not None:
            settings.matching.area_tolerance_percent = update.area_tolerance_percent
        if update.encumbrance_check_enabled is not None:
            settings.matching.encumbrance_check_enabled = update.encumbrance_check_enabled
        if update.date_order_check_enabled is not None:
            settings.matching.date_order_check_enabled = update.date_order_check_enabled

    elif request.section == ConfigSection.OCR:
        update = OCRConfigUpdate(**request.data)
        if update.primary_backend is not None:
            settings.ocr.primary_backend = update.primary_backend
        if update.fallback_backends is not None:
            settings.ocr.fallback_backends = update.fallback_backends
        if update.vision_llm_model is not None:
            settings.ocr.vision_llm_model = update.vision_llm_model
        if update.paddleocr_lang is not None:
            settings.ocr.paddleocr_lang = update.paddleocr_lang
        if update.tesseract_lang is not None:
            settings.ocr.tesseract_lang = update.tesseract_lang
        if update.confidence_threshold is not None:
            settings.ocr.confidence_threshold = update.confidence_threshold

    elif request.section == ConfigSection.RAG:
        update = RAGConfigUpdate(**request.data)
        if update.embedding_model is not None:
            settings.rag.embedding_model = update.embedding_model
        if update.embedding_device is not None:
            settings.rag.embedding_device = update.embedding_device
        if update.top_k is not None:
            settings.rag.top_k = update.top_k
        if update.similarity_threshold is not None:
            settings.rag.similarity_threshold = update.similarity_threshold
        if update.llm_model is not None:
            settings.rag.llm_model = update.llm_model

    elif request.section == ConfigSection.STORAGE:
        update = StorageConfigUpdate(**request.data)
        if update.max_file_size_mb is not None:
            settings.storage.max_file_size_mb = update.max_file_size_mb
        if update.max_files_per_case is not None:
            settings.storage.max_files_per_case = update.max_files_per_case
        if update.allowed_extensions is not None:
            settings.storage.allowed_extensions = update.allowed_extensions
        if update.encrypt_at_rest is not None:
            settings.storage.encrypt_at_rest = update.encrypt_at_rest
        if update.delete_after_session is not None:
            settings.storage.delete_after_session = update.delete_after_session
        if update.session_timeout_hours is not None:
            settings.storage.session_timeout_hours = update.session_timeout_hours

    elif request.section == ConfigSection.SECURITY:
        update = SecurityConfigUpdate(**request.data)
        if update.algorithm is not None:
            settings.security.algorithm = update.algorithm
        if update.access_token_expire_minutes is not None:
            settings.security.access_token_expire_minutes = update.access_token_expire_minutes
        if update.cnic_mask_digits is not None:
            settings.security.cnic_mask_digits = update.cnic_mask_digits

    elif request.section == ConfigSection.UNIT_CONVERSION:
        update = UnitConversionUpdate(**request.data)
        settings.unit_conversion = update.units

    elif request.section == ConfigSection.FLAG_SEVERITY:
        update = FlagSeverityUpdate(**request.data)
        settings.flag_severity = update.severities

    elif request.section == ConfigSection.BUSINESS_RULES:
        update = BusinessRuleUpdate(**request.data)
        if update.rule_id in settings.business_rules:
            rule = settings.business_rules[update.rule_id]
            if update.enabled is not None:
                rule["enabled"] = update.enabled
            if update.severity is not None:
                rule["severity"] = update.severity
            if update.fuzzy_threshold is not None:
                rule["fuzzy_threshold"] = update.fuzzy_threshold
            if update.tolerance is not None:
                rule["tolerance"] = update.tolerance
            if update.months is not None:
                rule["months"] = update.months
            if update.confidence_threshold is not None:
                rule["confidence_threshold"] = update.confidence_threshold
        else:
            raise HTTPException(status_code=404, detail=f"Rule {update.rule_id} not found")

    else:
        raise HTTPException(status_code=400, detail=f"Unknown config section: {request.section}")

    # Log the configuration change
    await _log_action(
        db=db,
        action="config_update",
        details={
            "section": request.section.value,
            "changes": request.data,
        },
        request=req,
    )
    await db.commit()

    logger.info(f"Configuration updated: {request.section.value}")

    # Return updated config
    return await get_config()


@router.get("/logs", response_model=AuditLogListResponse)
async def get_audit_logs(
    action: str | None = Query(None, description="Filter by action type"),
    case_id: str | None = Query(None, description="Filter by case ID"),
    user_id: str | None = Query(None, description="Filter by user ID"),
    start_date: datetime | None = Query(None, description="Filter by start date"),
    end_date: datetime | None = Query(None, description="Filter by end date"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """
    Get audit logs.

    FR-AD-2: Processing audit logs - timestamps, doc types, rule results (no content).
    """
    query = select(AuditLog).order_by(AuditLog.created_at.desc())

    if action:
        query = query.where(AuditLog.action == action)
    if case_id:
        query = query.where(AuditLog.case_id == case_id)
    if user_id:
        query = query.where(AuditLog.user_id == user_id)
    if start_date:
        query = query.where(AuditLog.created_at >= start_date)
    if end_date:
        query = query.where(AuditLog.created_at <= end_date)

    # Get total count
    count_query = select(func.count(AuditLog.log_id))
    if action:
        count_query = count_query.where(AuditLog.action == action)
    if case_id:
        count_query = count_query.where(AuditLog.case_id == case_id)
    if user_id:
        count_query = count_query.where(AuditLog.user_id == user_id)
    if start_date:
        count_query = count_query.where(AuditLog.created_at >= start_date)
    if end_date:
        count_query = count_query.where(AuditLog.created_at <= end_date)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # Get paginated results
    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    logs = result.scalars().all()

    return AuditLogListResponse(
        logs=[
            AuditLogResponse(
                log_id=log.log_id,
                action=log.action,
                case_id=log.case_id,
                user_id=log.user_id,
                details=log.details,
                ip_address=log.ip_address,
                user_agent=log.user_agent,
                created_at=log.created_at,
            )
            for log in logs
        ],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.delete("/logs", status_code=status.HTTP_204_NO_CONTENT)
async def clear_audit_logs(
    before_date: datetime | None = Query(None, description="Delete logs before this date"),
    db: AsyncSession = Depends(get_db),
):
    """Clear old audit logs (admin maintenance)."""
    query = delete(AuditLog)
    if before_date:
        query = query.where(AuditLog.created_at < before_date)

    result = await db.execute(query)
    await db.commit()

    logger.info(f"Cleared {result.rowcount} audit logs")
    return


@router.get("/stats", response_model=SystemStatsResponse)
async def get_system_stats(
    db: AsyncSession = Depends(get_db),
):
    """Get system statistics for admin dashboard."""
    # Total cases
    cases_result = await db.execute(select(func.count(Case.case_id)))
    total_cases = cases_result.scalar() or 0

    # Total documents
    docs_result = await db.execute(select(func.count(Document.doc_id)))
    total_documents = docs_result.scalar() or 0

    # Total flags by severity
    flags_result = await db.execute(
        select(Flag.severity, func.count(Flag.flag_id))
        .group_by(Flag.severity)
    )
    flags_by_severity = {row[0].value: row[1] for row in flags_result.all()}
    total_flags = sum(flags_by_severity.values())

    # Rule results
    rules_result = await db.execute(
        select(RuleResult.result, func.count(RuleResult.rule_id))
        .group_by(RuleResult.result)
    )
    rules_by_result = {row[0].value: row[1] for row in rules_result.all()}
    total_rules_evaluated = sum(rules_by_result.values())

    # Knowledge base docs
    kb_result = await db.execute(select(func.count(KnowledgeDoc.kb_id)))
    total_knowledge_docs = kb_result.scalar() or 0

    # Storage used (approximate)
    storage_result = await db.execute(select(func.sum(Document.file_size)))
    total_bytes = storage_result.scalar() or 0
    storage_used_mb = round(total_bytes / (1024 * 1024), 2)

    # Average processing time (placeholder - would need actual tracking)
    avg_processing_time_ms = 0.0

    return SystemStatsResponse(
        total_cases=total_cases,
        total_documents=total_documents,
        total_flags=total_flags,
        flags_by_severity=flags_by_severity,
        total_rules_evaluated=total_rules_evaluated,
        rules_by_result=rules_by_result,
        total_knowledge_docs=total_knowledge_docs,
        storage_used_mb=storage_used_mb,
        avg_processing_time_ms=avg_processing_time_ms,
    )


@router.post("/reindex")
async def reindex_knowledge(
    req: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Reindex knowledge base from database.

    FR-AD-1: Admin can re-index KB from stored documents.
    """
    # Get all knowledge docs from database
    result = await db.execute(select(KnowledgeDoc))
    docs = result.scalars().all()

    if not docs:
        return {"message": "No knowledge documents to reindex", "count": 0}

    # Prepare for reindex
    doc_list = [
        {
            "title": doc.title,
            "content": doc.content,
            "language": doc.language,
            "society": doc.society,
            "source": doc.source,
            "version": doc.version,
        }
        for doc in docs
    ]

    # Reindex
    count = rag_service.reindex_knowledge_base(doc_list)

    # Log the action
    await _log_action(
        db=db,
        action="kb_reindex",
        details={"reindexed_count": count},
        request=req,
    )
    await db.commit()

    return {"message": f"Successfully reindexed {count} documents", "count": count}


# Flag feedback endpoint (FR-AD-3) - already exists in matching.py as PATCH /matching/{case_id}/flags/{flag_id}
# This is an alias for convenience

@router.post("/flags/{flag_id}/feedback", response_model=FlagFeedbackResponse)
async def submit_flag_feedback(
    flag_id: str,
    request: FlagFeedbackRequest,
    req: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Submit user feedback on a flag.

    FR-AD-3: User feedback on flags - useful / not useful / wrong per flag.
    """
    from sqlalchemy import select

    from app.models.flag import Flag

    result = await db.execute(select(Flag).where(Flag.flag_id == flag_id))
    flag = result.scalar_one_or_none()

    if not flag:
        raise HTTPException(status_code=404, detail="Flag not found")

    flag.user_feedback = request.feedback
    await db.flush()
    await db.refresh(flag)

    # Log feedback
    await _log_action(
        db=db,
        action="flag_feedback",
        case_id=flag.case_id,
        details={"flag_id": flag_id, "feedback": request.feedback},
        request=req,
    )
    await db.commit()

    return FlagFeedbackResponse(
        flag_id=flag.flag_id,
        feedback=flag.user_feedback,
        updated_at=flag.updated_at,
    )
