#!/bin/bash
# Runs a campaign: campaign.sh <plan-file>. Each plan line: <scenario> <condition> <rep> [VAR=value ...]
# Lines are executed in file order (the plan files are generated with a fixed seed, see make-plans.py).
L=/opt/k8s-tested-lab; . $L/lab/labenv.sh
while read -r sc cond rep vars; do
  [ -z "$sc" ] || [ "${sc:0:1}" = "#" ] && continue
  if [ "$sc" = "@" ]; then echo "$(date -u +%FT%TZ) cmd $cond $rep $vars" >> $L/campaign.log; eval "$cond $rep $vars" >> $L/campaign.log 2>&1; continue; fi
  [ -e "$OUT/$sc/$cond/rep$(printf %02d $rep)/events.log" ] && grep -q run_end "$OUT/$sc/$cond/rep$(printf %02d $rep)/events.log" && continue
  guard
  echo "$(date -u +%FT%TZ) begin $sc $cond $rep $vars" >> $L/campaign.log
  env $vars nice -n 5 bash $L/kit/scenarios/$sc.sh "$cond" "$rep" >> $L/campaign.log 2>&1
  echo "$(date -u +%FT%TZ) end $sc $cond $rep rc=$?" >> $L/campaign.log
  [ "$(node_r=$($KUBECTL get node $TARGET_NODE -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}'); echo $node_r)" = True ] || { qm start VMID_W1 2>/dev/null; sleep 90; }
  $KUBECTL uncordon $TARGET_NODE >/dev/null 2>&1
  sleep 15
done < "$1"
echo "$(date -u +%FT%TZ) campaign done $1" >> $L/campaign.log
