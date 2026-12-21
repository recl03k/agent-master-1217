"""RBAC 测试夹具：临时 SQLite + 固定种子 + ASGITransport client。"""
import httpx
import pytest_asyncio
from sqlalchemy import insert as sa_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.core.base_model import Base
from src.modules.permission.model import Permission
from src.modules.role.model import Role, role_permissions
from src.modules.user.model import User, user_roles
from src.utils.jwt_utils import encode_jwt
from src.utils.password_utils import hash_password

# PRD §4 权限码字典全集：32 个细粒度码 + 9 个模块通配码 = 41
FINE_PERMISSION_CODES = [
    "user:list", "user:create", "user:update", "user:delete",
    "role:list", "role:create", "role:assign", "role:delete",
    "permission:list", "permission:update", "permission:delete",
    "provider:list", "provider:create", "provider:update", "provider:delete",
    "model:list", "model:create", "model:update", "model:delete",
    "prompt:list", "prompt:create", "prompt:update", "prompt:delete",
    "knowledge:list", "knowledge:update", "knowledge:delete",
    "tool:list", "tool:update", "tool:delete",
    "agent:list", "agent:update", "agent:delete",
]
WILDCARD_PERMISSION_CODES = [
    "user:*", "role:*", "permission:*", "provider:*", "model:*",
    "prompt:*", "knowledge:*", "tool:*", "agent:*",
]
PERMISSION_CODES = FINE_PERMISSION_CODES + WILDCARD_PERMISSION_CODES
OPERATOR_CODES = [
    "user:list", "role:list", "permission:list", "provider:list", "model:list",
    "prompt:list", "knowledge:list", "tool:list", "agent:list",
]


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def seed(tmp_path_factory):
    """临时文件 SQLite（aiosqlite 不支持 :memory: 跨连接）建表并写入固定种子。"""
    db_file = tmp_path_factory.mktemp("db") / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}")
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # 导入 src.main 以确保 Base.metadata 注册了全部表
    import src.main  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        perms = [
            Permission(code=code, name=code)
            for code in PERMISSION_CODES
        ]
        db.add_all(perms)
        await db.flush()

        admin_role = Role(code="admin", name="管理员", description="系统管理员,拥有全部权限")
        operator_role = Role(code="operator", name="运营人员", description="日常业务操作人员")
        editor_role = Role(code="editor", name="编辑", description="持有 user:update 的演示角色")
        db.add_all([admin_role, operator_role, editor_role])
        await db.flush()

        for perm in perms:
            await db.execute(sa_insert(role_permissions).values(
                role_id=admin_role.id, permission_id=perm.id))
        for perm in perms:
            if perm.code in OPERATOR_CODES:
                await db.execute(sa_insert(role_permissions).values(
                    role_id=operator_role.id, permission_id=perm.id))
        for perm in perms:
            if perm.code == "user:update":
                await db.execute(sa_insert(role_permissions).values(
                    role_id=editor_role.id, permission_id=perm.id))

        # 固定 id：admin=1 / operator=2 / zeroperm=3 / disabled=4 / writer=5
        admin_user = User(
            id=1, username="admin", email="admin@example.com",
            hashed_password=hash_password("123456"), is_active=True, is_superuser=True,
        )
        operator_user = User(
            id=2, username="operator", email="operator@example.com",
            hashed_password=hash_password("123456"), is_active=True, is_superuser=False,
        )
        zeroperm_user = User(
            id=3, username="zeroperm", email="zeroperm@example.com",
            hashed_password=hash_password("123456"), is_active=True, is_superuser=False,
        )
        disabled_user = User(
            id=4, username="disabled", email="disabled@example.com",
            hashed_password=hash_password("123456"), is_active=False, is_superuser=False,
        )
        writer_user = User(
            id=5, username="writer", email="writer@example.com",
            hashed_password=hash_password("123456"), is_active=True, is_superuser=False,
        )
        db.add_all([admin_user, operator_user, zeroperm_user, disabled_user, writer_user])
        await db.flush()

        await db.execute(sa_insert(user_roles).values(user_id=1, role_id=admin_role.id))
        await db.execute(sa_insert(user_roles).values(user_id=2, role_id=operator_role.id))
        await db.execute(sa_insert(user_roles).values(user_id=4, role_id=operator_role.id))
        await db.execute(sa_insert(user_roles).values(user_id=5, role_id=editor_role.id))
        await db.commit()

    yield {
        "engine": engine,
        "session_factory": session_factory,
        "admin_role_id": admin_role.id,
        "operator_role_id": operator_role.id,
        "editor_role_id": editor_role.id,
        "admin_id": 1,
        "operator_id": 2,
        "zeroperm_id": 3,
        "disabled_id": 4,
        "writer_id": 5,
    }
    await engine.dispose()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def client(seed):
    """httpx AsyncClient（ASGITransport），app 的 get_db 已覆盖为临时库。"""
    from src.infra.database import get_db
    from src.main import app

    session_factory = seed["session_factory"]

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def make_token():
    """生成 bearer token：make_token(user_id) -> str"""
    def _make(user_id: int) -> str:
        return encode_jwt({"sub": str(user_id)})

    return _make


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def auth_headers(make_token):
    """便捷头：auth_headers(user_id) -> {"Authorization": "Bearer ..."}"""
    def _headers(user_id: int) -> dict[str, str]:
        return {"Authorization": f"Bearer {make_token(user_id)}"}

    return _headers
