#!/bin/sh
# cyc.sh MODE ANY SECONDS: one sleep, says how long it slept and what woke it
L=$(cd "$(dirname "$0")"; pwd)/log
echo 'module goodix_ts +p' > /sys/kernel/debug/dynamic_debug/control
echo $2 > /sys/module/goodix_ts/parameters/wake_on_any_touch
echo $1 > /sys/power/mem_sleep
a=$(date +%s)
rtcwake -d rtc0 -m no -s $3 >/dev/null; echo mem > /sys/power/state; r=$?
b=$(date +%s); rtcwake -d rtc0 -m disable >/dev/null
i=$(cat /sys/power/pm_wakeup_irq 2>/dev/null)
{ echo "== $(date +%T) $1 any=$2 asked $3 slept $((b-a)) rc=$r irq=$i $(grep -E "^ *$i:" /proc/interrupts | sed 's/  */ /g' | cut -c1-200)"; sleep 1; journalctl -k -o short-monotonic --no-pager --since "@$a" | grep -E 'Goodix|suspend entry|suspend exit' | uniq; } >> $L
echo deep > /sys/power/mem_sleep; echo 0 > /sys/module/goodix_ts/parameters/wake_on_any_touch
