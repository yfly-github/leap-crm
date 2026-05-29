from typing import Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import require_roles
from app.db.session import get_db_session
from app.core.response import success_response
from app.services import customers_service

router = APIRouter(prefix="/customers", tags=["customers"])

@router.get("/", summary="获取客户主体列表")
async def get_customers_list(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    keyword: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
    current_staff: dict[str, Any] = Depends(require_roles("admin", "manager", "sales"))
):
    data = await customers_service.list_customers(db, page, page_size, keyword)
    return success_response(data=data, message="操作成功")

@router.get("/customers/search", summary="模糊搜索已有客户")
async def search_customers_endpoint(
    keyword: str = Query(..., min_length=1, description="客户姓名或手机号"),
    db: AsyncSession = Depends(get_db_session),
    current_staff: dict[str, Any] = Depends(require_roles("admin", "manager", "sales"))
):
    data = await customers_service.search_customers(db, keyword)
    return success_response(data=data, message="操作成功")

@router.post("/", summary="直接建立客户档案")
async def create_customer_endpoint(
    payload: dict[str, Any],
    db: AsyncSession = Depends(get_db_session),
    current_staff: dict[str, Any] = Depends(require_roles("admin", "manager", "sales"))
):
    data = await customers_service.create_customer(db, payload)
    return success_response(data=data, message="客户建档成功")

@router.put("/{customer_id}", summary="修改客户基本面资料")
async def update_customer_endpoint(
    customer_id: str,
    payload: dict[str, Any],
    db: AsyncSession = Depends(get_db_session),
    current_staff: dict[str, Any] = Depends(require_roles("admin", "manager", "sales"))
):
    await customers_service.update_customer(db, customer_id, payload)
    return success_response(message="客户资料更新成功")

@router.get("/{customer_id}/leads", summary="获取指定客户的所有商机历史单")
async def get_customer_leads_endpoint(
    customer_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_staff: dict[str, Any] = Depends(require_roles("admin", "manager", "sales"))
):
    data = await customers_service.get_customer_leads_history(db, customer_id)
    return success_response(data=data, message="操作成功")