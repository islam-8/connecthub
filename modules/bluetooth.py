# -*- coding: utf-8 -*-
"""
bluetooth.py — وحدة إدارة البلوتوث
تعتمد على BlueZ عبر أداة bluetoothctl. تدعم: الفحص، الإقران، الاتصال،
قطع الاتصال، الحذف، وقراءة قائمة الأجهزة المقترنة.
"""
import subprocess
import time

from modules.system_utils import run_cmd, tool_available


def get_status():
    """حالة محول البلوتوث: التشغيل، إمكانية الاكتشاف، الاسم."""
    if not tool_available("bluetoothctl"):
        return {"available": False, "error": "الأداة bluetoothctl (BlueZ) غير مثبتة"}

    res = run_cmd(["bluetoothctl", "show"])
    if not res["ok"] or not res["stdout"]:
        return {"available": False, "error": "تعذر الوصول إلى محول البلوتوث — تأكد من وجود جهاز بلوتوث"}

    status = {"available": True, "powered": False, "discoverable": False, "name": None}
    for line in res["stdout"].splitlines():
        line = line.strip()
        if line.startswith("Name:"):
            status["name"] = line.split(":", 1)[1].strip()
        elif line.startswith("Powered:"):
            status["powered"] = "yes" in line.lower()
        elif line.startswith("Discoverable:"):
            status["discoverable"] = "yes" in line.lower()

    connected = [d for d in get_paired_devices() if d.get("connected")]
    status["connected_count"] = len(connected)
    status["connected_devices"] = connected
    return status


def set_power(power=True):
    """تشغيل أو إيقاف محول البلوتوث."""
    res = run_cmd(["bluetoothctl", "power", "on" if power else "off"])
    return res["ok"]


def _guess_device_type(name):
    """تخمين نوع الجهاز من اسمه لعرض أيقونة مناسبة في الواجهة."""
    name_l = (name or "").lower()
    if any(k in name_l for k in ["headphone", "buds", "airpods", "earbud", "headset"]):
        return "headphones"
    if any(k in name_l for k in ["speaker", "soundbar", "boom"]):
        return "speaker"
    if any(k in name_l for k in ["mouse"]):
        return "mouse"
    if any(k in name_l for k in ["keyboard"]):
        return "keyboard"
    if any(k in name_l for k in ["iphone", "galaxy", "phone", "pixel", "xiaomi"]):
        return "phone"
    if any(k in name_l for k in ["watch", "band"]):
        return "watch"
    if any(k in name_l for k in ["tv", "chromecast"]):
        return "tv"
    return "device"


def scan_devices(duration=8):
    """فحص الأجهزة القريبة القابلة للاكتشاف لمدة محددة بالثواني."""
    if not tool_available("bluetoothctl"):
        return {"available": False, "error": "الأداة bluetoothctl غير مثبتة", "devices": []}

    run_cmd(["bluetoothctl", "power", "on"])
    try:
        proc = subprocess.Popen(
            ["bluetoothctl", "scan", "on"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        time.sleep(max(3, min(duration, 30)))
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
    except FileNotFoundError:
        return {"available": False, "error": "الأداة bluetoothctl غير مثبتة", "devices": []}

    res = run_cmd(["bluetoothctl", "devices"])
    devices = []
    if res["ok"]:
        for line in res["stdout"].splitlines():
            if line.startswith("Device"):
                parts = line.split(" ", 2)
                if len(parts) >= 3:
                    mac, name = parts[1], parts[2]
                    devices.append({"mac": mac, "name": name, "type": _guess_device_type(name)})
    return {"available": True, "devices": devices}


def get_paired_devices():
    """قائمة الأجهزة المقترنة مسبقاً مع حالة اتصال كل منها."""
    res = run_cmd(["bluetoothctl", "paired-devices"])
    devices = []
    if res["ok"]:
        for line in res["stdout"].splitlines():
            if line.startswith("Device"):
                parts = line.split(" ", 2)
                if len(parts) >= 3:
                    mac, name = parts[1], parts[2]
                    info_res = run_cmd(["bluetoothctl", "info", mac])
                    connected = "Connected: yes" in info_res["stdout"] if info_res["ok"] else False
                    devices.append(
                        {
                            "mac": mac,
                            "name": name,
                            "type": _guess_device_type(name),
                            "connected": connected,
                        }
                    )
    return devices


def pair(mac):
    """إقران جهاز بلوتوث جديد عبر عنوانه (MAC)."""
    if not mac:
        return False, "عنوان MAC مطلوب"
    run_cmd(["bluetoothctl", "agent", "NoInputNoOutput"])
    res = run_cmd(["bluetoothctl", "pair", mac], timeout=20)
    combined = (res["stdout"] + res["stderr"]).lower()
    if res["ok"] or "already" in combined or "paired: yes" in combined:
        run_cmd(["bluetoothctl", "trust", mac])
        return True, "تم الإقران بنجاح"
    return False, res["stderr"] or res["stdout"] or "فشل الإقران"


def connect(mac):
    """الاتصال بجهاز بلوتوث مقترن مسبقاً."""
    if not mac:
        return False, "عنوان MAC مطلوب"
    res = run_cmd(["bluetoothctl", "connect", mac], timeout=20)
    if res["ok"]:
        return True, "تم الاتصال بنجاح"
    return False, res["stderr"] or res["stdout"] or "فشل الاتصال"


def disconnect(mac):
    """قطع الاتصال بجهاز بلوتوث دون حذف الإقران."""
    if not mac:
        return False
    res = run_cmd(["bluetoothctl", "disconnect", mac])
    return res["ok"]


def remove(mac):
    """حذف إقران جهاز بلوتوث نهائياً من قائمة الأجهزة."""
    if not mac:
        return False
    res = run_cmd(["bluetoothctl", "remove", mac])
    return res["ok"]
