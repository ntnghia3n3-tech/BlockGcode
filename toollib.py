"""Thư viện dao: hình học và thông số cắt riêng của từng dao, lưu trong thư mục người dùng."""
import json
import os

import core

PATH = os.path.join(os.path.expanduser("~"), ".blockgcode_tools.json")
SHAPE = ("ttype", "tool", "tangle", "tneck")          # nhận ra một dao
KEYS = SHAPE + ("feed", "zspeed", "spindle", "zstep")   # mọi thứ được nhớ theo dao
SAMPLES = [("flat", 4.0, 60.0, 0.0), ("flat", 3.0, 60.0, 0.0), ("flat", 2.0, 60.0, 0.0),
           ("ball", 4.0, 60.0, 0.0), ("vbit", 6.0, 60.0, 0.2), ("thread", 6.0, 60.0, 3.0)]


def load():
    """Danh sách dao. Chưa có file thì dùng các dao mẫu; file hỏng thì ValueError."""
    if not os.path.isfile(PATH):
        return [parse(dict(zip(SHAPE, row))) for row in SAMPLES]
    with open(PATH, encoding="utf-8") as f:
        rows = json.load(f)
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError(PATH)
    return [parse(r) for r in rows]


def parse(values):
    """Thông số thiếu (file cũ chỉ có hình học) lấy giá trị mặc định."""
    tool = core.parse_params([row for row in core.GENERAL if row[0] in KEYS], values)
    core.check_general({**{k: d for k, _, d in core.GENERAL}, **tool})
    core.check_tool(tool)
    return tool


def find(tools, general):
    """Vị trí của dao có cùng hình học, hoặc None."""
    return next((i for i, t in enumerate(tools) if all(t[k] == general[k] for k in SHAPE)), None)


def save(tools):
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(tools, f, indent=1)
