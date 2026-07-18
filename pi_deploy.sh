#!/bin/bash
# USJ-R Attendance Kiosk - Automated Standalone Raspberry Pi Setup Script
# Designed for Raspberry Pi 4 Model B (Cortex-A72 ARM64 64-bit OS)

echo "=========================================================="
echo "🍓 USJ-R Face Recognition Kiosk - Standalone Pi Setup"
echo "=========================================================="

# 1. Install System Packages
echo "👉 [1/5] Installing core dependencies (PostgreSQL, build-essential, venv)..."
sudo apt update
sudo apt install -y postgresql postgresql-contrib libpq-dev build-essential python3-pip python3-dev python3-venv git chromium network-manager

# 2. Configure Local PostgreSQL Database
echo "👉 [2/5] Setting up local PostgreSQL server..."
sudo systemctl enable postgresql
sudo systemctl start postgresql

# Create database user 'admin' with password 'face_password' and create 'face_recognition' database
sudo -u postgres psql -c "CREATE USER admin WITH PASSWORD 'face_password' SUPERUSER;" 2>/dev/null || echo "User admin already exists."
sudo -u postgres psql -c "CREATE DATABASE face_recognition OWNER admin;" 2>/dev/null || echo "Database face_recognition already exists."

# 3. Create virtual environment and install optimized dependencies
echo "👉 [3/5] Setting up isolated Python virtual environment on Pi..."
if [ -d "venv" ]; then
    echo "✅ [INFO] Existing Python Virtual Environment (venv) detected!"
    echo "👉 [INFO] Keeping libraries frozen for absolute stability (skipping network checks/updates)!"
    source venv/bin/activate
else
    echo "ℹ️  [INFO] No virtual environment found. Constructing a fresh one..."
    python3 -m venv venv
    source venv/bin/activate

    # Check if online by attempting a fast TCP socket connection to pypi.org (2 second timeout)
    echo "🔌 [INFO] Checking network connectivity to pypi.org for fresh package installation..."
    if python3 -c "import socket; socket.setdefaulttimeout(2); socket.socket().connect(('pypi.org', 443))" >/dev/null 2>&1; then
        echo "✅ [SUCCESS] Connected! Downloading packages..."
        echo "👉 [3/5] Installing PyTorch (ARM64 CPU Optimized) & packages..."
        pip3 install --upgrade pip
        pip3 install torch torchvision --extra-index-url https://download.pytorch.org/whl/cpu
        pip3 install -r requirements.txt
    else
        echo "❌ [ERROR] You are offline, and no existing 'venv' folder was found!"
        echo "          A fresh setup requires internet access to download libraries."
        echo "          Please connect to the internet and re-run this script."
        exit 1
    fi
fi

# 4. Initialize Database Schema
echo "👉 [4/5] Creating database tables & schema..."
python3 -c "
import psycopg2
try:
    conn = psycopg2.connect(host='localhost', database='face_recognition', user='admin', password='face_password')
    conn.autocommit = True
    with conn.cursor() as cur:
        # Enable pgvector extension
        cur.execute('CREATE EXTENSION IF NOT EXISTS vector;')
        
        # Create Students Table
        cur.execute('''
            CREATE TABLE IF NOT EXISTS students (
                id SERIAL PRIMARY KEY,
                first_name VARCHAR(100) NOT NULL,
                last_name VARCHAR(100) NOT NULL,
                id_number VARCHAR(50) UNIQUE NOT NULL,
                face_centroid vector(512),
                registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN DEFAULT TRUE
            );
        ''')
        
        # Create Attendance Logs Table
        cur.execute('''
            CREATE TABLE IF NOT EXISTS attendance_logs (
                id SERIAL PRIMARY KEY,
                student_id_number VARCHAR(50) NOT NULL REFERENCES students(id_number) ON DELETE CASCADE,
                log_type VARCHAR(20) NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                photo_evidence TEXT,
                session_name VARCHAR(255),
                is_active BOOLEAN DEFAULT TRUE
            );
        ''')
    print('[SUCCESS] Database schema initialized successfully!')
except Exception as e:
    print('[ERROR] Schema initialization failed:', e)
"

# 5. Configure Local Hostname for mDNS (.local resolution)
echo "👉 [5/6] Configuring local hostname to 'usjr-kiosk' for easy access..."
sudo hostnamectl set-hostname usjr-kiosk 2>/dev/null || true
sudo sed -i 's/127.0.1.1.*/127.0.1.1\tusjr-kiosk/g' /etc/hosts 2>/dev/null || true

# 6. Build One-Click Standalone Kiosk Launcher
echo "👉 [6/6] Creating local kiosk launch wrapper script..."
cat << 'EOF' > launch_standalone_pi.sh
#!/bin/bash
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

# Force standalone hotspot to active on boot (wait 3 seconds for NetworkManager to settle first, no sudo required)
echo "[SYSTEM] Enforcing Standalone Wi-Fi Hotspot..."
sleep 3
nmcli connection up "Hotspot" 2>/dev/null

# Activate Virtual Environment
source venv/bin/activate

# Detect local IP address for LAN access
LOCAL_IP=$(ip route get 1.2.3.4 2>/dev/null | awk '{print $7}' | tr -d '\n')
if [ -z "$LOCAL_IP" ]; then
    LOCAL_IP=$(hostname -I | awk '{print $1}')
fi

# Launch FastAPI backend on all interfaces (0.0.0.0) so it's accessible on the LAN
SYS_HOSTNAME=$(hostname)
echo "[SYSTEM] Launching FastAPI local server..."
echo "[SYSTEM] Local Kiosk URL: http://localhost:8001/authenticate"
echo "[SYSTEM] LAN Access URL:  http://$LOCAL_IP:8001/authenticate"
echo "[SYSTEM] Custom Domain:   http://$SYS_HOSTNAME.local:8001/authenticate"
echo "[SYSTEM] Secure HTTPS:    https://$SYS_HOSTNAME.local/authenticate"
python3 -m uvicorn backend.main:app --host 0.0.0.0 --port 8001 &
BACKEND_PID=$!

# Wait for server to load AI models and respond successfully (dynamic polling up to 30 seconds)
echo "[SYSTEM] Waiting for local server to initialize and load AI models..."
for i in {1..30}; do
    if curl -s -f http://localhost:8001/authenticate > /dev/null; then
        echo "[SYSTEM] Local server is fully ready and responsive!"
        break
    fi
    echo "[SYSTEM] Still loading models... (Attempt $i/30)"
    sleep 1
done

# Read Kiosk Display Mode (default to maximized if not set)
KIOSK_MODE_FILE="$PROJECT_DIR/kiosk_mode.txt"
DISPLAY_FLAG="--start-maximized"
if [ -f "$KIOSK_MODE_FILE" ]; then
    CURRENT_MODE=$(cat "$KIOSK_MODE_FILE" | tr -d '\n' | xargs)
    if [ "$CURRENT_MODE" = "kiosk" ]; then
        DISPLAY_FLAG="--kiosk"
    fi
fi

# Launch Chromium Browser (using --password-store=basic to permanently disable keyring prompts)
echo "[SYSTEM] Launching Chromium (Display: $DISPLAY_FLAG)..."
chromium $DISPLAY_FLAG \
  --use-fake-ui-for-media-stream \
  --autoplay-policy=no-user-gesture-required \
  --user-data-dir=/tmp/chromium_kiosk \
  --password-store=basic \
  http://localhost:8001/authenticate

# Cleanup backend process on Kiosk closure
echo "[SYSTEM] Closing down local server..."
kill $BACKEND_PID
EOF

chmod +x launch_standalone_pi.sh

# Create Double-Clickable Desktop Shortcuts
echo "👉 [INFO] Creating Desktop Shortcuts..."
DESKTOP_DIR="/home/usjr/Desktop"
if [ -d "$DESKTOP_DIR" ]; then
    # 1. Kiosk Launcher Shortcut
    cat << EOF > "$DESKTOP_DIR/AttendanceKiosk.desktop"
[Desktop Entry]
Name=Attendance Kiosk
Comment=Launch Live Face Recognition Attendance Kiosk
Exec=lxterminal -e "bash '/home/usjr/Live Face Recognition Registration/launch_standalone_pi.sh'"
Icon=utilities-terminal
Terminal=false
Type=Application
Categories=Utility;
EOF
    chmod +x "$DESKTOP_DIR/AttendanceKiosk.desktop"
    gio set "$DESKTOP_DIR/AttendanceKiosk.desktop" metadata::trusted true 2>/dev/null || true

    # 2. Manage IP Utility Shortcut
    cat << EOF > "$DESKTOP_DIR/ManageIP.desktop"
[Desktop Entry]
Name=Manage IP Address
Comment=Add, delete, or reset allowed client IP addresses
Exec=lxterminal -e "bash '/home/usjr/Live Face Recognition Registration/allow_ip.sh'"
Icon=utilities-terminal
Terminal=false
Type=Application
Categories=Utility;
EOF
    chmod +x "$DESKTOP_DIR/ManageIP.desktop"
    gio set "$DESKTOP_DIR/ManageIP.desktop" metadata::trusted true 2>/dev/null || true
    
    # Remove deprecated shortcut name if it exists
    rm -f "$DESKTOP_DIR/AllowIP.desktop"

    # 3. Kiosk Display Toggle Shortcut
    cat << EOF > "$DESKTOP_DIR/ToggleScreen.desktop"
[Desktop Entry]
Name=Toggle Screen Mode
Comment=Switch between Fullscreen Kiosk and Maximized Window
Exec=lxterminal -e "bash '/home/usjr/Live Face Recognition Registration/toggle_kiosk.sh'"
Icon=utilities-terminal
Terminal=false
Type=Application
Categories=Utility;
EOF
    chmod +x "$DESKTOP_DIR/ToggleScreen.desktop"
    gio set "$DESKTOP_DIR/ToggleScreen.desktop" metadata::trusted true 2>/dev/null || true

    # 4. Standalone Wi-Fi Hotspot Toggle Shortcut
    cat << EOF > "$DESKTOP_DIR/ToggleHotspot.desktop"
[Desktop Entry]
Name=Toggle Wi-Fi Hotspot
Comment=Switch between Standalone Wi-Fi Hotspot and normal client Wi-Fi
Exec=lxterminal -e "bash '/home/usjr/Live Face Recognition Registration/toggle_hotspot.sh'"
Icon=network-wireless
Terminal=false
Type=Application
Categories=Utility;
EOF
    chmod +x "$DESKTOP_DIR/ToggleHotspot.desktop"
    gio set "$DESKTOP_DIR/ToggleHotspot.desktop" metadata::trusted true 2>/dev/null || true
 
    # 5. Configure Kiosk to Autostart on Boot (Desktop Session Autostart)
    echo "👉 [INFO] Configuring Kiosk and Local Server to Autostart on Boot..."
    AUTOSTART_DIR="/home/usjr/.config/autostart"
    mkdir -p "$AUTOSTART_DIR"
    cat << EOF > "$AUTOSTART_DIR/attendance_kiosk.desktop"
[Desktop Entry]
Name=Attendance Kiosk Autostart
Comment=Launch Attendance Kiosk and Local Server on Boot
Exec=lxterminal -e "bash '/home/usjr/Live Face Recognition Registration/launch_standalone_pi.sh'"
Icon=utilities-terminal
Terminal=false
Type=Application
X-GNOME-Autostart-enabled=true
EOF
    chmod +x "$AUTOSTART_DIR/attendance_kiosk.desktop"

    # 6. Reset GNOME/Chrome Keyrings to prevent password prompt overlays
    echo "👉 [INFO] Resetting local login keyrings to permanently disable keyring prompts..."
    rm -rf /home/usjr/.local/share/keyrings 2>/dev/null || true

    echo "[SUCCESS] Desktop shortcuts, autostart, and browser configurations completed successfully!"
else
    echo "[WARNING] Desktop directory not found at $DESKTOP_DIR. Skipping shortcut creation."
fi

echo "=========================================================="
echo "🎉 Setup Complete! To deploy on your standalone Pi:"
echo "   1. Copy this entire folder to your Raspberry Pi."
echo "   2. Run: chmod +x pi_deploy.sh && ./pi_deploy.sh"
echo "   3. To launch the kiosk: Double-click the 'Attendance Kiosk' icon on your desktop!"
echo "=========================================================="
