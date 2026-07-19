#!/bin/bash

# Navigate to the project root directory
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    echo "[SYSTEM] Activating virtual environment..."
    source venv/bin/activate
fi

# Detect local IP address
LOCAL_IP=$(ip route get 1.2.3.4 | awk '{print $7}' | tr -d '\n')

echo "[SYSTEM] Starting Face Recognition Attendance System..."
echo "[SYSTEM] Local URL: http://localhost:8001/authenticate"
echo "[SYSTEM] LAN URL:   http://$LOCAL_IP:8001/authenticate"

# Run the FastAPI server
uvicorn backend.main:app --host 0.0.0.0 --port 8001 --reload
