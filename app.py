#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ConnectHub — مركز الاتصالات الشامل
تطبيق ويب لإدارة الاتصال الخلوي، الإنترنت، الاتصال الفضائي، الواي فاي، والبلوتوث
من مكان واحد على أنظمة لينكس، مع خدمات متقدمة: فحص، تشخيص، ومراقبة حيّة.

التشغيل: python3 app.py  (أو عبر ./run.sh)
"""
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

import config
from modules import bluetooth, cellular, internet, network_monitor, satellite, system_utils, wifi

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("connecthub")


@app.errorhandler(HTTPException)
def handle_http_exception(exc):
    # نحافظ على رموز حالة HTTP القياسية (404، 405...) بدل تحويلها جميعاً إلى 500
    return jsonify({"success": False, "error": exc.description}), exc.code


@app.errorhandler(Exception)
def handle_unexpected_error(exc):
    logger.exception("خطأ غير متوقع أثناء معالجة الطلب")
    return jsonify({"success": False, "error": f"خطأ داخلي: {exc}"}), 500


# ==================================================================
#  الصفحة الرئيسية
# ==================================================================
@app.route("/")
def index():
    return render_template("index.html", app_name=config.APP_NAME_AR, version=config.VERSION)


@app.route("/api/health")
def api_health():
    return jsonify({"status": "ok", "app": config.APP_NAME, "version": config.VERSION})


@app.route("/api/overview")
def api_overview():
    return jsonify(system_utils.get_overview())


@app.route("/api/system/info")
def api_system_info():
    return jsonify(system_utils.get_system_info())


@app.route("/api/system/firewall")
def api_system_firewall():
    return jsonify(system_utils.get_firewall_status())


# ==================================================================
#  الواي فاي — WiFi
# ==================================================================
@app.route("/api/wifi/status")
def api_wifi_status():
    return jsonify(wifi.get_status())


@app.route("/api/wifi/scan")
def api_wifi_scan():
    return jsonify(wifi.scan_networks())


@app.route("/api/wifi/saved")
def api_wifi_saved():
    return jsonify({"networks": wifi.get_saved_networks()})


@app.route("/api/wifi/connect", methods=["POST"])
def api_wifi_connect():
    data = request.get_json(force=True, silent=True) or {}
    ok, msg = wifi.connect(data.get("ssid"), data.get("password"))
    return jsonify({"success": ok, "message": msg})


@app.route("/api/wifi/disconnect", methods=["POST"])
def api_wifi_disconnect():
    ok, msg = wifi.disconnect()
    return jsonify({"success": ok, "message": msg})


@app.route("/api/wifi/forget", methods=["POST"])
def api_wifi_forget():
    data = request.get_json(force=True, silent=True) or {}
    ok = wifi.forget(data.get("ssid"))
    return jsonify({"success": ok})


@app.route("/api/wifi/hotspot", methods=["POST"])
def api_wifi_hotspot():
    data = request.get_json(force=True, silent=True) or {}
    ok, msg = wifi.create_hotspot(data.get("ssid") or "ConnectHub-Hotspot", data.get("password") or "connecthub123")
    return jsonify({"success": ok, "message": msg})


@app.route("/api/wifi/radio", methods=["POST"])
def api_wifi_radio():
    data = request.get_json(force=True, silent=True) or {}
    ok = wifi.toggle_radio(bool(data.get("enabled", True)))
    return jsonify({"success": ok})


# ==================================================================
#  البلوتوث — Bluetooth
# ==================================================================
@app.route("/api/bluetooth/status")
def api_bt_status():
    return jsonify(bluetooth.get_status())


@app.route("/api/bluetooth/scan")
def api_bt_scan():
    return jsonify(bluetooth.scan_devices())


@app.route("/api/bluetooth/paired")
def api_bt_paired():
    return jsonify({"devices": bluetooth.get_paired_devices()})


@app.route("/api/bluetooth/power", methods=["POST"])
def api_bt_power():
    data = request.get_json(force=True, silent=True) or {}
    ok = bluetooth.set_power(bool(data.get("power", True)))
    return jsonify({"success": ok})


@app.route("/api/bluetooth/pair", methods=["POST"])
def api_bt_pair():
    data = request.get_json(force=True, silent=True) or {}
    ok, msg = bluetooth.pair(data.get("mac"))
    return jsonify({"success": ok, "message": msg})


@app.route("/api/bluetooth/connect", methods=["POST"])
def api_bt_connect():
    data = request.get_json(force=True, silent=True) or {}
    ok, msg = bluetooth.connect(data.get("mac"))
    return jsonify({"success": ok, "message": msg})


@app.route("/api/bluetooth/disconnect", methods=["POST"])
def api_bt_disconnect():
    data = request.get_json(force=True, silent=True) or {}
    ok = bluetooth.disconnect(data.get("mac"))
    return jsonify({"success": ok})


@app.route("/api/bluetooth/remove", methods=["POST"])
def api_bt_remove():
    data = request.get_json(force=True, silent=True) or {}
    ok = bluetooth.remove(data.get("mac"))
    return jsonify({"success": ok})


# ==================================================================
#  الاتصال الخلوي — Cellular
# ==================================================================
@app.route("/api/cellular/modems")
def api_cellular_modems():
    return jsonify(cellular.list_modems())


@app.route("/api/cellular/status/<modem_id>")
def api_cellular_status(modem_id):
    return jsonify(cellular.get_modem_status(modem_id))


@app.route("/api/cellular/connect", methods=["POST"])
def api_cellular_connect():
    data = request.get_json(force=True, silent=True) or {}
    ok, msg = cellular.connect(data.get("modem_id"), data.get("apn"))
    return jsonify({"success": ok, "message": msg})


@app.route("/api/cellular/disconnect", methods=["POST"])
def api_cellular_disconnect():
    data = request.get_json(force=True, silent=True) or {}
    ok = cellular.disconnect(data.get("modem_id"))
    return jsonify({"success": ok})


@app.route("/api/cellular/sms")
def api_cellular_sms_list():
    modem_id = request.args.get("modem_id")
    return jsonify(cellular.list_sms(modem_id))


@app.route("/api/cellular/sms/send", methods=["POST"])
def api_cellular_sms_send():
    data = request.get_json(force=True, silent=True) or {}
    ok, msg = cellular.send_sms(data.get("modem_id"), data.get("number"), data.get("text"))
    return jsonify({"success": ok, "message": msg})


# ==================================================================
#  الاتصال الفضائي — Satellite / GNSS
# ==================================================================
@app.route("/api/satellite/status")
def api_satellite_status():
    return jsonify(satellite.get_status())


@app.route("/api/satellite/satellites")
def api_satellite_list():
    return jsonify(satellite.get_satellites())


@app.route("/api/satellite/wan")
def api_satellite_wan():
    return jsonify(satellite.get_satellite_wan_status())


# ==================================================================
#  الإنترنت — Internet Diagnostics
# ==================================================================
@app.route("/api/internet/status")
def api_internet_status():
    return jsonify(internet.get_status())


@app.route("/api/internet/speedtest")
def api_internet_speedtest():
    return jsonify(internet.run_speed_test())


@app.route("/api/internet/ping", methods=["POST"])
def api_internet_ping():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify(internet.ping(data.get("host", "8.8.8.8"), data.get("count", 4)))


@app.route("/api/internet/traceroute", methods=["POST"])
def api_internet_traceroute():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify(internet.traceroute(data.get("host", "8.8.8.8")))


@app.route("/api/internet/dns", methods=["POST"])
def api_internet_dns():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify(internet.dns_lookup(data.get("domain")))


# ==================================================================
#  مراقبة الشبكة — Network Monitor
# ==================================================================
@app.route("/api/monitor/traffic")
def api_monitor_traffic():
    return jsonify(network_monitor.get_traffic())


@app.route("/api/monitor/connections")
def api_monitor_connections():
    return jsonify({"connections": network_monitor.get_active_connections()})


if __name__ == "__main__":
    banner = f"""
╔══════════════════════════════════════════════════════════╗
║   🛰  {config.APP_NAME}  —  {config.APP_NAME_AR}
║   الإصدار {config.VERSION}
║   الرابط:  http://{config.HOST}:{config.PORT}
╚══════════════════════════════════════════════════════════╝
"""
    print(banner)
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG, threaded=True)
