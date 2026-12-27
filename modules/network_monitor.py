# -*- coding: utf-8 -*-
"""
network_monitor.py — وحدة مراقبة الشبكة
قراءة إحصاءات الواجهات من /proc/net/dev، حساب سرعة النقل اللحظية،
وعرض قائمة الاتصالات النشطة الحالية على النظام.
"""
import time

from modules.system_utils import run_cmd

_last_reading = {}


def get_interfaces():
    """قراءة إجمالي البايتات والحزم المرسلة/المستقبلة لكل واجهة شبكة."""
    interfaces = []
    try:
        with open("/proc/net/dev", "r", encoding="utf-8") as f:
            lines = f.readlines()[2:]
        for line in lines:
            if ":" not in line:
                continue
            name, rest = line.split(":", 1)
            fields = rest.split()
            if len(fields) < 16:
                continue
            interfaces.append(
                {
                    "name": name.strip(),
                    "rx_bytes": int(fields[0]),
                    "rx_packets": int(fields[1]),
                    "tx_bytes": int(fields[8]),
                    "tx_packets": int(fields[9]),
                }
            )
    except FileNotFoundError:
        pass
    return interfaces


def get_traffic():
    """حساب سرعة النقل الحالية (بايت/ثانية) بمقارنة قراءتين متتاليتين."""
    global _last_reading
    current = {i["name"]: i for i in get_interfaces()}
    now = time.time()
    result = []

    prev_time = _last_reading.get("_time")
    for name, data in current.items():
        prev = _last_reading.get(name)
        rx_speed = tx_speed = 0.0
        if prev and prev_time:
            dt = now - prev_time
            if dt > 0:
                rx_speed = max(0.0, (data["rx_bytes"] - prev["rx_bytes"]) / dt)
                tx_speed = max(0.0, (data["tx_bytes"] - prev["tx_bytes"]) / dt)
        result.append(
            {
                "name": name,
                "rx_bytes_total": data["rx_bytes"],
                "tx_bytes_total": data["tx_bytes"],
                "rx_speed_bps": round(rx_speed, 1),
                "tx_speed_bps": round(tx_speed, 1),
            }
        )

    _last_reading = dict(current)
    _last_reading["_time"] = now
    return {"interfaces": result, "timestamp": now}


def get_active_connections():
    """قائمة الاتصالات الشبكية النشطة حالياً (حتى 50 اتصالاً) عبر أداة ss."""
    res = run_cmd(["ss", "-tunp"], timeout=5)
    connections = []
    if res["ok"]:
        lines = res["stdout"].splitlines()[1:]
        for line in lines[:50]:
            fields = line.split()
            if len(fields) >= 6:
                connections.append(
                    {
                        "protocol": fields[0],
                        "state": fields[1],
                        "local": fields[4],
                        "peer": fields[5],
                    }
                )
    return connections
