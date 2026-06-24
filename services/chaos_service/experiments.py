"""
============================================================
Chaos Experiments — Fault Injection Implementations
============================================================
6 experiments. Mỗi cái có 1 injector + 1 rollback function.

CRITICAL: experiments không touch real data — chỉ slow/kill/pause
infrastructure. Auto-rollback bắt buộc.
============================================================
"""

import logging
import subprocess
from typing import Dict

log = logging.getLogger("chaos.experiments")


# ============================================================
# Helpers
# ============================================================

def run(cmd: list, check=True, capture=True) -> str:
    """Run subprocess, return stdout. Raises on error if check=True."""
    log.debug("$ %s", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=capture, text=True, timeout=30)
    if check and r.returncode != 0:
        raise RuntimeError(f"cmd failed (rc={r.returncode}): {r.stderr[:500]}")
    return (r.stdout or "").strip()


# ============================================================
# Experiment 1: postgres_slow — inject pg_sleep vào sessions
# ============================================================

def postgres_slow_inject(target: str = "shopvn-postgres") -> dict:
    """Tạo background session làm exclusive lock trên audit.access_log
    để query khác bị chờ. KHÔNG drop data.
    """
    # Spawn 1 session chiếm lock exclusive 60s (auto-release nếu rollback fail).
    # Dùng pg_advisory_lock thay vì table lock để KHÔNG block real workload.
    pid_query = (
        "SELECT pg_backend_pid(); "
        "SELECT pg_advisory_lock(424242); "
        "SELECT pg_sleep(60); "
        "SELECT pg_advisory_unlock(424242);"
    )
    proc = subprocess.Popen(
        ["docker", "exec", target, "psql", "-U", "postgres", "-d", "warehouse",
         "-c", pid_query],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    log.info("postgres_slow: spawned blocker pid=%s on %s", proc.pid, target)
    return {"blocker_pid": proc.pid, "lock_key": 424242}


def postgres_slow_rollback(state: dict, target: str = "shopvn-postgres") -> dict:
    """Kill the blocker session — release advisory lock."""
    try:
        run([
            "docker", "exec", target, "psql", "-U", "postgres", "-d", "warehouse",
            "-c", f"SELECT pg_advisory_unlock_all(); "
                  f"SELECT pg_cancel_backend(pid) "
                  f"FROM pg_stat_activity "
                  f"WHERE query LIKE '%pg_advisory_lock(424242)%'",
        ])
        return {"released": True}
    except Exception as e:
        log.warning("postgres_slow rollback failed: %s", e)
        return {"released": False, "error": str(e)}


# ============================================================
# Experiment 2: kafka_pause_consumer — stop CDC consumer container
# ============================================================

def kafka_pause_consumer_inject(target: str = "shopvn-cdc-lag-exporter") -> dict:
    """Stop container — Kafka consumer offset không advance."""
    try:
        run(["docker", "stop", target])
        return {"stopped": target}
    except Exception as e:
        return {"stopped": None, "error": str(e)}


def kafka_pause_consumer_rollback(state: dict, target: str = "shopvn-cdc-lag-exporter") -> dict:
    try:
        run(["docker", "start", target])
        return {"restarted": target}
    except Exception as e:
        return {"restarted": None, "error": str(e)}


# ============================================================
# Experiment 3: mysql_kill_connections — KILL ~50% MySQL connections
# ============================================================

def mysql_kill_connections_inject(target: str = "shopvn-mysql") -> dict:
    """KILL random connections (không phải system) qua processlist."""
    sql = (
        "SELECT GROUP_CONCAT(CONCAT('KILL ', id, ';') SEPARATOR ' ') "
        "FROM information_schema.processlist "
        "WHERE COMMAND != 'Daemon' AND USER != 'system user' "
        "ORDER BY RAND() LIMIT 5"
    )
    out = run(["docker", "exec", target, "mysql", "-uroot", "-prootpass", "-N", "-e", sql])
    kill_cmds = out.strip()
    if not kill_cmds:
        return {"killed": 0}
    run(["docker", "exec", target, "mysql", "-uroot", "-prootpass", "-e", kill_cmds])
    return {"killed_count": kill_cmds.count("KILL"), "commands": kill_cmds[:200]}


def mysql_kill_connections_rollback(state: dict, target: str = "shopvn-mysql") -> dict:
    """Connections auto-reconnect — không cần rollback."""
    return {"note": "auto-recover qua reconnect pool"}


# ============================================================
# Experiment 4: network_lag — inject 300ms latency tới container
# ============================================================

def network_lag_inject(target: str = "shopvn-postgres") -> dict:
    """Add tc qdisc cho 300ms delay. Cần --cap-add NET_ADMIN."""
    try:
        # Add delay 300ms ± 50ms tới interface eth0
        run([
            "docker", "exec", target,
            "sh", "-c", "tc qdisc add dev eth0 root netem delay 300ms 50ms 2>&1",
        ], check=False)
        return {"injected": "300ms ± 50ms"}
    except Exception as e:
        return {"injected": None, "error": str(e), "note": "Cần NET_ADMIN capability"}


def network_lag_rollback(state: dict, target: str = "shopvn-postgres") -> dict:
    try:
        run(["docker", "exec", target, "sh", "-c", "tc qdisc del dev eth0 root"], check=False)
        return {"removed": True}
    except Exception as e:
        return {"removed": False, "error": str(e)}


# ============================================================
# Experiment 5: cdc_consumer_crash — SIGKILL container
# ============================================================

def cdc_consumer_crash_inject(target: str = "shopvn-cdc-lag-exporter") -> dict:
    """Kill -9 container. restart: unless-stopped sẽ auto-recover."""
    try:
        run(["docker", "kill", "--signal=KILL", target])
        return {"killed": target}
    except Exception as e:
        return {"killed": None, "error": str(e)}


def cdc_consumer_crash_rollback(state: dict, target: str = "shopvn-cdc-lag-exporter") -> dict:
    """Docker restart policy tự handle. Verify container up."""
    try:
        out = run(["docker", "inspect", "-f", "{{.State.Running}}", target], check=False)
        if "true" in out.lower():
            return {"running": True, "note": "auto-recovered by docker restart policy"}
        # Manual start nếu policy không kick in
        run(["docker", "start", target])
        return {"running": True, "note": "manually started"}
    except Exception as e:
        return {"running": False, "error": str(e)}


# ============================================================
# Experiment 6: faker_pause — stop data generator
# ============================================================

def faker_pause_inject(target: str = "shopvn-data-generator") -> dict:
    try:
        run(["docker", "stop", target])
        return {"paused": target}
    except Exception as e:
        return {"paused": None, "error": str(e)}


def faker_pause_rollback(state: dict, target: str = "shopvn-data-generator") -> dict:
    try:
        run(["docker", "start", target])
        return {"resumed": target}
    except Exception as e:
        return {"resumed": None, "error": str(e)}


# ============================================================
# Registry
# ============================================================

EXPERIMENTS = {
    "postgres_slow":           (postgres_slow_inject,           postgres_slow_rollback,           "shopvn-postgres"),
    "kafka_pause_consumer":    (kafka_pause_consumer_inject,    kafka_pause_consumer_rollback,    "shopvn-cdc-lag-exporter"),
    "mysql_kill_connections":  (mysql_kill_connections_inject,  mysql_kill_connections_rollback,  "shopvn-mysql"),
    "network_lag":             (network_lag_inject,             network_lag_rollback,             "shopvn-postgres"),
    "cdc_consumer_crash":      (cdc_consumer_crash_inject,      cdc_consumer_crash_rollback,      "shopvn-cdc-lag-exporter"),
    "faker_pause":             (faker_pause_inject,             faker_pause_rollback,             "shopvn-data-generator"),
}


def list_experiments() -> Dict[str, Dict[str, str]]:
    return {
        name: {"default_target": target, "type": _experiment_type(name)}
        for name, (_, _, target) in EXPERIMENTS.items()
    }


def _experiment_type(name: str) -> str:
    if "slow" in name or "lag" in name:
        return "latency"
    if "crash" in name or "kill" in name:
        return "fault"
    if "pause" in name:
        return "pause"
    return "other"
