#!/bin/bash

# Navigate to the script's directory to ensure relative paths work
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="$PROJECT_DIR/kiosk_mode.txt"

# Ensure the config file exists, default to maximized windowed mode
if [ ! -f "$CONFIG_FILE" ]; then
    echo "maximized" > "$CONFIG_FILE"
fi

CURRENT_MODE=$(cat "$CONFIG_FILE" | tr -d '\n' | xargs)

echo "=========================================================="
echo "🖥️   USJR Kiosk: Toggle Screen Display Mode"
echo "=========================================================="
echo "👉 Current launch mode: $(echo "$CURRENT_MODE" | tr '[:lower:]' '[:upper:]')"
echo "----------------------------------------------------------"

if [ "$CURRENT_MODE" = "kiosk" ]; then
    echo "maximized" > "$CONFIG_FILE"
    echo "🔄 Switched to: MAXIMIZED WINDOWED MODE"
    echo "   (Next launch will show URL bar, tabs, and close buttons)."
else
    echo "kiosk" > "$CONFIG_FILE"
    echo "🔄 Switched to: STRICT FULLSCREEN KIOSK MODE"
    echo "   (Next launch will lock the screen completely)."
fi

echo "=========================================================="
sleep 2.5
