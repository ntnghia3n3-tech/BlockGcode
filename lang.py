"""Hai ngôn ngữ giao diện. Mọi chữ hiện cho người dùng viết thành cặp tr("Việt", "English")."""
import json
import os

LANGUAGES = {"vi": "Tiếng Việt", "en": "English"}
SETTINGS = os.path.join(os.path.expanduser("~"), ".blockgcode.json")
current = "vi"


def tr(vi, en):
    return vi if current == "vi" else en


def load():
    """Đọc ngôn ngữ đã chọn lần trước. Chưa có file thì giữ tiếng Việt."""
    global current
    if not os.path.isfile(SETTINGS):
        return
    with open(SETTINGS, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and data.get("language") in LANGUAGES:
        current = data["language"]


def save():
    with open(SETTINGS, "w", encoding="utf-8") as f:
        json.dump({"language": current}, f)
