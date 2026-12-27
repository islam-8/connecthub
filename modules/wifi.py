# -*- coding: utf-8 -*-
"""
wifi.py — وحدة إدارة الواي فاي
تعتمد على NetworkManager عبر أداة nmcli المتوفرة على أغلب توزيعات لينكس الحديثة.
تدعم: الفحص، الاتصال، قطع الاتصال، الشبكات المحفوظة، ونقطة الاتصال (Hotspot).
"""
from modules.system_utils import run_cmd, tool_available


def _wifi_device():
    """إرجاع اسم أول واجهة واي فاي متوفرة على الجهاز (مثل wlan0)."""
    res = run_cmd(["nmcli", "-t", "-f", "DEVICE,TYPE", "device"])
    if res["ok"]:
        for line in res["stdout"].splitlines():
            parts = line.split(":")
            if len(parts) == 2 and parts[1] == "wifi":
                return parts[0]
    return None


def get_status():
    """حالة الواي فاي الحالية: الاتصال، اسم الشبكة، قوة الإشارة، عنوان IP."""
    if not tool_available("nmcli"):
        return {"available": False, "error": "الأداة nmcli (NetworkManager) غير مثبتة"}

    device = _wifi_device()
    if not device:
        return {"available": False, "error": "لم يتم العثور على واجهة واي فاي على هذا الجهاز"}

    status = {"available": True, "device": device, "connected": False, "ssid": None, "state": "unknown"}

    res = run_cmd(["nmcli", "-t", "-f", "DEVICE,STATE,CONNECTION", "device", "status"])
    if res["ok"]:
        for line in res["stdout"].splitlines():
            parts = line.split(":")
            if len(parts) >= 3 and parts[0] == device:
                status["state"] = parts[1]
                status["connected"] = parts[1] == "connected"
                status["ssid"] = parts[2] if parts[2] not in ("--", "") else None

    if status["connected"]:
        sig_res = run_cmd(["nmcli", "-t", "-f", "IN-USE,SIGNAL,SSID,SECURITY,RATE", "device", "wifi", "list"])
        if sig_res["ok"]:
            for line in sig_res["stdout"].splitlines():
                parts = line.split(":")
                if len(parts) >= 5 and parts[0] == "*":
                    status["signal"] = int(parts[1]) if parts[1].isdigit() else None
                    status["security"] = parts[3] if parts[3] not in ("", "--") else "مفتوحة"
                    status["rate"] = parts[4]
                    break

        ip_res = run_cmd(["nmcli", "-g", "IP4.ADDRESS", "device", "show", device])
        if ip_res["ok"] and ip_res["stdout"]:
            status["ip_address"] = ip_res["stdout"].splitlines()[0]

    radio_res = run_cmd(["nmcli", "-t", "-f", "WIFI", "radio"])
    status["radio_on"] = radio_res["stdout"].strip().lower() == "enabled" if radio_res["ok"] else True

    return status


def scan_networks():
    """فحص الشبكات اللاسلكية المتوفرة في المدى، مرتبة حسب قوة الإشارة."""
    if not tool_available("nmcli"):
        return {"available": False, "error": "الأداة nmcli (NetworkManager) غير مثبتة", "networks": []}

    run_cmd(["nmcli", "device", "wifi", "rescan"], timeout=15)
    res = run_cmd(
        ["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY,CHAN,BSSID", "device", "wifi", "list"],
        timeout=15,
    )
    if not res["ok"]:
        return {"available": False, "error": res["stderr"] or "تعذر فحص الشبكات", "networks": []}

    unique = {}
    for line in res["stdout"].splitlines():
        parts = line.split(":")
        if len(parts) < 5:
            continue
        in_use, ssid, signal, security, chan = parts[0], parts[1], parts[2], parts[3], parts[4]
        if not ssid:
            continue
        signal_val = int(signal) if signal.isdigit() else 0
        entry = {
            "ssid": ssid,
            "signal": signal_val,
            "security": security if security and security != "--" else "مفتوحة",
            "in_use": in_use == "*",
            "channel": chan,
        }
        if ssid not in unique or signal_val > unique[ssid]["signal"]:
            unique[ssid] = entry

    networks = sorted(unique.values(), key=lambda n: -n["signal"])
    return {"available": True, "networks": networks}


def connect(ssid, password=None):
    """الاتصال بشبكة واي فاي عبر اسمها (وكلمة المرور إن وُجدت)."""
    if not ssid:
        return False, "اسم الشبكة (SSID) مطلوب"

    cmd = ["nmcli", "device", "wifi", "connect", ssid]
    if password:
        cmd += ["password", password]

    res = run_cmd(cmd, timeout=30)
    if res["ok"]:
        return True, f"تم الاتصال بنجاح بشبكة «{ssid}»"
    return False, res["stderr"] or "فشل الاتصال — تحقق من كلمة المرور أو قوة الإشارة"


def disconnect():
    """قطع اتصال واجهة الواي فاي الحالية."""
    device = _wifi_device()
    if not device:
        return False, "لم يتم العثور على واجهة واي فاي"
    res = run_cmd(["nmcli", "device", "disconnect", device])
    return res["ok"], ("تم قطع الاتصال" if res["ok"] else res["stderr"])


def forget(ssid):
    """حذف شبكة محفوظة من قائمة الاتصالات المعروفة."""
    if not ssid:
        return False
    res = run_cmd(["nmcli", "connection", "delete", ssid])
    return res["ok"]


def get_saved_networks():
    """قائمة الشبكات اللاسلكية المحفوظة على الجهاز."""
    res = run_cmd(["nmcli", "-t", "-f", "NAME,TYPE,AUTOCONNECT", "connection", "show"])
    saved = []
    if res["ok"]:
        for line in res["stdout"].splitlines():
            parts = line.split(":")
            if len(parts) >= 3 and "wireless" in parts[1]:
                saved.append({"ssid": parts[0], "autoconnect": parts[2] == "yes"})
    return saved


def create_hotspot(ssid="ConnectHub-Hotspot", password="connecthub123"):
    """تحويل واجهة الواي فاي إلى نقطة اتصال (Hotspot) يمكن للأجهزة الأخرى الاتصال بها."""
    if not ssid:
        return False, "اسم نقطة الاتصال مطلوب"
    if not password or len(password) < 8:
        return False, "كلمة المرور يجب أن تكون 8 أحرف على الأقل"

    device = _wifi_device()
    if not device:
        return False, "لم يتم العثور على واجهة واي فاي"

    cmd = ["nmcli", "device", "wifi", "hotspot", "ifname", device, "ssid", ssid, "password", password]
    res = run_cmd(cmd, timeout=20)
    if res["ok"]:
        return True, f"تم تفعيل نقطة الاتصال «{ssid}» بنجاح"
    return False, res["stderr"] or "فشل تفعيل نقطة الاتصال"


def toggle_radio(enabled):
    """تشغيل أو إيقاف محول الواي فاي بالكامل."""
    res = run_cmd(["nmcli", "radio", "wifi", "on" if enabled else "off"])
    return res["ok"]
