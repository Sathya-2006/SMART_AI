#!/bin/bash

echo "========================================"
echo "  SMART ADAS - System Startup"
echo "========================================"

# Navigate to backend directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Set Python path
export PYTHONPATH="${PYTHONPATH}:${SCRIPT_DIR}"
echo "✓ PYTHONPATH set to: $PYTHONPATH"

# Check if required modules exist
echo ""
echo "Checking module structure..."

if [ ! -d "smart_adas" ]; then
    echo "ERROR: smart_adas directory not found!"
    exit 1
fi

if [ ! -f "smart_adas/main.py" ]; then
    echo "ERROR: main.py not found!"
    exit 1
fi

echo "✓ Module structure OK"

# Create __init__.py files if missing
echo ""
echo "Ensuring __init__.py files exist..."
touch smart_adas/__init__.py
touch smart_adas/vision/__init__.py 2>/dev/null
touch smart_adas/websocket/__init__.py 2>/dev/null
touch smart_adas/perception/__init__.py 2>/dev/null
touch smart_adas/decision/__init__.py 2>/dev/null
touch smart_adas/alerts/__init__.py 2>/dev/null
touch smart_adas/fusion/__init__.py 2>/dev/null
touch smart_adas/v2v/__init__.py 2>/dev/null
touch smart_adas/enum/__init__.py 2>/dev/null
touch smart_adas/diagnostics/__init__.py 2>/dev/null
echo "✓ __init__.py files created"

# Install dependencies
echo ""
read -p "Install/update dependencies? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    if [ -f "smart_adas/requirements.txt" ]; then
        echo "Installing dependencies..."
        pip3 install -r smart_adas/requirements.txt
    else
        echo "requirements.txt not found, skipping..."
    fi
fi

# Kill any existing processes on required ports
echo ""
echo "Checking for port conflicts..."
for port in 8000 8001 8002 8003 8004 8080; do
    if lsof -Pi :$port -sTCP:LISTEN -t >/dev/null ; then
        echo "⚠ Port $port is in use"
        read -p "Kill process on port $port? (y/n) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            lsof -ti:$port | xargs kill -9 2>/dev/null
            echo "✓ Port $port cleared"
        fi
    fi
done

# Start the system
echo ""
echo "========================================"
echo "Starting ADAS System..."
echo "========================================"
echo ""
echo "Main Controller will run on: http://0.0.0.0:8080"
echo "Camera Stream:                http://0.0.0.0:8000"
echo "GPS WebSocket:                ws://0.0.0.0:8001"
echo "Metrics WebSocket:            ws://0.0.0.0:8002"
echo "Alerts WebSocket:             ws://0.0.0.0:8003"
echo "System WebSocket:             ws://0.0.0.0:8004"
echo ""
echo "Press Ctrl+C to stop"
echo "========================================"
echo ""

python3 smart_adas/main.py