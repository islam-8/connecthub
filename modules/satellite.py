# -*- coding: utf-8 -*-
"""
satellite.py — وحدة الاتصال الفضائي (الأقمار الصناعية / GNSS)
تعتمد على gpsd للحصول على بيانات حقيقية من الأقمار الصناعية (GPS/GLONASS/Galileo/BeiDou):
عدد الأقمار المرئية، قوة إشارة كل قمر (SNR)، الموقع الجغرافي، وحالة التثبيت (Fix).
كما تتضمن كاشفاً عاماً لواجهات الإنترنت الفضائي (مثل محطات الاستقبال الأرضية VSAT/Starlink)
التي تظهر كواجهة شبكة عادية على النظام.
"""
import json
import socket
import time

from modules.system_utils import run_cmd, gpsd_available

GPSD_HOST = "127.0.0.1"
GPSD_PORT = 2947

_FIX_MODES = {0: "لا يوجد", 1: "لا يوجد تثبيت", 2: "ثنائي الأبعاد (2D)", 3: "ثلاثي الأبعاد (3D)"}

_GNSS_NAMES = {0: "GPS", 1: "SBAS", 2: "Galileo", 3: "BeiDou", 5: "GLONASS", 6: "QZSS"}


def _read_gpsd(read_seconds=3.5):
    """الاتصال بـ gpsd وقراءة أحدث تقارير TPV (الموقع) و SKY (الأقمار)."""
    result = {"tpv": {}, "satellites": []}
    try:
        sock = socket.create_connection((GPSD_HOST, GPSD_PORT), timeout=2)
        sock.sendall(b'?WATCH={"enable":true,"json":true}\n')
        sock.settimeout(1.5)
        buffer = ""
        start = time.time()
        while time.time() - start < read_seconds:
            try:
                chunk = sock.recv(4096).decode("utf-8", errors="ignore")
            except socket.timeout:
                break
            if not chunk:
                break
            buffer += chunk
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if obj.get("class") == "TPV":
                    result["tpv"] = obj
                elif obj.get("class") == "SKY":
                    result["satellites"] = obj.get("satellites", [])
        sock.close()
    except OSError:
        pass
    return result


def get_status():
    """حالة موجزة: وضع التثبيت، الموقع، وعدد الأقمار المستخدمة/المرئية."""
    if not gpsd_available():
        return {
            "available": False,
            "error": "خدمة gpsd غير متاحة — شغّل خدمة gpsd وتأكد من اتصال جهاز GNSS/فضائي",
        }

    data = _read_gpsd()
    tpv = data.get("tpv", {})
    sats = data.get("satellites", [])

    return {
        "available": True,
        "fix_mode": _FIX_MODES.get(tpv.get("mode", 0), "غير معروف"),
        "fix_code": tpv.get("mode", 0),
        "latitude": tpv.get("lat"),
        "longitude": tpv.get("lon"),
        "altitude": tpv.get("alt"),
        "speed": tpv.get("speed"),
        "track": tpv.get("track"),
        "time": tpv.get("time"),
        "satellites_visible": len(sats),
        "satellites_used": sum(1 for s in sats if s.get("used")),
    }


def get_satellites():
    """قائمة كاملة بالأقمار الصناعية المرئية حالياً مع الزاوية والارتفاع وقوة الإشارة."""
    if not gpsd_available():
        return {"available": False, "error": "خدمة gpsd غير متاحة", "satellites": []}

    data = _read_gpsd()
    sats = []
    for s in data.get("satellites", []):
        gnss_id = s.get("gnssid")
        sats.append(
            {
                "prn": s.get("PRN"),
                "elevation": s.get("el"),
                "azimuth": s.get("az"),
                "snr": s.get("ss", 0),
                "used": bool(s.get("used", False)),
                "system": _GNSS_NAMES.get(gnss_id, "GNSS"),
            }
        )
    sats.sort(key=lambda s: -(s["snr"] or 0))
    return {"available": True, "satellites": sats}


def get_position():
    """اسم بديل مختصر لحالة الموقع — يُستخدم من واجهة الويب."""
    return get_status()


def get_satellite_wan_status():
    """
    كاشف عام لطرفيات الإنترنت الفضائي (محطات VSAT / Starlink وما شابه) التي
    تظهر للنظام كواجهة شبكة عادية (مثل wwan0 أو أي اسم يحتوي 'sat').
    """
    res = run_cmd(["ip", "-j", "addr", "show"])
    interfaces = []
    if res["ok"] and res["stdout"]:
        try:
            data = json.loads(res["stdout"])
            for iface in data:
                name = iface.get("ifname", "")
                if any(k in name.lower() for k in ["sat", "starlink", "wwan"]):
                    interfaces.append(
                        {
                            "name": name,
                            "state": iface.get("operstate"),
                            "addresses": [
                                a.get("local") for a in iface.get("addr_info", []) if a.get("local")
                            ],
                        }
                    )
        except json.JSONDecodeError:
            pass
    return {"interfaces": interfaces}
