#!/bin/bash
# alternates diagnostic node-failure runs without and with the conntrack flush (reps 2..N)
L=/opt/k8s-tested-lab
for rep in 2 3 4 5; do
  ssh -n labuser@192.0.2.11 "sudo rm -f /tmp/flush.log /tmp/diag.log"
  COND=diag-tol10 bash $L/lab/diag.sh $rep
  sleep 15
  ssh -n labuser@192.0.2.11 "sudo rm -f /tmp/flush.log /tmp/diag.log"
  FLUSH=1 COND=diag-tol10-flush bash $L/lab/diag.sh $rep FLUSH=1
  sleep 15
done
echo diag-series-done
