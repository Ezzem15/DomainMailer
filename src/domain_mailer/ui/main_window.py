"""Main Window containing sidebar navigation, stacked page views, and lazy page instantiation."""

from __future__ import annotations
from typing import Optional
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QStackedWidget,
    QStatusBar,
)
from domain_mailer.ui.sidebar import Sidebar
from domain_mailer.ui.pages.dashboard_page import DashboardPage
from domain_mailer.ui.pages.new_campaign_page import NewCampaignPage
from domain_mailer.ui.pages.campaigns_page import CampaignsPage
from domain_mailer.ui.pages.leads_page import LeadsPage
from domain_mailer.ui.pages.settings_page import SettingsPage
from domain_mailer.ui.workers.campaign_send_worker import CampaignSendWorker


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DomainMailer")
        self.resize(1280, 800)
        self.setMinimumSize(1100, 720)

        self._dashboard_page: Optional[DashboardPage] = None
        self._new_campaign_page: Optional[NewCampaignPage] = None
        self._campaigns_page: Optional[CampaignsPage] = None
        self._leads_page: Optional[LeadsPage] = None
        self._settings_page: Optional[SettingsPage] = None

        self._init_ui()
        # Non-blocking delayed start for background worker to ensure fast initial window render
        QTimer.singleShot(100, self._init_send_worker)

    def _init_send_worker(self):
        self.send_worker = CampaignSendWorker(interval_seconds=3.0, parent=self)
        self.send_worker.tick_completed.connect(self._on_worker_tick_completed)
        self.send_worker.campaign_status_changed.connect(lambda cid, st: self._on_worker_tick_completed(1))
        self.send_worker.start()

    def _on_worker_tick_completed(self, count: int):
        if count <= 0:
            return
        idx = self.stack.currentIndex()
        if idx == 0 and self._dashboard_page:
            self._dashboard_page.refresh_dashboard()
        elif idx == 2 and self._campaigns_page:
            self._campaigns_page.refresh_campaigns()

    def closeEvent(self, event):
        if hasattr(self, "send_worker") and self.send_worker.isRunning():
            self.send_worker.stop()
            self.send_worker.wait(1500)
        super().closeEvent(event)

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        self.sidebar = Sidebar()
        main_layout.addWidget(self.sidebar)

        # Stacked Pages
        self.stack = QStackedWidget()
        self.stack.setObjectName("ContentArea")

        # Create placeholder slots for indexes 0-4
        for _ in range(5):
            self.stack.addWidget(QWidget())

        # Instantly instantiate primary Dashboard page for initial display
        self._load_dashboard_page()

        main_layout.addWidget(self.stack)

        # Navigation connection
        self.sidebar.page_changed.connect(self._handle_nav_change)

    # -------------------------------------------------------------------------
    # Lazy Page Loaders & Properties
    # -------------------------------------------------------------------------
    def _load_dashboard_page(self) -> DashboardPage:
        if self._dashboard_page is None:
            self._dashboard_page = DashboardPage()
            old = self.stack.widget(0)
            self.stack.removeWidget(old)
            if old:
                old.deleteLater()
            self.stack.insertWidget(0, self._dashboard_page)

            self._dashboard_page.create_campaign_requested.connect(self._start_new_campaign)
            self._dashboard_page.edit_campaign_requested.connect(self._edit_campaign)
            self._dashboard_page.open_campaign_requested.connect(self._edit_campaign)
        return self._dashboard_page

    @property
    def dashboard_page(self) -> DashboardPage:
        return self._load_dashboard_page()

    @property
    def new_campaign_page(self) -> NewCampaignPage:
        if self._new_campaign_page is None:
            self._new_campaign_page = NewCampaignPage()
            old = self.stack.widget(1)
            self.stack.removeWidget(old)
            if old:
                old.deleteLater()
            self.stack.insertWidget(1, self._new_campaign_page)

            self._new_campaign_page.campaign_cancelled.connect(lambda: self.sidebar.set_active_page(2))
            self._new_campaign_page.campaign_saved.connect(lambda cid: self.sidebar.set_active_page(2))
        return self._new_campaign_page

    @property
    def campaigns_page(self) -> CampaignsPage:
        if self._campaigns_page is None:
            self._campaigns_page = CampaignsPage()
            old = self.stack.widget(2)
            self.stack.removeWidget(old)
            if old:
                old.deleteLater()
            self.stack.insertWidget(2, self._campaigns_page)

            self._campaigns_page.create_campaign_requested.connect(self._start_new_campaign)
            self._campaigns_page.edit_campaign_requested.connect(self._edit_campaign)
            self._campaigns_page.open_campaign_requested.connect(self._edit_campaign)
        return self._campaigns_page

    @property
    def leads_page(self) -> LeadsPage:
        if self._leads_page is None:
            self._leads_page = LeadsPage()
            old = self.stack.widget(3)
            self.stack.removeWidget(old)
            if old:
                old.deleteLater()
            self.stack.insertWidget(3, self._leads_page)
        return self._leads_page

    @property
    def settings_page(self) -> SettingsPage:
        if self._settings_page is None:
            self._settings_page = SettingsPage()
            old = self.stack.widget(4)
            self.stack.removeWidget(old)
            if old:
                old.deleteLater()
            self.stack.insertWidget(4, self._settings_page)
        return self._settings_page

    # -------------------------------------------------------------------------
    # Navigation & Flow Actions
    # -------------------------------------------------------------------------
    def _start_new_campaign(self):
        self.new_campaign_page.reset_form()
        self.sidebar.set_active_page(1)

    def _edit_campaign(self, campaign_id: int):
        self.new_campaign_page.load_campaign(campaign_id)
        self.sidebar.set_active_page(1)

    def _handle_nav_change(self, index: int):
        if index == 0:  # Dashboard
            p = self.dashboard_page
            self.stack.setCurrentIndex(0)
            p.refresh_dashboard()
        elif index == 1:  # New Campaign
            _ = self.new_campaign_page
            self.stack.setCurrentIndex(1)
        elif index == 2:  # Campaigns page
            p = self.campaigns_page
            self.stack.setCurrentIndex(2)
            p.refresh_campaigns()
        elif index == 3:  # Leads page
            p = self.leads_page
            self.stack.setCurrentIndex(3)
            p.refresh_leads()
        elif index == 4:  # Settings page
            p = self.settings_page
            self.stack.setCurrentIndex(4)
            p.load_settings()
