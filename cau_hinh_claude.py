"""Thêm/gỡ MCP Server trong cấu hình Claude Desktop, luôn sao lưu trước và giữ nguyên các mục khác.

    python cau_hinh_claude.py --xem      # chỉ hiện file cấu hình sẽ dùng
    python cau_hinh_claude.py --cai      # sao lưu rồi thêm "autocad-pccc"
    python cau_hinh_claude.py --go       # sao lưu rồi gỡ
    (thêm --file "đường dẫn" nếu có nhiều bản Claude Desktop)
"""
import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

TEN = "autocad-pccc"
GOC = Path(__file__).resolve().parent
FILE = "claude_desktop_config.json"


def cac_thu_muc():
    """Thư mục dữ liệu Claude Desktop, ưu tiên kiểu cài mới nhất."""
    local, roam = Path(os.environ["LOCALAPPDATA"]), Path(os.environ["APPDATA"])
    ds = [*sorted((local / "Claude-Data").glob("claude_*")),
          *(p / "LocalCache" / "Roaming" / "Claude" for p in sorted((local / "Packages").glob("Claude_*"))),
          roam / "Claude"]
    return [d for d in ds if d.is_dir()]


def tim_file():
    tm = cac_thu_muc()
    co = [d / FILE for d in tm if (d / FILE).is_file()]
    if co:
        return co[0]
    if tm:
        return tm[0] / FILE
    raise SystemExit("Chưa thấy Claude Desktop. Cài và mở Claude Desktop một lần rồi chạy lại.")


def _doc(f):
    if not f.exists() or not f.read_bytes().strip():
        return {}
    try:
        d = json.loads(f.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        raise SystemExit(f"DỪNG: {f} không phải JSON hợp lệ ({e}). Chưa sửa gì.")
    if not isinstance(d, dict) or not isinstance(d.get("mcpServers", {}), dict):
        raise SystemExit(f"DỪNG: cấu trúc {f} không như mong đợi. Chưa sửa gì.")
    return d


def _ghi(f, d, thu_muc_sao_luu):
    sao = None
    if f.exists():
        thu_muc_sao_luu.mkdir(parents=True, exist_ok=True)
        sao = thu_muc_sao_luu / f"{f.stem}_{datetime.now():%Y%m%d_%H%M%S_%f}.json"
        shutil.copyfile(f, sao)
        if sao.read_bytes() != f.read_bytes():
            raise SystemExit("DỪNG: bản sao lưu không khớp. Chưa sửa gì.")
    tam = f.with_name(f.name + ".pccc_tam")
    tam.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    json.loads(tam.read_text(encoding="utf-8"))
    os.replace(tam, f)
    return sao


def cai(f, thu_muc_sao_luu=GOC / "backup_cau_hinh"):
    d = _doc(f)
    muc = {"command": sys.executable, "args": [str(GOC / "server.py")]}
    d.setdefault("mcpServers", {})[TEN] = muc
    return _ghi(f, d, thu_muc_sao_luu)


def go(f, thu_muc_sao_luu=GOC / "backup_cau_hinh"):
    d = _doc(f)
    if TEN not in d.get("mcpServers", {}):
        return None
    del d["mcpServers"][TEN]
    if not d["mcpServers"]:
        del d["mcpServers"]
    return _ghi(f, d, thu_muc_sao_luu)


def main():
    p = argparse.ArgumentParser()
    n = p.add_mutually_exclusive_group(required=True)
    for c in ("--xem", "--cai", "--go"):
        n.add_argument(c, action="store_true")
    p.add_argument("--file", type=Path)
    a = p.parse_args()
    f = a.file or tim_file()
    print("File cấu hình:", f)
    if not a.xem:
        sao = cai(f) if a.cai else go(f)
        print("Bản sao lưu:", sao or "(không cần: chưa có file cũ hoặc không có gì để gỡ)")
    print("MCP Server đang khai báo:", ", ".join(_doc(f).get("mcpServers", {})) or "(không có)")
    if not a.xem:
        print("Thoát hẳn Claude Desktop (biểu tượng ở khay hệ thống > Quit) rồi mở lại.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
