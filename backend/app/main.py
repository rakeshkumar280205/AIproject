"""Application entrypoint for the Enterprise Knowledge Assistant backend."""

from __future__ import annotations

import uvicorn

from app.application.startup import create_application
from app.infrastructure.config import get_settings

app = create_application()


def run() -> None:
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    run()
