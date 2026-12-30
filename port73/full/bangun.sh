#!/usr/bin/env bash
# Bangun semua modul X6882 untuk kernel 7.3.
# Pakai: bangun.sh <common> <device_modules> <vendor_modules> <manifest> <Module.symvers-inti> <dir-kerja>
set -uo pipefail
H=$(cd "$(dirname "$0")" && pwd)
C=$(realpath "$1"); DS=$(realpath "$2"); V=$(realpath "$3"); M=$(realpath "$4"); SYM=$(realpath -m "$5")
mkdir -p "$6"; W=$(realpath "$6"); L=${LLVMV:-1}; J=${J:-4}
rm -rf "$W/dev" "$W/lab" "$W/out" "$W/mgk"
cp -a "$DS" "$W/dev"; rm -rf "$W/dev/.git"
sed -i '/soc\/Kconfig.mt6895/d; /devices\/Kconfig.x6871/d' "$W/dev/Kconfig.ext"
python3 -I "$H/perbaiki.py" "$W/dev" "$V" || exit 1
mkdir -p "$W/lab/vendor/mediatek"
ln -s "$C" "$W/lab/common"; ln -s "$W/dev" "$W/lab/kernel_device_modules-7.3"
ln -s "$V" "$W/lab/vendor/mediatek/kernel_modules"
LLVMV=$L bash "$H/cfg.sh" "$C" "$W/dev" "$W/mgk" > "$W/config.log" 2>&1 || { tail "$W/config.log"; exit 1; }
export KCONFIG_EXT_PREFIX=$W/dev/
make -C "$C" O="$W/mgk" ARCH=arm64 LLVM=$L -j"$J" modules_prepare > "$W/prepare.log" 2>&1 || { tail -30 "$W/prepare.log"; exit 1; }
[[ -f $SYM ]] && cp "$SYM" "$W/mgk/Module.symvers"
python3 -c 'import sys,runpy; sys.path.pop(0); sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0], run_name="__main__")' \
    "$H/rakit.py" "$M/profiles/7.3/tools/build" "$W/lab" "$W/out" "$H/lsmod.names" || exit 1
for putaran in 1 2 3 4 5; do
    make -C "$C" O="$W/mgk" ARCH=arm64 LLVM=$L -j"$J" -k M="$W/out/src" MO="$W/out/obj" \
        "kbuild-file=$W/out/rules/\$(obj)/Kbuild" \
        KCFLAGS="-D__ANDROID_COMMON_KERNEL__ -Wno-error -Wno-missing-prototypes" \
        KBUILD_MODPOST_WARN=1 modules > "$W/build$putaran.log" 2>&1
    rc=$?
    echo "putaran $putaran: rc=$rc, $(find "$W/out" -name '*.ko' | wc -l) modul"
    [[ $rc == 0 ]] && break
    python3 -I "$H/buang.py" "$W/out" "$W/build$putaran.log"
done
NM=${NM:-llvm-nm} python3 -I "$H/kurang.py" "$W/out" "$SYM" > "$W/belum_ada.csv"
[[ $(find "$W/out" -name '*.ko' | wc -l) -gt 0 ]]
