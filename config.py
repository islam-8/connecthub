# -*- coding: utf-8 -*-
"""config.py — إعدادات تطبيق ConnectHub (قابلة للتعديل عبر متغيرات البيئة)."""
import os

HOST = os.environ.get("CONNECTHUB_HOST", "127.0.0.1")
PORT = int(os.environ.get("CONNECTHUB_PORT", "5757"))
DEBUG = os.environ.get("CONNECTHUB_DEBUG", "false").lower() == "true"

APP_NAME = "ConnectHub"
APP_NAME_AR = "مركز الاتصالات الشامل"
VERSION = "1.0.0"
