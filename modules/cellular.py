# -*- coding: utf-8 -*-
"""
cellular.py — وحدة إدارة الاتصال الخلوي (شبكات الجوال)
تعتمد على ModemManager عبر أداة mmcli. تدعم: اكتشاف المودم، قراءة قوة
الإشارة ونوع الشبكة (4G/5G)، تفعيل/إيقاف بيانات الجوال، والرسائل النصية.
"""
import json
import re

from modules.system_utils import run_cmd, tool_available


def list_modems():
    """قائمة أجهزة المودم الخلوي المتصلة بالنظام."""
    if not tool_available("mmcli"):
        return {"available": False, "error": "الأداة mmcli (ModemManager) غير مثبتة", "modems": []}

    res = run_cmd(["mmcli", "-L", "-J"])
    modems = []
    if res["ok"] and res["stdout"]:
        try:
            data = json.loads(res["stdout"])
            for path in data.get("modem-list", []):
                modem_id = path.rstrip("/").split("/")[-1]
                modems.append({"id": modem_id, "path": path})
        except json.JSONDecodeError:
            pass
    return {"available": True, "modems": modems}


def get_summary():
    """ملخص سريع لأول مودم متوفر — يُستخدم في لوحة التحكم الرئيسية."""
    result = list_modems()
    if not result["available"]:
        return {"available": False, "error": result.get("error")}
    if not result["modems"]:
        return {"available": True, "modem_found": False, "connected": False}

    modem_id = result["modems"][0]["id"]
    status = get_modem_status(modem_id)
    return {
        "available": True,
        "modem_found": True,
        "modem_id": modem_id,
        "connected": status.get("state") == "connected",
        "signal": status.get("signal_quality"),
        "network_type": status.get("access_tech"),
        "operator": status.get("operator_name"),
    }


def get_modem_status(modem_id):
    """تفاصيل كاملة عن مودم محدد: الإشارة، المشغّل، نوع الشبكة، حالة الاتصال."""
    if not modem_id:
        return {"error": "معرف المودم مطلوب"}

    res = run_cmd(["mmcli", "-m", modem_id, "-J"], timeout=15)
    if not res["ok"]:
        return {"error": res["stderr"] or "تعذر قراءة بيانات المودم"}

    try:
        data = json.loads(res["stdout"])
        modem = data.get("modem", {})
        generic = modem.get("generic", {}) or {}
        modem3gpp = modem.get("3gpp", {}) or {}

        access_tech = generic.get("access-technologies") or []
        signal_quality = generic.get("signal-quality") or {}

        return {
            "state": generic.get("state"),
            "signal_quality": signal_quality.get("value"),
            "access_tech": access_tech[0] if access_tech else None,
            "manufacturer": generic.get("manufacturer"),
            "model": generic.get("model"),
            "operator_name": modem3gpp.get("operator-name") or None,
            "operator_code": modem3gpp.get("operator-code") or None,
            "registration_state": modem3gpp.get("registration-state"),
            "imei": modem3gpp.get("imei"),
            "power_state": generic.get("power-state"),
        }
    except json.JSONDecodeError:
        return {"error": "تعذر تحليل بيانات المودم"}


def connect(modem_id, apn):
    """تفعيل بيانات الجوال (الاتصال بالإنترنت عبر الشبكة الخلوية)."""
    if not modem_id:
        return False, "معرف المودم مطلوب"
    if not apn:
        return False, "نقطة الوصول APN مطلوبة (اسألي مزوّد الخدمة الخلوية)"

    res = run_cmd(["mmcli", "-m", modem_id, "--simple-connect", f"apn={apn}"], timeout=30)
    if res["ok"]:
        return True, "تم تفعيل بيانات الجوال بنجاح"
    return False, res["stderr"] or "فشل الاتصال بالشبكة الخلوية"


def disconnect(modem_id):
    """إيقاف بيانات الجوال."""
    if not modem_id:
        return False
    res = run_cmd(["mmcli", "-m", modem_id, "--simple-disconnect"])
    return res["ok"]


def list_sms(modem_id):
    """قراءة الرسائل النصية القصيرة (SMS) المخزّنة على المودم."""
    if not modem_id:
        return {"available": False, "messages": []}

    res = run_cmd(["mmcli", "-m", modem_id, "--messaging-list-sms", "-J"])
    if not res["ok"]:
        return {"available": False, "error": res["stderr"], "messages": []}

    paths = []
    try:
        data = json.loads(res["stdout"])
        raw_list = data.get("modem.messaging.sms") or data.get("sms-list") or []
        paths = raw_list if isinstance(raw_list, list) else []
    except json.JSONDecodeError:
        pass

    messages = []
    for path in paths[:20]:
        sms_id = path.rstrip("/").split("/")[-1]
        detail = run_cmd(["mmcli", "-s", path, "-J"])
        entry = {"id": sms_id, "number": None, "text": None, "state": None}
        if detail["ok"]:
            try:
                content = json.loads(detail["stdout"]).get("sms", {}).get("content", {}) or {}
                props = json.loads(detail["stdout"]).get("sms", {}).get("properties", {}) or {}
                entry["number"] = content.get("number") or props.get("number")
                entry["text"] = content.get("text")
                entry["state"] = props.get("state")
            except (json.JSONDecodeError, AttributeError):
                pass
        messages.append(entry)
    return {"available": True, "messages": messages}


def send_sms(modem_id, number, text):
    """إرسال رسالة نصية قصيرة عبر المودم الخلوي."""
    if not all([modem_id, number, text]):
        return False, "جميع الحقول مطلوبة (المودم، الرقم، نص الرسالة)"

    create_res = run_cmd(
        ["mmcli", "-m", modem_id, "--messaging-create-sms", f"text={text}", f"number={number}"]
    )
    if not create_res["ok"]:
        return False, create_res["stderr"] or "فشل إنشاء الرسالة"

    match = re.search(r"(/org/freedesktop/ModemManager1/SMS/\d+)", create_res["stdout"])
    if not match:
        return False, "تعذر تحديد مسار الرسالة بعد إنشائها"

    sms_path = match.group(1)
    send_res = run_cmd(["mmcli", "-s", sms_path, "--send"], timeout=20)
    if send_res["ok"]:
        return True, "تم إرسال الرسالة بنجاح"
    return False, send_res["stderr"] or "فشل إرسال الرسالة"
