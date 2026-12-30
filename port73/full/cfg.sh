# pakai: cfg.sh <common> <dev> <out>
set -e
C=$(realpath $1); D=$(realpath $2); mkdir -p $3; O=$(realpath $3)
export KCONFIG_EXT_PREFIX=$D/
cat $C/arch/arm64/configs/gki_defconfig $D/arch/arm64/configs/mgk_64_k73_defconfig > $O/.config
cat >> $O/.config <<F
# CONFIG_LTO_CLANG_FULL is not set
# CONFIG_LTO_CLANG_THIN is not set
CONFIG_LTO_NONE=y
# CONFIG_DEBUG_INFO_BTF is not set
# CONFIG_TRIM_UNUSED_KSYMS is not set
# CONFIG_RUST is not set
# CONFIG_MODULE_SIG_PROTECT is not set
F
sed -i -E '/MT6789|MT6366|MT6358/!s/^(CONFIG_[A-Z0-9_]*(MT|ISP)(68[0-9]{2}|69[0-9]{2}|67[0-9]{2}|81[0-9]{2})[A-Z0-9_]*)=[ym]$/# \1 is not set/' $O/.config
printf 'CONFIG_MTK_GPU_MT6789_SUPPORT=y\nCONFIG_MTK_CM_MGR_MT6789=m\n' >> $O/.config
sed -i 's/^CONFIG_DEVICE_MODULES_ARM_SMMU_V3=.*/# CONFIG_DEVICE_MODULES_ARM_SMMU_V3 is not set/' $O/.config
echo CONFIG_TC_CLASS_SUPPORT=y >> $O/.config
make -C $C O=$O ARCH=arm64 LLVM=${LLVMV:-1} olddefconfig >/dev/null
