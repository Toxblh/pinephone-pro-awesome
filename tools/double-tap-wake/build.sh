#!/bin/bash
# build.sh DIR : as root in ALT p11 aarch64 (kernel-headers-modules-pine, gcc13, dtc). Builds goodix_ts.ko and new.dtb into DIR/out.
# DIR holds goodix.c and goodix.h of ALT's kernel-image-pine 6.18.29-alt1 (the same as megi's orange-pi-6.18), from plain
# Linux 6.18.29 goodix_fwupload.c, scripts/module.lds.S and scripts/module-common.c (ALT's headers lack the last two),
# and orig.dtb, the device tree the phone boots with now.
set -e
S=$(cd "$1"; pwd); H=$(cd "$(dirname "$0")"; pwd); K=/usr/src/linux-6.18.29-pine-alt1; W=$S/out
rm -rf "$W"; mkdir -p "$W/m"; cp "$S"/goodix.c "$S"/goodix.h "$S"/goodix_fwupload.c "$W/m/"; cd "$W/m"
patch -p4 < "$(ls "$H"/../../patches/linux-6.18-pine/0001-*.patch)"
printf 'obj-m += goodix_ts.o\ngoodix_ts-y := goodix.o goodix_fwupload.o\n' > Makefile
[ -s $K/scripts/module.lds ] || gcc-13 -E -P -Ulinux -D__ASSEMBLY__ -nostdinc -I$K/arch/arm64/include -I$K/arch/arm64/include/generated \
	-I$K/include -I$K/include/uapi -I$K/arch/arm64/include/uapi -include $K/include/linux/kconfig.h \
	-x assembler-with-cpp "$S/module.lds.S" -o $K/scripts/module.lds
[ -e $K/scripts/module-common.c ] || cp "$S/module-common.c" $K/scripts/
make -C $K M="$W/m" CC=gcc-13 modules
strip --strip-debug goodix_ts.ko -o "$W/goodix_ts.ko"; modinfo "$W/goodix_ts.ko" | grep vermagic
cd "$W"; cp "$S/orig.dtb" new.dtb
L=/i2c@ff3c0000/pmic@1c/regulators/LDO_REG2
[ "$(fdtget new.dtb $L regulator-name)" = vcc3v0_touch ]
fdtput -d new.dtb $L/regulator-state-mem regulator-off-in-suspend
fdtput -t bx new.dtb $L/regulator-state-mem regulator-on-in-suspend
fdtput -t bx new.dtb /i2c@ff130000/touchscreen@14 wakeup-source
cp "$H/install.sh" "$W/"; ls -l "$W"
