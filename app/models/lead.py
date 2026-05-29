from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class Lead(TimestampMixin, Base):
    __tablename__ = "leads"
    __table_args__ = (
        Index("ix_leads_status", "status"),
        Index("ix_leads_source", "source"),
        Index("ix_leads_owner_id", "owner_id"),
        Index("ix_leads_customer_id", "customer_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)

    # 核心外键关联：多条线索意向可归属于同一个客户主体
    customer_id: Mapped[str] = mapped_column(String(32), ForeignKey("customers.id"), nullable=False)

    project: Mapped[str] = mapped_column(String(128), nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    level: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    last_follow_up: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    dynamic_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    # 自动建立预加载关系
    customer = relationship("Customer", lazy="joined")