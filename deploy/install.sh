#!/bin/sh
set -eu
[ "$(id -u)" = 0 ] || { echo 'Run as root'; exit 1; }
cd "$(dirname "$0")/.."
command -v python3 >/dev/null
command -v git >/dev/null
command -v systemctl >/dev/null
python3 -c 'import sys; assert sys.version_info >= (3,10)'
if systemctl is-active --quiet kueper-intake.service; then echo 'Stop intake and all workspace writers before upgrade'; exit 1; fi
id kueper-intake >/dev/null 2>&1 || useradd --system --user-group --home-dir /nonexistent --shell /usr/sbin/nologin kueper-intake
install -d -m 0755 /opt/kueper-integration
install -m 0644 agent_api.py coordinator.py gate.py github_evidence.py patch_store.py planner.py test_cache.py test_policy.py workspace.py backup.py publication.py cost.py /opt/kueper-integration/
install -d -m 0700 /etc/kueper-integration
install -d -m 0700 -o kueper-intake -g kueper-intake /var/lib/kueper-integration
install -m 0644 deploy/kueper-intake.service /etc/systemd/system/
systemctl daemon-reload
echo 'Installed only. Configure credentials and register projects before starting. No service enabled or started.'
