#!/bin/sh
# On the phone, as root: install.sh on|trial|confirm|off|status
# A kernel of its own next to the stock one: own modules, initrd, DTB directory and boot entry "ppp1".
#   on       copy the files and add the entry; the default entry stays as it is
#   trial    make ppp1 the default for the next boot only: the first thing a booted system does is to put the old default back
#   confirm  make ppp1 the default for good
#   off      remove everything again (run it from the other kernel)
set -e
V=6.18.29-ppp1; OLD=6.18.29-pine-alt1; B=${PPP_BOOT:-/boot}; X=$B/extlinux/extlinux.conf; H=$(cd "$(dirname "$0")" && pwd)
U=/etc/systemd/system/ppp-kernel-trial.service; K=$B/extlinux/default-before-ppp1
setdef() { sed "s/^default .*/default $1/" $X > $X.new; grep -qx "default $1" $X.new; mv $X.new $X; sync; }
def() { sed -n 's/^default //p' $X | head -1; }
case $1 in
on)
	[ $(($(df --output=avail -k / | tail -1))) -gt 500000 ] || { echo "no space"; exit 1; }
	[ -e $K ] || def > $K
	rm -rf /lib/modules/$V; zstd -dc "$H/modules.tar.zst" | tar -C /lib/modules -xf -; chown -R root:root /lib/modules/$V
	depmod -a -F "$H/System.map" $V
	install -m644 "$H/vmlinuz" $B/vmlinuz-$V; install -m644 "$H/System.map" $B/System.map-$V; install -m644 "$H/config" $B/config-$V
	rm -rf $B/devicetree/$V; cp -a $B/devicetree/$OLD $B/devicetree/$V
	install -m644 "$H/rk3399-pinephone-pro.dtb" $B/devicetree/$V/rockchip/rk3399-pinephone-pro.dtb
	make-initrd -k $V
	[ -s $B/initrd-$V.img ]
	if ! grep -qx 'label ppp1' $X; then
		A=$(sed -n "/^label $OLD\$/,/^label [^6]/s/^[[:space:]]*append //p" $X | head -1); [ -n "$A" ]
		cp $X $X.new
		printf '\nlabel ppp1\n\tkernel ../vmlinuz-%s\n\tinitrd ../initrd-%s.img\n\tfdtdir ../devicetree/%s\n\tappend %s\n' $V $V $V "$A" >> $X.new
		mv $X.new $X
	fi
	sync; cat $X; ls -la $B ;;
trial)
	grep -qx 'label ppp1' $X; o=$(cat $K); grep -qx "label $o" $X
	cat > $U <<I
[Unit]
Description=Put the old default kernel back after a trial boot
DefaultDependencies=no
After=systemd-remount-fs.service
Before=sysinit.target
[Service]
Type=oneshot
ExecStart=/bin/sed -i "s/^default .*/default $o/" $X
ExecStart=/bin/sync
[Install]
WantedBy=sysinit.target
I
	systemctl daemon-reload; systemctl enable ppp-kernel-trial.service; setdef ppp1; echo "next boot: $(def), then $o" ;;
confirm)
	[ "$(uname -r)" = $V ]; systemctl disable ppp-kernel-trial.service; rm -f $U; systemctl daemon-reload; setdef ppp1; echo "default: $(def)" ;;
off)
	[ "$(uname -r)" != $V ] || { echo "boot the other kernel first: setting it as default"; setdef "$(cat $K)"; exit 1; }
	systemctl disable ppp-kernel-trial.service 2>/dev/null || true; rm -f $U; systemctl daemon-reload
	[ "$(def)" != ppp1 ] || setdef "$(cat $K)"
	sed '/^label ppp1$/,/^$/d' $X > $X.new; mv $X.new $X
	rm -rf /lib/modules/$V $B/devicetree/$V $B/vmlinuz-$V $B/System.map-$V $B/config-$V $B/initrd-$V.img $K; sync; cat $X ;;
status) echo "running $(uname -r), default $(def)"; systemctl is-enabled ppp-kernel-trial.service 2>/dev/null || true ;;
*) echo "install.sh on|trial|confirm|off|status"; exit 2 ;;
esac
