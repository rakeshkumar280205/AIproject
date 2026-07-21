"""Application service for local Ollama-backed text generation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from app.core.logging import get_logger
from app.core.metrics import OLLAMA_ERRORS_TOTAL
from app.domain.models.llm import LLMGenerationResponse, LLMStreamChunk
from app.domain.services.llm_service import LLMService as LLMServiceProtocol


class OllamaLLM(Protocol):
    """Minimal Ollama-compatible interface for unit-testable generation."""

    def complete(self, prompt: str, **kwargs: object) -> Any:
        """Return a completion response object."""

    def stream_complete(self, prompt: str, **kwargs: object) -> Any:
        """Return an iterator/generator of streaming response objects."""


@dataclass(slots=True)
class OllamaLLMService(LLMServiceProtocol):
    """Generate text with a configurable local Ollama model.

    The service is intentionally narrow: it only wraps prompt generation and streaming, and does
    not perform retrieval or RAG orchestration.
    """

    llm: OllamaLLM
    model_name: str
    logger: Any | None = None

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="llm")

    def generate(self, prompt: str, system_prompt: str | None = None) -> LLMGenerationResponse:
        """Generate a structured non-streaming completion."""

        self._validate_prompt(prompt)
        structured_logger = self._logger.bind(model=self.model_name)
        structured_logger.info("llm_generation_started")

        try:
            response = self._call_complete(prompt=prompt, system_prompt=system_prompt)
        except Exception as err:
            OLLAMA_ERRORS_TOTAL.labels(error_type=type(err).__name__).inc()
            structured_logger.exception("llm_generation_failed")
            raise

        text = self._extract_text(response)
        structured_response = LLMGenerationResponse(
            model=self.model_name,
            prompt=prompt,
            response=text,
            created_at=datetime.now(tz=UTC),
            metadata=self._build_metadata(system_prompt=system_prompt, mode="generate"),
        )
        structured_logger.bind(response_length=len(text)).info("llm_generation_completed")
        return structured_response

    def stream(self, prompt: str, system_prompt: str | None = None) -> tuple[LLMStreamChunk, ...]:
        """Stream a structured completion and return the collected chunks."""

        self._validate_prompt(prompt)
        structured_logger = self._logger.bind(model=self.model_name)
        structured_logger.info("llm_stream_started")

        chunks: list[LLMStreamChunk] = []
        try:
            stream_result = self._call_stream_complete(prompt=prompt, system_prompt=system_prompt)
            for raw_chunk in stream_result:
                chunk_text = self._extract_stream_text(raw_chunk)
                if not chunk_text:
                    continue
                chunks.append(
                    LLMStreamChunk(
                        model=self.model_name,
                        prompt=prompt,
                        chunk=chunk_text,
                        created_at=datetime.now(tz=UTC),
                        metadata=self._build_metadata(system_prompt=system_prompt, mode="stream"),
                    )
                )
        except Exception as err:
            OLLAMA_ERRORS_TOTAL.labels(error_type=type(err).__name__).inc()
            structured_logger.exception("llm_stream_failed")
            raise

        structured_logger.bind(chunk_count=len(chunks)).info("llm_stream_completed")
        return tuple(chunks)

    def stream_tokens(self, prompt: str, system_prompt: str | None = None):
        """Yield individual text tokens directly from Ollama streaming generator."""

        self._validate_prompt(prompt)
        structured_logger = self._logger.bind(model=self.model_name)
        structured_logger.info("llm_stream_tokens_started")

        try:
            stream_result = self._call_stream_complete(prompt=prompt, system_prompt=system_prompt)
            for raw_chunk in stream_result:
                chunk_text = self._extract_stream_text(raw_chunk)
                if chunk_text:
                    yield chunk_text
        except Exception as err:
            OLLAMA_ERRORS_TOTAL.labels(error_type=type(err).__name__).inc()
            structured_logger.exception("llm_stream_tokens_failed")
            raise

    def _call_complete(self, prompt: str, system_prompt: str | None) -> Any:
        kwargs: dict[str, object] = {}
        if system_prompt:
            kwargs["system_prompt"] = system_prompt
        return self.llm.complete(prompt, **kwargs)

    def _call_stream_complete(self, prompt: str, system_prompt: str | None) -> Any:
        kwargs: dict[str, object] = {}
        if system_prompt:
            kwargs["system_prompt"] = system_prompt
        return self.llm.stream_complete(prompt, **kwargs)

    @staticmethod
    def _extract_text(response: Any) -> str:
        if response is None:
            return ""
        if hasattr(response, "text"):
            return str(response.text)
        if hasattr(response, "message") and hasattr(response.message, "content"):
            return str(response.message.content)
        return str(response)

    @staticmethod
    def _extract_stream_text(chunk: Any) -> str:
        if chunk is None:
            return ""
        if hasattr(chunk, "delta") and hasattr(chunk.delta, "text"):
            return str(chunk.delta.text)
        if hasattr(chunk, "text"):
            return str(chunk.text)
        if hasattr(chunk, "message") and hasattr(chunk.message, "content"):
            return str(chunk.message.content)
        return str(chunk)

    @staticmethod
    def _build_metadata(system_prompt: str | None, mode: str) -> dict[str, str]:
        metadata = {"mode": mode}
        if system_prompt:
            metadata["system_prompt"] = system_prompt
        return metadata

    @staticmethod
    def _validate_prompt(prompt: str) -> None:
        if not isinstance(prompt, str):
            raise TypeError("prompt must be a string")
        if not prompt.strip():
            raise ValueError("prompt cannot be empty")
