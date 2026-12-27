#!/bin/bash
# ==============================================================================
#  ConnectHub — سكربت التثبيت
#  يقوم بتثبيت أدوات النظام المطلوبة (NetworkManager, BlueZ, ModemManager, gpsd)
#  وإعداد بيئة بايثون الافتراضية وتثبيت المكتبات المطلوبة.
# ==============================================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "╔══════════════════════════════════════════════════════════╗"
echo "║   🔧  تثبيت ConnectHub — مركز الاتصالات الشامل            ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

# ------------------------------------------------------------------
# 1) اكتشاف مدير الحزم
# ------------------------------------------------------------------
if command -v apt-get &> /dev/null; then
    PKG_MANAGER="apt"
elif command -v dnf &> /dev/null; then
    PKG_MANAGER="dnf"
elif command -v pacman &> /dev/null; then
    PKG_MANAGER="pacman"
elif command -v zypper &> /dev/null; then
    PKG_MANAGER="zypper"
else
    PKG_MANAGER="unknown"
fi
echo "📦 مدير الحزم المكتشف: $PKG_MANAGER"
echo ""

install_system_deps() {
    echo "📡 تثبيت أدوات الشبكة النظامية (يتطلب صلاحيات root عبر sudo)..."
    case "$PKG_MANAGER" in
        apt)
            sudo apt-get update -qq
            sudo apt-get install -y network-manager bluez modemmanager gpsd gpsd-clients \
                python3 python3-pip python3-venv iproute2 iputils-ping traceroute
            ;;
        dnf)
            sudo dnf install -y NetworkManager bluez ModemManager gpsd gpsd-clients \
                python3 python3-pip iproute iputils traceroute
            ;;
        pacman)
            sudo pacman -Sy --noconfirm networkmanager bluez bluez-utils modemmanager gpsd \
                python python-pip iproute2 iputils traceroute
            ;;
        zypper)
            sudo zypper install -y NetworkManager bluez ModemManager gpsd \
                python3 python3-pip iproute2 iputils traceroute
            ;;
        *)
            echo "⚠️  تعذر اكتشاف مدير الحزم تلقائياً."
            echo "   الرجاء تثبيت الأدوات التالية يدوياً قبل المتابعة:"
            echo "   NetworkManager · bluez · ModemManager · gpsd · python3 · python3-pip · python3-venv"
            ;;
    esac
}

read -p "هل تريد تثبيت أدوات النظام (NetworkManager, BlueZ, ModemManager, gpsd)? [y/N]: " install_sys
if [[ "$install_sys" =~ ^[Yy]$ ]]; then
    install_system_deps
else
    echo "⏭️  تم تخطي تثبيت أدوات النظام — تأكد من توفرها يدوياً لاحقاً."
fi
echo ""

# ------------------------------------------------------------------
# 2) تفعيل الخدمات الأساسية (اختياري)
# ------------------------------------------------------------------
if command -v systemctl &> /dev/null; then
    read -p "هل تريد تفعيل خدمات NetworkManager / bluetooth / gpsd الآن؟ [y/N]: " enable_services
    if [[ "$enable_services" =~ ^[Yy]$ ]]; then
        sudo systemctl enable --now NetworkManager 2>/dev/null || true
        sudo systemctl enable --now bluetooth 2>/dev/null || true
        sudo systemctl enable --now gpsd 2>/dev/null || true
        echo "✅ تم تفعيل الخدمات المتوفرة."
    fi
fi
echo ""

# ------------------------------------------------------------------
# 3) إعداد بيئة بايثون الافتراضية
# ------------------------------------------------------------------
echo "🐍 إعداد بيئة Python الافتراضية..."
python3 -m venv venv
# shellcheck disable=SC1091
source venv/bin/activate

echo "📥 تثبيت مكتبات Python المطلوبة..."
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║   ✅  اكتمل التثبيت بنجاح!                                 ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
echo "لتشغيل التطبيق نفّذ:"
echo "   ./run.sh"
echo ""
