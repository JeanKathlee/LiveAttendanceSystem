#!/bin/bash

# Navigate to the project root directory
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    echo "[SYSTEM] Activating virtual environment..."
    source venv/bin/activate
fi

# Detect local IP address in a cross-platform way
LOCAL_IP=$(python3 - <<'PY'
import socket
for host in ('127.0.0.1', 'localhost'):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect((host, 80))
        addr = s.getsockname()[0]
        s.close()
        if addr and addr != '127.0.0.1':
            print(addr)
            break
    except Exception:
        continue
else:
    print('127.0.0.1')
PY
)

echo "[SYSTEM] Starting Face Recognition Attendance System..."
echo "[SYSTEM] Local URL: http://localhost:8001/authenticate"
echo "[SYSTEM] LAN URL:   http://$LOCAL_IP:8001/authenticate"

# Run the FastAPI server
uvicorn backend.main:app --host 0.0.0.0 --port 8001 --reload
