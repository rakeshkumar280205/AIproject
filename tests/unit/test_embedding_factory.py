"""Unit tests for app.infrastructure.llm.ollama factory functions."""

from __future__ import annotations

from app.infrastructure.config import Settings
from app.infrastructure.llm.ollama import create_ollama_embedding_model, create_ollama_llm


def test_create_ollama_llm(test_settings: Settings):
    llm = create_ollama_llm(test_settings)
    assert llm.model == test_settings.ollama_llm_model
    assert llm.base_url == test_settings.ollama_base_url
    assert llm.temperature == test_settings.ollama_temperature


def test_create_ollama_embedding_model(test_settings: Settings):
    embed_model = create_ollama_embedding_model(test_settings)
    assert embed_model.model_name == test_settings.ollama_embedding_model
    assert embed_model.base_url == test_settings.ollama_base_url
