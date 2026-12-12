"""工具函数、通用响应与简单 Schema 的单元测试。"""
import builtins
import json
import os
import shutil

import pytest

from app import utils
from app.models.message import Message
from app.schemas.private_chat import (
    PrivateChatBase,
    PrivateChatCreate,
    PrivateChatResponse,
    PrivateChatWithUserResponse,
)
from app.utils import file_utils, validators
from app.utils.response import (
    created,
    fail,
    forbidden,
    not_found,
    page,
    server_error,
    success,
    unauthorized,
)


class TestValidators:
    def test_email_and_normalize(self):
        assert validators.is_valid_email("a.b+c@example.com")
        assert not validators.is_valid_email("")
        assert not validators.is_valid_email(None)
        assert not validators.is_valid_email("a" * 250 + "@example.com")
        assert not validators.is_valid_email("not-an-email")
        assert validators.normalize_email("  ADMIN@Example.COM ") == "admin@example.com"

    def test_password_strength_all_levels(self):
        assert validators.check_password_strength("") [:2] == (
            False,
            "Password must be at least 6 characters",
        )
        assert validators.check_password_strength("A1!")[2] == 0
        assert validators.check_password_strength("a" * 129)[0] is False

        strong = validators.check_password_strength("Abcdefg1!Long")
        assert strong[0] is True
        assert strong[1] == "Strong password"
        assert strong[2] >= 4

        medium = validators.check_password_strength("Abcdef1")
        assert medium[0] is True
        assert medium[1] == "Medium password"
        assert medium[2] == 3

        weak = validators.check_password_strength("abcdef")
        assert weak[0] is False
        assert "uppercase" in weak[1]
        assert "digit" in weak[1]
        assert "special" in weak[1]

        assert len(validators.hash_password("secret")) == 16

    def test_sanitizers(self):
        assert validators.sanitize_username("") == ""
        assert validators.sanitize_username(" <b>Alice</b> ") == "Alice"
        assert validators.sanitize_username("a" * 80) == "a" * 50

        assert validators.sanitize_display_name("") == ""
        assert validators.sanitize_display_name("<i>Bob</i>") == "Bob"
        assert len(validators.sanitize_display_name("n" * 120)) == 100

        assert validators.sanitize_message_text("") == ""
        assert validators.sanitize_message_text(
            '<b>hi</b><a href="x" onclick="y">l</a>'
        ) == '<b>hi</b><a href="x">l</a>'
        assert len(validators.sanitize_message_text("m" * 6000)) == 5000
        assert validators.strip_html("<p>abc</p>") == "abc"

    def test_file_type_and_size_validation(self):
        assert not validators.is_allowed_file_type("")
        assert not validators.is_allowed_file_type("noext")
        assert not validators.is_allowed_file_type("evil.exe")
        assert validators.is_allowed_file_type("a.png", "image/png", strict_image=True)
        assert not validators.is_allowed_file_type("a.png", "text/plain", strict_image=True)
        assert not validators.is_allowed_file_type("a.exe", "image/png", strict_image=True)
        assert validators.is_allowed_file_type("a.pdf", "application/pdf")
        assert not validators.is_allowed_file_type("a.pdf", "text/html")

        assert validators.validate_file_size(0) == (False, "Empty file")
        ok, message = validators.validate_file_size(2 * 1024 * 1024, max_mb=1)
        assert ok is False and "2.0 MB" in message
        assert validators.validate_file_size(10)[0] is True

    def test_username_room_name_and_rate_limit(self):
        assert validators.is_valid_username("")[0] is False
        assert validators.is_valid_username("   ")[0] is False
        assert validators.is_valid_username("a")[0] is False
        assert validators.is_valid_username("a" * 51)[0] is False
        assert validators.is_valid_username("alice") == (True, "OK")

        assert validators.validate_room_name("")[0] is False
        assert validators.validate_room_name("  ")[0] is False
        assert validators.validate_room_name("a" * 101)[0] is False
        assert validators.validate_room_name("room") == (True, "OK")

        assert validators.parse_rate_limit("3/s") == 3
        assert validators.parse_rate_limit("4/m") == 240
        assert validators.parse_rate_limit("5/h") == 18000
        assert validators.parse_rate_limit("6/d") == 518400
        with pytest.raises(ValueError):
            validators.parse_rate_limit("bad")


class TestResponseHelpers:
    def test_all_helpers(self):
        assert success().code == 200
        assert success("x", "done").data == "x"
        assert fail(418, "teapot").code == 418
        assert created().code == 201
        assert unauthorized().code == 401
        assert forbidden().code == 403
        assert not_found().code == 404
        assert server_error().code == 500

        result = page(["a", "b"], total=5, page_num=2, page_size=2)
        assert result.data.total_pages == 3
        empty = page([], total=0, page_num=1, page_size=0)
        assert empty.data.total_pages == 0


class TestSimpleSchemasAndModels:
    def test_private_chat_schemas(self):
        assert PrivateChatBase().model_dump() == {}
        assert PrivateChatCreate(user2_id=2).user2_id == 2
        response = PrivateChatResponse(
            id=1,
            user1_id=1,
            user2_id=2,
            created_at="2026-01-01T00:00:00",
            updated_at="2026-01-01T00:00:00",
        )
        assert response.id == 1
        detailed = PrivateChatWithUserResponse(
            **response.model_dump(),
            other_user_id=2,
            other_username="bob",
        )
        assert detailed.unread_count == 0

    def test_message_json_helpers(self):
        message = Message(mentions=None, edit_history=None)
        assert message.get_mentions_list() == []
        assert message.get_edit_history_list() == []
        message.mentions = "not-json"
        message.edit_history = "{}"
        assert message.get_mentions_list() == []
        assert message.get_edit_history_list() == {}
        message.mentions = json.dumps([1, 2])
        message.edit_history = json.dumps([{"content": "old"}])
        assert message.get_mentions_list() == [1, 2]
        assert message.get_edit_history_list()[0]["content"] == "old"


class TestFileUtils:
    def test_paths_and_basic_operations(self, monkeypatch, tmp_path):
        data_root = tmp_path / "data"
        messages = data_root / "messages"
        uploads = data_root / "uploads"
        exports = data_root / "exports"
        chunks = data_root / "chunks"
        monkeypatch.setattr(file_utils, "DATA_ROOT", str(data_root))
        monkeypatch.setattr(file_utils, "MESSAGES_DIR", str(messages))
        monkeypatch.setattr(file_utils, "UPLOADS_DIR", str(uploads))
        monkeypatch.setattr(file_utils, "EXPORTS_DIR", str(exports))
        monkeypatch.setattr(file_utils, "CHUNK_DIR", str(chunks))
        file_utils.ensure_dirs()
        assert messages.is_dir() and uploads.is_dir()

        room_path = file_utils.room_message_path(1)
        assert room_path.endswith(os.path.join("messages", "room_1.json"))
        assert file_utils.private_message_path(9, 2).endswith("private_2-9.json")
        assert file_utils.safe_filename("a.TXT").endswith(".txt")
        assert "." not in file_utils.safe_filename("noext")
        assert file_utils.upload_path("a.png").startswith(str(uploads))
        assert file_utils.export_path("x.txt").startswith(str(exports))

        path = tmp_path / "messages.json"
        assert file_utils.append_message(str(path), {"a": 1}) is True
        assert file_utils.append_message(str(path), {"a": 2}) is True
        write_dir = tmp_path / "as-file"
        write_dir.mkdir()
        assert file_utils.append_message(str(write_dir), {"a": 3}) is False

        records = file_utils.read_messages_reverse(str(path))
        assert records == [{"a": 2}, {"a": 1}]
        assert file_utils.read_messages_reverse(str(path), max_lines=1) == [{"a": 2}]
        assert file_utils.read_messages_reverse(str(tmp_path / "none.json")) == []

        mixed = tmp_path / "mixed.json"
        mixed.write_text('{"ts": 1}\nnot-json\n{"ts": 2}\n', encoding="utf-8")
        assert len(file_utils.read_messages_reverse(str(mixed))) == 2

        timed = tmp_path / "timed.json"
        timed.write_text(
            '{"ts": 1}\n{"ts": 2000000000000}\n{"ts": 3}\n',
            encoding="utf-8",
        )
        assert [m["ts"] for m in file_utils.read_messages_by_time(
            str(timed), start_time=1.5, end_time=4
        )] == [3]
        assert len(file_utils.read_messages_by_time(str(timed), max_lines=2)) == 2

        assert file_utils.count_message_lines(str(path)) == 2
        assert file_utils.count_message_lines(str(write_dir)) == 0
        assert file_utils.get_file_size_mb(str(path)) > 0
        assert file_utils.get_file_size_mb(str(write_dir)) == 0
        assert file_utils.file_exists(str(path)) is True

    def test_list_delete_and_disk_space(self, monkeypatch, tmp_path):
        target = tmp_path / "messages"
        target.mkdir(exist_ok=True)
        (target / "a.json").write_text("{}", encoding="utf-8")
        (target / "b.txt").write_text("x", encoding="utf-8")
        assert [os.path.basename(p) for p in file_utils.list_message_files(str(target))] == ["a.json"]
        assert list(file_utils.list_message_files(str(tmp_path / "missing"))) == []

        file_path = target / "delete.json"
        file_path.write_text("x", encoding="utf-8")
        assert file_utils.delete_message_file(str(file_path)) is True
        assert file_utils.delete_message_file(str(file_path)) is False
        assert file_utils.delete_message_file(str(target)) is False

        monkeypatch.setattr(file_utils, "DATA_ROOT", str(tmp_path))
        assert file_utils.check_disk_space(0) is True

        def broken_disk_usage(_):
            raise OSError("boom")

        monkeypatch.setattr(shutil, "disk_usage", broken_disk_usage)
        assert file_utils.check_disk_space(10**9) is True
