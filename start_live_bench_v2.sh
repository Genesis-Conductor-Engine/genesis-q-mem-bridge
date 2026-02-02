#!/bin/bash
#
# Q-Mem Live Bench Startup Script - Groq JTV Edition
# Starts benchmark daemon and gateway with proper dependencies
#

set -e

# Configuration
STATS_FILE="${STATS_FILE:-/dev/shm/qmem_live_stats.json}"
CSV_LOG_DIR="${CSV_LOG_DIR:-/var/log/qmem}"
MONITORING_MODE="${MONITORING_MODE:-real}"
MINI_MODE="${1:-}"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Q-Mem Live Bench Startup - Groq JTV${NC}"
echo -e "${GREEN}========================================${NC}"

# Check for mini mode
if [ "$MINI_MODE" == "--mini" ]; then
    echo -e "${YELLOW}[INFO] Mini mode enabled (quick validation)${NC}"
    export UPDATE_INTERVAL_SEC=0.1
    export P_WINDOW_SIZE=50
    export CSV_ROTATION_SAMPLES=100
fi

# Create log directory
echo -e "${YELLOW}[1/5] Creating log directories...${NC}"
mkdir -p "$CSV_LOG_DIR"
chmod 755 "$CSV_LOG_DIR"

# Check Python dependencies
echo -e "${YELLOW}[2/5] Checking Python dependencies...${NC}"
python3 -c "import pynvml, psutil, numpy, yaml, fastapi, uvicorn" 2>/dev/null
if [ $? -ne 0 ]; then
    echo -e "${RED}[ERROR] Missing Python dependencies${NC}"
    echo "Install with: pip install pynvml psutil numpy pyyaml fastapi uvicorn"
    exit 1
fi
echo -e "${GREEN}  ✓ Dependencies OK${NC}"

# Check GPU availability
echo -e "${YELLOW}[3/5] Checking GPU availability...${NC}"
if command -v nvidia-smi &> /dev/null; then
    nvidia-smi -L | head -n 1
    echo -e "${GREEN}  ✓ GPU detected${NC}"
else
    echo -e "${YELLOW}  ⚠ No GPU detected, will use simulated mode${NC}"
    export MONITORING_MODE=simulated
fi

# Check Ground Truth system
echo -e "${YELLOW}[4/5] Checking Ground Truth system...${NC}"
if [ -f "./libgroundtruth.so" ]; then
    echo -e "${GREEN}  ✓ Ground Truth library found${NC}"
    ls -lh /dev/shm/genesis_ground_truth 2>/dev/null || echo "  (will create on first run)"
else
    echo -e "${YELLOW}  ⚠ Ground Truth library not found${NC}"
fi

# Stop any existing processes
echo -e "${YELLOW}[5/5] Stopping existing processes...${NC}"
pkill -f "qmem_live_bench" 2>/dev/null || true
pkill -f "qmem_bubble_gateway" 2>/dev/null || true
sleep 1

# Start benchmark daemon
echo -e "${GREEN}Starting Q-Mem Live Bench daemon...${NC}"
export STATS_FILE
export CSV_LOG_DIR
export MONITORING_MODE

if [ "$MINI_MODE" == "--mini" ]; then
    python3 ./qmem_live_bench_v2.py --mini &
else
    python3 ./qmem_live_bench_v2.py &
fi
BENCH_PID=$!
echo -e "${GREEN}  ✓ Daemon started (PID: $BENCH_PID)${NC}"

# Wait for valid stats file
echo -e "${YELLOW}Waiting for valid stats file...${NC}"
for i in {1..30}; do
    if [ -f "$STATS_FILE" ]; then
        if python3 -c "import json; json.load(open('$STATS_FILE'))" 2>/dev/null; then
            echo -e "${GREEN}  ✓ Stats file ready${NC}"
            break
        fi
    fi
    sleep 0.5
done

if [ ! -f "$STATS_FILE" ]; then
    echo -e "${RED}[ERROR] Stats file not created after 15 seconds${NC}"
    kill $BENCH_PID 2>/dev/null || true
    exit 1
fi

# Start gateway
echo -e "${GREEN}Starting Q-Mem Bubble Gateway...${NC}"
python3 ./qmem_bubble_gateway_v2.py --port 8003 &
GATEWAY_PID=$!
echo -e "${GREEN}  ✓ Gateway started (PID: $GATEWAY_PID)${NC}"

# Wait for gateway to be ready
sleep 2

# Health check
echo -e "${YELLOW}Running health checks...${NC}"
curl -s http://localhost:8003/api/health | python3 -m json.tool || echo "Health check failed"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✓ Q-Mem Live Bench is running${NC}"
echo -e "${GREEN}========================================${NC}"
echo -e "Benchmark Daemon PID: ${GREEN}$BENCH_PID${NC}"
echo -e "Gateway PID:          ${GREEN}$GATEWAY_PID${NC}"
echo -e "Stats File:           ${GREEN}$STATS_FILE${NC}"
echo -e "CSV Logs:             ${GREEN}$CSV_LOG_DIR${NC}"
echo -e "Monitoring Mode:      ${GREEN}$MONITORING_MODE${NC}"
echo ""
echo -e "${YELLOW}Endpoints:${NC}"
echo -e "  Live Bench:  http://localhost:8003/api/bench/live"
echo -e "  Raw Logs:    http://localhost:8003/api/bench/raw"
echo -e "  Health:      http://localhost:8003/api/health"
echo -e "  API Docs:    http://localhost:8003/docs"
echo ""
echo -e "${YELLOW}To stop:${NC} kill $BENCH_PID $GATEWAY_PID"
echo -e "${YELLOW}Logs:${NC}    tail -f $CSV_LOG_DIR/live_bench.log"
echo ""

# Keep script alive if mini mode
if [ "$MINI_MODE" == "--mini" ]; then
    echo -e "${YELLOW}Mini mode: Running for 60 seconds...${NC}"
    sleep 60
    echo -e "${GREEN}Mini mode complete, stopping services...${NC}"
    kill $BENCH_PID $GATEWAY_PID 2>/dev/null || true
    echo -e "${GREEN}✓ Services stopped${NC}"
fi
