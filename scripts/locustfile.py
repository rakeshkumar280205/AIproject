"""Locust load testing script for Enterprise Knowledge Assistant."""

from __future__ import annotations

import random
from locust import HttpUser, between, task


QUESTIONS = [
    "What is the maximum operating temperature specification of the controller?",
    "What cooling mechanisms are required for high temperature operations?",
    "What is the rated input power supply voltage for the module?",
    "How is controller redundancy configured in the network?",
    "What is the maximum communication bus speed for field devices?",
    "Which authentication scheme is required for secure API endpoints?",
    "What are the default rate limiting thresholds for API calls?",
    "What personal protective equipment is mandatory on the factory floor?",
]


class RAGUser(HttpUser):
    wait_time = between(1, 3)

    @task(3)
    def health_check(self):
        self.client.get("/api/v1/health")

    @task(5)
    def ask_chat_question(self):
        question = random.choice(QUESTIONS)
        self.client.post(
            "/api/v1/chat",
            json={"question": question, "collection": "Engineering"},
            headers={"Content-Type": "application/json"},
        )

    @task(2)
    def list_documents(self):
        self.client.get("/api/v1/documents")
