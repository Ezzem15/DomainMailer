"""Main Window containing sidebar navigation and stacked page views."""

from __future__ import annotations
from PySide6.QtCore import Qt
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

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DomainMailer")
        self.resize(1280, 800)
        self.setMinimumSize(1100, 720)
        self._init_ui()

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

        self.dashboard_page = DashboardPage()
        self.new_campaign_page = NewCampaignPage()
        self.campaigns_page = CampaignsPage()
        self.leads_page = LeadsPage()
        self.settings_page = SettingsPage()

        self.stack.addWidget(self.dashboard_page)      # 0
        self.stack.addWidget(self.new_campaign_page)    # 1
        self.stack.addWidget(self.campaigns_page)       # 2
        self.stack.addWidget(self.leads_page)           # 3
        self.stack.addWidget(self.settings_page)        # 4

        main_layout.addWidget(self.stack)

        # Signal connections
        self.sidebar.page_changed.connect(self._handle_nav_change)
        self.dashboard_page.create_campaign_requested.connect(self._start_new_campaign)
        self.dashboard_page.edit_campaign_requested.connect(self._edit_campaign)
        self.dashboard_page.open_campaign_requested.connect(self._edit_campaign)

        self.campaigns_page.create_campaign_requested.connect(self._start_new_campaign)
        self.campaigns_page.edit_campaign_requested.connect(self._edit_campaign)
        self.campaigns_page.open_campaign_requested.connect(self._edit_campaign)

        self.new_campaign_page.campaign_cancelled.connect(lambda: self.sidebar.set_active_page(2))

    def _start_new_campaign(self):
        self.new_campaign_page.reset_form()
        self.sidebar.set_active_page(1)

    def _edit_campaign(self, campaign_id: int):
        self.new_campaign_page.load_campaign(campaign_id)
        self.sidebar.set_active_page(1)

    def _handle_nav_change(self, index: int):
        self.stack.setCurrentIndex(index)
        if index == 0:  # Dashboard
            self.dashboard_page.refresh_dashboard()
        elif index == 1:  # New Campaign
            pass
        elif index == 2:  # Campaigns page
            self.campaigns_page.refresh_campaigns()
        elif index == 3:  # Leads page
            self.leads_page.refresh_leads()
        elif index == 4:  # Settings page
            self.settings_page.load_settings()
