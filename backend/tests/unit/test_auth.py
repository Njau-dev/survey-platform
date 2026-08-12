from http.cookies import SimpleCookie

from fastapi import Response
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_admin_user
from app.api.v1.admin.auth import login, logout, refresh
from app.core.security import hash_password
from app.db.base import Base
from app.main import app
from app.models.admin_user import AdminUser
from app.schemas.auth import LoginRequest


def test_admin_cookie_session_flow() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(engine)

    with testing_session() as db:
        db.add(
            AdminUser(
                email="admin@example.com",
                full_name="Test Administrator",
                password_hash=hash_password("test-password-123"),
                is_active=True,
                is_superuser=True,
            )
        )
        db.commit()

    with testing_session() as db:
        login_http_response = Response()
        login_response = login(
            LoginRequest(email="ADMIN@example.com", password="test-password-123"),
            login_http_response,
            db,
        )
        assert login_response.user.email == "admin@example.com"

        cookies = SimpleCookie()
        for value in login_http_response.headers.getlist("set-cookie"):
            cookies.load(value)
        access_token = cookies["access_token"].value
        refresh_token = cookies["refresh_token"].value

        current_user = get_current_admin_user(db, access_token, None)
        assert current_user.full_name == "Test Administrator"

        refresh_http_response = Response()
        refreshed = refresh(refresh_http_response, db, refresh_token)
        assert refreshed.user.id == current_user.id
        assert "access_token=" in refresh_http_response.headers.get("set-cookie", "")

        logout_http_response = Response()
        message = logout(logout_http_response)
        assert message.message == "Logged out successfully"
        assert "Max-Age=0" in logout_http_response.headers.get("set-cookie", "")

    engine.dispose()


def test_auth_routes_are_in_openapi_schema() -> None:
    paths = app.openapi()["paths"]
    assert "/api/v1/admin/auth/login" in paths
    assert "/api/v1/admin/auth/refresh" in paths
    assert "/api/v1/admin/auth/me" in paths
    assert "/api/v1/admin/auth/logout" in paths
