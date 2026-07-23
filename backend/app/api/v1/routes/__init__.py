"""Aggregated API routes for version 1."""

from fastapi import APIRouter

from app.api.v1.routes.admin import router as admin_router
from app.api.v1.routes.analytics import router as analytics_router
from app.api.v1.routes.approvals import router as approvals_router
from app.api.v1.routes.auth import router as auth_router
from app.api.v1.routes.chat import router as chat_router
from app.api.v1.routes.chats import router as chats_router
from app.api.v1.routes.collections import router as collections_router
from app.api.v1.routes.document_versions import router as document_versions_router
from app.api.v1.routes.documents import router as documents_router
from app.api.v1.routes.health import router as health_router
from app.api.v1.routes.idp import router as idp_router
from app.api.v1.routes.ingest import router as ingest_router
from app.api.v1.routes.jobs import router as jobs_router
from app.api.v1.routes.metrics import router as metrics_router
from app.api.v1.routes.notifications import router as notifications_router
from app.api.v1.routes.pdf_highlight import router as pdf_highlight_router
from app.api.v1.routes.prompts import router as prompts_router
from app.api.v1.routes.reports import router as reports_router
from app.api.v1.routes.workflows import router as workflows_router
from app.api.v1.routes.workspace import router as workspace_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(chat_router)
api_router.include_router(chats_router)
api_router.include_router(collections_router)
api_router.include_router(ingest_router)
api_router.include_router(documents_router)
api_router.include_router(document_versions_router)
api_router.include_router(idp_router)
api_router.include_router(jobs_router)
api_router.include_router(workflows_router)
api_router.include_router(reports_router)
api_router.include_router(prompts_router)
api_router.include_router(workspace_router)
api_router.include_router(notifications_router)
api_router.include_router(approvals_router)
api_router.include_router(analytics_router)
api_router.include_router(admin_router)
api_router.include_router(pdf_highlight_router)
api_router.include_router(health_router)
api_router.include_router(metrics_router)
