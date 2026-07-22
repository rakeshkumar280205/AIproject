"""Background directory watcher that automatically ingests newly added PDFs."""

from __future__ import annotations

import time
import threading
from pathlib import Path
from typing import TYPE_CHECKING
from watchfiles import watch

if TYPE_CHECKING:
    from app.application.container import AppContainer


def start_folder_watcher(container: AppContainer) -> None:
    """Start a background daemon thread watching the dataset directory for new PDFs."""

    def watch_loop():
        # Ensure watch directory exists
        watch_dir = container.settings.dataset_directory
        watch_dir.mkdir(parents=True, exist_ok=True)
        container.logger.info(f"Starting background folder watcher on {watch_dir}")

        recently_processed: dict[str, float] = {}
        try:
            for changes in watch(watch_dir):
                for change_type, filepath_str in changes:
                    filepath = Path(filepath_str)
                    # Look for newly added or modified .pdf files
                    if change_type.name in ("added", "modified") and filepath.suffix.lower() == ".pdf":
                        now = time.time()
                        last_processed = recently_processed.get(filepath_str, 0.0)
                        if now - last_processed < 5.0:
                            continue
                        recently_processed[filepath_str] = now

                        # Wait a moment to ensure write operation completes
                        time.sleep(1.5)
                        container.logger.info(f"Folder watcher detected PDF: {filepath.name}")
                        try:
                            # Ingest the PDF using the ingestion service
                            container.ingestion_service.ingest_pdf(filepath, collection="Engineering")
                            container.logger.info(f"Folder watcher automatically ingested: {filepath.name}")
                        except Exception as e:
                            container.logger.exception(
                                f"Folder watcher automatic ingestion failed for {filepath.name}: {e}"
                            )
        except Exception as e:
            container.logger.exception(f"Folder watcher error: {e}")

    thread = threading.Thread(target=watch_loop, daemon=True)
    thread.start()
