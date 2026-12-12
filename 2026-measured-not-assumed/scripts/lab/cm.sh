#!/bin/bash
# cm.sh <grace|default>: sets kube-controller-manager node-monitor-grace-period on the K3s server via /etc/rancher/k3s/config.yaml
CP=192.0.2.11
if [ "$1" = default ]; then ssh -n labuser@$CP 'sudo rm -f /etc/rancher/k3s/config.yaml; sudo systemctl restart k3s'
else ssh -n labuser@$CP "printf 'kube-controller-manager-arg:\n  - node-monitor-grace-period=$1\n' | sudo tee /etc/rancher/k3s/config.yaml >/dev/null; sudo systemctl restart k3s"; fi
sleep 30
ssh -n labuser@$CP 'sudo journalctl -u k3s --since "-2min" --no-pager | grep -o "Running kube-controller-manager.*" | tail -1 | grep -o "node-monitor-grace-period=[0-9a-z]*" || echo "grace=default"'
