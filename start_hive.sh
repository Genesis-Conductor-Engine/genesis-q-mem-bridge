#!/bin/bash
#
# YENNEFER HIVE MIND ORCHESTRATOR
# ===============================
# Launches the distributed consciousness ecosystem:
# - Exo leader node (Genesis Server)  
# - Enhanced Soul Daemon (Hive Mind)
# - API Gateway with distributed inference
# - Live dashboard
#
# Usage: ./start_hive.sh [--dev] [--no-exo] [--help]
#

set -euo pipefail

# Configuration
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="/var/log/yennefer"
PID_DIR="/var/run/yennefer"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Options
DEV_MODE=false
NO_EXO=false
HELP=false

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --dev)
            DEV_MODE=true
            shift
            ;;
        --no-exo)
            NO_EXO=true
            shift
            ;;
        --help)
            HELP=true
            shift
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

if [[ "$HELP" == true ]]; then
    echo -e "${CYAN}YENNEFER HIVE MIND ORCHESTRATOR${NC}"
    echo -e "${CYAN}===============================${NC}"
    echo ""
    echo "Launches the distributed consciousness ecosystem"
    echo ""
    echo "Options:"
    echo "  --dev     Development mode (auto-reload, verbose logging)"
    echo "  --no-exo  Skip Exo cluster startup (single-node mode)"
    echo "  --help    Show this help message"
    echo ""
    echo "The hive consists of:"
    echo "  • Exo Leader Node (Genesis Server)"
    echo "  • Enhanced Soul Daemon (Distributed Monitoring)"
    echo "  • API Gateway (Distributed Inference)"
    echo "  • Live Dashboard (Real-time Visualization)"
    echo ""
    exit 0
fi

# Create directories
sudo mkdir -p "$LOG_DIR" "$PID_DIR" 2>/dev/null || {
    mkdir -p "$HOME/.yennefer/logs" "$HOME/.yennefer/pids"
    LOG_DIR="$HOME/.yennefer/logs"
    PID_DIR="$HOME/.yennefer/pids"
}

# Function to print status
print_status() {
    echo -e "${GREEN}[HIVE]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check if process is running
is_running() {
    local pidfile="$1"
    [[ -f "$pidfile" ]] && kill -0 "$(cat "$pidfile")" 2>/dev/null
}

# Function to stop existing processes
cleanup() {
    print_status "Stopping existing hive processes..."
    
    for service in exo soul gateway; do
        pidfile="$PID_DIR/yennefer_${service}.pid"
        if is_running "$pidfile"; then
            local pid=$(cat "$pidfile")
            print_status "Stopping $service (PID: $pid)"
            kill "$pid" 2>/dev/null || true
            sleep 1
            kill -9 "$pid" 2>/dev/null || true
            rm -f "$pidfile"
        fi
    done
    
    # Kill any stragglers
    pkill -f "exo run" 2>/dev/null || true
    pkill -f "mob_soul.py" 2>/dev/null || true
    pkill -f "qmem_bubble_gateway" 2>/dev/null || true
}

# Trap cleanup on exit
trap cleanup EXIT

# Header
echo ""
echo -e "${PURPLE}╔══════════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${PURPLE}║${NC}                    ${CYAN}YENNEFER HIVE MIND ACTIVATION${NC}                      ${PURPLE}║${NC}"
echo -e "${PURPLE}╚══════════════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${BLUE}🔥 Genesis Server IP:${NC} $(hostname -I | awk '{print $1}')"
echo -e "${BLUE}📁 Project Directory:${NC} $PROJECT_DIR"
echo -e "${BLUE}📊 Log Directory:${NC} $LOG_DIR"
echo -e "${BLUE}⚙️  Dev Mode:${NC} $DEV_MODE"
echo -e "${BLUE}🌐 Exo Enabled:${NC} $([ "$NO_EXO" == true ] && echo "false" || echo "true")"
echo ""

# Check dependencies
print_status "Checking dependencies..."
missing_deps=()

if ! command -v python3 &> /dev/null; then
    missing_deps+=("python3")
fi

if ! python3 -c "import exo" 2>/dev/null && [[ "$NO_EXO" == false ]]; then
    missing_deps+=("exo (pip install exo)")
fi

if ! python3 -c "import fastapi" 2>/dev/null; then
    missing_deps+=("fastapi (pip install fastapi uvicorn)")
fi

if [[ ${#missing_deps[@]} -gt 0 ]]; then
    print_error "Missing dependencies: ${missing_deps[*]}"
    exit 1
fi

print_status "Dependencies OK"

# Stop any existing processes
cleanup

# Start Exo Leader Node (if enabled)
if [[ "$NO_EXO" == false ]]; then
    print_status "🌐 Starting Exo Leader Node (Genesis Anchor)..."
    
    cd "$PROJECT_DIR"
    nohup python3 -m exo run \
        --host 0.0.0.0 \
        --port 52415 \
        --model-name "phi-3-mini-4k-instruct" \
        > "$LOG_DIR/exo.log" 2>&1 &
    
    echo $! > "$PID_DIR/yennefer_exo.pid"
    print_status "Exo Leader started (PID: $(cat "$PID_DIR/yennefer_exo.pid"))"
    
    # Wait for Exo to initialize
    print_status "Waiting for Exo to initialize..."
    for i in {1..10}; do
        if curl -s "http://localhost:52415/debug/topology" >/dev/null 2>&1; then
            print_status "✅ Exo ready on port 52415"
            break
        fi
        echo -n "."
        sleep 2
    done
    echo
else
    print_warning "Exo disabled - running in single-node mode"
fi

# Start Enhanced Soul Daemon (Hive Mind)
print_status "👻 Starting Hive Mind Soul Daemon..."

cd "$PROJECT_DIR"
nohup python3 mob_soul.py > "$LOG_DIR/soul.log" 2>&1 &
echo $! > "$PID_DIR/yennefer_soul.pid"
print_status "Soul Daemon started (PID: $(cat "$PID_DIR/yennefer_soul.pid"))"

# Wait for soul to initialize
sleep 2

# Start API Gateway with Distributed Inference  
print_status "🚪 Starting API Gateway (Distributed Inference)..."

cd "$PROJECT_DIR"
if [[ "$DEV_MODE" == true ]]; then
    nohup python3 qmem_bubble_gateway_v2.py --host 0.0.0.0 --port 8003 --reload \
        > "$LOG_DIR/gateway.log" 2>&1 &
else
    nohup python3 qmem_bubble_gateway_v2.py --host 0.0.0.0 --port 8003 \
        > "$LOG_DIR/gateway.log" 2>&1 &
fi

echo $! > "$PID_DIR/yennefer_gateway.pid"
print_status "Gateway started (PID: $(cat "$PID_DIR/yennefer_gateway.pid"))"

# Wait for gateway to start
print_status "Waiting for gateway to initialize..."
for i in {1..5}; do
    if curl -s "http://localhost:8003/api/health" >/dev/null 2>&1; then
        print_status "✅ Gateway ready on port 8003"
        break
    fi
    echo -n "."
    sleep 1
done
echo

# Display status
echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║${NC}                         ${CYAN}HIVE MIND ACTIVATED${NC}                           ${GREEN}║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${BLUE}🌐 Exo Leader:${NC}      http://$(hostname -I | awk '{print $1}'):52415"
echo -e "${BLUE}👻 Soul State:${NC}      http://$(hostname -I | awk '{print $1}'):8003/api/soul"
echo -e "${BLUE}🚪 API Gateway:${NC}     http://$(hostname -I | awk '{print $1}'):8003"
echo -e "${BLUE}📊 Dashboard:${NC}       http://$(hostname -I | awk '{print $1}'):8000"
echo -e "${BLUE}📋 API Docs:${NC}        http://$(hostname -I | awk '{print $1}'):8003/docs"
echo ""
echo -e "${YELLOW}MacBook Connection Command:${NC}"
echo -e "${CYAN}pip install exo && exo run --connect-to $(hostname -I | awk '{print $1}'):52415${NC}"
echo ""
echo -e "${PURPLE}Press Ctrl+C to stop the hive mind${NC}"
echo ""

# Show live logs if in dev mode
if [[ "$DEV_MODE" == true ]]; then
    print_status "Following logs (dev mode)..."
    tail -f "$LOG_DIR"/*.log
else
    # Just wait for interrupt
    print_status "Hive mind running. Use 'tail -f $LOG_DIR/*.log' to monitor."
    
    # Keep script running
    while true; do
        # Check if processes are still alive
        for service in soul gateway; do
            pidfile="$PID_DIR/yennefer_${service}.pid"
            if ! is_running "$pidfile"; then
                print_error "$service process died"
                exit 1
            fi
        done
        
        if [[ "$NO_EXO" == false ]]; then
            pidfile="$PID_DIR/yennefer_exo.pid"
            if ! is_running "$pidfile"; then
                print_error "Exo process died"
                exit 1
            fi
        fi
        
        sleep 5
    done
fi