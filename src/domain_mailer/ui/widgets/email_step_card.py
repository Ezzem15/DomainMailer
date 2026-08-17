"""Collapsible, editable email card widget for DomainMailer sequence steps."""

from __future__ import annotations
from typing import Optional, Callable
from datetime import datetime
from PySide6.QtCore import Qt, Signal, QDateTime
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QComboBox,
    QSpinBox,
    QDateTimeEdit,
    QFrame,
    QSizePolicy,
)
from domain_mailer.services.spin_service import SpinService

class EmailStepCard(QFrame):
    """Editable card for an individual sequence step with timing controls and regeneration trigger."""
    
    step_changed = Signal(int) # emits step_number on change
    regenerate_requested = Signal(int) # emits step_number

    STEP_TITLES = {
        1: "Initial Email",
        2: "Follow-up 1",
        3: "Follow-up 2",
        4: "Follow-up 3",
        5: "Follow-up 4 / Final",
    }

    def __init__(self, step_number: int, parent=None):
        super().__init__(parent)
        self.step_number = step_number
        self.step_type = "Initial" if step_number == 1 else "FollowUp"
        self._is_collapsed = False
        self._block_signals = False
        self._ab_testing_enabled = False
        self._ab_test_mode = "Subject Only"
        self._spin_text_enabled = False
        self._variants_data: list[dict] = []

        self._init_ui()

    def _init_ui(self):
        self.setProperty("class", "card")
        self.setStyleSheet("""
            EmailStepCard {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 10px;
            }
        """)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(16, 14, 16, 16)
        self.main_layout.setSpacing(12)

        # Header Row
        header_row = QHBoxLayout()
        header_row.setSpacing(8)

        step_badge = QLabel(f"Step {self.step_number}")
        step_badge.setStyleSheet("""
            background-color: #EFF6FF;
            color: #2563EB;
            font-size: 11px;
            font-weight: 700;
            padding: 4px 8px;
            border-radius: 6px;
        """)
        header_row.addWidget(step_badge)

        self.title_label = QLabel(self.STEP_TITLES.get(self.step_number, f"Step {self.step_number}"))
        self.title_label.setStyleSheet("font-size: 14px; font-weight: 700; color: #0F172A;")
        header_row.addWidget(self.title_label)

        self.status_pill = QLabel("Draft")
        self.status_pill.setStyleSheet("font-size: 11px; color: #64748B; background-color: #F1F5F9; padding: 2px 8px; border-radius: 4px;")
        header_row.addWidget(self.status_pill)

        # Subtle A/B badge
        self.ab_badge = QLabel("A/B")
        self.ab_badge.setStyleSheet("""
            font-size: 11px;
            font-weight: 700;
            color: #7C3AED;
            background-color: #F5F3FF;
            border: 1px solid #DDD6FE;
            padding: 2px 6px;
            border-radius: 4px;
        """)
        self.ab_badge.hide()
        header_row.addWidget(self.ab_badge)

        # Subtle Spin badge
        self.spin_badge = QLabel("Spin")
        self.spin_badge.setStyleSheet("""
            font-size: 11px;
            font-weight: 700;
            color: #059669;
            background-color: #ECFDF5;
            border: 1px solid #A7F3D0;
            padding: 2px 6px;
            border-radius: 4px;
        """)
        self.spin_badge.hide()
        header_row.addWidget(self.spin_badge)

        header_row.addStretch()

        self.regen_btn = QPushButton("↺ Regenerate")
        self.regen_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #2563EB;
                border: 1px solid #BFDBFE;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #EFF6FF;
            }
            QPushButton:disabled {
                color: #94A3B8;
                border-color: #E2E8F0;
            }
        """)
        self.regen_btn.clicked.connect(lambda: self.regenerate_requested.emit(self.step_number))
        header_row.addWidget(self.regen_btn)

        self.collapse_btn = QPushButton("▼")
        self.collapse_btn.setFixedSize(24, 24)
        self.collapse_btn.setStyleSheet("border: none; background: transparent; color: #64748B; font-weight: bold;")
        self.collapse_btn.clicked.connect(self.toggle_collapse)
        header_row.addWidget(self.collapse_btn)

        self.main_layout.addLayout(header_row)

        # Content container
        self.content_widget = QWidget()
        content_layout = QVBoxLayout(self.content_widget)
        content_layout.setContentsMargins(0, 4, 0, 0)
        content_layout.setSpacing(10)

        # Timing Row (only for follow-ups)
        if self.step_number > 1:
            timing_row = QHBoxLayout()
            timing_row.setSpacing(8)

            timing_label = QLabel("Send:")
            timing_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569;")
            timing_row.addWidget(timing_label)

            self.timing_mode_combo = QComboBox()
            self.timing_mode_combo.addItems(["After", "Specific Date & Time"])
            self.timing_mode_combo.setStyleSheet("font-size: 12px; padding: 4px 8px;")
            self.timing_mode_combo.currentIndexChanged.connect(self._on_timing_mode_changed)
            timing_row.addWidget(self.timing_mode_combo)

            # "After" container
            self.after_container = QWidget()
            after_layout = QHBoxLayout(self.after_container)
            after_layout.setContentsMargins(0, 0, 0, 0)
            after_layout.setSpacing(6)

            self.delay_spin = QSpinBox()
            self.delay_spin.setRange(1, 365)
            default_delays = {2: 3, 3: 4, 4: 5, 5: 7}
            self.delay_spin.setValue(default_delays.get(self.step_number, 3))
            self.delay_spin.setStyleSheet("font-size: 12px; padding: 4px;")
            self.delay_spin.valueChanged.connect(self._on_field_changed)
            after_layout.addWidget(self.delay_spin)

            self.unit_combo = QComboBox()
            self.unit_combo.addItems(["Days", "Hours", "Minutes", "Weeks"])
            self.unit_combo.setStyleSheet("font-size: 12px; padding: 4px 8px;")
            self.unit_combo.currentIndexChanged.connect(self._on_field_changed)
            after_layout.addWidget(self.unit_combo)

            timing_row.addWidget(self.after_container)

            # "Specific Date & Time" container
            self.datetime_edit = QDateTimeEdit(QDateTime.currentDateTime().addDays(self.step_number))
            self.datetime_edit.setCalendarPopup(True)
            self.datetime_edit.setDisplayFormat("yyyy-MM-dd HH:mm")
            self.datetime_edit.setStyleSheet("font-size: 12px; padding: 4px;")
            self.datetime_edit.dateTimeChanged.connect(self._on_field_changed)
            self.datetime_edit.hide()
            timing_row.addWidget(self.datetime_edit)

            timing_row.addStretch()
            content_layout.addLayout(timing_row)

        # Subject field
        subj_layout = QVBoxLayout()
        subj_layout.setSpacing(4)
        subj_lbl = QLabel("Subject")
        subj_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #334155;")
        self.subject_input = QLineEdit()
        self.subject_input.setPlaceholderText(f"Subject line for {self.STEP_TITLES.get(self.step_number)}...")
        self.subject_input.setStyleSheet("font-size: 13px; padding: 8px 10px; border: 1px solid #CBD5E1; border-radius: 6px;")
        self.subject_input.textChanged.connect(self._on_field_changed)
        subj_layout.addWidget(subj_lbl)
        subj_layout.addWidget(self.subject_input)
        content_layout.addLayout(subj_layout)

        # Body field
        body_layout = QVBoxLayout()
        body_layout.setSpacing(4)
        body_lbl = QLabel("Body")
        body_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #334155;")
        self.body_edit = QPlainTextEdit()
        self.body_edit.setPlaceholderText("Email body content. Supports {{first_name}}, {{company}}, {{domain}}, etc.")
        self.body_edit.setMinimumHeight(110)
        self.body_edit.setStyleSheet("font-size: 13px; padding: 8px 10px; border: 1px solid #CBD5E1; border-radius: 6px; font-family: sans-serif;")
        self.body_edit.textChanged.connect(self._on_field_changed)
        body_layout.addWidget(body_lbl)
        body_layout.addWidget(self.body_edit)
        content_layout.addLayout(body_layout)

        self.main_layout.addWidget(self.content_widget)

    def _on_timing_mode_changed(self):
        if self.step_number > 1:
            mode = self.timing_mode_combo.currentText()
            if mode == "After":
                self.after_container.show()
                self.datetime_edit.hide()
            else:
                self.after_container.hide()
                self.datetime_edit.show()
        self._on_field_changed()

    def _on_field_changed(self):
        if not self._block_signals:
            has_content = bool(self.subject_input.text().strip() or self.body_edit.toPlainText().strip())
            if has_content:
                self.status_pill.setText("Ready")
                self.status_pill.setStyleSheet("font-size: 11px; color: #16A34A; background-color: #DCFCE7; padding: 2px 8px; border-radius: 4px; font-weight: 600;")
            else:
                self.status_pill.setText("Empty")
                self.status_pill.setStyleSheet("font-size: 11px; color: #94A3B8; background-color: #F1F5F9; padding: 2px 8px; border-radius: 4px;")
            
            # Spin badge check
            has_spin = SpinService.contains_spin_syntax(self.subject_input.text()) or SpinService.contains_spin_syntax(self.body_edit.toPlainText())
            self.spin_badge.setVisible(has_spin or self._spin_text_enabled)
            self.ab_badge.setVisible(self._ab_testing_enabled)

            self.step_changed.emit(self.step_number)

    def set_ab_badge(self, enabled: bool):
        self._ab_testing_enabled = enabled
        self.ab_badge.setVisible(enabled)

    def set_spin_badge(self, enabled: bool):
        self._spin_text_enabled = enabled
        has_spin = SpinService.contains_spin_syntax(self.subject_input.text()) or SpinService.contains_spin_syntax(self.body_edit.toPlainText())
        self.spin_badge.setVisible(enabled or has_spin)

    def toggle_collapse(self):
        self._is_collapsed = not self._is_collapsed
        self.content_widget.setVisible(not self._is_collapsed)
        self.collapse_btn.setText("▶" if self._is_collapsed else "▼")

    def set_loading(self, loading: bool):
        self.regen_btn.setEnabled(not loading)
        if loading:
            self.regen_btn.setText("Generating...")
        else:
            self.regen_btn.setText("↺ Regenerate")

    def get_step_data(self) -> dict:
        data = {
            "step_number": self.step_number,
            "step_type": self.step_type,
            "subject": self.subject_input.text(),
            "body": self.body_edit.toPlainText(),
            "timing_mode": "After",
            "delay_value": 0,
            "delay_unit": "Days",
            "scheduled_datetime": None,
            "ab_testing_enabled": self._ab_testing_enabled,
            "ab_test_mode": self._ab_test_mode,
            "spin_text_enabled": self._spin_text_enabled,
            "variants": self._variants_data,
        }
        if self.step_number > 1:
            mode = self.timing_mode_combo.currentText()
            data["timing_mode"] = mode
            if mode == "After":
                data["delay_value"] = self.delay_spin.value()
                data["delay_unit"] = self.unit_combo.currentText()
            else:
                py_dt = self.datetime_edit.dateTime().toPython()
                data["scheduled_datetime"] = py_dt
        return data

    def load_step_data(self, step_data: dict):
        self._block_signals = True
        try:
            self.subject_input.setText(step_data.get("subject", "") or "")
            self.body_edit.setPlainText(step_data.get("body", "") or "")
            self._ab_testing_enabled = bool(step_data.get("ab_testing_enabled", False))
            self._ab_test_mode = str(step_data.get("ab_test_mode", "Subject Only") or "Subject Only")
            self._spin_text_enabled = bool(step_data.get("spin_text_enabled", False))
            self._variants_data = list(step_data.get("variants", []) or [])

            if self.step_number > 1:
                mode = step_data.get("timing_mode", "After") or "After"
                idx = self.timing_mode_combo.findText(mode)
                if idx != -1:
                    self.timing_mode_combo.setCurrentIndex(idx)

                if mode == "After":
                    self.after_container.show()
                    self.datetime_edit.hide()
                    self.delay_spin.setValue(int(step_data.get("delay_value", 3) or 3))
                    unit = step_data.get("delay_unit", "Days") or "Days"
                    uidx = self.unit_combo.findText(unit)
                    if uidx != -1:
                        self.unit_combo.setCurrentIndex(uidx)
                else:
                    self.after_container.hide()
                    self.datetime_edit.show()
                    sched = step_data.get("scheduled_datetime")
                    if isinstance(sched, datetime):
                        self.datetime_edit.setDateTime(QDateTime(sched))
                    elif isinstance(sched, str) and sched:
                        try:
                            dt = datetime.fromisoformat(sched)
                            self.datetime_edit.setDateTime(QDateTime(dt))
                        except Exception:
                            pass

            has_content = bool(self.subject_input.text().strip() or self.body_edit.toPlainText().strip())
            if has_content:
                self.status_pill.setText("Ready")
                self.status_pill.setStyleSheet("font-size: 11px; color: #16A34A; background-color: #DCFCE7; padding: 2px 8px; border-radius: 4px; font-weight: 600;")
            else:
                self.status_pill.setText("Empty")
                self.status_pill.setStyleSheet("font-size: 11px; color: #94A3B8; background-color: #F1F5F9; padding: 2px 8px; border-radius: 4px;")

            has_spin = SpinService.contains_spin_syntax(self.subject_input.text()) or SpinService.contains_spin_syntax(self.body_edit.toPlainText())
            self.spin_badge.setVisible(self._spin_text_enabled or has_spin)
            self.ab_badge.setVisible(self._ab_testing_enabled)
        finally:
            self._block_signals = False
