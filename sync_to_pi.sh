#!/bin/bash

# USJ-R Attendance Kiosk - Raspberry Pi Sync Utility
# Designed to fast-sync code from laptop to Pi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

# Clear terminal screen
clear

echo "=========================================================="
echo "🍓  USJR Attendance Kiosk: Sync to Raspberry Pi"
echo "=========================================================="

# 1. Attempt to auto-detect the Raspberry Pi IP address
echo "🔍 Scanning local network for Raspberry Pi..."
DETECTED_IP=$(ip neigh show | grep -E -i "e4:5f:01|b8:27:eb|dc:a6:32" | awk '{print $1}' | head -n 1)

PI_IP=""
if [ -n "$DETECTED_IP" ]; then
    echo "✅ Auto-detected a Raspberry Pi at IP: $DETECTED_IP"
    read -p "👉 Do you want to use this IP? (Y/n): " use_detected
    if [[ "$use_detected" =~ ^[nN]$ ]]; then
        read -p "👉 Enter Raspberry Pi IP address: " PI_IP
    else
        PI_IP="$DETECTED_IP"
    fi
else
    echo "⚠️  Could not auto-detect Pi IP address on the network."
    read -p "👉 Enter Raspberry Pi IP address manually (e.g., 172.30.15.235): " PI_IP
fi

if [ -z "$PI_IP" ]; then
    echo "❌ Error: No IP address specified."
    echo ""
    read -n 1 -s -r -p "Press any key to close..."
    exit 1
fi

# 2. Prompt for username (defaults to your exact usjr account)
DEFAULT_USER="usjr"
read -p "👉 Enter Raspberry Pi username (default: $DEFAULT_USER): " PI_USER
PI_USER=${PI_USER:-$DEFAULT_USER}

# 3. Prompt for destination directory (defaults to your exact path /home/usjr/Live Face Recognition Registration)
DEFAULT_DIR="/home/usjr/Live Face Recognition Registration"
read -p "👉 Enter destination folder on Pi (default: $DEFAULT_DIR): " PI_DIR
PI_DIR=${PI_DIR:-$DEFAULT_DIR}

echo "----------------------------------------------------------"
echo "📤 Syncing code to $PI_USER@$PI_IP:$PI_DIR ..."
echo "⚠️  Excluding venv, cache, git history, and local databases..."
echo "----------------------------------------------------------"

# Ensure target directory exists on Pi
ssh "$PI_USER@$PI_IP" "mkdir -p \"$PI_DIR\""

if command -v rsync &> /dev/null; then
    # Run high-speed rsync
    rsync -avz --progress \
        --exclude='venv/' \
        --exclude='__pycache__/' \
        --exclude='.git/' \
        --exclude='.gemini/' \
        --exclude='.idea/' \
        --exclude='*.db' \
        --exclude='*.log' \
        ./ "$PI_USER@$PI_IP:$PI_DIR/"
else
    # Fallback to scp
    echo "ℹ️  'rsync' not found on laptop. Falling back to scp..."
    scp -r --exclude='venv' --exclude='__pycache__' ./ "$PI_USER@$PI_IP:$PI_DIR/"
fi

if [ $? -eq 0 ]; then
    echo "----------------------------------------------------------"
    echo "🎉 SUCCESS: Code successfully synced to Raspberry Pi!"
    echo "📂 Target Location: $PI_USER@$PI_IP:$PI_DIR"
    echo "----------------------------------------------------------"
else
    echo "❌ Sync failed. Please check network connection, IP address, and SSH password."
fi

echo ""
read -n 1 -s -r -p "Press any key to close this window..."
echo ""
