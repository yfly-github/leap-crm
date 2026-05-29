import asyncio
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.services.auth_security_service import hash_password


async def reset_password(phone: str, new_password: str):
    async with AsyncSessionLocal() as session:
        # 根据手机号查询用户
        stmt = select(User).where(User.phone == phone)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            print(f"❌ 找不到手机号为 {phone} 的用户！请检查手机号是否正确。")
            return

        # 生成新密码的哈希值并更新
        user.password_hash = hash_password(new_password)

        # 顺便解锁账号并清除错误次数（防止账号之前被锁死）
        user.failed_attempts = 0
        user.locked_until = None
        user.must_change_password = False  # 如果你想让他登录后不用强制改密，可以设为 False

        await session.commit()
        print(f"✅ 成功！用户 {user.name} ({phone}) 的密码已重置为: {new_password}")


if __name__ == "__main__":
    # 默认重置老板账号 (13800000001)，如果你要重置其他账号，请修改此处的手机号
    target_phone = "13800000001"
    target_password = "yf123456"

    asyncio.run(reset_password(target_phone, target_password))