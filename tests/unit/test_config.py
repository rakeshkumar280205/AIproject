"""Unit tests for app.infrastructure.config.config."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.infrastructure.config.config import Settings, get_settings


def test_default_settings():
    settings = Settings()
    assert settings.app_name == "Enterprise Knowledge Assistant"
    assert settings.api_prefix == "/api/v1"
    assert settings.chunk_size == 1024
    assert settings.chunk_overlap == 128
    assert settings.top_k_retrieval == 3
    assert settings.sqlite_url.startswith("sqlite:///")
    assert settings.host == settings.api_host
    assert settings.port == settings.api_port


def test_directory_path_validation(tmp_path: Path):
    settings = Settings(
        dataset_directory=tmp_path / "data",
        chroma_persist_directory=str(tmp_path / "chroma"),
    )
    assert settings.dataset_directory == tmp_path / "data"
    assert settings.chroma_persist_directory == tmp_path / "chroma"

    with pytest.raises((ValidationError, TypeError)) as exc:
        Settings(dataset_directory=123)  # Invalid type
    assert "Directory paths must be strings or Path instances" in str(exc.value)


def test_ollama_base_url_validation():
    settings = Settings(ollama_base_url="http://localhost:11434/")
    assert settings.ollama_base_url == "http://localhost:11434"

    with pytest.raises(ValidationError) as exc:
        Settings(ollama_base_url="")
    assert "ollama_base_url cannot be empty" in str(exc.value)

    with pytest.raises(ValidationError) as exc:
        Settings(ollama_base_url="invalid_url")
    assert "ollama_base_url must be a valid HTTP or HTTPS URL" in str(exc.value)


def test_model_name_validation():
    with pytest.raises(ValidationError) as exc:
        Settings(ollama_llm_model="   ")
    assert "Model names cannot be empty" in str(exc.value)

    with pytest.raises(ValidationError) as exc:
        Settings(ollama_embedding_model="  ")
    assert "Model names cannot be empty" in str(exc.value)


def test_log_level_validation():
    settings = Settings(log_level="debug")
    assert settings.log_level == "DEBUG"

    with pytest.raises(ValidationError) as exc:
        Settings(log_level="INVALID_LEVEL")
    assert "log_level must be one of" in str(exc.value)


def test_api_host_validation():
    with pytest.raises(ValidationError) as exc:
        Settings(api_host="")
    assert "api_host cannot be empty" in str(exc.value)

    with pytest.raises(ValidationError) as exc:
        Settings(api_host="127.0.0.1 8000")
    assert "api_host cannot contain whitespace" in str(exc.value)


def test_allowed_origins_validation():
    settings = Settings(allowed_origins=[" http://localhost:3000 ", ""])
    assert settings.allowed_origins == ["http://localhost:3000"]

    with pytest.raises(ValidationError) as exc:
        Settings(allowed_origins=[" ", ""])
    assert "allowed_origins must contain at least one origin" in str(exc.value)


def test_chunk_overlap_validation():
    with pytest.raises(ValidationError) as exc:
        Settings(chunk_size=100, chunk_overlap=100)
    assert "chunk_overlap must be smaller than chunk_size" in str(exc.value)


def test_get_settings_caching():
    settings_1 = get_settings()
    settings_2 = get_settings()
    assert settings_1 is settings_2
