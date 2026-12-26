#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# install.sh on|off|status, as root on the phone. "on" writes down the state of everything it changes in
# /var/lib/ppp-power before it changes it, "off" puts exactly that back. "on" again applies a changed config.
set -eu
export SYSTEMCTL_SKIP_SYSV=1            # else systemctl also changes the old /etc/rc.d links, which "off" does not know
R=${PPP_ROOT:-}                         # tests: a false / tree
V=/var/lib/ppp-power                    # what was there before
L=/usr/libexec/ppp-power
CONF=/etc/ppp-power.conf
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
# every unit whose links in /etc/systemd we touch; MASKS belong to the user's session
OURS="ppp-power.service ppp-power-tune.service"
UNITS="cups.service cups.path cups.socket fstrim.timer"
GSD="org.gnome.SettingsDaemon"
MASKS="$GSD.Smartcard.target $GSD.Wacom.target $GSD.PrintNotifications.target"
AVAHI=/etc/avahi/avahi-daemon.conf
STAMP=/var/lib/systemd/timers/stamp-fstrim.timer

say() { echo "ppp-power: $*"; }
conf() { sed -n "s/^$1=//p" "$R$CONF" | tail -n 1 | sed 's/#.*//; s/["'\'']//g; s/[[:space:]]*$//'; }
is() { [ "$(conf "$1")" = on ]; }
have() { [ -n "$(systemctl list-unit-files --no-legend "$1" 2>/dev/null)" ]; }

# --- writing down

keep() { # keep PATH: remember the file, or that there was none
  grep -qxF "$1" "$R$V/files" 2>/dev/null && return 0
  if [ -e "$R$1" ]; then mkdir -p "$R$V/old${1%/*}"; cp -a "$R$1" "$R$V/old$1"; fi
  echo "$1" >> "$R$V/files"
}
dir() { # dir PATH: make it, remember which levels are new
  [ ! -d "$R$1" ] || return 0
  dir "${1%/*}"; echo "$1" >> "$R$V/dirs"; mkdir "$R$1"
}
put() { # put PATH MODE < content
  dir "${1%/*}"; keep "$1"; cat > "$R$1.ppp-new"; chmod "$2" "$R$1.ppp-new"; mv -f "$R$1.ppp-new" "$R$1"
}
links() { # all links of the units we touch, as "path<TAB>target"
  for u in $OURS $UNITS $MASKS ppp-power-dark.service; do
    find "$R/etc/systemd/system" "$R/etc/systemd/user" -type l -name "$u" 2>/dev/null
  done | sort | while IFS= read -r l; do printf '%s\t%s\n' "${l#"$R"}" "$(readlink "$l")"; done
}

# --- sessions of people

as_user() { # as_user UID command...
  id=$1; shift
  setpriv --reuid "$id" --regid "$(id -g "$id")" --init-groups --reset-env \
    env "XDG_RUNTIME_DIR=/run/user/$id" "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$id/bus" "$@"
}
sessions() { # user numbers with a running user manager
  for d in "$R"/run/user/*; do
    [ -S "$d/bus" ] || [ -n "${PPP_FAKE_BUS:-}" ] || continue
    [ -d "$d" ] && [ "${d##*/}" -ge 500 ] && echo "${d##*/}"
  done
  return 0
}
each_user() { for s in $(sessions); do as_user "$s" "$@" || true; done; }

# --- on

on() {
  CARRY=no                              # yes: the config came from us and goes with us at "off"
  if [ -d "$R$V" ]; then
    if grep -qxF "$CONF" "$R$V/files"; then CARRY=yes; fi
    undo again
  fi
  mkdir -p "$R$V"; chmod 700 "$R$V"; : > "$R$V/files"; : > "$R$V/dirs"
  trap 'say "stopped by an error; \"off\" puts everything back" >&2' EXIT
  links > "$R$V/links"
  find "$R/etc/systemd" -type d | sort > "$R$V/unitdirs"
  for u in $UNITS; do
    if systemctl is-active --quiet "$u"; then echo "$u"; fi
  done > "$R$V/active"
  if [ "$CARRY" = yes ]; then echo "$CONF" >> "$R$V/files"; fi

  [ -e "$R$CONF" ] || { put "$CONF" 644 < "$HERE/ppp-power.conf"; }
  for f in common.py dark helper tune wifi-tail doze-hook; do
    m=755; [ $f != common.py ] || m=644
    put "$L/$f" $m < "$HERE/libexec/$f"
  done
  put /etc/systemd/system/ppp-power.service 644 < "$HERE/units/ppp-power.service"
  put /etc/systemd/system/ppp-power-tune.service 644 < "$HERE/units/ppp-power-tune.service"
  put /etc/systemd/user/ppp-power-dark.service 644 < "$HERE/units/ppp-power-dark.service"

  if is WIFI_TAIL; then
    ms=$(conf WIFI_TAIL_MS); case $ms in ''|*[!0-9]*) ms=200;; esac
    put /etc/udev/rules.d/80-ppp-power-wifi.rules 644 <<I
# ppp-power: the Wi-Fi chip sleeps $ms ms after the last packet, not 2 s
ACTION=="add", SUBSYSTEM=="net", KERNEL=="wlan0", RUN+="$L/wifi-tail wlan0 $ms"
I
  fi
  if is LENS_RELEASE; then
    put /etc/wireplumber/wireplumber.conf.d/50-ppp-power-lens.conf 644 <<I
# ppp-power: do not open the cameras through libcamera, it keeps the lens driver powered
wireplumber.profiles = {
  main = {
    monitor.libcamera = disabled
  }
}
I
    say "LENS_RELEASE: takes effect at the next login; browsers no longer see the camera"
  fi
  if is DOZE; then
    if [ -e "$R/opt/phosh-feel/quiet-wake" ]; then
      put /usr/lib/systemd/system-sleep/ppp-doze 755 <<I
#!/bin/sh
exec $L/doze-hook "\$@"
I
    else
      say "DOZE refused: /opt/phosh-feel/quiet-wake is missing, so phosh would light the screen at every wake" >&2
    fi
  fi

  if is AVAHI_NO_IPV6 && [ -e "$R$AVAHI" ] && grep -q '^use-ipv6=yes' "$R$AVAHI"; then
    keep "$AVAHI"; sed -i 's/^use-ipv6=yes/use-ipv6=no/' "$R$AVAHI"
    cp -a "$R$AVAHI" "$R$V/avahi.ours"
    systemctl try-restart avahi-daemon.service
  fi
  mask() { if is "$1" && have_user "$2"; then dir /etc/systemd/user; ln -sfn /dev/null "$R/etc/systemd/user/$2"; fi; }
  have_user() { [ -e "$R/usr/lib/systemd/user/$1" ] && [ ! -e "$R/etc/systemd/user/$1" ]; }
  mask NO_SMARTCARD $GSD.Smartcard.target
  mask NO_WACOM $GSD.Wacom.target
  mask NO_PRINT_NOTIFICATIONS $GSD.PrintNotifications.target
  if is CUPS_ON_DEMAND && have cups.socket; then
    systemctl disable cups.service cups.path       # takes the socket with it (Also= in the unit)
    systemctl enable cups.socket
    systemctl stop cups.path cups.service
    systemctl start cups.socket
  fi
  if is FSTRIM && have fstrim.timer; then
    keep "$STAMP"; systemctl enable fstrim.timer; systemctl start fstrim.timer
  fi

  systemctl daemon-reload
  systemctl enable $OURS
  systemctl start $OURS
  each_user systemctl --user daemon-reload
  if is DARK_SLEEP || is FREEZE || is GPU_POLL || is VOLUME_KEYS || is HEAT; then
    systemctl --global enable ppp-power-dark.service
    for s in $(sessions); do
      if as_user "$s" systemctl --user is-active --quiet graphical-session.target; then
        as_user "$s" systemctl --user start ppp-power-dark.service || say "ppp-power-dark did not start for user $s"
      fi
    done
  fi
  trap - EXIT
  say "on; some session services change at the next login"
}

# --- off

undo() { # undo [again]: put everything back; "again" keeps the config
  [ -d "$R$V" ] || { say "not installed"; return 0; }
  each_user systemctl --user stop ppp-power-dark.service       # lets the paused programs go on
  for u in $OURS; do systemctl stop "$u" 2>/dev/null || true; done
  if [ -x "$R$L/doze-hook" ]; then "$R$L/doze-hook" off || true; fi

  links | cut -f1 | while IFS= read -r l; do rm -f "$R$l"; done
  while IFS='	' read -r l t; do mkdir -p "$R${l%/*}"; ln -sfn "$t" "$R$l"; done < "$R$V/links"

  find "$R/etc/systemd" -depth -type d -empty | while IFS= read -r d; do
    grep -qxF "$d" "$R$V/unitdirs" || rmdir "$d"
  done

  tac "$R$V/files" | while IFS= read -r f; do
    if [ "$f" = "$CONF" ]; then
      [ "${1:-}" != again ] || continue
      if [ -e "$R$CONF" ] && ! cmp -s "$R$CONF" "$HERE/ppp-power.conf"; then
        say "$CONF was edited and stays; delete it by hand if you do not need it"; continue
      fi
    fi
    if [ "$f" = "$AVAHI" ] && ! cmp -s "$R$f" "$R$V/avahi.ours"; then
      say "$f was edited since; only our line goes back"; sed -i 's/^use-ipv6=no/use-ipv6=yes/' "$R$f"; continue
    fi
    if [ -e "$R$V/old$f" ]; then cp -a "$R$V/old$f" "$R$f"; else rm -f "$R$f"; fi
  done
  tac "$R$V/dirs" | while IFS= read -r d; do rmdir "$R$d" 2>/dev/null || true; done

  systemctl daemon-reload
  each_user systemctl --user daemon-reload
  for u in $UNITS; do
    have "$u" || continue
    if grep -qxF "$u" "$R$V/active"; then systemctl start "$u"; else systemctl stop "$u" 2>/dev/null || true; fi
  done || true
  if grep -qxF "$AVAHI" "$R$V/files"; then systemctl try-restart avahi-daemon.service || true; fi
  rm -rf "$R$V.gone"; mv "$R$V" "$R$V.gone"; rm -rf "$R$V.gone"   # V is never empty
}

# --- status

show() { printf '  %-24s %s\n' "$1" "$2"; }
val() { cat "$R$1" 2>/dev/null || echo "-"; }
status() {
  if [ -d "$R$V" ]; then say "installed"; else say "not installed"; fi
  for u in $OURS; do show "$u" "$(systemctl is-active "$u" 2>/dev/null || true)"; done
  for s in $(sessions); do
    show "dark, user $s" "$(as_user "$s" systemctl --user is-active ppp-power-dark.service 2>/dev/null || true)"
  done
  g=/sys/class/devfreq/ff9a0000.gpu; c=/sys/devices/system/cpu/cpufreq
  show "big CPU limit, kHz" "$(val $c/policy4/scaling_max_freq)"
  show "GPU limit, Hz" "$(val $g/max_freq)"
  show "GPU load interval, ms" "$(val $g/polling_interval)"
  show "governor" "$(val $c/policy0/scaling_governor) $(val $c/policy4/scaling_governor)"
  show "eMMC tail, ms" "$(val /sys/bus/platform/devices/fe330000.mmc/power/autosuspend_delay_ms)"
  show "min_ttl_ms" "$(val /sys/kernel/mm/lru_gen/min_ttl_ms)"
  show "charger input, uA" "$(val /sys/class/power_supply/rk818-usb/input_current_limit)"
  for i in "$R"/sys/class/input/input*; do
    if [ "$(cat "$i/name" 2>/dev/null)" = adc-keys ]; then show "volume keys stopped" "$(cat "$i/inhibited")"; fi
  done
  if [ -s "$R/run/ppp-power/saved.json" ]; then show "values to put back" "$(cat "$R/run/ppp-power/saved.json")"; fi
  if [ -e "$R/usr/lib/systemd/system-sleep/ppp-doze" ]; then d=on; else d=off; fi
  show "timed wake" "$d (patches: $([ -e "$R/opt/phosh-feel/quiet-wake" ] && echo there || echo missing))"
  for u in $UNITS; do show "$u" "$(systemctl is-enabled "$u" 2>/dev/null || true)"; done
}

case ${1:-} in
on|off) [ "$(id -u)" = 0 ] || { say "run as root" >&2; exit 1; };;
esac
case ${1:-} in
on) on;;
off) undo; say "off";;
status) status;;
*) echo "usage: $0 on|off|status" >&2; exit 2;;
esac
