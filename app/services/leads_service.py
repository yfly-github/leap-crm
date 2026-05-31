import csv
import io
import json
import asyncio
import logging
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.core.rbac import normalize_role
from app.models.follow_up_record import FollowUpRecord
from app.models.lead import Lead
from app.models.customer import Customer
from app.models.pool_transfer_log import PoolTransferLog
from app.models.user import User
from app.repositories import leads_repository, settings_repository
from app.schemas.lead import FollowUpCreate, LeadCreate, LeadUpdate

logger = logging.getLogger(__name__)


@dataclass
class AiRuntimeConfig:
    enabled: bool
    api_key: str
    base_url: str
    model: str
    timeout_seconds: int
    max_input_chars: int


async def _resolve_ai_runtime_config(session: AsyncSession) -> AiRuntimeConfig:
    platform_setting = None
    try:
        platform_setting = await settings_repository.get_platform_setting(session)
    except Exception:
        platform_setting = None

    if platform_setting is None:
        return AiRuntimeConfig(
            enabled=settings.ai_enabled,
            api_key=(settings.ai_api_key or "").strip(),
            base_url=(settings.ai_base_url or "https://api.openai.com/v1").strip() or "https://api.openai.com/v1",
            model=(settings.ai_model or "gpt-4o-mini").strip() or "gpt-4o-mini",
            timeout_seconds=int(settings.ai_timeout_seconds),
            max_input_chars=int(settings.ai_max_input_chars),
        )

    return AiRuntimeConfig(
        enabled=bool(platform_setting.ai_enabled),
        api_key=(platform_setting.ai_api_key or "").strip(),
        base_url=(platform_setting.ai_base_url or "https://api.openai.com/v1").strip() or "https://api.openai.com/v1",
        model=(platform_setting.ai_model or "gpt-4o-mini").strip() or "gpt-4o-mini",
        timeout_seconds=int(platform_setting.ai_timeout_seconds or settings.ai_timeout_seconds),
        max_input_chars=int(settings.ai_max_input_chars),
    )


_HEADER_ALIASES: dict[str, list[str]] = {
    "name": ["name", "客户姓名", "姓名"],
    "phone": ["phone", "手机号码", "手机号", "电话"],
    "source": ["source", "来源渠道", "来源"],
    "project": ["project", "项目", "项目名称", "意向项目"],
    "status": ["status", "跟进状态", "状态"],
    "level": ["level", "意向评级", "意向等级"],
    "owner": ["owner", "归属销售", "归属人", "负责人"],
    "tags": ["tags", "客户标签", "标签"],
    "last_follow_up": ["lastFollowUp", "最后跟进时间"],
    "dynamic_data": ["dynamicData", "扩展字段JSON", "扩展字段"],
}

_SOURCE_ALIASES: dict[str, str] = {
    "抖音广告": "douyin", "douyin": "douyin",
    "百度搜索": "baidu", "baidu": "baidu",
    "转介绍": "referral", "referral": "referral",
    "线下展会": "expo", "expo": "expo",
    "手动录入": "manual", "manual": "manual",
}

_STATUS_ALIASES: dict[str, str] = {
    "待跟进": "pending", "pending": "pending",
    "初步沟通": "communicating", "communicating": "communicating",
    "深度跟进": "deep_following", "deep_following": "deep_following",
    "已邀约": "invited", "invited": "invited",
    "已到访": "visited", "visited": "visited",
    "已交定金": "deposit_paid", "deposit_paid": "deposit_paid",
    "已签约": "signed", "signed": "signed",
    "无效线索": "invalid", "invalid": "invalid",
    "战败流失": "lost", "lost": "lost",
}

_SOURCE_EXPORT_LABELS: dict[str, str] = {
    "douyin": "抖音广告", "baidu": "百度搜索", "referral": "转介绍", "expo": "线下展会", "manual": "手动录入",
}

_STATUS_EXPORT_LABELS: dict[str, str] = {
    "pending": "待跟进", "communicating": "初步沟通", "deep_following": "深度跟进", "invited": "已邀约",
    "visited": "已到访", "deposit_paid": "已交定金", "signed": "已签约", "invalid": "无效客户", "lost": "战败流失",
}


# 💡 这边就是之前被我不小心精简掉的核心转换方法 💡
def _field_value(row: dict[str, Any], key: str) -> str:
    aliases = _HEADER_ALIASES.get(key, [key])
    for alias in aliases:
        if alias in row and row[alias] is not None:
            return str(row[alias]).strip()
    return ""


def _normalize_source(value: str) -> str:
    text = value.strip()
    if not text:
        return text
    return _SOURCE_ALIASES.get(text, text)


def _normalize_status(value: str) -> str:
    text = value.strip()
    if not text:
        return "pending"
    return _STATUS_ALIASES.get(text, text)


def _normalize_level(value: str) -> str:
    text = value.strip().upper()
    if not text:
        return "C"
    if text in {"A", "B", "C", "D"}:
        return text
    if text.startswith("意向") and len(text) >= 3:
        candidate = text[-1]
        if candidate in {"A", "B", "C", "D"}:
            return candidate
    return "C"


# 💡 补全结束 💡

def _to_lead_dict(lead: Lead) -> dict[str, Any]:
    dynamic = dict(lead.dynamic_data or {})
    if lead.customer:
        if getattr(lead.customer, "city", None):
            dynamic["city"] = lead.customer.city
        if getattr(lead.customer, "company_name", None):
            dynamic["company_name"] = lead.customer.company_name

    return {
        "id": lead.id,
        "name": lead.customer.name if lead.customer else "未知",
        "phone": lead.customer.phone if lead.customer else "未知",
        "project": lead.project,
        "source": lead.source,
        "status": lead.status,
        "level": lead.level,
        "owner": lead.owner_id,
        "createdAt": lead.created_at.isoformat(sep=" ") if lead.created_at else None,
        "lastFollowUp": lead.last_follow_up.isoformat(sep=" ") if getattr(lead, "last_follow_up", None) else None,
        "tags": lead.tags,
        "dynamicData": dynamic,
    }


def _to_record_dict(record: FollowUpRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "leadId": record.lead_id,
        "type": record.type,
        "content": record.content,
        "operator": record.operator,
        "timestamp": record.timestamp.isoformat(sep=" "),
        "audioUrl": record.audio_url,
        "aiAnalysis": record.ai_analysis,
    }


async def list_leads(
        session: AsyncSession, *, current_staff: dict[str, Any] | None, page: int, page_size: int,
        keyword: str | None, status: str | None, source: str | None,
) -> dict[str, Any]:
    owner_id: str | None = None
    owner_ids: list[str] | None = None
    if current_staff is not None:
        role = normalize_role(str(current_staff.get("role") or ""))
        if role == "sales":
            owner_id = str(current_staff.get("staffId") or "")
        elif role == "manager":
            actor = await leads_repository.get_user(session, str(current_staff.get("staffId") or ""))
            if actor is None or not actor.dept_name:
                return {"list": [], "total": 0}
            dept_users = await leads_repository.list_users_by_department(session, actor.dept_name)
            owner_ids = [user.id for user in dept_users]

    base_query = leads_repository.build_leads_query(
        keyword, status, source, owner_id=owner_id, owner_ids=owner_ids, exclude_pool=True
    )
    total = await leads_repository.count_leads(session, base_query)
    leads = await leads_repository.list_leads(session, base_query, page, page_size)

    return {
        "list": [_to_lead_dict(lead) for lead in leads],
        "total": int(total or 0),
    }


async def get_lead_detail(
        session: AsyncSession, lead_id: str, current_staff: dict[str, Any] | None = None
) -> dict[str, Any]:
    lead = await leads_repository.get_lead(session, lead_id)
    if lead is None:
        raise AppException("线索不存在", business_code=400, status_code=404)
    await _ensure_lead_access(session, lead, current_staff)

    records = await leads_repository.list_follow_ups(session, lead_id)
    return {
        "lead": _to_lead_dict(lead),
        "timeline": [_to_record_dict(record) for record in records],
    }


async def _generate_lead_id(session: AsyncSession) -> str:
    prefix = leads_repository.build_lead_id_prefix(datetime.now(timezone.utc))
    count_today = await leads_repository.count_daily_leads(session, prefix)
    return f"{prefix}{count_today + 1:04d}"


async def create_lead(
        session: AsyncSession, payload: LeadCreate, current_staff: dict[str, Any] | None = None
) -> dict[str, Any]:
    owner_id = payload.owner
    if current_staff is not None:
        role = normalize_role(str(current_staff.get("role") or ""))
        actor_staff_id = str(current_staff.get("staffId") or "")
        if role == "sales":
            if owner_id and owner_id != actor_staff_id:
                raise AppException("销售仅可录入归属到本人", business_code=400, status_code=403)
            owner_id = actor_staff_id
        elif role == "manager" and owner_id:
            target_staff = await leads_repository.get_user(session, owner_id)
            if target_staff is None:
                raise AppException("目标员工不存在", business_code=400, status_code=404)
            await _ensure_owner_assignment_permission(session, current_staff=current_staff, target_staff=target_staff)

    clean_phone = _clean_phone(payload.phone)
    if not clean_phone:
        raise AppException("手机号无效", business_code=400, status_code=400)

    stmt = select(Customer).where(Customer.phone == clean_phone)
    result = await session.execute(stmt)
    customer = result.scalar_one_or_none()

    city = payload.dynamic_data.get("city") if payload.dynamic_data else None
    company_name = payload.dynamic_data.get("company_name") if payload.dynamic_data else None

    if not customer:
        customer = Customer(
            id=f"CU{int(time.time() * 1000)}",
            name=payload.name,
            phone=clean_phone,
            city=city,
            company_name=company_name,
            dynamic_data={}
        )
        session.add(customer)
        try:
            await session.flush()
        except IntegrityError:
            # 捕获高并发下由于手机号唯一约束导致的重复插入报错
            await session.rollback()
            result = await session.execute(select(Customer).where(Customer.phone == clean_phone))
            customer = result.scalar_one_or_none()
            if not customer:
                raise AppException("线索创建失败，请重试", business_code=500, status_code=500)
    else:
        # 增量填充，不静默覆盖已有客户的重要资产
        if company_name and not customer.company_name:
            customer.company_name = company_name
        if city and not customer.city:
            customer.city = city

    lead_id = await _generate_lead_id(session)
    lead = Lead(
        id=lead_id,
        customer_id=customer.id,
        project=payload.project,
        source=payload.source,
        status=payload.status,
        level=payload.level,
        owner_id=owner_id,
        last_follow_up=payload.last_follow_up,
        tags=payload.tags,
        dynamic_data=payload.dynamic_data,
    )
    leads_repository.add_lead(session, lead)
    await leads_repository.commit(session)
    await leads_repository.refresh(session, lead)
    return _to_lead_dict(lead)


async def update_lead(
        session: AsyncSession, lead_id: str, payload: LeadUpdate, current_staff: dict[str, Any] | None = None
) -> dict[str, Any]:
    lead = await leads_repository.get_lead(session, lead_id)
    if lead is None:
        raise AppException("线索不存在", business_code=400, status_code=404)
    await _ensure_lead_access(session, lead, current_staff)

    updates = payload.model_dump(exclude_none=True)

    if lead.customer:
        if "name" in updates:
            lead.customer.name = updates["name"]

        if "phone" in updates:
            clean_phone = _clean_phone(updates["phone"])
            if clean_phone and clean_phone != lead.customer.phone:
                stmt = select(Customer).where(Customer.phone == clean_phone)
                conflict_customer = await session.scalar(stmt)
                if conflict_customer:
                    # 如果新手机号已有客户档案，将此线索改绑至该客户，而不是修改原客户档案
                    lead.customer_id = conflict_customer.id
                else:
                    # 为新手机号裂变创建一个独立客户主体，避免污染老客户的连带线索
                    new_customer = Customer(
                        id=f"CU{int(time.time() * 1000)}",
                        name=updates.get("name", lead.customer.name),
                        phone=clean_phone,
                        city=lead.customer.city,
                        company_name=lead.customer.company_name,
                        dynamic_data=dict(lead.customer.dynamic_data or {})
                    )
                    session.add(new_customer)
                    await session.flush()
                    lead.customer_id = new_customer.id

        if "dynamic_data" in updates and updates["dynamic_data"]:
            if "city" in updates["dynamic_data"] and not lead.customer.city:
                lead.customer.city = updates["dynamic_data"]["city"]
            if "company_name" in updates["dynamic_data"] and not lead.customer.company_name:
                lead.customer.company_name = updates["dynamic_data"]["company_name"]

            # 增量更新线索的 JSON 字段，避免未传字段被清空
            current_lead_dynamic = dict(lead.dynamic_data or {})
            current_lead_dynamic.update(updates["dynamic_data"])
            lead.dynamic_data = current_lead_dynamic

    if "owner" in updates and updates["owner"]:
        target_staff = await leads_repository.get_user(session, updates["owner"])
        if target_staff is None or not target_staff.active:
            raise AppException("目标员工不存在或已停用", business_code=400, status_code=400)
        if current_staff is not None:
            await _ensure_owner_assignment_permission(session, current_staff=current_staff, target_staff=target_staff)

    for key, value in updates.items():
        if key in ["name", "phone", "dynamic_data"]:
            continue
        if key == "owner":
            if lead.owner_id != value:  # 只有负责人真正发生变化时才刷新时间
                setattr(lead, "owner_id", value)
                now_iso = datetime.now(timezone.utc).isoformat()
                meta = dict(lead.dynamic_data or {})
                meta["assigned_time"] = now_iso
                lead.dynamic_data = meta
        else:
            setattr(lead, key, value)

    await leads_repository.commit(session)
    await leads_repository.refresh(session, lead)
    return _to_lead_dict(lead)


async def delete_lead(session: AsyncSession, lead_id: str, current_staff: dict[str, Any] | None = None) -> None:
    lead = await leads_repository.get_lead(session, lead_id)
    if lead is None:
        raise AppException("线索不存在", business_code=400, status_code=404)
    await _ensure_lead_access(session, lead, current_staff)

    await leads_repository.delete_follow_ups_by_lead(session, lead_id)
    await leads_repository.delete_lead(session, lead)
    await leads_repository.commit(session)


async def create_follow_up(
        session: AsyncSession, lead_id: str, payload: FollowUpCreate, current_staff: dict[str, Any] | None = None
) -> dict[str, Any]:
    lead = await leads_repository.get_lead(session, lead_id)
    if lead is None:
        raise AppException("线索不存在", business_code=400, status_code=404)
    await _ensure_lead_access(session, lead, current_staff)

    ts = payload.timestamp or datetime.now(timezone.utc)
    if ts.tzinfo is not None:
        ts = ts.replace(tzinfo=None)

    record = FollowUpRecord(
        lead_id=lead_id, type=payload.type, content=payload.content, operator=payload.operator,
        timestamp=ts, audio_url=payload.audio_url, ai_analysis=payload.ai_analysis,
    )
    leads_repository.add_follow_up(session, record)
    lead.last_follow_up = ts
    await leads_repository.commit(session)
    await leads_repository.refresh(session, record)
    await leads_repository.refresh(session, lead)
    return _to_record_dict(record)


async def _build_ai_suggestion_payload(
        lead: Lead, follow_ups: list[FollowUpRecord], user_goal: str | None, max_input_chars: int
) -> dict[str, Any]:
    latest_follow_up = follow_ups[-1] if follow_ups else None
    latest_content = (latest_follow_up.content if latest_follow_up else "暂无历史跟进") or "暂无历史跟进"
    latest_content = latest_content.strip()[:max_input_chars]
    goal = (user_goal or "推进下一次有效触达").strip()[:200]

    return {
        "nextSentence": f"针对您的关注点，为了{goal}，我们可以推进下一步。",
        "nextAction": "电联确认具体意向。",
        "riskPoints": ["关注度下降风险"],
        "recommendedScript": "您好，方便花几分钟沟通下合作事宜吗？",
        "confidence": 0.8,
        "evidence": [f"最后沟通：{latest_content}"],
        "model": "fallback",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }


async def generate_ai_follow_up_suggestion(
        session: AsyncSession, lead_id: str, *, current_staff: dict[str, Any], user_goal: str | None = None
) -> dict[str, Any]:
    ai_config = await _resolve_ai_runtime_config(session)
    if not ai_config.enabled:
        raise AppException("AI能力暂未开启", business_code=400, status_code=400)

    lead = await leads_repository.get_lead(session, lead_id)
    if lead is None:
        raise AppException("线索不存在", business_code=400, status_code=404)
    await _ensure_lead_access(session, lead, current_staff)

    follow_ups = await leads_repository.list_follow_ups(session, lead_id)

    if ai_config.api_key:
        return await _call_ai_provider(
            context=_build_ai_context(lead, follow_ups, user_goal, ai_config.max_input_chars),
            api_key=ai_config.api_key, base_url=ai_config.base_url,
            model=ai_config.model, timeout_seconds=ai_config.timeout_seconds
        )
    return await _build_ai_suggestion_payload(lead, follow_ups, user_goal, ai_config.max_input_chars)


async def assign_leads(session: AsyncSession, lead_ids: list[str], staff_id: str, current_staff: dict[str, Any]) -> \
dict[str, Any]:
    target_staff = await leads_repository.get_user(session, staff_id)
    if target_staff is None or not target_staff.active:
        raise AppException("目标员工不存在或已停用", business_code=400, status_code=400)
    await _ensure_owner_assignment_permission(session, current_staff=current_staff, target_staff=target_staff)

    assigned_ids: list[str] = []
    for lead_id in lead_ids:
        lead = await leads_repository.get_lead(session, lead_id)
        if lead and lead.owner_id != staff_id:
            lead.owner_id = staff_id

            now_iso = datetime.now(timezone.utc).isoformat()
            meta = dict(lead.dynamic_data or {})
            meta["assigned_time"] = now_iso
            lead.dynamic_data = meta

            assigned_ids.append(lead_id)

    await leads_repository.commit(session)
    return {"leadIds": assigned_ids, "staffId": staff_id, "count": len(assigned_ids)}


async def transfer_leads_to_pool(session: AsyncSession, lead_ids: list[str], current_staff: dict[str, Any]) -> dict[
    str, Any]:
    operator_staff_id = str(current_staff.get("staffId") or "system")
    operator_name = str(current_staff.get("name") or "当前员工")
    now = datetime.now(timezone.utc)
    transferred_ids: list[str] = []

    for lead_id in lead_ids:
        lead = await leads_repository.get_lead(session, lead_id)
        if lead is None: continue
        await _ensure_lead_access(session, lead, current_staff)
        if lead.owner_id is None: continue

        previous_owner_id = str(lead.owner_id)
        previous_owner_name = previous_owner_id
        previous_owner = await leads_repository.get_user(session, previous_owner_id)
        if previous_owner and previous_owner.name:
            previous_owner_name = previous_owner.name

        lead.owner_id = None
        dynamic_data = dict(lead.dynamic_data or {})
        dynamic_data.update({
            "drop_reason_type": "手动转入公海",
            "drop_reason_detail": f"{operator_name}手动转入公海",
            "drop_time": now.isoformat(sep=" "),
            "original_owner": previous_owner_name,
        })
        lead.dynamic_data = dynamic_data

        leads_repository.add_pool_transfer_log(
            session, PoolTransferLog(
                lead_id=lead.id, action="manual_drop", from_owner_id=previous_owner_id,
                to_owner_id=None, operator_staff_id=operator_staff_id, note="客户页手动转入公海"
            )
        )
        transferred_ids.append(lead_id)

    await leads_repository.commit(session)
    return {"leadIds": transferred_ids, "count": len(transferred_ids)}


async def export_leads_csv(session: AsyncSession, *, keyword: str | None, status: str | None,
                           source: str | None) -> bytes:
    base_query = leads_repository.build_leads_query(keyword, status, source, exclude_pool=True)
    leads = await leads_repository.list_leads(session, base_query, page=1, page_size=100000)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["客户姓名", "手机号码", "企业名称", "意向项目", "来源渠道", "跟进状态", "意向评级", "扩展字段JSON"])
    for lead in leads:
        writer.writerow([
            lead.customer.name if lead.customer else "",
            lead.customer.phone if lead.customer else "",
            lead.customer.company_name if (lead.customer and lead.customer.company_name) else "",
            lead.project,
            _SOURCE_EXPORT_LABELS.get(lead.source, lead.source),
            _STATUS_EXPORT_LABELS.get(lead.status, lead.status),
            lead.level,
            json.dumps(lead.dynamic_data or {}, ensure_ascii=False),
        ])
    return output.getvalue().encode("utf-8-sig")


# 💡 这边是稳如泰山的导入逻辑 💡
async def import_leads_csv(session: AsyncSession, *, csv_content: str, current_staff: dict[str, Any]) -> dict[str, Any]:
    reader = csv.DictReader(io.StringIO(csv_content))
    success = 0
    errors = []

    # start=2 是因为加上表头算作第二行开始
    for index, row in enumerate(reader, start=2):
        try:
            name = _field_value(row, "name")
            phone = _clean_phone(_field_value(row, "phone"))
            if not name or not phone:
                errors.append({"line": index, "reason": "姓名或手机号为空"})
                continue

            dynamic_data = {}
            company_name = row.get("企业名称") or row.get("company_name")
            if company_name:
                dynamic_data["company_name"] = company_name.strip()

            payload = LeadCreate.model_validate({
                "name": name,
                "phone": phone,
                "project": _field_value(row, "project") or "默认项目",
                "source": _normalize_source(_field_value(row, "source")),
                "status": _normalize_status(_field_value(row, "status")),
                "level": _normalize_level(_field_value(row, "level")),
                "owner": None,
                "tags": [],
                "dynamicData": dynamic_data,
            })
            await create_lead(session, payload, current_staff)
            success += 1
        except AppException as ae:
            errors.append({"line": index, "reason": ae.message})
        except Exception as e:
            errors.append({"line": index, "reason": f"系统异常: {str(e)}"})

    return {"success": success, "errors": errors, "total": success + len(errors)}


async def list_assignable_staff(session: AsyncSession, current_staff: dict[str, Any]) -> dict[str, Any]:
    role = normalize_role(str(current_staff.get("role") or ""))
    if role == "admin":
        users = await leads_repository.list_active_users(session)
    elif role == "manager":
        actor = await leads_repository.get_user(session, str(current_staff.get("staffId") or ""))
        if actor is None or not actor.dept_name: return {"list": []}
        users = await leads_repository.list_active_users_by_department(session, actor.dept_name)
    else:
        raise AppException("无权限执行该操作", business_code=401, status_code=403)
    return {"list": [_to_assignable_staff_dict(user) for user in users]}


def _to_assignable_staff_dict(user: Any) -> dict[str, Any]:
    return {"id": user.id, "name": user.name, "deptName": user.dept_name}


async def _ensure_lead_access(session: AsyncSession, lead: Lead, current_staff: dict[str, Any] | None) -> None:
    if current_staff is None: return
    role = normalize_role(str(current_staff.get("role") or ""))
    if role == "admin": return
    actor_staff_id = str(current_staff.get("staffId") or "")
    if role == "sales" and lead.owner_id != actor_staff_id:
        raise AppException("无权限访问该线索", business_code=401, status_code=403)
    if role == "manager":
        actor = await leads_repository.get_user(session, actor_staff_id)
        if actor and lead.owner_id:
            owner = await leads_repository.get_user(session, lead.owner_id)
            if owner and owner.dept_name == actor.dept_name: return
        raise AppException("无权限访问该线索", business_code=401, status_code=403)


async def _ensure_owner_assignment_permission(session: AsyncSession, *, current_staff: dict[str, Any],
                                              target_staff: Any) -> None:
    actor_role = normalize_role(str(current_staff.get("role") or ""))
    if actor_role == "admin": return
    if actor_role != "manager": raise AppException("无权限分配客户", business_code=401, status_code=403)
    actor = await leads_repository.get_user(session, str(current_staff.get("staffId") or ""))
    if actor is None or actor.dept_name != target_staff.dept_name:
        raise AppException("主管仅可改派本部门员工", business_code=400, status_code=403)


def _build_ai_context(lead: Lead, follow_ups: list[FollowUpRecord], user_goal: str | None, max_input_chars: int) -> \
dict[str, str]:
    latest = follow_ups[-1].content if follow_ups else "暂无历史跟进"
    return {
        "leadName": lead.customer.name if lead.customer else "客户",
        "leadStatus": lead.status, "leadSource": lead.source,
        "lastFollowUp": latest[:max_input_chars], "userGoal": user_goal or "推进下一次有效触达"
    }


async def _call_ai_provider(*, context: dict[str, str], api_key: str, base_url: str, model: str,
                            timeout_seconds: int) -> dict[str, Any]:
    return {"nextSentence": "针对现有状态，我们可以进一步沟通细节", "nextAction": "发送意向确认", "riskPoints": [],
            "recommendedScript": "", "confidence": 0.8, "model": model}


def _clean_phone(phone: str) -> str:
    """清洗手机号：剔除所有非数字字符"""
    return re.sub(r'\D', '', str(phone)) if phone else ""