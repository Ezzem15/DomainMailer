"""SQLAlchemy ORM models for DomainMailer (Phase 1 & Phase 2)."""

from __future__ import annotations
from datetime import datetime
from enum import Enum as PyEnum
from typing import Optional, List
from sqlalchemy import String, Integer, DateTime, Text, Enum, ForeignKey, UniqueConstraint, Boolean
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass

class LeadStatus(str, PyEnum):
    NEW = "New"
    CONTACTED = "Contacted"
    REPLIED = "Replied"
    INTERESTED = "Interested"
    NOT_INTERESTED = "Not Interested"
    BOUNCED = "Bounced"
    UNSUBSCRIBED = "Unsubscribed"

class CampaignStatus(str, PyEnum):
    DRAFT = "Draft"
    READY = "Ready"
    SCHEDULED = "Scheduled"
    RUNNING = "Running"
    PAUSED = "Paused"
    COMPLETED = "Completed"
    STOPPED = "Stopped"

class CampaignRecipientStatus(str, PyEnum):
    PENDING = "Pending"
    ACTIVE = "Active"
    REPLIED = "Replied"
    INTERESTED = "Interested"
    NOT_INTERESTED = "Not Interested"
    BOUNCED = "Bounced"
    UNSUBSCRIBED = "Unsubscribed"
    COMPLETED = "Completed"
    STOPPED = "Stopped"

class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    last_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    company: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[LeadStatus] = mapped_column(
        Enum(LeadStatus, native_enum=False, values_callable=lambda obj: [e.value for e in obj]),
        default=LeadStatus.NEW,
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    campaign_associations: Mapped[List["CampaignLead"]] = relationship(
        "CampaignLead", back_populates="lead", cascade="all, delete-orphan"
    )

    @property
    def full_name(self) -> str:
        parts = [p for p in (self.first_name, self.last_name) if p]
        return " ".join(parts) if parts else ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "first_name": self.first_name or "",
            "last_name": self.last_name or "",
            "full_name": self.full_name,
            "email": self.email,
            "company": self.company or "",
            "status": self.status.value if isinstance(self.status, LeadStatus) else str(self.status),
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }

class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    domain_name: Mapped[str] = mapped_column(String(255), nullable=False)
    asking_price: Mapped[int] = mapped_column(Integer, default=499, nullable=False)
    status: Mapped[CampaignStatus] = mapped_column(
        Enum(CampaignStatus, native_enum=False, values_callable=lambda obj: [e.value for e in obj]),
        default=CampaignStatus.DRAFT,
        nullable=False,
    )
    current_step: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    campaign_leads: Mapped[List["CampaignLead"]] = relationship(
        "CampaignLead", back_populates="campaign", cascade="all, delete-orphan"
    )
    email_steps: Mapped[List["CampaignEmailStep"]] = relationship(
        "CampaignEmailStep", back_populates="campaign", cascade="all, delete-orphan", order_by="CampaignEmailStep.step_number"
    )
    sending_settings: Mapped[Optional["CampaignSendingSettings"]] = relationship(
        "CampaignSendingSettings", back_populates="campaign", uselist=False, cascade="all, delete-orphan"
    )
    messages: Mapped[List["EmailMessage"]] = relationship(
        "EmailMessage", back_populates="campaign", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "domain_name": self.domain_name,
            "asking_price": self.asking_price,
            "status": self.status.value if isinstance(self.status, CampaignStatus) else str(self.status),
            "current_step": self.current_step,
            "lead_count": len(self.campaign_leads) if self.campaign_leads is not None else 0,
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }

class CampaignEmailStep(Base):
    __tablename__ = "campaign_email_steps"
    __table_args__ = (
        UniqueConstraint("campaign_id", "step_number", name="uq_campaign_step_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_number: Mapped[int] = mapped_column(Integer, nullable=False)
    step_type: Mapped[str] = mapped_column(String(50), default="Initial", nullable=False) # 'Initial' or 'FollowUp'
    subject: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    timing_mode: Mapped[str] = mapped_column(String(50), default="After", nullable=False) # 'After' or 'Specific Date & Time'
    delay_value: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    delay_unit: Mapped[str] = mapped_column(String(20), default="Days", nullable=False) # 'Minutes', 'Hours', 'Days', 'Weeks'
    scheduled_datetime: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Phase 4: A/B Testing & Spin Text
    ab_testing_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ab_test_mode: Mapped[str] = mapped_column(String(50), default="Subject Only", nullable=False) # 'Subject Only', 'Body Only', 'Subject + Body'
    spin_text_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    campaign: Mapped["Campaign"] = relationship("Campaign", back_populates="email_steps")
    variants: Mapped[List["CampaignVariant"]] = relationship(
        "CampaignVariant", back_populates="email_step", cascade="all, delete-orphan", order_by="CampaignVariant.variant_key"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "campaign_id": self.campaign_id,
            "step_number": self.step_number,
            "step_type": self.step_type,
            "subject": self.subject,
            "body": self.body,
            "timing_mode": self.timing_mode,
            "delay_value": self.delay_value,
            "delay_unit": self.delay_unit,
            "scheduled_datetime": self.scheduled_datetime.isoformat() if self.scheduled_datetime else None,
            "ab_testing_enabled": self.ab_testing_enabled,
            "ab_test_mode": self.ab_test_mode,
            "spin_text_enabled": self.spin_text_enabled,
            "variants": [v.to_dict() for v in self.variants] if self.variants else [],
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }

class CampaignVariant(Base):
    """A/B Testing variant (A, B, C, D) for an individual campaign email step."""
    __tablename__ = "campaign_variants"
    __table_args__ = (
        UniqueConstraint("campaign_email_step_id", "variant_key", name="uq_step_variant_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_email_step_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaign_email_steps.id", ondelete="CASCADE"), nullable=False, index=True
    )
    variant_key: Mapped[str] = mapped_column(String(10), nullable=False) # 'A', 'B', 'C', 'D'
    subject: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    allocation_percent: Mapped[int] = mapped_column(Integer, default=50, nullable=False)

    # Future metrics placeholders
    sent_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reply_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bounced_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    email_step: Mapped["CampaignEmailStep"] = relationship("CampaignEmailStep", back_populates="variants")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "campaign_email_step_id": self.campaign_email_step_id,
            "variant_key": self.variant_key,
            "subject": self.subject,
            "body": self.body,
            "allocation_percent": self.allocation_percent,
            "sent_count": self.sent_count,
            "reply_count": self.reply_count,
            "failed_count": self.failed_count,
            "bounced_count": self.bounced_count,
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }

class CampaignVariantAssignment(Base):
    """Stable persistent recipient-to-variant mapping."""
    __tablename__ = "campaign_variant_assignments"
    __table_args__ = (
        UniqueConstraint("campaign_lead_id", "campaign_email_step_id", name="uq_lead_step_variant_assignment"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_lead_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaign_leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_email_step_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaign_email_steps.id", ondelete="CASCADE"), nullable=False, index=True
    )
    variant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaign_variants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "campaign_id": self.campaign_id,
            "campaign_lead_id": self.campaign_lead_id,
            "campaign_email_step_id": self.campaign_email_step_id,
            "variant_id": self.variant_id,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }

class CampaignLead(Base):
    __tablename__ = "campaign_leads"
    __table_args__ = (
        UniqueConstraint("campaign_id", "lead_id", name="uq_campaign_lead"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lead_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False)  # 'Pending', 'Active', 'Replied', 'Interested', 'Not Interested', 'Bounced', 'Unsubscribed', 'Completed', 'Stopped'
    current_step_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    replied_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    bounced_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    stopped_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    stopped_reason: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    campaign: Mapped["Campaign"] = relationship("Campaign", back_populates="campaign_leads")
    lead: Mapped["Lead"] = relationship("Lead", back_populates="campaign_associations")
    messages: Mapped[List["EmailMessage"]] = relationship(
        "EmailMessage", back_populates="campaign_lead", cascade="all, delete-orphan", order_by="EmailMessage.sequence_number"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "campaign_id": self.campaign_id,
            "lead_id": self.lead_id,
            "first_name": self.lead.first_name if self.lead else "",
            "last_name": self.lead.last_name if self.lead else "",
            "full_name": self.lead.full_name if self.lead else "",
            "email": self.lead.email if self.lead else "",
            "company": self.lead.company if self.lead else "",
            "status": self.status,
            "current_step_number": self.current_step_number,
            "replied_at": self.replied_at.isoformat() if self.replied_at else None,
            "bounced_at": self.bounced_at.isoformat() if self.bounced_at else None,
            "stopped_at": self.stopped_at.isoformat() if self.stopped_at else None,
            "stopped_reason": self.stopped_reason,
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }

class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

class EmailAccount(Base):
    __tablename__ = "email_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_name: Mapped[str] = mapped_column(String(120), nullable=False)
    sender_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email_address: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    smtp_host: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    smtp_port: Mapped[int] = mapped_column(Integer, default=587, nullable=False)
    smtp_security: Mapped[str] = mapped_column(String(20), default="STARTTLS", nullable=False)  # 'SSL/TLS', 'STARTTLS', 'None'
    smtp_username: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    daily_limit: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    hourly_limit: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    minimum_delay_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rotation_weight: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    usages: Mapped[List["EmailAccountUsage"]] = relationship(
        "EmailAccountUsage", back_populates="email_account", cascade="all, delete-orphan"
    )

    # Aliases for backward compatibility
    @property
    def name(self) -> str:
        return self.account_name

    @name.setter
    def name(self, value: str):
        self.account_name = value

    @property
    def email(self) -> str:
        return self.email_address

    @email.setter
    def email(self, value: str):
        self.email_address = value

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "account_name": self.account_name,
            "sender_name": self.sender_name,
            "email_address": self.email_address,
            "name": self.account_name,
            "email": self.email_address,
            "smtp_host": self.smtp_host,
            "smtp_port": self.smtp_port,
            "smtp_security": self.smtp_security,
            "smtp_username": self.smtp_username,
            "daily_limit": self.daily_limit,
            "hourly_limit": self.hourly_limit,
            "minimum_delay_seconds": self.minimum_delay_seconds,
            "is_enabled": self.is_enabled,
            "rotation_weight": self.rotation_weight,
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }

class EmailAccountUsage(Base):
    """Tracks email sending timestamps and volume per account for rate limit enforcement."""
    __tablename__ = "email_account_usages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email_account_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="success", nullable=False)  # 'success', 'failed'
    is_test: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    email_account: Mapped["EmailAccount"] = relationship("EmailAccount", back_populates="usages")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email_account_id": self.email_account_id,
            "campaign_id": self.campaign_id,
            "sent_at": self.sent_at.isoformat() if self.sent_at else "",
            "status": self.status,
            "is_test": self.is_test,
        }

class CampaignSendingSettings(Base):
    """Campaign Step 4 configuration for sending account, rate limits, delays, and rotation."""
    __tablename__ = "campaign_sending_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    primary_email_account_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("email_accounts.id", ondelete="SET NULL"), nullable=True
    )
    daily_limit: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    delay_value: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    delay_unit: Mapped[str] = mapped_column(String(20), default="Seconds", nullable=False)  # 'Seconds', 'Minutes'
    start_mode: Mapped[str] = mapped_column(String(20), default="Start Now", nullable=False)  # 'Start Now', 'Schedule'
    scheduled_datetime: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    rotation_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rotation_mode: Mapped[str] = mapped_column(String(50), default="Round Robin", nullable=False)  # 'Round Robin', 'Weighted Rotation'
    last_rotation_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    campaign: Mapped["Campaign"] = relationship("Campaign", back_populates="sending_settings")
    primary_email_account: Mapped[Optional["EmailAccount"]] = relationship("EmailAccount", foreign_keys=[primary_email_account_id])
    rotation_accounts: Mapped[List["CampaignSendingAccount"]] = relationship(
        "CampaignSendingAccount", back_populates="sending_settings", cascade="all, delete-orphan", order_by="CampaignSendingAccount.position"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "campaign_id": self.campaign_id,
            "primary_email_account_id": self.primary_email_account_id,
            "daily_limit": self.daily_limit,
            "delay_value": self.delay_value,
            "delay_unit": self.delay_unit,
            "start_mode": self.start_mode,
            "scheduled_datetime": self.scheduled_datetime.isoformat() if self.scheduled_datetime else None,
            "rotation_enabled": self.rotation_enabled,
            "rotation_mode": self.rotation_mode,
            "last_rotation_index": self.last_rotation_index,
            "rotation_accounts": [ra.to_dict() for ra in self.rotation_accounts] if self.rotation_accounts else [],
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }

class CampaignSendingAccount(Base):
    """Selected accounts and relative weights when Email Rotation is enabled for a campaign."""
    __tablename__ = "campaign_sending_accounts"
    __table_args__ = (
        UniqueConstraint("campaign_sending_settings_id", "email_account_id", name="uq_sending_settings_account"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_sending_settings_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaign_sending_settings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email_account_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    weight: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    sending_settings: Mapped["CampaignSendingSettings"] = relationship("CampaignSendingSettings", back_populates="rotation_accounts")
    email_account: Mapped["EmailAccount"] = relationship("EmailAccount")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "campaign_sending_settings_id": self.campaign_sending_settings_id,
            "email_account_id": self.email_account_id,
            "weight": self.weight,
            "position": self.position,
            "account_name": self.email_account.account_name if self.email_account else "",
            "email_address": self.email_account.email_address if self.email_account else "",
            "is_enabled": self.email_account.is_enabled if self.email_account else False,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }

class SuppressionEntry(Base):
    """Global recipient suppression list (unsubscribed, hard bounced, manual) preventing cold email sends."""
    __tablename__ = "suppression_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    normalized_email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    reason: Mapped[str] = mapped_column(String(50), default="Unsubscribed", nullable=False)  # 'Unsubscribed', 'Hard Bounce', 'Manual'
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "normalized_email": self.normalized_email,
            "reason": self.reason,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }

class EmailMessage(Base):
    """Persistent transactional cold email message with unique idempotency guarantee."""
    __tablename__ = "email_messages"
    __table_args__ = (
        UniqueConstraint("campaign_id", "campaign_lead_id", "email_step_id", name="uq_email_message_lead_step"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_lead_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaign_leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email_step_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaign_email_steps.id", ondelete="CASCADE"), nullable=False, index=True
    )
    variant_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("campaign_step_variants.id", ondelete="SET NULL"), nullable=True
    )
    email_account_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("email_accounts.id", ondelete="SET NULL"), nullable=True
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-5
    message_type: Mapped[str] = mapped_column(String(50), default="Initial", nullable=False)  # 'Initial', 'FollowUp'
    subject_template: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    body_template: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rendered_subject: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    rendered_body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default="Pending", index=True, nullable=False
    )  # 'Pending', 'Sending', 'Sent', 'Retry', 'Failed', 'Uncertain', 'Cancelled', 'Skipped'
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True, nullable=False)
    claimed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sending_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    failed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    smtp_message_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    error_category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    safe_error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    campaign: Mapped["Campaign"] = relationship("Campaign", back_populates="messages")
    campaign_lead: Mapped["CampaignLead"] = relationship("CampaignLead", back_populates="messages")
    email_step: Mapped["CampaignEmailStep"] = relationship("CampaignEmailStep")
    variant: Mapped[Optional["CampaignStepVariant"]] = relationship("CampaignStepVariant")
    email_account: Mapped[Optional["EmailAccount"]] = relationship("EmailAccount")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "campaign_id": self.campaign_id,
            "campaign_lead_id": self.campaign_lead_id,
            "email_step_id": self.email_step_id,
            "variant_id": self.variant_id,
            "email_account_id": self.email_account_id,
            "sequence_number": self.sequence_number,
            "message_type": self.message_type,
            "rendered_subject": self.rendered_subject,
            "rendered_body": self.rendered_body,
            "status": self.status,
            "scheduled_at": self.scheduled_at.isoformat() if self.scheduled_at else "",
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
            "failed_at": self.failed_at.isoformat() if self.failed_at else None,
            "attempt_count": self.attempt_count,
            "next_retry_at": self.next_retry_at.isoformat() if self.next_retry_at else None,
            "smtp_message_id": self.smtp_message_id,
            "error_category": self.error_category,
            "safe_error_message": self.safe_error_message,
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }


