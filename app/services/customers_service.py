import re
import time
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.models.customer import Customer
from app.models.lead import Lead
from app.repositories import customers_repository


def _clean_phone(phone: str) -> str:
    return re.sub(r'\D', '', str(phone)) if phone else ""

async def list_customers(session: AsyncSession, page: int, page_size: int, keyword: str | None) -> dict[str, Any]:
    """系统独立客户资产列表分页查询"""
    base_query = customers_repository.build_customers_query(keyword)
    total = await customers_repository.count_customers(session, base_query)
    customers = await customers_repository.list_customers_page(session, base_query, page, page_size)

    return {
        "list": [
            {
                "id": c.id,
                "name": c.name,
                "phone": c.phone,
                "companyName": c.company_name,
                "city": c.city,
                "createdAt": c.created_at.isoformat(sep=" ") if c.created_at else None,
            } for c in customers
        ],
        "total": total
    }


async def search_customers(session: AsyncSession, keyword: str) -> dict[str, Any]:
    """录入新线索时下拉框的远程模糊检索服务"""
    customers = await customers_repository.search_customers_by_keyword(session, keyword)
    return {
        "list": [
            {
                "id": c.id,
                "name": c.name,
                "phone": c.phone,
                "company_name": c.company_name,
                "city": c.city
            } for c in customers
        ]
    }


async def create_customer(session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    """公海或展会名单无明确意向时，直接建立唯一的客户档案"""
    phone = _clean_phone(data.get("phone", ""))
    if not phone:
        raise AppException("手机号格式无效", business_code=400, status_code=400)

    existing = await customers_repository.get_customer_by_phone(session, phone)
    if existing:
        raise AppException("该手机号的客户已存在，请勿重复创建", business_code=400, status_code=400)

    customer = Customer(
        id=f"CU{int(time.time() * 1000)}",
        name=str(data.get("name", "")).strip(),
        phone=phone,
        company_name=data.get("companyName"),
        city=data.get("city"),
        dynamic_data=data.get("dynamicData", {})
    )
    customers_repository.add_customer(session, customer)
    await session.commit()
    return {"id": customer.id, "name": customer.name}


async def update_customer(session: AsyncSession, customer_id: str, data: dict[str, Any]) -> None:
    """客户基础面属性资料的全局修改更新"""
    customer = await customers_repository.get_customer_by_id(session, customer_id)
    if not customer:
        raise AppException("客户不存在", business_code=400, status_code=404)

    if "name" in data:
        customer.name = str(data["name"]).strip()
    if "companyName" in data:
        customer.company_name = data["companyName"]
    if "city" in data:
        customer.city = data["city"]

    # JSON 字段必须做增量更新，避免覆盖
    if "dynamicData" in data and isinstance(data["dynamicData"], dict):
        current_data = dict(customer.dynamic_data or {})
        current_data.update(data["dynamicData"])
        customer.dynamic_data = current_data

    await session.commit()


async def get_customer_leads_history(session: AsyncSession, customer_id: str) -> list[dict[str, Any]]:
    """核心：支撑1对N视图，获取指定客户名下派生的所有商机项目单"""
    stmt = select(Lead).where(Lead.customer_id == customer_id).order_by(Lead.created_at.desc())
    result = await session.execute(stmt)
    leads = result.scalars().all()
    return [
        {
            "id": l.id,
            "project": l.project,
            "status": l.status,
            "level": l.level,
            "createdAt": l.created_at.isoformat(sep=" ") if l.created_at else None,
            "lastFollowUp": l.last_follow_up.isoformat(sep=" ") if l.last_follow_up else "尚未联系"
        }
        for l in leads
    ]