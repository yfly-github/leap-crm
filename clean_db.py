import asyncio
from sqlalchemy import text
from app.db.session import engine


async def clean_db():
    print("开始清空数据库...")
    async with engine.begin() as conn:
        # 关闭外键检查，防止因为关联关系删不掉表
        await conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))

        # 查出当前数据库里的所有表
        result = await conn.execute(text("SHOW TABLES"))
        tables = result.scalars().all()

        if not tables:
            print("数据库已经是空的了！")

        # 遍历并删掉所有表（包括 alembic_version）
        for table in tables:
            print(f"正在删除表: {table}")
            await conn.execute(text(f"DROP TABLE IF EXISTS `{table}`"))

        # 恢复外键检查
        await conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        print("✅ 数据库已彻底清空，干干净净！")


if __name__ == "__main__":
    asyncio.run(clean_db())