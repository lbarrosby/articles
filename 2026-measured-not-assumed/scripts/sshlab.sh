#!/bin/bash
# uso: scripts/sshlab.sh cp|w1|host 'comando'   (o comando vai por stdin para evitar aspas aninhadas)
case "$1" in cp) T=192.0.2.11;; w1) T=192.0.2.12;; host) T="";; esac
shift
if [ -z "$T" ]; then printf '%s\n' "$*" | ssh -o BatchMode=yes pve-host bash -s
else printf '%s\n' "$*" | ssh -o BatchMode=yes pve-host ssh -o BatchMode=yes -o ConnectTimeout=8 labuser@$T bash -s; fi
