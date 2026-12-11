"""私聊会话、私聊消息与文件上传下载接口测试。"""
import pytest

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def _create_room(client, headers, name="general"):
    response = client.post(
        "/api/rooms", json={"name": name}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


def _open_private_chat(client, headers, target_id):
    return client.get(f"/api/private/{target_id}", headers=headers)


def _send_private(client, headers, chat_id, content):
    return client.post(
        "/api/messages",
        json={"private_chat_id": chat_id, "content": content},
        headers=headers,
    )


def _upload(client, headers, *, room_id=None, chat_id=None, name="note.txt",
            content=b"hello file", mime="text/plain"):
    data = {}
    if room_id is not None:
        data["room_id"] = str(room_id)
    if chat_id is not None:
        data["private_chat_id"] = str(chat_id)
    return client.post(
        "/api/messages/upload",
        data=data,
        files={"file": (name, content, mime)},
        headers=headers,
    )


def _latest_attachment_id(db_session):
    from app.models.attachment import Attachment

    attachment = (
        db_session.query(Attachment).order_by(Attachment.id.desc()).first()
    )
    assert attachment is not None
    return attachment.id


class TestPrivateChat:
    def test_get_private_chat_is_idempotent_and_order_independent(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        alice_headers = auth_headers(alice)
        bob_headers = auth_headers(bob)

        first = _open_private_chat(client, alice_headers, bob.id)
        second = _open_private_chat(client, alice_headers, bob.id)
        reverse = _open_private_chat(client, bob_headers, alice.id)

        assert first.status_code == 200
        assert first.json()["private_chat_id"] == second.json()["private_chat_id"]
        assert reverse.json()["private_chat_id"] == first.json()["private_chat_id"]
        assert first.json()["target_user_id"] == bob.id
        assert first.json()["target_nickname"] == bob.nickname

    def test_private_chat_with_missing_target_returns_404(
        self, client, user_factory, auth_headers, db_session
    ):
        alice = user_factory("Alice")
        response = _open_private_chat(
            client, auth_headers(alice), 999999
        )
        assert response.status_code == 404

        from app.models.private_chat import PrivateChat

        assert db_session.query(PrivateChat).count() == 0

    def test_both_participants_can_send_and_read_private_messages(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        alice_headers = auth_headers(alice)
        bob_headers = auth_headers(bob)
        chat_id = _open_private_chat(
            client, alice_headers, bob.id
        ).json()["private_chat_id"]

        first = _send_private(client, alice_headers, chat_id, "hi bob")
        second = _send_private(client, bob_headers, chat_id, "hi alice")
        assert first.status_code == 201
        assert second.status_code == 201
        assert first.json()["private_chat_id"] == chat_id

        history = client.get(
            f"/api/messages/private/{chat_id}", headers=bob_headers
        )
        assert history.status_code == 200
        assert [m["content"] for m in history.json()] == ["hi alice", "hi bob"]

    def test_outsider_cannot_read_or_send_private_messages(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        eve = user_factory("Eve")
        alice_headers = auth_headers(alice)
        eve_headers = auth_headers(eve)
        chat_id = _open_private_chat(
            client, alice_headers, bob.id
        ).json()["private_chat_id"]
        _send_private(client, alice_headers, chat_id, "secret")

        read = client.get(
            f"/api/messages/private/{chat_id}", headers=eve_headers
        )
        send = _send_private(client, eve_headers, chat_id, "intrude")
        assert read.status_code == 403
        assert send.status_code == 403
        assert "不是该私聊的参与者" in send.json()["detail"]

    def test_missing_private_chat_returns_404(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        headers = auth_headers(alice)
        assert client.get(
            "/api/messages/private/999999", headers=headers
        ).status_code == 404
        assert _send_private(
            client, headers, 999999, "x"
        ).status_code == 404

    def test_private_record_is_written_and_exported(
        self, client, user_factory, auth_headers, isolate_message_storage
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        alice_headers = auth_headers(alice)
        bob_headers = auth_headers(bob)
        chat_id = _open_private_chat(
            client, alice_headers, bob.id
        ).json()["private_chat_id"]
        _send_private(client, alice_headers, chat_id, "私聊导出内容")

        low, high = sorted((alice.id, bob.id))
        path = isolate_message_storage["messages"] / (
            f"private_{low}-{high}.json"
        )
        assert path.exists()

        exported = client.get(
            f"/api/private/{bob.id}/export", headers=alice_headers
        )
        assert exported.status_code == 200
        assert "私聊导出内容" in exported.text
        assert "attachment" in exported.headers["content-disposition"]
        assert exported.headers["x-content-type-options"] == "nosniff"

    def test_private_export_requires_existing_conversation(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        response = client.get(
            f"/api/private/{bob.id}/export", headers=auth_headers(alice)
        )
        assert response.status_code == 404


class TestRoomFileUpload:
    def test_upload_info_download_roundtrip(
        self, client, user_factory, auth_headers, db_session
    ):
        alice = user_factory("Alice")
        headers = auth_headers(alice)
        room = _create_room(client, headers)

        uploaded = _upload(
            client, headers, room_id=room["id"],
            name="hello.txt", content="你好，附件".encode("utf-8"),
        )
        assert uploaded.status_code == 200, uploaded.text
        assert uploaded.json()["file"] == "hello.txt"

        history = client.get(
            f"/api/messages/room/{room['id']}", headers=headers
        ).json()
        assert history[0]["msg_type"] == "file"
        assert history[0]["attachments"][0]["original_name"] == "hello.txt"
        assert history[0]["attachments"][0]["file_size"] == len(
            "你好，附件".encode("utf-8")
        )

        attachment_id = _latest_attachment_id(db_session)
        info = client.get(
            f"/api/messages/files/{attachment_id}/info", headers=headers
        )
        assert info.status_code == 200
        assert info.json()["exists"] is True
        assert info.json()["mime_type"].startswith("text/plain")

        downloaded = client.get(
            f"/api/messages/files/{attachment_id}/download", headers=headers
        )
        assert downloaded.status_code == 200
        assert downloaded.content == "你好，附件".encode("utf-8")
        assert downloaded.headers["x-content-type-options"] == "nosniff"
        assert "attachment" in downloaded.headers["content-disposition"]

    def test_non_member_cannot_upload_or_download(
        self, client, user_factory, auth_headers, db_session
    ):
        owner = user_factory("Owner")
        outsider = user_factory("Outsider")
        owner_headers = auth_headers(owner)
        outsider_headers = auth_headers(outsider)
        room = _create_room(client, owner_headers)

        uploaded = _upload(
            client, owner_headers, room_id=room["id"]
        )
        assert uploaded.status_code == 200
        attachment_id = _latest_attachment_id(db_session)

        assert _upload(
            client, outsider_headers, room_id=room["id"]
        ).status_code == 403
        assert client.get(
            f"/api/messages/files/{attachment_id}/info",
            headers=outsider_headers,
        ).status_code == 403
        assert client.get(
            f"/api/messages/files/{attachment_id}/download",
            headers=outsider_headers,
        ).status_code == 403

    def test_upload_rejects_bad_extension_and_missing_scope(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        headers = auth_headers(owner)
        room = _create_room(client, headers)

        bad_ext = _upload(
            client, headers, room_id=room["id"],
            name="payload.exe", content=b"MZ",
            mime="application/octet-stream",
        )
        assert bad_ext.status_code == 400
        assert "不支持的文件类型" in bad_ext.json()["detail"]

        no_scope = _upload(client, headers)
        assert no_scope.status_code == 400
        assert "必须指定" in no_scope.json()["detail"]

        missing_room = _upload(
            client, headers, room_id=999999
        )
        assert missing_room.status_code == 404

    def test_missing_attachment_returns_404(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        headers = auth_headers(alice)
        assert client.get(
            "/api/messages/files/999999/info", headers=headers
        ).status_code == 404
        assert client.get(
            "/api/messages/files/999999/download", headers=headers
        ).status_code == 404

    def test_private_attachment_is_accessible_to_both_participants_only(
        self, client, user_factory, auth_headers, db_session
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        eve = user_factory("Eve")
        alice_headers = auth_headers(alice)
        bob_headers = auth_headers(bob)
        eve_headers = auth_headers(eve)
        chat_id = _open_private_chat(
            client, alice_headers, bob.id
        ).json()["private_chat_id"]

        uploaded = _upload(
            client, alice_headers, chat_id=chat_id,
            name="secret.txt", content=b"private file",
        )
        assert uploaded.status_code == 200, uploaded.text
        attachment_id = _latest_attachment_id(db_session)

        for headers in (alice_headers, bob_headers):
            info = client.get(
                f"/api/messages/files/{attachment_id}/info", headers=headers
            )
            assert info.status_code == 200
            downloaded = client.get(
                f"/api/messages/files/{attachment_id}/download",
                headers=headers,
            )
            assert downloaded.status_code == 200
            assert downloaded.content == b"private file"

        assert client.get(
            f"/api/messages/files/{attachment_id}/info", headers=eve_headers
        ).status_code == 403
        assert client.get(
            f"/api/messages/files/{attachment_id}/download",
            headers=eve_headers,
        ).status_code == 403

    def test_participant_can_upload_to_missing_private_chat(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        response = _upload(
            client, auth_headers(alice), chat_id=999999
        )
        assert response.status_code == 404
