"""Global exception handling for the FastAPI application."""

from __future__ import annotations

from typing import Any, Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.application.services.ingestion_service import IngestionError
from app.infrastructure.document_processing.pdf_reader_service import PDFReaderError


def register_exception_handlers(app: FastAPI, logger: Any) -> None:
    """Register application-wide exception handlers."""

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.bind(request_id=request_id, status_code=exc.status_code).warning("http_exception")
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "request_id": request_id},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.bind(request_id=request_id, errors=exc.errors()).warning("validation_failed")
        return JSONResponse(
            status_code=422,
            content={"detail": exc.errors(), "request_id": request_id},
        )

    @app.exception_handler(IngestionError)
    async def ingestion_exception_handler(request: Request, exc: IngestionError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.bind(request_id=request_id).exception("ingestion_error")
        return JSONResponse(
            status_code=500,
            content={"detail": str(exc), "request_id": request_id},
        )

    @app.exception_handler(PDFReaderError)
    async def pdf_reader_exception_handler(request: Request, exc: PDFReaderError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.bind(request_id=request_id).exception("pdf_reader_error")
        return JSONResponse(
            status_code=400,
            content={"detail": str(exc), "request_id": request_id},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.bind(request_id=request_id).exception("unhandled_exception")
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": request_id},
        )
