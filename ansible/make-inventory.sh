#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

hcloud server list -l bootcamp=true -o json | jq -r '
  def line: "\(.name) ansible_host=\(.public_net.ipv4.ip) private_ip=\(.private_net[0].ip // "null")";
  "[control_plane]",
  (.[] | select(.labels.role == "control-plane") | line),
  "",
  "[workers]",
  (.[] | select(.labels.role == "worker") | line),
  "",
  "[k8s:children]",
  "control_plane",
  "workers"
' > inventory.ini

cat inventory.ini
