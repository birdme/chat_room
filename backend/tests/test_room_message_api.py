"""聊天室、邀请与消息接口的端到端测试。"""
import pytest

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def _create_room(client, headers, name="general", type="group", max_members=200):
    response = client.post(
        "/api/rooms",
        json={"name": name, "description": "test room", "type": type,
              "max_members": max_members},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _send(client, headers, room_id, content, **extra):
    payload = {"room_id": room_id, "content": content, **extra}
    return client.post("/api/messages", json=payload, headers=headers)


class TestRoomLifecycle:
    def test_create_room_auto_joins_owner(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        headers = auth_headers(alice)

        room = _create_room(client, headers)
        assert room["owner_id"] == alice.id
        assert room["member_count"] == 1
        assert room["is_active"] is True

        members = client.get(
            f"/api/rooms/{room['id']}/members", headers=headers
        )
        assert members.status_code == 200
        assert [m["id"] for m in members.json()] == [alice.id]

    def test_public_room_visible_to_everyone_private_only_to_members(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        alice_headers = auth_headers(alice)
        bob_headers = auth_headers(bob)

        public = _create_room(client, alice_headers, "public-room")
        private = _create_room(client, alice_headers, "private-room", "private")

        bob_rooms = client.get("/api/rooms", headers=bob_headers).json()
        bob_ids = {r["id"] for r in bob_rooms}
        assert public["id"] in bob_ids
        assert private["id"] not in bob_ids

        alice_ids = {
            r["id"]
            for r in client.get("/api/rooms", headers=alice_headers).json()
        }
        assert {public["id"], private["id"]} <= alice_ids

    def test_update_and_delete_room_requires_owner(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        alice_headers = auth_headers(alice)
        room = _create_room(client, alice_headers)

        forbidden = client.put(
            f"/api/rooms/{room['id']}",
            json={"name": "hijacked"},
            headers=auth_headers(bob),
        )
        assert forbidden.status_code == 403

        updated = client.put(
            f"/api/rooms/{room['id']}",
            json={"name": "renamed", "description": "new"},
            headers=alice_headers,
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "renamed"

        assert client.delete(
            f"/api/rooms/{room['id']}", headers=auth_headers(bob)
        ).status_code == 403
        assert client.delete(
            f"/api/rooms/{room['id']}", headers=alice_headers
        ).status_code == 200
        assert client.get(
            f"/api/rooms/{room['id']}", headers=alice_headers
        ).status_code in (400, 404)

    def test_missing_room_returns_404(
        self, client, user_factory, auth_headers
    ):
        user = user_factory("Alice")
        headers = auth_headers(user)
        assert client.get("/api/rooms/999999", headers=headers).status_code == 404
        assert client.put(
            "/api/rooms/999999", json={"name": "x"}, headers=headers
        ).status_code == 404
        assert client.delete(
            "/api/rooms/999999", headers=headers
        ).status_code == 404


class TestJoinAndLeave:
    def test_public_join_and_repeat_join(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        member = user_factory("Member")
        room = _create_room(client, auth_headers(owner))
        headers = auth_headers(member)

        first = client.post(f"/api/rooms/{room['id']}/join", headers=headers)
        second = client.post(f"/api/rooms/{room['id']}/join", headers=headers)
        assert first.status_code == 200
        assert second.status_code == 200

        detail = client.get(f"/api/rooms/{room['id']}", headers=headers)
        assert detail.json()["member_count"] == 2

    def test_private_room_rejects_direct_join(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        outsider = user_factory("Outsider")
        room = _create_room(client, auth_headers(owner), "secret", "private")

        response = client.post(
            f"/api/rooms/{room['id']}/join",
            headers=auth_headers(outsider),
        )
        assert response.status_code == 403
        assert "不公开" in response.json()["detail"]

    def test_full_room_returns_409(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        member = user_factory("Member")
        room = _create_room(
            client, auth_headers(owner), max_members=1
        )

        response = client.post(
            f"/api/rooms/{room['id']}/join",
            headers=auth_headers(member),
        )
        assert response.status_code == 409
        assert "已满" in response.json()["detail"]

    def test_member_can_leave_but_owner_cannot(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        member = user_factory("Member")
        room = _create_room(client, auth_headers(owner))
        member_headers = auth_headers(member)
        client.post(f"/api/rooms/{room['id']}/join", headers=member_headers)

        owner_leave = client.post(
            f"/api/rooms/{room['id']}/leave",
            headers=auth_headers(owner),
        )
        assert owner_leave.status_code == 400
        assert "群主" in owner_leave.json()["detail"]

        member_leave = client.post(
            f"/api/rooms/{room['id']}/leave", headers=member_headers
        )
        assert member_leave.status_code == 200
        assert client.get(
            f"/api/rooms/{room['id']}/members", headers=auth_headers(owner)
        ).json()[0]["id"] == owner.id


class TestRoomInvites:
    def test_invite_list_accept_flow(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        invitee = user_factory("Invitee")
        owner_headers = auth_headers(owner)
        invitee_headers = auth_headers(invitee)
        room = _create_room(client, owner_headers, "secret", "private")

        invite = client.post(
            f"/api/rooms/{room['id']}/invites",
            json={"invitee_id": invitee.id},
            headers=owner_headers,
        )
        assert invite.status_code == 201
        payload = invite.json()
        assert payload["status"] == "pending"
        assert payload["room_name"] == "secret"

        pending = client.get("/api/rooms/invites", headers=invitee_headers)
        assert pending.status_code == 200
        assert [i["id"] for i in pending.json()] == [payload["id"]]

        accepted = client.post(
            f"/api/rooms/invites/{payload['id']}/accept",
            headers=invitee_headers,
        )
        assert accepted.status_code == 200
        assert client.get(
            "/api/rooms/invites", headers=invitee_headers
        ).json() == []
        member_ids = {
            m["id"]
            for m in client.get(
                f"/api/rooms/{room['id']}/members", headers=owner_headers
            ).json()
        }
        assert member_ids == {owner.id, invitee.id}
        assert client.get(
            "/api/rooms", headers=invitee_headers
        ).json()[0]["id"] == room["id"]

    def test_reject_invite_does_not_join(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        invitee = user_factory("Invitee")
        owner_headers = auth_headers(owner)
        invitee_headers = auth_headers(invitee)
        room = _create_room(client, owner_headers, "secret", "private")
        invite = client.post(
            f"/api/rooms/{room['id']}/invites",
            json={"invitee_id": invitee.id},
            headers=owner_headers,
        ).json()

        rejected = client.post(
            f"/api/rooms/invites/{invite['id']}/reject",
            headers=invitee_headers,
        )
        assert rejected.status_code == 200
        assert client.get(
            "/api/rooms/invites", headers=invitee_headers
        ).json() == []
        assert client.get(
            f"/api/rooms/{room['id']}", headers=invitee_headers
        ).status_code == 200
        member_ids = {
            m["id"]
            for m in client.get(
                f"/api/rooms/{room['id']}/members", headers=owner_headers
            ).json()
        }
        assert member_ids == {owner.id}
        assert client.post(
            f"/api/rooms/invites/{invite['id']}/accept",
            headers=invitee_headers,
        ).status_code == 400

    def test_only_owner_can_invite_and_member_cannot_be_invited_twice(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        intruder = user_factory("Intruder")
        member = user_factory("Member")
        owner_headers = auth_headers(owner)
        room = _create_room(client, owner_headers)
        client.post(
            f"/api/rooms/{room['id']}/join", headers=auth_headers(member)
        )

        forbidden = client.post(
            f"/api/rooms/{room['id']}/invites",
            json={"invitee_id": intruder.id},
            headers=auth_headers(intruder),
        )
        assert forbidden.status_code == 403
        assert "群主或管理员" in forbidden.json()["detail"]

        already_member = client.post(
            f"/api/rooms/{room['id']}/invites",
            json={"invitee_id": member.id},
            headers=owner_headers,
        )
        assert already_member.status_code == 400
        assert "已是聊天室成员" in already_member.json()["detail"]

    def test_reinvite_resets_same_record_to_pending(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        invitee = user_factory("Invitee")
        owner_headers = auth_headers(owner)
        invitee_headers = auth_headers(invitee)
        room = _create_room(client, owner_headers, "secret", "private")

        first = client.post(
            f"/api/rooms/{room['id']}/invites",
            json={"invitee_id": invitee.id},
            headers=owner_headers,
        ).json()
        client.post(
            f"/api/rooms/invites/{first['id']}/reject",
            headers=invitee_headers,
        )
        second = client.post(
            f"/api/rooms/{room['id']}/invites",
            json={"invitee_id": invitee.id},
            headers=owner_headers,
        ).json()

        assert second["id"] == first["id"]
        assert second["status"] == "pending"
        assert len(client.get(
            "/api/rooms/invites", headers=invitee_headers
        ).json()) == 1
        assert client.post(
            f"/api/rooms/invites/{first['id']}/accept",
            headers=auth_headers(user_factory("Other")),
        ).status_code == 404

    def test_invitable_users_exclude_self_and_members(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        member = user_factory("Member")
        outsider = user_factory("Outsider")
        owner_headers = auth_headers(owner)
        room = _create_room(client, owner_headers)
        client.post(
            f"/api/rooms/{room['id']}/join", headers=auth_headers(member)
        )

        users = client.get(
            "/api/rooms/invitable-users", headers=owner_headers
        )
        assert users.status_code == 200
        ids = {u["id"] for u in users.json()}
        assert owner.id not in ids
        assert member.id not in ids
        assert outsider.id in ids

    def test_outsider_cannot_see_members(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        outsider = user_factory("Outsider")
        room = _create_room(client, auth_headers(owner), "secret", "private")
        response = client.get(
            f"/api/rooms/{room['id']}/members",
            headers=auth_headers(outsider),
        )
        assert response.status_code == 403
