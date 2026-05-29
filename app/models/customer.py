from typing import Any

from sqlalchemy import String, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin

class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    # 手机号作为客户个体的唯一身份标识
    phone: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    # 核心新增：企业名称/公司全称资产
    company_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    city: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dynamic_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)