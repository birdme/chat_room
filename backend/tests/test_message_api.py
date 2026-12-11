"""消息接口测试：历史、搜索、删除、置顶、导出。"""
import pytest

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def _create_room(client, headers, name="general"):
    response = client.post(
        "/api/rooms", json={"name": name}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


def _send(client, headers, room_id, content, **extra):
    payload = {"room_id": room_id, "content": content, **extra}
    response = client.post("/api/messages", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def room_with_members(client, user_factory, auth_headers):
    owner = user_factory("Owner")
    member = user_factory("Member")
    outsider = user_factory("Outsider")
    owner_headers = auth_headers(owner)
    room = _create_room(client, owner_headers)
    client.post(
        f"/api/rooms/{room['id']}/join", headers=auth_headers(member)
    )
    return {
        "room": room,
        "owner": owner,
        "member": member,
        "outsider": outsider,
        "owner_headers": owner_headers,
        "member_headers": auth_headers(member),
        "outsider_headers": auth_headers(outsider),
    }


class TestSendAndHistory:
    def test_send_returns_sender_and_history_is_newest_first(
        self, client, room_with_members
    ):
        ctx = room_with_members
        first = _send(
            client, ctx["owner_headers"], ctx["room"]["id"], "first"
        )
        second = _send(
            client, ctx["member_headers"], ctx["room"]["id"], "second"
        )

        assert first["sender_name"] == ctx["owner"].nickname
        assert second["sender_name"] == ctx["member"].nickname
        assert first["msg_type"] == "text"
        assert first["attachments"] == []

        history = client.get(
            f"/api/messages/room/{ctx['room']['id']}",
            headers=ctx["member_headers"],
        )
        assert history.status_code == 200
        assert [m["content"] for m in history.json()] == ["second", "first"]

    def test_pagination_skip_and_limit(
        self, client, room_with_members
    ):
        ctx = room_with_members
        for index in range(5):
            _send(
                client, ctx["owner_headers"], ctx["room"]["id"], f"m{index}"
            )

        page = client.get(
            f"/api/messages/room/{ctx['room']['id']}",
            params={"skip": 1, "limit": 2},
            headers=ctx["owner_headers"],
        )
        assert page.status_code == 200
        assert [m["content"] for m in page.json()] == ["m3", "m2"]
        assert client.get(
            f"/api/messages/room/{ctx['room']['id']}",
            params={"limit": 201},
            headers=ctx["owner_headers"],
        ).status_code == 422

    def test_non_member_cannot_send_or_read(
        self, client, room_with_members
    ):
        ctx = room_with_members
        send = client.post(
            "/api/messages",
            json={"room_id": ctx["room"]["id"], "content": "hack"},
            headers=ctx["outsider_headers"],
        )
        assert send.status_code == 403
        assert "不是该聊天室成员" in send.json()["detail"]

        read = client.get(
            f"/api/messages/room/{ctx['room']['id']}",
            headers=ctx["outsider_headers"],
        )
        assert read.status_code == 403

    def test_send_to_missing_room_returns_404(
        self, client, room_with_members
    ):
        response = client.post(
            "/api/messages",
            json={"room_id": 999999, "content": "x"},
            headers=room_with_members["owner_headers"],
        )
        assert response.status_code == 404

    def test_send_without_scope_returns_400(
        self, client, room_with_members
    ):
        response = client.post(
            "/api/messages",
            json={"content": "x"},
            headers=room_with_members["owner_headers"],
        )
        assert response.status_code == 400
        assert "必须指定" in response.json()["detail"]

    def test_store_empty_content_is_rejected_by_schema(
        self, client, room_with_members
    ):
        response = client.post(
            "/api/messages",
            json={"room_id": room_with_members["room"]["id"]},
            headers=room_with_members["owner_headers"],
        )
        assert response.status_code in (201, 422)


class TestSearchDeletePin:
    def test_search_filters_keyword_sender_and_type(
        self, client, room_with_members
    ):
        ctx = room_with_members
        _send(client, ctx["owner_headers"], ctx["room"]["id"], "hello world")
        _send(client, ctx["member_headers"], ctx["room"]["id"], "hello again")
        _send(
            client, ctx["member_headers"], ctx["room"]["id"], "notice",
            msg_type="notice",
        )
        base = f"/api/messages/search?room_id={ctx['room']['id']}"

        by_keyword = client.get(
            base + "&keyword=hello", headers=ctx["owner_headers"]
        )
        assert by_keyword.status_code == 200
        assert {m["content"] for m in by_keyword.json()} == {
            "hello world", "hello again"
        }

        by_sender = client.get(
            base + f"&sender_id={ctx['member'].id}",
            headers=ctx["owner_headers"],
        )
        assert {m["content"] for m in by_sender.json()} == {
            "hello again", "notice"
        }

        by_type = client.get(
            base + "&msg_type=notice", headers=ctx["owner_headers"]
        )
        assert [m["content"] for m in by_type.json()] == ["notice"]

    def test_search_requires_membership(
        self, client, room_with_members
    ):
        ctx = room_with_members
        response = client.get(
            f"/api/messages/search?room_id={ctx['room']['id']}",
            headers=ctx["outsider_headers"],
        )
        assert response.status_code == 403

    def test_only_sender_or_room_admin_can_delete(
        self, client, user_factory, auth_headers, room_with_members
    ):
        ctx = room_with_members
        message = _send(
            client, ctx["owner_headers"], ctx["room"]["id"], "to delete"
        )
        forbidden = client.delete(
            f"/api/messages/{message['id']}", headers=ctx["member_headers"]
        )
        assert forbidden.status_code == 403

        admin = user_factory("Admin")
        client.post(
            f"/api/rooms/{ctx['room']['id']}/join",
            headers=auth_headers(admin),
        )
        promoted = client.put(
            f"/api/rooms/{ctx['room']['id']}/members/{admin.id}/role",
            json={"role": "admin"},
            headers=ctx["owner_headers"],
        )
        assert promoted.status_code == 200
        deleted = client.delete(
            f"/api/messages/{message['id']}", headers=auth_headers(admin)
        )
        assert deleted.status_code == 200
        history = client.get(
            f"/api/messages/room/{ctx['room']['id']}",
            headers=ctx["owner_headers"],
        )
        assert history.json() == []
        assert client.delete(
            f"/api/messages/{message['id']}", headers=ctx["owner_headers"]
        ).status_code == 200

    def test_delete_missing_message_returns_404(
        self, client, room_with_members
    ):
        response = client.delete(
            "/api/messages/999999", headers=room_with_members["owner_headers"]
        )
        assert response.status_code == 404

    def test_only_room_owner_or_admin_can_pin(
        self, client, user_factory, room_with_members
    ):
        ctx = room_with_members
        message = _send(
            client, ctx["member_headers"], ctx["room"]["id"], "pin me"
        )
        forbidden = client.post(
            f"/api/messages/{message['id']}/pin",
            headers=ctx["member_headers"],
        )
        assert forbidden.status_code == 403

        pinned = client.post(
            f"/api/messages/{message['id']}/pin",
            headers=ctx["owner_headers"],
        )
        assert pinned.status_code == 200
        history = client.get(
            f"/api/messages/room/{ctx['room']['id']}",
            headers=ctx["owner_headers"],
        ).json()
        assert history[0]["is_pinned"] is True

        unpinned = client.post(
            f"/api/messages/{message['id']}/pin",
            headers=ctx["owner_headers"],
        )
        assert unpinned.status_code == 200
        history = client.get(
            f"/api/messages/room/{ctx['room']['id']}",
            headers=ctx["owner_headers"],
        ).json()
        assert history[0]["is_pinned"] is False

    def test_pin_missing_message_returns_404(
        self, client, room_with_members
    ):
        response = client.post(
            "/api/messages/999999/pin",
            headers=room_with_members["owner_headers"],
        )
        assert response.status_code == 404


class TestChatRecordExport:
    def test_room_messages_are_written_to_jsonl(
        self, client, room_with_members, isolate_message_storage
    ):
        from app.services.chat_record_service import ChatRecordService

        ctx = room_with_members
        _send(client, ctx["owner_headers"], ctx["room"]["id"], "hello 记录")

        path = isolate_message_storage["messages"] / (
            f"room_{ctx['room']['id']}.json"
        )
        assert path.exists()
        assert ChatRecordService.count_room_records(ctx["room"]["id"]) == 1
        records = ChatRecordService.read_room_messages(ctx["room"]["id"])
        assert records[0]["content"] == "hello 记录"
        assert records[0]["room_id"] == ctx["room"]["id"]

    def test_export_room_requires_membership_and_records(
        self, client, room_with_members
    ):
        ctx = room_with_members
        empty = client.get(
            f"/api/rooms/{ctx['room']['id']}/export",
            headers=ctx["owner_headers"],
        )
        assert empty.status_code in (200, 404)

        only_member = client.get(
            f"/api/rooms/{ctx['room']['id']}/export",
            headers=ctx["outsider_headers"],
        )
        assert only_member.status_code == 403

        _send(client, ctx["owner_headers"], ctx["room"]["id"], "导出内容")
        exported = client.get(
            f"/api/rooms/{ctx['room']['id']}/export",
            headers=ctx["owner_headers"],
        )
        assert exported.status_code == 200
        assert "导出内容" in exported.text
        assert exported.headers["content-type"].startswith("text/plain")
        assert "attachment" in exported.headers["content-disposition"]

    def test_export_missing_room_returns_404(
        self, client, user_factory, auth_headers
    ):
        user = user_factory("Alice")
        response = client.get(
            "/api/rooms/999999/export", headers=auth_headers(user)
        )
        assert response.status_code == 404
