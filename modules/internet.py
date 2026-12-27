# -*- coding: utf-8 -*-
"""
internet.py — وحدة تشخيص الإنترنت
اختبار الاتصال، عنوان IP العام والمحلي، اختبار سرعة الإنترنت، فحص البينغ،
تتبع المسار (traceroute)، والبحث عن نطاق (DNS lookup).
"""
import json
import socket
import urllib.request

from modules.system_utils import run_cmd, tool_available


def _check_internet(host="1.1.1.1", port=53, timeout=3):
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        return True
    except OSError:
        return False


def _get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None


def get_public_ip():
    """جلب عنوان IP العام الحالي عبر خدمة خارجية بسيطة."""
    try:
        req = urllib.request.Request(
            "https://api.ipify.org?format=json", headers={"User-Agent": "ConnectHub/1.0"}
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.loads(r.read().decode())
            return data.get("ip")
    except Exception:
        return None


def get_status():
    """حالة الاتصال بالإنترنت مع عناوين IP المحلي والعام."""
    connected = _check_internet()
    status = {"connected": connected}
    if connected:
        status["public_ip"] = get_public_ip()
        status["local_ip"] = _get_local_ip()
    return status


def ping(host="8.8.8.8", count=4):
    """اختبار البينغ (زمن الاستجابة) لعنوان أو نطاق محدد."""
    host = host or "8.8.8.8"
    count = max(1, min(int(count or 4), 10))
    res = run_cmd(["ping", "-c", str(count), "-W", "2", host], timeout=count * 3 + 5)

    stats = {"success": res["ok"], "raw": res["stdout"] or res["stderr"]}
    if res["ok"]:
        for line in res["stdout"].splitlines():
            if "min/avg/max" in line or "= " in line and "/" in line:
                try:
                    values = line.split("=")[1].strip().split()[0]
                    parts = values.split("/")
                    stats["min_ms"] = float(parts[0])
                    stats["avg_ms"] = float(parts[1])
                    stats["max_ms"] = float(parts[2])
                except (IndexError, ValueError):
                    pass
            if "packet loss" in line:
                try:
                    loss = line.split(",")[2].strip().split("%")[0]
                    stats["packet_loss_percent"] = float(loss)
                except (IndexError, ValueError):
                    pass
    return stats


def traceroute(host="8.8.8.8"):
    """تتبع مسار الحزم إلى عنوان أو نطاق محدد."""
    host = host or "8.8.8.8"
    tool = "traceroute" if tool_available("traceroute") else ("tracepath" if tool_available("tracepath") else None)
    if not tool:
        return {"available": False, "error": "أداة traceroute/tracepath غير مثبتة"}
    res = run_cmd([tool, host], timeout=30)
    return {"available": True, "raw": res["stdout"] or res["stderr"]}


def dns_lookup(domain):
    """تحويل اسم نطاق إلى عنوان IP."""
    if not domain:
        return {"success": False, "error": "اسم النطاق مطلوب"}
    try:
        ip = socket.gethostbyname(domain)
        return {"domain": domain, "ip": ip, "success": True}
    except socket.gaierror as exc:
        return {"domain": domain, "success": False, "error": str(exc)}


def run_speed_test():
    """اختبار سرعة التنزيل والرفع وزمن الاستجابة عبر مكتبة speedtest-cli."""
    try:
        import speedtest
    except ImportError:
        return {"available": False, "error": "مكتبة speedtest-cli غير مثبتة (راجع requirements.txt)"}

    try:
        st = speedtest.Speedtest(secure=True)
        st.get_best_server()
        download_bps = st.download()
        upload_bps = st.upload()
        return {
            "available": True,
            "download_mbps": round(download_bps / 1_000_000, 2),
            "upload_mbps": round(upload_bps / 1_000_000, 2),
            "ping_ms": round(st.results.ping, 1),
            "server": (st.results.server or {}).get("sponsor"),
            "isp": st.results.client.get("isp") if st.results.client else None,
        }
    except Exception as exc:
        return {"available": False, "error": f"فشل اختبار السرعة: {exc}"}
