#!/bin/bash
# SPDX-License-Identifier: MIT
# GPU jobs with the screen dark and CPU0 alone, SODI on (A) and off (B) in turn.
# Run it unplugged, from this directory: SODI refuses with USB active. usage: gpu-sodi.sh ROUNDS SECONDS
st=/sys/devices/system/cpu/cpu0/cpuidle/state1/disable
back() { echo 0 | sudo tee $st >/dev/null; sudo /usr/lib/gemini/cpus-dark on; umbriel msg dpms-on; }
trap back EXIT
umbriel msg dpms-off; sudo /usr/lib/gemini/cpus-dark off
echo "dpms $(cat /sys/class/drm/card0-DSI-1/dpms) cpus $(cat /sys/devices/system/cpu/online)"
for _ in $(seq "$1"); do for m in A B; do
  off=1; [ "$m" = A ] && off=0
  echo "$off" | sudo tee $st >/dev/null
  t=$(journalctl -k -b --no-pager | grep -c "sched timeout")
  echo "$(date +%T) $m $(./gpu-sodi "$2" 1024 40 | tr '\n' ';') timeouts $(( $(journalctl -k -b --no-pager | grep -c "sched timeout") - t )) cpus $(cat /sys/devices/system/cpu/online) dpms $(cat /sys/class/drm/card0-DSI-1/dpms)"
done; done
