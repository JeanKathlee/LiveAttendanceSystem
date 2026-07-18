#!/bin/bash

# USJ-R Attendance Kiosk: Whitelist IP Management Utility
# Designed to add, delete, or clear client IP addresses for non-hotspot network modes

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ALLOWED_FILE="$PROJECT_DIR/backend/allowed_ips.txt"

# Ensure the backend directory and allowed file exist
mkdir -p "$PROJECT_DIR/backend"
touch "$ALLOWED_FILE"

# Make sure basic loopbacks exist
if ! grep -q "127.0.0.1" "$ALLOWED_FILE" 2>/dev/null; then
    echo "127.0.0.1" >> "$ALLOWED_FILE"
    echo "::1" >> "$ALLOWED_FILE"
    echo "localhost" >> "$ALLOWED_FILE"
fi

# Function to read and display current custom client IPs in indexed style
show_list() {
    # Read the file and build an array of user-defined custom IPs
    USER_IPS=()
    while IFS= read -r line || [ -n "$line" ]; do
        # Trim whitespace
        line=$(echo "$line" | xargs)
        # Skip empty lines, comments, wildcard subnets (like 10.42.*.*), and standard loopbacks
        if [[ -n "$line" && ! "$line" =~ ^# && "$line" != "127.0.0.1" && "$line" != "::1" && "$line" != "localhost" ]]; then
            USER_IPS+=("$line")
        fi
    done < "$ALLOWED_FILE"

    echo "----------------------------------------------------------"
    echo "📋 Current Whitelisted Client IPs:"
    echo "----------------------------------------------------------"
    if [ ${#USER_IPS[@]} -eq 0 ]; then
        echo "  (No custom client IPs whitelisted yet)"
    else
        for i in "${!USER_IPS[@]}"; do
            echo "  [$i] ${USER_IPS[$i]}"
        done
    fi
    echo "----------------------------------------------------------"
}

# Clear the console
clear

echo "=========================================================="
echo "🛡️  USJR Attendance Kiosk: Whitelist IP Management"
echo "=========================================================="
echo "  [0] Add a Client IP Address"
echo "  [1] Delete an IP Address (Index Style)"
echo "  [2] Remove All Whitelisted IP Addresses"
echo "  [3] Exit"
echo "=========================================================="
echo ""

read -p "👉 Choose an option (0-3): " CHOICE
CHOICE=$(echo "$CHOICE" | xargs)

if [ "$CHOICE" = "0" ]; then
    echo ""
    read -p "👉 Enter the client IP address to whitelist (e.g., 172.30.15.100): " IP_INPUT
    IP_INPUT=$(echo "$IP_INPUT" | xargs)
    
    # Validate standard IPv4 format
    if [[ ! "$IP_INPUT" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]]; then
        echo "❌ Error: '$IP_INPUT' is not a valid IPv4 address."
    else
        # Check if already present in file
        if grep -Fxq "$IP_INPUT" "$ALLOWED_FILE" 2>/dev/null; then
            echo "ℹ️  IP '$IP_INPUT' is already in the whitelist."
        else
            # Add to file
            echo "$IP_INPUT" >> "$ALLOWED_FILE"
            echo "✅ Success: IP '$IP_INPUT' has been successfully whitelisted!"
        fi
    fi

elif [ "$CHOICE" = "1" ]; then
    # Parse the array and show indexed list
    # Re-build user IP array locally inside this block
    USER_IPS=()
    while IFS= read -r line || [ -n "$line" ]; do
        line=$(echo "$line" | xargs)
        if [[ -n "$line" && ! "$line" =~ ^# && "$line" != "127.0.0.1" && "$line" != "::1" && "$line" != "localhost" ]]; then
            USER_IPS+=("$line")
        fi
    done < "$ALLOWED_FILE"

    show_list
    if [ ${#USER_IPS[@]} -eq 0 ]; then
        echo "❌ No custom IPs to delete."
    else
        read -p "👉 Enter the index number of the IP you want to remove: " INDEX_INPUT
        INDEX_INPUT=$(echo "$INDEX_INPUT" | xargs)
        
        # Check that index is numeric and within bounds
        if [[ "$INDEX_INPUT" =~ ^[0-9]+$ ]] && [ "$INDEX_INPUT" -lt ${#USER_IPS[@]} ]; then
            IP_TO_DELETE="${USER_IPS[$INDEX_INPUT]}"
            
            # Create a temporary file and filter out the chosen IP
            TEMP_FILE=$(mktemp)
            while IFS= read -r line || [ -n "$line" ]; do
                line_trimmed=$(echo "$line" | xargs)
                if [ "$line_trimmed" != "$IP_TO_DELETE" ]; then
                    echo "$line" >> "$TEMP_FILE"
                fi
            done < "$ALLOWED_FILE"
            mv "$TEMP_FILE" "$ALLOWED_FILE"
            
            echo "✅ Success: IP '$IP_TO_DELETE' has been removed from the whitelist!"
        else
            echo "❌ Error: Invalid index number."
        fi
    fi

elif [ "$CHOICE" = "2" ]; then
    echo ""
    read -p "⚠️ Are you sure you want to remove ALL custom client IPs? (y/N): " CONFIRM
    if [[ "$CONFIRM" =~ ^[yY]$ ]]; then
        # Reset file back to standard safe defaults (loopbacks only)
        echo "127.0.0.1" > "$ALLOWED_FILE"
        echo "::1" >> "$ALLOWED_FILE"
        echo "localhost" >> "$ALLOWED_FILE"
        # Always maintain the hotspot wildcard so local hotspot clients never get blocked
        echo "10.42.*.*" >> "$ALLOWED_FILE"
        echo "✅ Success: All custom whitelisted client IPs have been removed!"
    else
        echo "ℹ️  Operation cancelled."
    fi

elif [ "$CHOICE" = "3" ]; then
    echo "👋 Exiting."
    exit 0
else
    echo "❌ Error: Invalid selection."
fi

# Print final status lists
echo ""
show_list

echo ""
read -n 1 -s -r -p "Press any key to close this window..."
echo ""
