#!/bin/bash

# USJ-R Attendance Kiosk - Wi-Fi Hotspot Toggle Utility
# Designed for Raspberry Pi OS (Bullseye/Bookworm) with NetworkManager

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ALLOWED_FILE="$PROJECT_DIR/backend/allowed_ips.txt"

# Clear terminal screen
clear

echo "=========================================================="
echo "📶  USJR Attendance Kiosk: Standalone Wi-Fi Hotspot"
echo "=========================================================="

# Check if nmcli (NetworkManager) is installed
if ! command -v nmcli &> /dev/null; then
    echo "❌ Error: NetworkManager ('nmcli') is not installed on this system."
    echo "   Ensure you are running on Raspberry Pi OS (Bullseye/Bookworm)."
    echo ""
    read -n 1 -s -r -p "Press any key to close..."
    exit 1
fi

# Auto-detect the primary Wi-Fi interface name
WIFI_INTF=$(nmcli device | grep -w "wifi" | awk '{print $1}' | head -n 1)

if [ -z "$WIFI_INTF" ]; then
    echo "❌ Error: No Wi-Fi adapter detected on this system."
    echo ""
    read -n 1 -s -r -p "Press any key to close..."
    exit 1
fi

CONNECTION_NAME="Hotspot"
HOTSPOT_SSID="USJR_Attendance_Kiosk"
HOTSPOT_PASSWORD="usjr1234"

# Check if the connection profile already exists in NetworkManager
CONNECTION_EXISTS=$(nmcli connection show | grep -w "$CONNECTION_NAME")

if [ -z "$CONNECTION_EXISTS" ]; then
    echo "ℹ️  Hotspot profile not found. Creating a fresh profile..."
    
    # Create the hotspot connection profile
    sudo nmcli device wifi hotspot ssid "$HOTSPOT_SSID" password "$HOTSPOT_PASSWORD" ifname "$WIFI_INTF" con-name "$CONNECTION_NAME"
    
    if [ $? -ne 0 ]; then
        echo "❌ Failed to create hotspot profile."
        echo "   Please make sure your Wi-Fi interface ($WIFI_INTF) is active and not blocked."
        echo ""
        read -n 1 -s -r -p "Press any key to close..."
        exit 1
    fi
    echo "✅ Hotspot profile '$HOTSPOT_SSID' created successfully!"
    echo "----------------------------------------------------------"
fi

# Determine if the Hotspot connection is currently active
IS_ACTIVE=$(nmcli connection show --active | grep -w "$CONNECTION_NAME")

# Ensure the hotspot's standard IP subnet is whitelisted
mkdir -p "$PROJECT_DIR/backend"
touch "$ALLOWED_FILE"
if ! grep -q "10.42.\*" "$ALLOWED_FILE" 2>/dev/null; then
    echo "" >> "$ALLOWED_FILE"
    echo "# Automatic Whitelist for Raspberry Pi Local Hotspot Subnets" >> "$ALLOWED_FILE"
    echo "10.42.*.*" >> "$ALLOWED_FILE"
fi

if [ -n "$IS_ACTIVE" ]; then
    echo "Current Status: 🟢 ACTIVE (Broadcasting)"
    echo ""
    echo "👉 Disabling Hotspot..."
    # Disable autoconnect on boot when manually toggled OFF
    sudo nmcli connection modify "$CONNECTION_NAME" connection.autoconnect no
    
    sudo nmcli connection down "$CONNECTION_NAME"
    echo "----------------------------------------------------------"
    echo "🔄 Hotspot has been successfully TURNED OFF."
    echo "   Your Raspberry Pi is now scanning/reconnecting to standard Wi-Fi."
else
    echo "Current Status: 🔴 INACTIVE"
    echo ""
    # Force pure WPA2-PSK (no WPA3/SAE) for 100% USB dongle driver compatibility
    sudo nmcli connection modify "$CONNECTION_NAME" 802-11-wireless-security.key-mgmt wpa-psk 802-11-wireless-security.proto rsn
    
    # Disable IPv6 to prevent a 30-second DHCP connection delay on client devices (laptops/phones)
    sudo nmcli connection modify "$CONNECTION_NAME" ipv6.method disabled
    
    # Enforce using the detected wireless interface (migrating from wlan1/wlan0 if needed)
    sudo nmcli connection modify "$CONNECTION_NAME" connection.interface-name "$WIFI_INTF"
    
    # Force 2.4 GHz band (bg) for 100% device compatibility (as some devices don't support 5 GHz hotspots)
    sudo nmcli connection modify "$CONNECTION_NAME" 802-11-wireless.band bg
    
    # Configure the hotspot to automatically start on boot with highest priority
    sudo nmcli connection modify "$CONNECTION_NAME" connection.autoconnect yes connection.autoconnect-priority 100
    
    # Apply latest SSID and Password changes defined in this script
    sudo nmcli connection modify "$CONNECTION_NAME" 802-11-wireless.ssid "$HOTSPOT_SSID"
    sudo nmcli connection modify "$CONNECTION_NAME" 802-11-wireless-security.psk "$HOTSPOT_PASSWORD"
    
    echo "👉 Enabling Standalone Hotspot..."
    sudo nmcli connection up "$CONNECTION_NAME"
    
    if [ $? -eq 0 ]; then
        echo "----------------------------------------------------------"
        echo "🎉 SUCCESS: Hotspot is now BROADCASTING!"
        echo "----------------------------------------------------------"
        echo "📶 Wi-Fi Name (SSID): $HOTSPOT_SSID"
        echo "🔑 Wi-Fi Password:   $HOTSPOT_PASSWORD"
        echo "🌐 Dashboard Link:    http://10.42.0.1:8001"
        echo "----------------------------------------------------------"
        echo "ℹ️  Connect your client device (laptop/phone) to this Wi-Fi"
        echo "   and visit the Dashboard Link above to manage attendance."
    else
        echo "❌ Failed to activate the Hotspot. Please check your Wi-Fi hardware."
    fi
fi

echo "=========================================================="
echo ""
read -n 1 -s -r -p "Press any key to close this window..."
echo ""
