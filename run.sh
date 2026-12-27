#!/bin/bash
# ==============================================================================
#  ConnectHub — سكربت التشغيل
# ==============================================================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ ! -d "venv" ]; then
    echo "❌ لم يتم العثور على البيئة الافتراضية."
    echo "   الرجاء تشغيل الأمر التالي أولاً:  ./install.sh"
    exit 1
fi

# shellcheck disable=SC1091
source venv/bin/activate

export CONNECTHUB_HOST="${CONNECTHUB_HOST:-127.0.0.1}"
export CONNECTHUB_PORT="${CONNECTHUB_PORT:-5757}"

echo "╔══════════════════════════════════════════════════════════╗"
echo "║   🚀  تشغيل ConnectHub                                     ║"
echo "║   افتح المتصفح على: http://${CONNECTHUB_HOST}:${CONNECTHUB_PORT}"
echo "║   لإيقاف التطبيق اضغط  Ctrl+C                              ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

python3 app.py
