"""Thư viện dao của người dùng: danh sách hình học dao, lưu trong thư mục người dùng."""
import json
import os

import core

PATH = os.path.join(os.path.expanduser("~"), ".blockgcode_tools.json")
KEYS = ("ttype", "tool", "tangle", "tneck")
SAMPLES = [("flat", 4.0, 60.0, 0.0), ("flat", 3.0, 60.0, 0.0), ("flat", 2.0, 60.0, 0.0),
           ("ball", 4.0, 60.0, 0.0), ("vbit", 6.0, 60.0, 0.2), ("thread", 6.0, 60.0, 4.0)]


def load():
    """Danh sách dao. Chưa có file thì dùng các dao mẫu; file hỏng thì ValueError."""
    if not os.path.isfile(PATH):
        return [dict(zip(KEYS, row)) for row in SAMPLES]
    with open(PATH, encoding="utf-8") as f:
        rows = json.load(f)
    spec = [row for row in core.GENERAL if row[0] in KEYS]
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError(PATH)
    tools = [core.parse_params(spec, r) for r in rows]
    for t in tools:
        core.check_tool(t)
    return tools


def save(tools):
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(tools, f, indent=1)
