#!/bin/sh
# install.sh on|off|status : as root on the phone. Puts patched phoc, phosh and gsd-power in /opt/phosh-feel and mounts them over
# the system files; packages stay as they are. Works with or without phosh-super.service, goes on top of it.
# Takes effect at the next start of the session (reboot, or restart of the login manager).
# Run "off" before updating phoc, phosh or gnome-settings-daemon: rpm can't replace a file that is mounted over.
set -e; P=/opt/phosh-feel; U=/etc/systemd/system; R=/etc/udev/rules.d/80-phosh-feel-touch.rules; D=$(cd "$(dirname "$0")" && pwd)
BUILT='phoc 0.49.0-alt2
phosh 0.49.0-alt2
gnome-settings-daemon 48.1-alt1
libgtk+3 3.24.51-alt1'
versions() { echo "$BUILT" | while read -r n v; do
  h=$(rpm -q --qf '%{version}-%{release}' "$n") || h=none; [ "$h" = "$v" ] || { echo "built for $n $v, here is $h"; exit 1; }; done; }
active() { systemctl is-active --quiet phosh-feel.service; }
case "$1" in
on)
  versions; [ "$(uname -m)" = aarch64 ] || { echo "built for aarch64"; exit 1; }
  active && { echo "already on, run off first"; exit 1; }
  rm -rf $P; mkdir -p $P; cp "$D/phosh" "$D/phoc" "$D/gsd-power" $P/; cp -r "$D/schemas" $P/; cp "$D/install.sh" $P/
  : > $P/quiet-wake                       # tells ppp-power that phosh and gsd-power keep the screen dark on timed wakes
  chown -R root:root $P
  chmod 755 $P $P/schemas $P/install.sh; chmod 644 $P/schemas/*
  for f in /usr/libexec/phosh /usr/bin/phoc /usr/libexec/gsd-power; do n=$P/${f##*/}
    chmod 755 $n; if ldd -r $n 2>&1 | grep -E 'not found|undefined symbol'; then echo "$n does not fit this system"; rm -rf $P; exit 1; fi
    chown --reference=$f $n; chmod --reference=$f $n; C=$(getcap $f | sed 's/^[^ ]* *=* *//'); [ -z "$C" ] || setcap "$C" $n; done
  $P/phoc --version && $P/phosh --version || { echo "the programs don't start here"; rm -rf $P; exit 1; }
  # Not at all when a package got updated. And not after three starts in a row without a session that lasted: nobody should be
  # locked out by a compositor that crashes. phosh-feel-ok.service resets the count, "off" and "on" do so too.
  cat > $P/check <<I
#!/bin/sh
$P/install.sh versions || exit 1
n=\$(cat $P/starts 2>/dev/null || echo 0); [ "\$n" -lt 3 ] || { echo "three starts without a lasting session, staying off"; exit 1; }
echo \$((n + 1)) > $P/starts
I
  cat > $P/ok <<I
#!/bin/sh
# The session lasts when phosh, which phoc started after the login, is the same process for a minute
while :; do a=\$(pgrep -x -o phosh) && sleep 60 && [ "\$a" = "\$(pgrep -x -o phosh)" ] && { rm -f $P/starts; exit 0; }; sleep 20; done
I
  chmod 755 $P/check $P/ok
  cat > $U/phosh-feel.service <<I
[Unit]
Description=Patched phoc, phosh and gsd-power over the system ones
After=phosh-super.service
PartOf=phosh-super.service
Before=display-manager.service phosh.service greetd.service phrog.service
[Service]
Type=oneshot
RemainAfterExit=yes
ExecCondition=$P/check
ExecStart=/bin/mount --bind $P/phosh /usr/libexec/phosh
ExecStart=/bin/mount --bind $P/gsd-power /usr/libexec/gsd-power
ExecStart=/bin/mount --bind $P/phoc /usr/bin/phoc
ExecStop=-/bin/umount -l /usr/bin/phoc
ExecStop=-/bin/umount -l /usr/libexec/gsd-power
ExecStop=-/bin/umount -l /usr/libexec/phosh
[Install]
WantedBy=multi-user.target
I
  cat > $U/phosh-feel-ok.service <<I
[Unit]
Description=Note that the session with the patched phoc lasts
After=phosh-feel.service
[Service]
ExecStart=$P/ok
[Install]
WantedBy=multi-user.target
I
  # phosh runs as the user and tells the touch controller when to look for the double tap (kernel ppp1 has the switch)
  cat > $R <<'I'
ACTION!="remove", SUBSYSTEM=="i2c", DRIVER=="Goodix-TS", RUN+="/bin/sh -c 'f=/sys$devpath/double_tap_wake; [ ! -e $$f ] || { chgrp video $$f; chmod 664 $$f; }'"
I
  udevadm control --reload; udevadm trigger --action=change --subsystem-match=i2c
  systemctl daemon-reload; systemctl enable --now phosh-feel.service phosh-feel-ok.service
  active || { echo "did not start, see: journalctl -u phosh-feel"; exit 1; }
  echo "on; reboot or restart the login manager";;
off) systemctl disable --now phosh-feel-ok.service phosh-feel.service || true; rm -f $U/phosh-feel.service $U/phosh-feel-ok.service $R; udevadm control --reload; systemctl daemon-reload; rm -rf $P; echo "off; reboot or restart the login manager";;
versions) versions;;
*) active && echo "mounted" || echo "not mounted"; [ ! -f $P/starts ] || echo "starts without a lasting session: $(cat $P/starts)"; versions || true
  for p in $(pgrep -x phoc) $(pgrep -x phosh) $(pgrep -x gsd-power); do i=$(stat -L -c %d:%i /proc/$p/exe); r=packaged; for f in phoc phosh gsd-power; do [ ! -e $P/$f ] || [ "$(stat -c %d:%i $P/$f)" != "$i" ] || r=patched; done; echo "$(cat /proc/$p/comm) $p: $r"; done;;
esac
