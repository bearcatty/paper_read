#!/bin/bash

# Configuration
PORT=8000
LOG_FILE="backend.log"

echo "=========================================="
echo "   Restarting Paper Reader Backend..."
echo "=========================================="

# 1. Find and Kill Process on Port 8000
PID=$(lsof -ti :$PORT)
if [ -n "$PID" ]; then
    echo "Found running server with PID: $PID. Killing it..."
    kill -9 $PID
    echo "Process killed."
else
    echo "No server running on port $PORT."
fi

# 2. Wait for port release
echo "Waiting for port to clear..."
sleep 2

# 3. Start Uvicorn in Background
echo "Starting Uvicorn server..."
# Check if running from root or scripts dir
if [ -f "backend/main.py" ]; then
    nohup /opt/miniconda3/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port $PORT --reload > $LOG_FILE 2>&1 &
elif [ -f "../backend/main.py" ]; then
    cd ..
    nohup /opt/miniconda3/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port $PORT --reload > $LOG_FILE 2>&1 &
else
    echo "Error: Could not find backend/main.py. Please run from project root."
    exit 1
fi

NEW_PID=$!
echo "Server started successfully with PID: $NEW_PID"
echo "Logs are being written to: $LOG_FILE"
echo "=========================================="
