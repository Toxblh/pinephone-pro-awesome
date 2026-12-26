#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# install.sh, tune and the sleep hook in a false / tree. Run as root on a machine with systemd: the links are
# made by the real "systemctl --root=", only starting and stopping is simulated. Nothing outside the tree changes.
set -eu; export LC_ALL=C
HERE=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export PPP_ROOT=$T/root PPP_FAKE_BUS=1 PPP_WIFI_TAIL=$T/bin/wifi-tail
R=$PPP_ROOT; B=$T/bin; mkdir -p "$B" "$R" "$T/active"
REAL=$(command -v systemctl); LOG=$T/log; : > "$LOG"
fail() { echo "FAILED: $*"; cat "$LOG"; exit 1; }
ok() { echo "ok: $*"; }
eq() { [ "$1" = "$2" ] || fail "$3: got '$1', wanted '$2'"; }

cat > "$B/systemctl" <<E1
#!/bin/bash
echo "systemctl \$*" >> $LOG
case " \$* " in
*" --user "*is-active*) echo active; exit 0;;
*" --user "*) exit 0;;
esac
v=\$1; shift
case \$v in
enable) [ "\${FAIL_ENABLE:-}" != "\$1" ] || exit 1; exec $REAL --root=$R enable "\$@";;
--global) exec $REAL --root=$R --global "\$@";;
disable|is-enabled|list-unit-files) exec $REAL --root=$R \$v "\$@";;
start) for u; do touch $T/active/\$u; [ \$u != ppp-power-tune.service ] || $R/usr/libexec/ppp-power/tune on; done;;
stop) for u; do rm -f $T/active/\$u; [ \$u != ppp-power-tune.service ] || [ ! -x $R/usr/libexec/ppp-power/tune ] || $R/usr/libexec/ppp-power/tune off; done;;
is-active) [ "\$1" != --quiet ] || shift; [ -e $T/active/\$1 ] && echo active;;
daemon-reload|try-restart) ;;
*) echo "unknown \$v"; exit 1;;
esac
E1
cat > "$B/wifi-tail" <<E1
#!/bin/sh
echo "wifi-tail \$*" >> $LOG
[ \$# -gt 1 ] || echo on
E1
cat > "$B/busctl" <<E1
#!/bin/sh
echo "busctl \$*" >> $LOG
E1
cat > "$B/setpriv" <<E1
#!/bin/sh
while [ "\$1" != env ]; do shift; done
exec "\$@"
E1
chmod +x "$B"/*; export PATH=$B:$PATH

w() { mkdir -p "$R${1%/*}"; printf '%s\n' "$2" > "$R$1"; }
C=/sys/devices/system/cpu/cpufreq
for p in policy0 policy4; do
  w $C/$p/scaling_governor ondemand; w $C/$p/scaling_available_governors "ondemand performance schedutil"
  w $C/$p/ondemand/sampling_rate 2000; w $C/$p/ondemand/up_threshold 95; w $C/$p/schedutil/rate_limit_us 166
done
M=/sys/bus/platform/devices/fe330000.mmc/power/autosuspend_delay_ms; w $M 2000
G=/sys/kernel/mm/lru_gen/min_ttl_ms; w $G 0
U=/usr/lib/systemd/system
w $U/cups.service "[Service]
ExecStart=/bin/true
[Install]
Also=cups.socket cups.path
WantedBy=printer.target multi-user.target"
w $U/cups.path "[Path]
PathExists=/x
[Install]
WantedBy=multi-user.target"
w $U/cups.socket "[Socket]
ListenStream=/run/cups/cups.sock
[Install]
WantedBy=sockets.target"
w $U/fstrim.timer "[Timer]
OnCalendar=weekly
[Install]
WantedBy=timers.target"
for t in Smartcard Wacom PrintNotifications; do w /usr/lib/systemd/user/org.gnome.SettingsDaemon.$t.target "[Unit]"; done
w /etc/avahi/avahi-daemon.conf "[server]
use-ipv4=yes
use-ipv6=yes"
chmod 640 "$R/etc/avahi/avahi-daemon.conf"
mkdir -p "$R/run/user/1000" "$R/etc/systemd/system" "$R/etc/systemd/user" "$R/var/lib" "$R/etc/udev/rules.d" "$R/usr/libexec" \
  "$R/usr/lib/systemd/system-sleep"
"$REAL" --root="$R" enable cups.service 2>/dev/null
touch "$T/active/cups.service" "$T/active/cups.path" "$T/active/cups.socket"
# (the kernel removes the directory of a governor that is not in use, the false tree cannot)
snap() { (cd "$R"; find . -path ./sys -prune -o -type d -printf '%p %m %U\n' -o -type l -printf '%p %l\n' -o -printf '%p %m %U %T@\n' | sort
          find . -type f ! -path './sys/*' | sort | xargs sha256sum; grep -r . sys | grep -v /schedutil/ | sort; ls "$T/active"); }
snap > "$T/before"
same() { snap > "$T/after"; diff "$T/before" "$T/after" || fail "$1: not the same as before"; ok "$1"; }
I="sh $HERE/install.sh"

$I on >> "$LOG" 2>&1 || fail "on"
eq "$(cat "$R$C/policy0/scaling_governor") $(cat "$R$C/policy4/schedutil/rate_limit_us")" "schedutil 2000" governor
eq "$(cat "$R$M") $(cat "$R$G")" "200 1000" "eMMC, lru_gen"
grep -q 'wifi-tail wlan0 200$' "$LOG" || fail wifi
grep -q 'wifi-tail wlan0 200"' "$R/etc/udev/rules.d/80-ppp-power-wifi.rules" || fail "udev rule"
grep -q '^use-ipv6=no' "$R/etc/avahi/avahi-daemon.conf" || fail avahi
eq "$("$REAL" --root="$R" is-enabled cups.service cups.path cups.socket fstrim.timer ppp-power.service | tr '\n' ' ' || true)" \
   "disabled disabled enabled enabled enabled " units
eq "$(readlink "$R/etc/systemd/user/org.gnome.SettingsDaemon.Smartcard.target")" /dev/null mask
eq "$(ls "$T/active" | tr '\n' ' ')" "cups.socket fstrim.timer ppp-power-tune.service ppp-power.service " active
[ -L "$R/etc/systemd/user/graphical-session.target.wants/ppp-power-dark.service" ] || fail "user service not enabled"
[ ! -e "$R/usr/lib/systemd/system-sleep/ppp-doze" ] || fail "doze must be off"
[ ! -e "$R/etc/wireplumber" ] || fail "lens must be off"
ok on
$I status >> "$LOG" 2>&1 || fail status
$I off >> "$LOG" 2>&1 || fail "off"
same "off after on"

$I on >> "$LOG" 2>&1; $I on >> "$LOG" 2>&1; $I off >> "$LOG" 2>&1
same "off after two times on"
$I off >> "$LOG" 2>&1; same "off twice"

FAIL_ENABLE=fstrim.timer $I on >> "$LOG" 2>&1 && fail "an error was not seen"
$I off >> "$LOG" 2>&1; same "off after a broken on"

# other switches; the config of the user stays
$I on >> "$LOG" 2>&1
sed -i 's/^LENS_RELEASE=off/LENS_RELEASE=on/; s/^DOZE=off/DOZE=on/; s/^CUPS_ON_DEMAND=on/CUPS_ON_DEMAND=off/; s/^SCHEDUTIL=on/SCHEDUTIL=off/' "$R/etc/ppp-power.conf"
$I on > "$T/out" 2>&1; cat "$T/out" >> "$LOG"
grep -q 'DOZE refused' "$T/out" || fail "doze not refused"
[ ! -e "$R/usr/lib/systemd/system-sleep/ppp-doze" ] || fail "doze without patches"
[ -e "$R/etc/wireplumber/wireplumber.conf.d/50-ppp-power-lens.conf" ] || fail lens
eq "$(cat "$R$C/policy0/scaling_governor")" ondemand "governor switched off"
eq "$("$REAL" --root="$R" is-enabled cups.service)" enabled "cups switched off"
$I off >> "$LOG" 2>&1
[ -e "$R/etc/ppp-power.conf" ] || fail "edited config lost"
cp "$R/etc/ppp-power.conf" "$T/conf"; rm "$R/etc/ppp-power.conf"
same "off after other switches"

# avahi's file edited in between: only our line goes back
cp -a "$R/etc/avahi/avahi-daemon.conf" "$T/avahi"
$I on >> "$LOG" 2>&1; echo "# mine" >> "$R/etc/avahi/avahi-daemon.conf"; $I off >> "$LOG" 2>&1
eq "$(tail -n 2 "$R/etc/avahi/avahi-daemon.conf" | tr '\n' ' ')" "use-ipv6=yes # mine " "avahi edited"
cp -a "$T/avahi" "$R/etc/avahi/avahi-daemon.conf"; same "avahi edited"

# --- the sleep hook
H=$HERE/libexec/doze-hook; D=$R/run/ppp-doze
w /sys/class/wakeup/wakeup1/name gpio-keys; w /sys/class/wakeup/wakeup1/event_count 5
w /sys/class/power_supply/b/type Battery; w /sys/class/power_supply/b/capacity 60
mkdir -p "$R/run/ppp-power" "$R/opt/phosh-feel"
printf '#!/bin/sh\n[ "$1" = +%%s ] && cat %s/now\n' "$T" > "$B/date"; chmod +x "$B/date"
at() { echo "$1" > "$T/now"; }
cp "$T/conf" "$R/etc/ppp-power.conf"; at 1000000
none() { "$H" pre suspend; [ ! -e "$D/next" ] || fail "$1"; ok "hook: $1"; }
none "no patches, no alarm"
touch "$R/opt/phosh-feel/quiet-wake"; none "slept with a lit screen or no ppp-power-dark, no alarm"
touch "$R/run/ppp-power/dark"
w /sys/class/power_supply/b/capacity 19; none "battery low, no alarm"
w /sys/class/power_supply/b/capacity 60
sed -i 's/^DOZE=on/DOZE=off/' "$R/etc/ppp-power.conf"; none "switched off, no alarm"
sed -i 's/^DOZE=off/DOZE=on/' "$R/etc/ppp-power.conf"
now=1000000
for m in 15 15 15 15 30 30 30 30 60 60 60; do
  at $now; "$H" pre suspend; eq "$(cat "$D/next")" $((now + m * 60)) "window"
  [ ! -e "$D/quiet" ] || fail "quiet flag before sleep"
  now=$((now + m * 60 + 1)); at $now; "$H" post suspend; [ -e "$D/quiet" ] || fail "no quiet flag"
done
ok "hook: windows 4x15, 4x30, then 60"
"$H" pre suspend; at $((now + 3600)); w /sys/class/wakeup/wakeup1/event_count 6; "$H" post suspend
[ ! -e "$D/quiet" ] || fail "key press in the same second must light the screen"; ok "hook: a key press wins"
"$H" pre suspend; eq "$(cat "$D/next")" $((now + 3600 + 900)) "starts again at 15"
at $((now + 3700)); "$H" post suspend; [ ! -e "$D/quiet" ] && [ ! -e "$D/next" ] || fail "woken early by something else"
grep -q 'Remove s ppp-doze' "$LOG" || fail "stale alarm"; ok "hook: woken early, alarm removed"
echo "all passed"
