S="ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"
CP=lab@192.0.2.11; W1=lab@192.0.2.12
cp_(){ $S $CP "$@"; }; w1_(){ $S $W1 "$@"; }
