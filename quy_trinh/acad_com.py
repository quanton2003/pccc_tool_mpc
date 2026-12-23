"""Hàm dùng chung để điều khiển AutoCAD đang mở qua COM (pywin32)."""
import ctypes
import os
import time

import pythoncom
import pywintypes
import win32com.client
import win32gui
import win32ui
from win32com.client import VARIANT

# AutoCAD đang bận (đang chạy lệnh, mở hộp thoại...) -> chờ rồi thử lại
_BUSY = {-2147418111, -2147417846}  # RPC_E_CALL_REJECTED, RPC_E_SERVERCALL_RETRYLATER


def retry(fn, tries=40, wait=0.25):
    for i in range(tries):
        try:
            return fn()
        except pywintypes.com_error as e:
            if e.hresult not in _BUSY or i == tries - 1:
                raise
        except AttributeError:          # win32com báo thế này khi AutoCAD bận lúc tra tên hàm
            if i >= min(tries - 1, 20):
                raise
        time.sleep(wait)


# Có máy không đăng ký tên chung (vd chỉ có AutoCAD 2022) -> thử tiếp tên theo phiên bản: 24 = 2021/2022, 24.1 = 2022
_PROGID = ("AutoCAD.Application", "AutoCAD.Application.24", "AutoCAD.Application.24.1")


def connect():
    """Gắn vào AutoCAD ĐANG MỞ; không tự khởi động phiên mới."""
    for ten in _PROGID:
        try:
            app = win32com.client.GetActiveObject(ten)
            break
        except pywintypes.com_error as e:
            loi = e
    else:
        raise SystemExit(f"Không tìm thấy AutoCAD đang mở: {loi}")
    for _ in range(20):                 # bận chốc lát thì chờ tối đa 5 giây
        if retry(lambda: app.GetAcadState().IsQuiescent):
            break
        time.sleep(0.25)
    else:
        raise SystemExit("AutoCAD đang chạy lệnh dở. Nhấn ESC trong AutoCAD rồi chạy lại.")
    return app


def pt(x, y, z=0.0):
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, (float(x), float(y), float(z)))


def pts2d(points):
    flat = [float(c) for p in points for c in p]
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, flat)


def wait_ready(app, doc, timeout=30):
    """Chờ AutoCAD rảnh thật sự (2 lần đọc liên tiếp thành công) sau Add/Zoom/SaveAs."""
    end, good = time.time() + timeout, 0
    while time.time() < end:
        try:
            good = good + 1 if (app.GetAcadState().IsQuiescent and doc.Layers.Count
                                and doc.ModelSpace.Count >= 0 and doc.Name) else 0
        except (AttributeError, pywintypes.com_error):
            good = 0
        if good >= 2:
            return
        time.sleep(0.15)
    raise TimeoutError("AutoCAD bận quá lâu")


def save_as(app, doc, path):
    retry(lambda: doc.SaveAs(str(path)))
    wait_ready(app, doc)


def zoom_all(app, doc):
    retry(lambda: doc.Regen(1))
    wait_ready(app, doc)
    retry(lambda: app.ZoomExtents())
    wait_ready(app, doc)
    retry(lambda: app.ZoomScaled(0.88, 1))      # chừa lề cho thanh điều hướng/ViewCube
    wait_ready(app, doc)


def new_metric_doc(app):
    """Documents.Add() không tham số có thể ra bản vẽ hệ inch -> chỉ rõ acadiso.dwt."""
    tpl = os.path.join(app.Preferences.Files.TemplateDwgPath, "acadiso.dwt")
    doc = retry(lambda: app.Documents.Add(tpl))
    wait_ready(app, doc)      # ngay sau Add, win32com báo AttributeError thay vì lỗi bận
    return doc


def is_blank(doc):
    """Bản vẽ trắng = chưa lưu ra file và không có đối tượng nào."""
    return doc.FullName == "" and doc.ModelSpace.Count == 0 and doc.PaperSpace.Count == 0


def send(doc, cmd, timeout=120):
    """Gửi lệnh ra dòng lệnh AutoCAD và chờ chạy xong."""
    retry(lambda: doc.SendCommand(cmd))
    end = time.time() + timeout
    while time.time() < end:
        time.sleep(0.1)
        try:
            if doc.Application.GetAcadState().IsQuiescent and not doc.GetVariable("CMDACTIVE"):
                return
        except pywintypes.com_error as e:
            if e.hresult not in _BUSY:
                raise
    raise TimeoutError(cmd)


def capture(hwnd, path):
    l, t, r, b = win32gui.GetWindowRect(hwnd)
    w, h = r - l, b - t
    hdc = win32gui.GetWindowDC(hwnd)
    src = win32ui.CreateDCFromHandle(hdc)
    mem = src.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(src, w, h)
    mem.SelectObject(bmp)
    ok = ctypes.windll.user32.PrintWindow(hwnd, mem.GetSafeHdc(), 2)  # PW_RENDERFULLCONTENT
    bmp.SaveBitmapFile(mem, str(path))
    mem.DeleteDC(); src.DeleteDC(); win32gui.ReleaseDC(hwnd, hdc)
    return bool(ok)
