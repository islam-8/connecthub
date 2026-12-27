# ConnectHub — Unified Connectivity Hub

A local web application for managing and monitoring communication channels on Linux from a single dashboard: **Wi-Fi, Bluetooth, Cellular, Satellite (GNSS), and Internet diagnostics**, along with live network monitoring.

Everything runs locally on your machine using standard Linux utilities (`NetworkManager`, `BlueZ`, `ModemManager`, `gpsd`). No data is sent to external servers except when running the optional internet speed test or fetching the public IP address.

---

## Features

| Module | Capabilities |
|---|---|
| **Wi-Fi** | Scan nearby networks, connect/disconnect, remove saved networks, create a hotspot, toggle the wireless radio |
| **Bluetooth** | Scan nearby devices, pair, connect/disconnect, remove paired devices, toggle adapter power |
| **Cellular** | Detect modems, inspect signal strength and network type (2G/3G/4G/5G), view carrier info, toggle mobile data, send/receive SMS |
| **Satellite (GNSS)** | Real-time satellite data via `gpsd`: visible and used satellites, per-satellite signal strength, coordinates, altitude, speed, polar sky plot |
| **Internet** | Connectivity status, local and public IP addresses, speed test (download/upload/ping), ping, traceroute, DNS lookup |
| **Network Monitor** | Live traffic chart, per-interface statistics, active connections list |
| **Settings** | Light/dark theme toggle, auto-refresh interval, firewall status |

---

## Requirements

- A modern Linux distribution (tested on Ubuntu / Debian / Fedora / Arch)
- Python 3.8 or later
- `sudo` privileges (only for installing system packages, not for running the app)
- System utilities (installed automatically by `install.sh`):
  - `NetworkManager` (Wi-Fi and network status)
  - `bluez` (Bluetooth management)
  - `ModemManager` (cellular management — requires a cellular modem/SIM card)
  - `gpsd` (GNSS/satellite data — requires a connected GPS/GNSS receiver)

> If no cellular modem or GPS receiver is attached, those sections display an unavailable status message while Wi-Fi, Bluetooth, and Internet diagnostics continue to work normally.

---

## Installation & Usage

```bash
# 1) Extract (if not already extracted)
unzip connecthub.zip
cd connecthub

# 2) Make scripts executable
chmod +x install.sh run.sh

# 3) Install (interactive — prompts to install system packages)
./install.sh

# 4) Run
./run.sh
```

Then open your browser at: **http://127.0.0.1:5757**

### Manual Setup (Without Scripts)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

### Custom Host and Port

```bash
CONNECTHUB_PORT=8080 CONNECTHUB_HOST=0.0.0.0 ./run.sh
```

> **Security Note:** The default host `127.0.0.1` restricts access to the local machine. Do not bind to `0.0.0.0` (exposing the app to the network) unless you understand the risks—the application has no authentication layer, and anyone with network access can control your device's connections.

---

## Permissions Notes

- Run `./run.sh` as your **regular desktop user** (not `root`) so PolicyKit (`polkit`) permissions for `NetworkManager` and `BlueZ` work properly.
- Certain operations (such as starting a Wi-Fi hotspot) may require additional privileges depending on your distribution's `polkit` policy. If an action fails, test the corresponding command directly in the terminal (e.g., `nmcli device wifi hotspot ...`) to check for permission restrictions.
- `ModemManager` and `gpsd` require physical hardware (a cellular modem / GNSS receiver). The app handles missing hardware safely and reflects the status in the UI.

---

## Troubleshooting

| Issue | Resolution |
|---|---|
| `nmcli` not installed | Install via `sudo apt install network-manager` (or the equivalent for your distro) |
| Failed to connect to Wi-Fi | Verify the password and ensure the radio is enabled (`nmcli radio wifi on`) |
| No Bluetooth devices found | Confirm the target device is in discoverable mode and the local adapter is powered on |
| Cellular shows "No modem found" | Verify the modem is connected and detected via `mmcli -L` |
| Satellite shows "`gpsd` unavailable" | Start the service with `sudo systemctl start gpsd` and verify the GPS/GNSS hardware connection |
| Speed test fails | Requires an active internet connection and `speedtest-cli` (included in `requirements.txt`) |
| Port `5757` already in use | Run on another port: `CONNECTHUB_PORT=8080 ./run.sh` |

---

## Project Structure

```text
connecthub/
├── app.py                              # Main Flask application and API routes
├── config.py                           # General configuration (host, port, etc.)
├── requirements.txt                    # Python dependencies
├── install.sh                          # Automated installation script
├── run.sh                              # Startup script
├── modules/                            # Backend modules
│   ├── system_utils.py                 #   Shared utilities & unified overview
│   ├── wifi.py                         #   Wi-Fi (nmcli)
│   ├── bluetooth.py                    #   Bluetooth (bluetoothctl)
│   ├── cellular.py                     #   Cellular (mmcli)
│   ├── satellite.py                    #   Satellite / GNSS (gpsd)
│   ├── internet.py                     #   Internet diagnostics
│   └── network_monitor.py              #   Network traffic monitoring
├── templates/index.html                # Single-page UI template
├── static/css/style.css                # Stylesheet
├── static/js/dashboard.js              # Frontend logic and API integration
└── systemd/connecthub.service.template # Optional systemd background service template
```

---

## Running as a Background Service (Optional)

See the instructions in `systemd/connecthub.service.template` to start ConnectHub automatically at boot and keep it available at `http://127.0.0.1:5757`.

---

## Extending

The architecture is modular: each connectivity type lives in a separate Python module under `modules/` returning JSON-serializable dictionaries, exposed through dedicated endpoints in `app.py`. To add a new feature, add a function to the relevant module, register an `@app.route` endpoint in `app.py`, and call it from `static/js/dashboard.js`.

---

**ConnectHub v1.0.0** — Built with standard open-source Linux networking utilities.
