"""Unit tests for app.application.services.llm_service."""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import MagicMock

import pytest

from app.application.services.llm_service import OllamaLLMService


@dataclass
class MessageObj:
    content: str


@dataclass
class MessageContentResponse:
    message: MessageObj


@dataclass
class DeltaObj:
    text: str


@dataclass
class DeltaWrapperObj:
    delta: DeltaObj


def test_ollama_llm_service_generate(mock_ollama_llm):
    service = OllamaLLMService(llm=mock_ollama_llm, model_name="qwen2.5:3b")

    response = service.generate("Hello world", system_prompt="System prompt")
    assert response.model == "qwen2.5:3b"
    assert response.prompt == "Hello world"
    assert response.response == "This is a mocked answer [1]."
    assert response.metadata["system_prompt"] == "System prompt"
    assert response.metadata["mode"] == "generate"
    assert mock_ollama_llm.last_kwargs["system_prompt"] == "System prompt"


def test_ollama_llm_service_extract_text_variants():
    service = OllamaLLMService(llm=MagicMock(), model_name="qwen2.5:3b")

    # 1. AttributeError / None
    assert service._extract_text(None) == ""

    # 2. Object with .text
    @dataclass
    class TextObj:
        text: str
    assert service._extract_text(TextObj(text="sample text")) == "sample text"

    # 3. Object with .message.content
    msg_obj = MessageContentResponse(message=MessageObj(content="msg text"))
    assert service._extract_text(msg_obj) == "msg text"

    # 4. Fallback string
    assert service._extract_text("raw string response") == "raw string response"


def test_ollama_llm_service_stream(mock_ollama_llm):
    service = OllamaLLMService(llm=mock_ollama_llm, model_name="qwen2.5:3b")

    chunks = service.stream("Stream prompt")
    assert len(chunks) > 0
    full_text = "".join(c.chunk for c in chunks)
    assert full_text == "This is a mocked answer [1]."
    assert chunks[0].metadata["mode"] == "stream"


def test_ollama_llm_service_stream_tokens(mock_ollama_llm):
    service = OllamaLLMService(llm=mock_ollama_llm, model_name="qwen2.5:3b")

    tokens = list(service.stream_tokens("Token stream prompt"))
    assert "".join(tokens) == "This is a mocked answer [1]."


def test_ollama_llm_service_stream_text_variants():
    service = OllamaLLMService(llm=MagicMock(), model_name="qwen2.5:3b")

    assert service._extract_stream_text(None) == ""

    delta_obj = DeltaWrapperObj(delta=DeltaObj(text="delta text"))
    assert service._extract_stream_text(delta_obj) == "delta text"


def test_ollama_llm_service_validation(mock_ollama_llm):
    service = OllamaLLMService(llm=mock_ollama_llm, model_name="qwen2.5:3b")

    with pytest.raises(TypeError):
        service.generate(123)  # type: ignore

    with pytest.raises(ValueError):
        service.generate("   ")


def test_ollama_llm_service_exception():
    mock_llm = MagicMock()
    mock_llm.complete.side_effect = RuntimeError("Ollama connection failed")

    service = OllamaLLMService(llm=mock_llm, model_name="qwen2.5:3b")

    with pytest.raises(RuntimeError) as exc:
        service.generate("Prompt")
    assert "Ollama connection failed" in str(exc.value)
