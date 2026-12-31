from collections.abc import Generator

from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def _build_engine():
    settings = get_settings()
    url = settings.DATABASE_URL
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    eng = create_engine(url, connect_args=connect_args, pool_pre_ping=True)

    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return eng


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_user_rbac_columns() -> None:
    """Safely add RBAC columns to existing `users` tables without losing data."""
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return
    existing_cols = {c["name"] for c in inspector.get_columns("users")}
    dialect = engine.dialect.name

    alters: list[str] = []
    if "role" not in existing_cols:
        alters.append("ALTER TABLE users ADD COLUMN role VARCHAR(24) NOT NULL DEFAULT 'user'")
    if "is_active" not in existing_cols:
        default_bool = "TRUE" if dialect == "postgresql" else "1"
        alters.append(f"ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT {default_bool}")
    if "must_change_password" not in existing_cols:
        default_bool = "FALSE" if dialect == "postgresql" else "0"
        alters.append(
            f"ALTER TABLE users ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT {default_bool}"
        )
    if "failed_login_count" not in existing_cols:
        alters.append("ALTER TABLE users ADD COLUMN failed_login_count INTEGER NOT NULL DEFAULT 0")
    if "locked_until" not in existing_cols:
        ts_type = "TIMESTAMP WITH TIME ZONE" if dialect == "postgresql" else "DATETIME"
        alters.append(f"ALTER TABLE users ADD COLUMN locked_until {ts_type}")

    if alters:
        with engine.begin() as conn:
            for stmt in alters:
                conn.execute(text(stmt))


def _bootstrap_admin_from_env() -> None:
    """Create or promote the configured ADMIN_EMAIL account on startup."""
    settings = get_settings()
    admin_email = (settings.ADMIN_EMAIL or "").strip().lower()
    admin_password = settings.ADMIN_PASSWORD or ""
    if not admin_email:
        return

    from app.core.security import hash_password
    from app.models.user import User
    from app.models.workspace import Workspace

    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == admin_email))
        if existing is not None:
            if existing.role != "admin" or not existing.is_active:
                existing.role = "admin"
                existing.is_active = True
                db.commit()
            return
        if len(admin_password) < 8:
            return
        admin_user = User(
            email=admin_email,
            full_name=settings.ADMIN_FULL_NAME.strip() or "System Admin",
            password_hash=hash_password(admin_password),
            role="admin",
            is_active=True,
            must_change_password=False,
        )
        db.add(admin_user)
        db.flush()
        db.add(
            Workspace(
                user_id=admin_user.id,
                name="Admin Workspace",
                description="Default workspace for the system administrator.",
            )
        )
        db.commit()


def init_db() -> None:
    import app.models  # noqa: F401 - register all ORM models

    Base.metadata.create_all(bind=engine)
    _ensure_user_rbac_columns()
    _bootstrap_admin_from_env()
