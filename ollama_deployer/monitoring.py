# ollama_deployer/monitoring.py

#!/usr/bin/env python3
import subprocess
from pathlib import Path
import shutil


def log(msg: str):
    print(f"[MONITORING] {msg}")


def run(cmd: list[str], check=True):
    log(f"RUN: {' '.join(cmd)}")
    return subprocess.run(cmd, check=check)


NODE_EXPORTER_VERSION = "1.7.0"
NODE_EXPORTER_URL = (
    f"https://github.com/prometheus/node_exporter/releases/download/"
    f"v{NODE_EXPORTER_VERSION}/node_exporter-{NODE_EXPORTER_VERSION}.linux-amd64.tar.gz"
)

SERVICE_FILE = Path("/etc/systemd/system/node_exporter.service")
BIN_PATH = Path("/usr/local/bin/node_exporter")


# ============================================================
#  INSTALL NODE EXPORTER
# ============================================================
def install_node_exporter():
    """Install Node Exporter if not installed."""
    if shutil.which("node_exporter"):
        log("Node Exporter already installed — skipping install.")
        return

    log(f"Installing Node Exporter v{NODE_EXPORTER_VERSION}...")

    tmp_dir = Path("/tmp/node_exporter_install")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    tar_file = tmp_dir / "node_exporter.tar.gz"

    # Download
    result = run(["curl", "-L", "-o", str(tar_file), NODE_EXPORTER_URL], check=False)
    if result.returncode != 0:
        raise RuntimeError("Failed to download Node Exporter.")

    # Extract
    run(["tar", "-xzf", str(tar_file), "-C", str(tmp_dir)])

    extracted_dir = tmp_dir / f"node_exporter-{NODE_EXPORTER_VERSION}.linux-amd64"
    extracted_bin = extracted_dir / "node_exporter"

    if not extracted_bin.exists():
        raise RuntimeError("Node Exporter binary not found after extraction.")

    # Move binary
    run(["cp", str(extracted_bin), str(BIN_PATH)])
    run(["chmod", "+x", str(BIN_PATH)])

    # Create service
    SERVICE_FILE.write_text(f"""[Unit]
Description=Prometheus Node Exporter
After=network.target

[Service]
User=root
ExecStart={BIN_PATH}

[Install]
WantedBy=multi-user.target
""")

    run(["systemctl", "daemon-reload"])
    run(["systemctl", "enable", "node_exporter"])
    run(["systemctl", "start", "node_exporter"])

    log("Node Exporter installed and running.")

    # Cleanup
    shutil.rmtree(tmp_dir, ignore_errors=True)


# ============================================================
#  VERIFY NODE EXPORTER
# ============================================================
def verify_node_exporter_running():
    """Ensure Node Exporter is running."""
    result = subprocess.run(
        ["systemctl", "is-active", "--quiet", "node_exporter"]
    )
    if result.returncode != 0:
        log("Node Exporter not running — restarting...")
        run(["systemctl", "restart", "node_exporter"], check=False)
    else:
        log("Node Exporter is active.")


# ============================================================
#  MAIN ENTRY
# ============================================================
def setup_monitoring():
    """Main entry for monitoring setup."""
    log("Setting up monitoring stack...")

    install_node_exporter()
    verify_node_exporter_running()

    log("Monitoring setup completed.")
