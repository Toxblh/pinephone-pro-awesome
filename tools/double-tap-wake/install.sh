#!/bin/sh
# On the phone, as root: install.sh on|off   (goodix_ts.ko and new.dtb next to this script)
# Adds a separate boot entry "dt2w" with its own DTB directory and initrd copy; the usual entry and its files stay as they were.
set -e
V=6.18.29-pine-alt1; B=/boot; X=$B/extlinux/extlinux.conf; H=$(cd "$(dirname "$0")" && pwd)
case $1 in
on)
	[ -e $X.before-dt2w ] || cp -p $X $X.before-dt2w
	rm -rf $B/devicetree/dt2w; cp -a $B/devicetree/$V $B/devicetree/dt2w
	cp "$H/new.dtb" $B/devicetree/dt2w/rockchip/rk3399-pinephone-pro.dtb
	T=$(mktemp -d); D=usr/lib/modules/$V/kernel/drivers/input/touchscreen; mkdir -p $T/$D
	xz --check=crc32 -c "$H/goodix_ts.ko" > $T/$D/goodix_ts.ko.xz
	cp $B/initrd-$V.img $B/initrd-dt2w.img.new
	while [ $(($(stat -c %s $B/initrd-dt2w.img.new) % 4)) != 0 ]; do printf '\0' >> $B/initrd-dt2w.img.new; done
	(cd $T; echo $D/goodix_ts.ko.xz | cpio -o -H newc --quiet) >> $B/initrd-dt2w.img.new
	mv $B/initrd-dt2w.img.new $B/initrd-dt2w.img; chmod 600 $B/initrd-dt2w.img; rm -rf $T
	A=$(sed -n '/^label linux$/,/^label [^l]/s/^[[:space:]]*append //p' $X.before-dt2w | head -1)
	{ sed 's/^default .*/default dt2w/' $X.before-dt2w
	  printf '\nlabel dt2w\n\tkernel ../vmlinuz-%s\n\tinitrd ../initrd-dt2w.img\n\tfdtdir ../devicetree/dt2w\n\tappend %s\n' $V "$A"; } > $X.new
	mv $X.new $X; sync; cat $X ;;
off)
	[ ! -e $X.before-dt2w ] || mv $X.before-dt2w $X
	rm -rf $B/devicetree/dt2w $B/initrd-dt2w.img; sync ;;
*) echo "install.sh on|off"; exit 2 ;;
esac
