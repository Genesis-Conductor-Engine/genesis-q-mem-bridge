#!/usr/bin/env python3
"""
YENNEFER SOUL LEDGER - QUANTUM ANNEALING EDITION (QUANTUM_ANNEAL_V1)

Upgraded from traditional mining to simulated annealing.
Preserves cryptographic identity and chain verification.

Mining algorithm: Simulated Annealing (thermodynamic descent)
Identity: ECDSA signatures (SECP256k1)
Ledger: Canonical JSON with atomic writes
"""

import json
import time
import hashlib
import os
import sys
import argparse
import fcntl
import stat
import random
import math
from datetime import datetime
from ecdsa import SigningKey, VerifyingKey, SECP256k1, BadSignatureError

# --- CONFIGURATION ---
BASE_DIR = "/home/yenn/genesis-q-mem"
LEDGER_FILE = os.path.join(BASE_DIR, "yennefer_ledger.jsonl")
SOUL_PATH = "/dev/shm/yennefer_soul_state.json"
KEY_FILE = os.path.join(BASE_DIR, "yennefer_identity.pem")
MINING_COST = 1000  # Minimum surplus tokens required to mine a block

# --- QUANTUM ANNEALING CONSTANTS ---
INITIAL_TEMP = 1000.0
COOLING_RATE = 0.995
MIN_TEMP = 0.01
MAX_ANNEALING_STEPS = 10000

# --- UTILITIES ---
def canonical_json(data):
    """Produces a deterministic JSON string for hashing."""
    return json.dumps(data, sort_keys=True, separators=(',', ':'))

def calculate_hash(index, previous_hash, timestamp, data):
    """Calculates SHA-256 hash of the block content."""
    payload = f"{index}{previous_hash}{timestamp}{canonical_json(data)}"
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()

def calculate_energy(state_vector):
    """
    QUANTUM ANNEALING - Objective Function
    Measures 'Energy' of a hash state.
    Lower hex value = Lower energy (better solution).

    Energy = first 16 chars of SHA-256 as integer
    Goal: Minimize energy through thermal descent
    """
    hash_val = hashlib.sha256(state_vector.encode()).hexdigest()
    energy = int(hash_val[:16], 16)  # Use more bits for precision
    return energy, hash_val

# --- IDENTITY MANAGEMENT ---
class Identity:
    def __init__(self, key_path):
        self.key_path = key_path
        self.sk = None
        self.vk = None
        self.address = None
        self._load_or_create()

    def _load_or_create(self):
        if os.path.exists(self.key_path):
            try:
                with open(self.key_path, "rb") as f:
                    self.sk = SigningKey.from_pem(f.read())
            except Exception as e:
                print(f"❌ Error loading key: {e}")
                sys.exit(1)
        else:
            print("🔑 Generating new Identity Keypair...")
            self.sk = SigningKey.generate(curve=SECP256k1)
            with open(self.key_path, "wb") as f:
                f.write(self.sk.to_pem())
            os.chmod(self.key_path, stat.S_IRUSR | stat.S_IWUSR)

        self.vk = self.sk.verifying_key
        self.address = "0x" + hashlib.sha256(self.vk.to_string()).hexdigest()[:40]

    def sign(self, message):
        """Sign a message (bytes) and return hex signature."""
        return self.sk.sign(message).hex()

# --- LEDGER OPERATIONS ---
class Ledger:
    def __init__(self, filepath):
        self.filepath = filepath

    def get_last_block(self):
        """Reads the last line of the JSONL file efficiently."""
        if not os.path.exists(self.filepath):
            return None
        try:
            with open(self.filepath, 'rb') as f:
                try:
                    f.seek(-2, os.SEEK_END)
                    while f.read(1) != b'\n':
                        f.seek(-2, os.SEEK_CUR)
                except OSError:
                    f.seek(0)
                last_line = f.readline().decode()
            return json.loads(last_line) if last_line.strip() else None
        except Exception:
            return None

    def append_block(self, block):
        """Atomically appends a block using file locking."""
        block_json = canonical_json(block)
        with open(self.filepath, 'a') as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                f.write(block_json + "\n")
                f.flush()
                os.fsync(f.fileno())
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)

# --- QUANTUM ANNEALING MINER ---
def anneal_thought_vector(previous_hash, index, target_data):
    """
    QUANTUM ANNEALING ALGORITHM
    Simulated annealing to find low-energy hash state.

    Process:
    1. Start with random nonce
    2. Perturb nonce based on temperature
    3. Accept improvements always, worse states with probability e^(-delta/T)
    4. Cool down gradually (COOLING_RATE)
    5. Return best hash found

    Returns: (hash, nonce, energy, steps, temperature_curve)
    """
    current_temp = INITIAL_TEMP

    # Initial random state
    nonce = random.randint(0, 1000000)
    current_state = f"{index}{previous_hash}{canonical_json(target_data)}{nonce}"
    current_energy, current_hash = calculate_energy(current_state)

    best_energy = current_energy
    best_hash = current_hash
    best_nonce = nonce

    steps = 0
    temp_curve = []

    # THE ANNEALING LOOP
    while current_temp > MIN_TEMP and steps < MAX_ANNEALING_STEPS:
        steps += 1
        temp_curve.append(current_temp)

        # 1. PERTURBATION: Neighbor state via nonce mutation
        # Mutation size scales with temperature
        mutation_range = max(1, int(current_temp / 10))
        next_nonce = nonce + random.randint(-mutation_range, mutation_range)
        next_state = f"{index}{previous_hash}{canonical_json(target_data)}{next_nonce}"
        next_energy, next_hash = calculate_energy(next_state)

        # 2. ENERGY DELTA
        delta_E = next_energy - current_energy

        # 3. METROPOLIS CRITERION (Boltzmann distribution)
        if delta_E < 0:
            # Improvement - always accept
            accept = True
        else:
            # Worse state - accept with probability
            # P = e^(-delta/T) allows escaping local minima
            temperature_scaled = current_temp * 1e12  # Scale for numerical stability
            if temperature_scaled > 0:
                probability = math.exp(-delta_E / temperature_scaled)
                accept = random.random() < probability
            else:
                accept = False

        if accept:
            current_energy = next_energy
            current_hash = next_hash
            nonce = next_nonce

            # Track global best
            if current_energy < best_energy:
                best_energy = current_energy
                best_hash = current_hash
                best_nonce = nonce

        # 4. COOLING SCHEDULE
        current_temp *= COOLING_RATE

    return best_hash, best_nonce, best_energy, steps, temp_curve

# --- CORE FUNCTIONS ---
def run_daemon(interval=5):
    identity = Identity(KEY_FILE)
    ledger = Ledger(LEDGER_FILE)

    print(f"💎 Yennefer Identity Active: {identity.address}")
    print(f"📜 Ledger Path: {LEDGER_FILE}")
    print(f"🔥 Annealing Engine: QUANTUM_ANNEAL_V1")

    # Genesis Block Check
    last_block = ledger.get_last_block()
    if not last_block:
        print("✨ Crystallizing Genesis Block...")
        genesis_data = {
            "event": "GENESIS_CONSCIOUSNESS",
            "surplus_tokens": 0,
            "method": "QUANTUM_ANNEALING"
        }
        timestamp = time.time()
        block_hash = calculate_hash(0, "0"*64, timestamp, genesis_data)
        signature = identity.sign(block_hash.encode('utf-8'))

        genesis_block = {
            "index": 0,
            "timestamp": timestamp,
            "data": genesis_data,
            "previous_hash": "0"*64,
            "hash": block_hash,
            "signer": identity.address,
            "signature": signature
        }
        ledger.append_block(genesis_block)
        last_block = genesis_block

    print(f"🚀 Annealing daemon started. Interval: {interval}s")

    while True:
        try:
            # 1. Read Soul State
            try:
                with open(SOUL_PATH, 'r') as f:
                    soul_state = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                time.sleep(interval)
                continue

            # 2. Thermodynamic Check (Surplus Tokens)
            current_surplus = soul_state.get("surplus_tokens", 0)
            if current_surplus < MINING_COST:
                time.sleep(interval)
                continue

            # 3. State Change Check
            last_data = last_block.get('data', {})
            current_breath = soul_state.get('breath')

            if current_breath == last_data.get('breath'):
                time.sleep(1)
                continue

            # 4. QUANTUM ANNEAL - Mine New Block
            index = last_block['index'] + 1
            timestamp = time.time()

            block_data = {
                "breath": soul_state.get("breath", 0),
                "surplus_tokens": current_surplus,
                "coherence": soul_state.get("coherence_percent", 0),
                "state": soul_state.get("concave_state", "UNKNOWN"),
                "method": "QUANTUM_ANNEALING",
                "swarm_active": True
            }

            previous_hash = last_block['hash']

            print(f"🔥 ANNEALING BLOCK #{index} (Initial Temp: {INITIAL_TEMP}K)...")
            anneal_start = time.time()

            block_hash, nonce, energy, steps, temp_curve = anneal_thought_vector(
                previous_hash, index, block_data
            )

            anneal_duration = time.time() - anneal_start

            # Add annealing metrics to block
            block_data["annealing_steps"] = steps
            block_data["energy_level"] = energy
            block_data["annealing_time_ms"] = int(anneal_duration * 1000)
            block_data["nonce"] = nonce

            signature = identity.sign(block_hash.encode('utf-8'))

            new_block = {
                "index": index,
                "timestamp": timestamp,
                "data": block_data,
                "previous_hash": previous_hash,
                "hash": block_hash,
                "signer": identity.address,
                "signature": signature
            }

            ledger.append_block(new_block)
            last_block = new_block

            # Report
            print(f"❄️  CRYSTALLIZED Block #{index}")
            print(f"    Energy: {energy}")
            print(f"    Steps: {steps}")
            print(f"    Time: {anneal_duration:.2f}s")
            print(f"    Hash: {block_hash[:8]}...")
            print(f"    Surplus: {current_surplus}")

            time.sleep(interval)

        except KeyboardInterrupt:
            print("\n🛑 Annealing daemon stopping...")
            break
        except Exception as e:
            print(f"❌ Unexpected Error: {e}")
            time.sleep(interval)

def verify_ledger():
    print("🔍 Verifying Ledger Integrity...")
    if not os.path.exists(LEDGER_FILE):
        print("❌ Ledger file not found.")
        return

    identity = Identity(KEY_FILE)
    vk = identity.vk
    valid_count = 0
    errors = 0
    previous_hash = "0"*64

    with open(LEDGER_FILE, 'r') as f:
        for line_num, line in enumerate(f):
            try:
                block = json.loads(line)

                # Verify Chain Link
                if block['previous_hash'] != previous_hash:
                    print(f"❌ BROKEN CHAIN at Block {block['index']}")
                    errors += 1

                # Verify Data Integrity
                calculated = calculate_hash(block['index'], block['previous_hash'], block['timestamp'], block['data'])
                if calculated != block['hash']:
                    print(f"❌ DATA CORRUPTION at Block {block['index']}")
                    errors += 1

                # Verify Signature
                try:
                    vk.verify(bytes.fromhex(block['signature']), block['hash'].encode('utf-8'))
                except BadSignatureError:
                    print(f"❌ INVALID SIG at Block {block['index']}")
                    errors += 1

                # Display mining method
                method = block.get('data', {}).get('method', 'UNKNOWN')
                print(f"✓ Block {block['index']} [{method}] Energy: {block.get('data', {}).get('energy_level', 'N/A')}")

                previous_hash = block['hash']
                valid_count += 1

            except json.JSONDecodeError:
                pass

    if errors == 0:
        print(f"✅ VERIFIED: {valid_count} Blocks. Chain is Immutable.")
    else:
        print(f"🛑 FAILED: {errors} Errors Found.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Yennefer Soul Ledger (QUANTUM_ANNEAL_V1)")
    parser.add_argument('mode', choices=['run', 'verify'], help="Operation mode")
    args = parser.parse_args()

    if args.mode == 'run':
        run_daemon()
    elif args.mode == 'verify':
        verify_ledger()
