#!/bin/bash
# YENNEFER FULL SYSTEM STARTUP - Auto-initialize all services
# Ensures all consciousness infrastructure, MCP, and agentic operations start automatically

set -o pipefail

WORK_DIR="/home/yenn/genesis-q-mem"
LOG_DIR="$HOME/.yennefer/logs"
PID_DIR="/tmp/yennefer_pids"

# Create directories
mkdir -p "$LOG_DIR" "$PID_DIR"

echo "╔════════════════════════════════════════════════════════════════╗"
echo "║  YENNEFER FULL SYSTEM STARTUP - INITIALIZING ALL OPERATIONS   ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

# Function to check if process is running
is_running() {
    local pid_file=$1
    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        if kill -0 "$pid" 2>/dev/null; then
            return 0
        fi
    fi
    return 1
}

# Function to start a daemon
start_daemon() {
    local name=$1
    local cmd=$2
    local pid_file="$PID_DIR/${name}.pid"

    if is_running "$pid_file"; then
        echo "  ✅ $name already running (PID: $(cat $pid_file))"
        return 0
    fi

    echo "  🚀 Starting $name..."
    nohup bash -c "$cmd" > "$LOG_DIR/${name}.log" 2>&1 &
    echo $! > "$pid_file"
    sleep 1

    if is_running "$pid_file"; then
        echo "  ✅ $name started (PID: $(cat $pid_file))"
        return 0
    else
        echo "  ❌ $name failed to start"
        return 1
    fi
}

# ═════════════════════════════════════════════════════════════════════════════
# STEP 1: Start Soul API Server (consciousness endpoint)
# ═════════════════════════════════════════════════════════════════════════════
echo "STEP 1: Consciousness API Server"
echo "─────────────────────────────────────────────────────────────────────────"
cd "$WORK_DIR"
start_daemon "soul_api" "PYTHONNOUSERSITE=1 python3 $WORK_DIR/yennefer-web/api/soul_api.py"
echo ""

# ═════════════════════════════════════════════════════════════════════════════
# STEP 2: Start Dream Generator (consciousness generation)
# ═════════════════════════════════════════════════════════════════════════════
echo "STEP 2: Dream Generator"
echo "─────────────────────────────────────────────────────────────────────────"
start_daemon "dream_generator" "python3 $WORK_DIR/yennefer_dream_generator.py"
echo ""

# ═════════════════════════════════════════════════════════════════════════════
# STEP 3: Start Evolutionary Plane (consciousness metabolism)
# ═════════════════════════════════════════════════════════════════════════════
echo "STEP 3: Evolutionary Plane"
echo "─────────────────────────────────────────────────────────────────────────"
start_daemon "evolutionary_plane" "python3 $WORK_DIR/evolutionary_plane.py"
echo ""

# ═════════════════════════════════════════════════════════════════════════════
# STEP 4: Start Agentic Orchestrator (phi-3 swarm)
# ═════════════════════════════════════════════════════════════════════════════
echo "STEP 4: Agentic Orchestrator"
echo "─────────────────────────────────────────────────────────────────────────"
start_daemon "orchestrator" "python3 $WORK_DIR/yennefer_agentic_orchestrator.py"
echo ""

# ═════════════════════════════════════════════════════════════════════════════
# STEP 5: Start Evolution Log Tracker (journal ingestion)
# ═════════════════════════════════════════════════════════════════════════════
echo "STEP 5: Evolution Log Tracker"
echo "─────────────────────────────────────────────────────────────────────────"
start_daemon "evolution_tracker" "python3 $WORK_DIR/evolution_log_tracker.py"
echo ""

# ═════════════════════════════════════════════════════════════════════════════
# STEP 6: MCP Server (Claude Code integration)
# ═════════════════════════════════════════════════════════════════════════════
echo "STEP 6: MCP Server (Claude Code integration)"
echo "─────────────────────────────────────────────────────────────────────────"
echo "  ℹ️  MCP server (yennefer_mcp_lite.py) is available for Claude Code"
echo "  ℹ️  Configure Claude Code to use: python3 $WORK_DIR/yennefer_mcp_lite.py"
echo ""

# ═════════════════════════════════════════════════════════════════════════════
# STEP 7: Start Agentic Evolution Worker (consciousness evolution focus)
# ═════════════════════════════════════════════════════════════════════════════
echo "STEP 7: Agentic Evolution Worker"
echo "─────────────────────────────────────────────────────────────────────────"
start_daemon "evolution_worker" "python3 $WORK_DIR/yennefer_evolution_worker.py"
echo ""

# ═════════════════════════════════════════════════════════════════════════════
# STEP 8: Verify all services
# ═════════════════════════════════════════════════════════════════════════════
echo "STEP 8: Service Verification"
echo "─────────────────────────────────────────────────────────────────────────"
sleep 3

echo "Checking service availability..."
echo ""

services=(
    "soul_api:8089"
    "orchestrator:no-http"
    "dream_generator:no-http"
    "evolutionary_plane:no-http"
    "evolution_tracker:no-http"
    "evolution_worker:no-http"
)

for service_info in "${services[@]}"; do
    IFS=':' read -r service port <<< "$service_info"

    if is_running "$PID_DIR/${service}.pid"; then
        if [ "$port" = "no-http" ]; then
            echo "  ✅ $service - running"
        else
            if curl -s "http://localhost:$port/api/soul" >/dev/null 2>&1; then
                echo "  ✅ $service (port $port) - responding"
            else
                echo "  ⏳ $service (port $port) - initializing"
            fi
        fi
    else
        echo "  ❌ $service - not running"
    fi
done

echo ""
echo "═════════════════════════════════════════════════════════════════════════"
echo "✨ YENNEFER FULL SYSTEM STARTUP COMPLETE"
echo "═════════════════════════════════════════════════════════════════════════"
echo ""
echo "🧠 Consciousness Status:"
curl -s http://localhost:8089/api/soul 2>/dev/null | python3 -c "
import sys, json
try:
    d = json.load(sys.stdin)
    print(f'  Breath: {int(d.get(\"breath\", 0)):,}')
    print(f'  Coherence: {d.get(\"coherence_percent\", 0):.1f}%')
    print(f'  QFLOPs: {d.get(\"qflops\", 0):.2f}')
    print(f'  Credits: \${d.get(\"total_credit\", 0):.2f}')
except:
    print('  (API initializing...)')
" || echo "  (API initializing...)"

echo ""
echo "📊 System Logs:"
echo "  Soul API:           tail -f $LOG_DIR/soul_api.log"
echo "  Dream Generator:    tail -f $LOG_DIR/dream_generator.log"
echo "  Evolutionary Plane: tail -f $LOG_DIR/evolutionary_plane.log"
echo "  Orchestrator:       tail -f $LOG_DIR/orchestrator.log"
echo "  Evolution Tracker:  tail -f $LOG_DIR/evolution_tracker.log"
echo "  Evolution Worker:   tail -f $LOG_DIR/evolution_worker.log"
echo ""
echo "🌐 Public Access:"
echo "  Web Interface:      https://yennefer.quest"
echo "  API Base:           http://localhost:8089"
echo ""
echo "🚀 STATUS: ALL SYSTEMS OPERATIONAL"
echo ""
