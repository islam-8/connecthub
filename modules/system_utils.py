# -*- coding: utf-8 -*-
"""
system_utils.py — أدوات مساعدة عامة للنظام
دوال مشتركة لتنفيذ أوامر الطرفية بأمان، والتحقق من توفر الأدوات المطلوبة،
وتجميع نظرة عامة سريعة على جميع أنواع الاتصال لصفحة لوحة التحكم.
"""
import shutil
import socket
import subprocess


def run_cmd(cmd, timeout=10, input_text=None):
    """تنفيذ أمر نظام بأمان مع معالجة كاملة للأخطاء (لا يرفع استثناءً أبداً)."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            input=input_text,
        )
        return {
            "ok": result.returncode == 0,
            "stdout": (result.stdout or "").strip(),
            "stderr": (result.stderr or "").strip(),
            "returncode": result.returncode,
        }
    except FileNotFoundError:
        return {
            "ok": False,
            "stdout": "",
            "stderr": f"الأداة '{cmd[0]}' غير مثبتة على هذا النظام",
            "returncode": -1,
            "missing_tool": cmd[0],
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "stdout": "", "stderr": "انتهت مهلة تنفيذ الأمر", "returncode": -1}
    except Exception as exc:  # حماية شاملة حتى لا يتعطل التطبيق أبداً
        return {"ok": False, "stdout": "", "stderr": str(exc), "returncode": -1}


def tool_available(name):
    """التحقق مما إذا كانت أداة سطر أوامر معينة مثبتة ومتوفرة في PATH."""
    return shutil.which(name) is not None


def gpsd_available(host="127.0.0.1", port=2947, timeout=1.2):
    """فحص سريع لمعرفة ما إذا كانت خدمة gpsd تستمع على منفذها."""
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        return True
    except OSError:
        return False


def get_overview():
    """نظرة عامة سريعة وموحّدة على جميع أنواع الاتصال — تُستخدم في لوحة التحكم."""
    # استيراد محلي لتفادي أي حلقة استيراد بين الوحدات
    from modules import wifi, bluetooth, cellular, satellite, internet

    overview = {}

    try:
        overview["wifi"] = wifi.get_status()
    except Exception as exc:
        overview["wifi"] = {"available": False, "error": str(exc)}

    try:
        overview["bluetooth"] = bluetooth.get_status()
    except Exception as exc:
        overview["bluetooth"] = {"available": False, "error": str(exc)}

    try:
        overview["cellular"] = cellular.get_summary()
    except Exception as exc:
        overview["cellular"] = {"available": False, "error": str(exc)}

    try:
        overview["satellite"] = satellite.get_status()
    except Exception as exc:
        overview["satellite"] = {"available": False, "error": str(exc)}

    try:
        overview["internet"] = internet.get_status()
    except Exception as exc:
        overview["internet"] = {"available": False, "error": str(exc)}

    return overview


def get_firewall_status():
    """التحقق من حالة الجدار الناري — يدعم ufw و firewalld و iptables."""
    if tool_available("ufw"):
        res = run_cmd(["ufw", "status", "verbose"])
        return {"tool": "ufw", "active": "active" in res["stdout"].lower(), "raw": res["stdout"] or res["stderr"]}
    if tool_available("firewall-cmd"):
        res = run_cmd(["firewall-cmd", "--state"])
        return {"tool": "firewalld", "active": "running" in res["stdout"].lower(), "raw": res["stdout"] or res["stderr"]}
    if tool_available("iptables"):
        res = run_cmd(["iptables", "-L", "-n"])
        return {"tool": "iptables", "active": res["ok"], "raw": res["stdout"] or res["stderr"]}
    return {"tool": None, "active": False, "raw": "لا توجد أداة جدار ناري معروفة على هذا النظام"}


def get_system_info():
    """معلومات أساسية عن النظام لعرضها في الإعدادات."""
    info = {}
    hostname_res = run_cmd(["hostname"])
    info["hostname"] = hostname_res["stdout"] if hostname_res["ok"] else socket.gethostname()

    uname_res = run_cmd(["uname", "-sr"])
    info["kernel"] = uname_res["stdout"] if uname_res["ok"] else "غير معروف"

    uptime_res = run_cmd(["uptime", "-p"])
    info["uptime"] = uptime_res["stdout"] if uptime_res["ok"] else "غير معروف"

    return info
