"""附件响应中的 url 字段：供前端预览，派生自 file_path，不参与入库。"""

from datetime import datetime
from types import SimpleNamespace

from app.schemas.message import AttachmentResponse


def make_attachment(file_path):
    return SimpleNamespace(
        id=1,
        message_id=2,
        filename="u.png",
        original_name="截图.png",
        file_size=10,
        mime_type="image/png",
        file_path=file_path,
        created_at=datetime(2026, 1, 1),
    )


def test_url_derived_from_posix_file_path():
    resp = AttachmentResponse.model_validate(
        make_attachment("files/1/2026/0101/u.png")
    )
    assert resp.url == "/static/files/1/2026/0101/u.png"


def test_url_normalizes_windows_separators():
    resp = AttachmentResponse.model_validate(
        make_attachment("files\\private_7\\2026\\0101\\u.png")
    )
    assert resp.url == "/static/files/private_7/2026/0101/u.png"


def test_url_is_empty_without_file_path():
    resp = AttachmentResponse.model_validate(make_attachment(None))
    assert resp.url == ""
