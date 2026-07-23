"""Unit tests for app.application.services.query_rewriter."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.application.services.query_rewriter import LLMQueryRewriter


def test_query_rewriter_skip_heuristic():
    mock_llm = MagicMock()
    rewriter = LLMQueryRewriter(llm_service=mock_llm)

    # Question with 8 or more words ending with "?" should skip rewrite
    long_question = "What is the maximum operating temperature specification of the controller?"
    res = rewriter.rewrite(long_question)

    assert res == long_question
    mock_llm.generate.assert_not_called()


def test_query_rewriter_short_question():
    mock_llm = MagicMock()
    mock_response = MagicMock()
    mock_response.response = "Rewritten query: Max operating temperature of controller"
    mock_llm.generate.return_value = mock_response

    rewriter = LLMQueryRewriter(llm_service=mock_llm)
    short_question = "temp limit?"

    res = rewriter.rewrite(short_question)

    assert res == "Max operating temperature of controller"
    mock_llm.generate.assert_called_once()


def test_query_rewriter_clean_output_prefixes():
    rewriter = LLMQueryRewriter(llm_service=MagicMock())

    assert rewriter._clean_output('Rewritten query: "hello world"') == "hello world"
    assert rewriter._clean_output("Query: 'test query'") == "test query"
    assert rewriter._clean_output("Question: plain text") == "plain text"
    assert rewriter._clean_output("Result: clean result") == "clean result"


def test_query_rewriter_exception_fallback():
    mock_llm = MagicMock()
    mock_llm.generate.side_effect = RuntimeError("Ollama network error")
    rewriter = LLMQueryRewriter(llm_service=mock_llm)

    res = rewriter.rewrite("short q")

    assert res == "short q"


def test_query_rewriter_generate_hyde():
    mock_llm = MagicMock()
    mock_response = MagicMock()
    mock_response.response = "The controller operates up to 70C."
    mock_llm.generate.return_value = mock_response

    rewriter = LLMQueryRewriter(llm_service=mock_llm)
    hyde = rewriter.generate_hyde("What temperature?")

    assert hyde == "The controller operates up to 70C."


def test_query_rewriter_generate_hyde_fallback():
    mock_llm = MagicMock()
    mock_llm.generate.side_effect = RuntimeError("HyDE failure")

    rewriter = LLMQueryRewriter(llm_service=mock_llm)
    hyde = rewriter.generate_hyde("What temperature?")

    assert hyde == ""
