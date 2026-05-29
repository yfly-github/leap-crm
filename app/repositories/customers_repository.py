# app/repositories/customers_repository.py
from sqlalchemy import select, or_, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import Select

from app.models.customer import Customer

def build_customers_query(keyword: str | None) -> Select[tuple[Customer]]:
    query = select(Customer)
    if keyword:
        query = query.where(
            or_(
                Customer.name.ilike(f"%{keyword}%"),
                Customer.phone.ilike(f"%{keyword}%"),
                Customer.company_name.ilike(f"%{keyword}%")
            )
        )
    return query

async def count_customers(session: AsyncSession, base_query: Select[tuple[Customer]]) -> int:
    stmt = select(func.count()).select_from(base_query.subquery())
    value = await session.scalar(stmt)
    return int(value or 0)

async def list_customers_page(session: AsyncSession, base_query: Select[tuple[Customer]], page: int, page_size: int) -> list[Customer]:
    stmt = base_query.order_by(Customer.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await session.execute(stmt)
    return list(result.scalars().all())

async def search_customers_by_keyword(session: AsyncSession, keyword: str, limit: int = 20) -> list[Customer]:
    stmt = select(Customer).where(
        or_(
            Customer.name.ilike(f"%{keyword}%"),
            Customer.phone.ilike(f"%{keyword}%")
        )
    ).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())

async def get_customer_by_id(session: AsyncSession, customer_id: str) -> Customer | None:
    return await session.get(Customer, customer_id)

async def get_customer_by_phone(session: AsyncSession, phone: str) -> Customer | None:
    stmt = select(Customer).where(Customer.phone == phone)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

def add_customer(session: AsyncSession, customer: Customer) -> None:
    session.add(customer)