"""Qt Background Workers for AI sequence generation without blocking the GUI."""

from __future__ import annotations
from typing import Optional, Any
from PySide6.QtCore import QThread, Signal
from domain_mailer.services.ai_service import AIService

class FullSequenceWorker(QThread):
    finished = Signal(dict)
    error = Signal(str)

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        domain: str,
        price: int | float | str,
        master_prompt: str = "",
        verified_data: Optional[dict[str, str]] = None,
        lead_info: Optional[dict[str, str]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.domain = domain
        self.price = price
        self.master_prompt = master_prompt
        self.verified_data = verified_data
        self.lead_info = lead_info

    def run(self):
        try:
            res = AIService.generate_email_sequence(
                base_url=self.base_url,
                api_key=self.api_key,
                model=self.model,
                domain=self.domain,
                price=self.price,
                master_prompt=self.master_prompt,
                verified_data=self.verified_data,
                lead_info=self.lead_info,
            )
            self.finished.emit(res)
        except Exception as ex:
            self.error.emit(str(ex))

class SingleStepWorker(QThread):
    finished = Signal(int, dict)
    error = Signal(int, str)

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        domain: str,
        price: int | float | str,
        step_number: int,
        master_prompt: str = "",
        existing_steps: Optional[list[dict[str, Any]]] = None,
        verified_data: Optional[dict[str, str]] = None,
        lead_info: Optional[dict[str, str]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.domain = domain
        self.price = price
        self.step_number = step_number
        self.master_prompt = master_prompt
        self.existing_steps = existing_steps
        self.verified_data = verified_data
        self.lead_info = lead_info

    def run(self):
        try:
            res = AIService.generate_single_step(
                base_url=self.base_url,
                api_key=self.api_key,
                model=self.model,
                domain=self.domain,
                price=self.price,
                step_number=self.step_number,
                master_prompt=self.master_prompt,
                existing_steps=self.existing_steps,
                verified_data=self.verified_data,
                lead_info=self.lead_info,
            )
            self.finished.emit(self.step_number, res)
        except Exception as ex:
            self.error.emit(self.step_number, str(ex))

class VariantGeneratorWorker(QThread):
    finished = Signal(int, list)
    error = Signal(int, str)

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        domain: str,
        price: int | float | str,
        step_number: int,
        original_subject: str,
        original_body: str,
        test_mode: str = "Subject Only",
        variant_count: int = 2,
        master_prompt: str = "",
        verified_data: Optional[dict[str, str]] = None,
        lead_info: Optional[dict[str, str]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.domain = domain
        self.price = price
        self.step_number = step_number
        self.original_subject = original_subject
        self.original_body = original_body
        self.test_mode = test_mode
        self.variant_count = variant_count
        self.master_prompt = master_prompt
        self.verified_data = verified_data
        self.lead_info = lead_info

    def run(self):
        try:
            res = AIService.generate_variants(
                base_url=self.base_url,
                api_key=self.api_key,
                model=self.model,
                domain=self.domain,
                price=self.price,
                original_subject=self.original_subject,
                original_body=self.original_body,
                test_mode=self.test_mode,
                variant_count=self.variant_count,
                master_prompt=self.master_prompt,
                verified_data=self.verified_data,
                lead_info=self.lead_info,
            )
            self.finished.emit(self.step_number, res)
        except Exception as ex:
            self.error.emit(self.step_number, str(ex))
