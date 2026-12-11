"""管理员权限、认证与个人资料、登录会话接口测试。"""
import pytest

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _login(client, user, password="password123", ip="127.0.0.1",
           ua="Mozilla PC"):
    return client.post(
        "/api/auth/login",
        json={"email": user.email, "password": password},
        headers={"X-Forwarded-For": ip, "User-Agent": ua},
    )


class TestAuthAndProfile:
    def test_register_then_login_and_duplicate_registration(
        self, client
    ):
        payload = {
            "username": "new@example.com",
            "password": "password123",
            "nickname": "新人",
            "email": "new@example.com",
        }
        created = client.post("/api/auth/register", json=payload)
        assert created.status_code == 201
        body = created.json()
        assert body["user"]["email"] == "new@example.com"
        assert body["user"]["nickname"] == "新人"
        assert body["token_type"] == "bearer"
        assert body["access_token"]
        assert body["expires_in"] > 0

        duplicate = client.post("/api/auth/register", json=payload)
        assert duplicate.status_code == 400
        assert "已被注册" in duplicate.json()["detail"]

        login = client.post(
            "/api/auth/login",
            json={"email": "new@example.com", "password": "password123"},
        )
        assert login.status_code == 200
        me = client.get(
            "/api/auth/me",
            headers=_auth(login.json()["access_token"]),
        )
        assert me.status_code == 200
        assert me.json()["username"] == "new@example.com"

    def test_login_rejects_wrong_password_and_unknown_email(
        self, client, user_factory
    ):
        user = user_factory("Alice")
        wrong = client.post(
            "/api/auth/login",
            json={"email": user.email, "password": "wrong-pass"},
        )
        unknown = client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "password123"},
        )
        assert wrong.status_code == 401
        assert unknown.status_code == 401
        assert wrong.json()["detail"] == "邮箱或密码错误"

    def test_protected_endpoints_require_valid_token(
        self, client
    ):
        for url in ("/api/auth/me", "/api/rooms", "/api/sessions/active"):
            assert client.get(url).status_code == 401
        assert client.get(
            "/api/auth/me", headers=_auth("not-a-token")
        ).status_code == 401

    def test_update_profile_and_password_validation(
        self, client, user_factory, auth_headers
    ):
        user = user_factory("Alice")
        headers = auth_headers(user)

        updated = client.put(
            "/api/auth/me",
            json={"nickname": "新昵称", "avatar": "https://example.com/a.png"},
            headers=headers,
        )
        assert updated.status_code == 200
        assert updated.json()["nickname"] == "新昵称"
        assert updated.json()["avatar"] == "https://example.com/a.png"

        missing_old = client.put(
            "/api/auth/me",
            json={"password": "new-password"},
            headers=headers,
        )
        assert missing_old.status_code == 400
        assert "old_password" in missing_old.json()["detail"]

        wrong_old = client.put(
            "/api/auth/me",
            json={"password": "new-password", "old_password": "bad-pass"},
            headers=headers,
        )
        assert wrong_old.status_code == 400
        assert "当前密码不正确" in wrong_old.json()["detail"]

        changed = client.put(
            "/api/auth/me",
            json={"password": "new-password", "old_password": "password123"},
            headers=headers,
        )
        assert changed.status_code == 200
        assert _login(
            client, user, password="password123"
        ).status_code == 401
        assert _login(
            client, user, password="new-password"
        ).status_code == 200

    def test_refresh_rotates_token_and_missing_token_is_rejected(
        self, client, user_factory, auth_headers
    ):
        user = user_factory("Alice")
        assert client.post("/api/auth/refresh").status_code == 401

        legacy_headers = auth_headers(user)
        response = client.post(
            "/api/auth/refresh", headers=legacy_headers
        )
        assert response.status_code == 401
        assert "缺少登录会话" in response.json()["detail"]

        token = _login(client, user, ip="10.0.0.1").json()["access_token"]
        refreshed = client.post("/api/auth/refresh", headers=_auth(token))
        assert refreshed.status_code == 200
        new_token = refreshed.json()["access_token"]
        assert client.get(
            "/api/auth/me", headers=_auth(new_token)
        ).status_code == 200


class TestSessionEndpoints:
    def test_multi_terminal_visible_then_logout_explicit_session(
        self, client, user_factory
    ):
        user = user_factory("Alice")
        pc = _login(client, user, ip="10.0.0.10", ua="PC").json()
        mobile = _login(
            client, user, ip="10.0.0.11", ua="Android Mobile"
        ).json()
        pc_headers = _auth(pc["access_token"])
        mobile_headers = _auth(mobile["access_token"])

        listing = client.get("/api/sessions/active", headers=pc_headers)
        assert listing.status_code == 200
        assert len(listing.json()) == 1
        assert listing.json()[0]["terminal_count"] == 2

        terminals = client.get(
            f"/api/sessions/active/{user.id}/terminals", headers=pc_headers
        )
        assert terminals.status_code == 200
        assert {t["terminal_type"] for t in terminals.json()} == {
            "pc", "mobile"
        }

        from jose import jwt
        from app.core.config import settings

        pc_session = jwt.decode(
            pc["access_token"], settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )["session_id"]
        logout = client.post(
            "/api/sessions/logout",
            params={"session_id": pc_session},
            headers=pc_headers,
        )
        assert logout.status_code == 200
        assert client.get(
            "/api/auth/me", headers=pc_headers
        ).status_code == 401
        assert client.get(
            "/api/auth/me", headers=mobile_headers
        ).status_code == 200

    def test_logout_without_session_id_deactivates_every_terminal(
        self, client, user_factory
    ):
        user = user_factory("Alice")
        pc = _login(client, user, ip="10.0.0.10", ua="PC").json()
        mobile = _login(
            client, user, ip="10.0.0.11", ua="Android Mobile"
        ).json()
        pc_headers = _auth(pc["access_token"])

        logout_all = client.post(
            "/api/sessions/logout", headers=pc_headers
        )
        assert logout_all.status_code == 200
        assert client.get(
            "/api/auth/me", headers=pc_headers
        ).status_code == 401
        assert client.get(
            "/api/auth/me", headers=_auth(mobile["access_token"])
        ).status_code == 401

    def test_cannot_logout_another_users_session(
        self, client, user_factory
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        alice_token = _login(client, alice, ip="10.0.0.1").json()
        bob_token = _login(client, bob, ip="10.0.0.2").json()

        from jose import jwt
        from app.core.config import settings

        bob_session = jwt.decode(
            bob_token["access_token"],
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )["session_id"]
        response = client.post(
            "/api/sessions/logout",
            json={"session_id": bob_session},
            headers=_auth(alice_token["access_token"]),
        )
        assert response.status_code in (200, 404)
        assert client.get(
            "/api/auth/me", headers=_auth(bob_token["access_token"])
        ).status_code == 200
