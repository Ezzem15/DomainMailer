"""Qt Background Worker thread for periodic campaign sending engine ticks without blocking the GUI."""

from __future__ import annotations
import time
import logging
from typing import Optional
from PySide6.QtCore import QThread, Signal

from domain_mailer.services.campaign_execution_service import CampaignExecutionService

logger = logging.getLogger("domain_mailer.worker")

class CampaignSendWorker(QThread):
    """
    Background worker that runs the CampaignExecutionService sending loop.
    Ticks every `interval_seconds` (default 3s) to process due messages,
    update sequence progress, and emit real-time signals to the GUI.
    """
    tick_completed = Signal(int)  # processed_count
    campaign_status_changed = Signal(int, str)  # campaign_id, status
    error_occurred = Signal(str)

    def __init__(self, interval_seconds: float = 3.0, parent=None):
        super().__init__(parent)
        self.interval_seconds = interval_seconds
        self._is_running = True

    def stop(self):
        """Signal the worker thread to stop gracefully."""
        self._is_running = False

    def run(self):
        logger.info("CampaignSendWorker background loop started (interval=%.1fs)", self.interval_seconds)
        while self._is_running:
            try:
                processed = CampaignExecutionService.process_due_messages(limit_batch=10)
                if processed > 0:
                    self.tick_completed.emit(processed)
            except Exception as e:
                logger.error("Error during campaign send worker tick: %s", str(e), exc_info=True)
                self.error_occurred.emit(str(e))

            # Sleep in smaller increments for responsive shutdown
            steps = int(self.interval_seconds / 0.2)
            for _ in range(max(1, steps)):
                if not self._is_running:
                    break
                time.sleep(0.2)

        logger.info("CampaignSendWorker background loop stopped.")
