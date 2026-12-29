#!/usr/bin/env python3
"""Rakit driver MT6789 jadi modul .ko di atas kernel 7.3.
Pakai: modul.py <common> <device_modules> <out-kernel> <dir-kerja>"""
import subprocess, sys, shutil
from pathlib import Path
K, D, O, W = (Path(a).resolve() for a in sys.argv[1:5])

# direktori: {nama_modul: [file .c tanpa akhiran]}
CLK = 'fmeter-mt6789 mt6789-audiosys mt6789-bus mt6789-cam mt6789-disp_dsc mt6789-i2c mt6789-img mt6789-impen mt6789-mfgcfg mt6789-mmsys mt6789-vcodec mt6789'.split()
MODS = {
    'drivers/clk/mediatek': {**{'clk-' + n: ['clk-' + n] for n in CLK},
                             'clkchk-mt6789': ['clkchk-mt6789'], 'clkdbg-mt6789': ['clkdbg-mt6789'],
                             'mtk-pd-chk-mt6789': ['mtk-pd-chk-mt6789'],
                             **{n: [n] for n in ['clk-mtk', 'clk-gate', 'clk-mux', 'clk-pll', 'clk-fmeter',
                                                 'clkchk', 'clkdbg', 'mtk-pd-chk']}},
    'drivers/pinctrl/mediatek': {n: [n] for n in ['pinctrl-mt6789', 'pinctrl-paris', 'pinctrl-mtk-common-v2', 'pinctrl-mtk-common-v2_debug', 'mtk-eint']},
    'drivers/soc/mediatek': {n: [n] for n in ['mtk-scpsys-mt6789', 'mtk-scpsys', 'mtk-pmic-wrap']},
    'drivers/watchdog': {'mtk_wdt': ['mtk_wdt']},
    'drivers/tty/serial/8250': {'8250_mtk': ['8250_mtk']},
    'drivers/i2c/busses': {'i2c-mt65xx': ['i2c-mt65xx']},
    'drivers/spi': {'spi-mt65xx': ['spi-mt65xx']},
    'drivers/regulator': {n: [n] for n in ['mt6358-regulator', 'rt5133-regulator']},
    'drivers/mfd': {'mt6397': ['mt6397-core', 'mt6397-irq', 'mt6358-irq']},
    'drivers/iommu': {'mtk_iommu': ['mtk_iommu']},
    'drivers/memory': {'mtk-smi': ['mtk-smi']},
    'drivers/mmc/host': {'mtk-sd': ['mtk-sd'], 'cqhci': ['cqhci-core', 'cqhci-crypto']},
    'drivers/misc/mediatek/iommu': {n: [n] for n in ['iommu-debug', 'mtk-iommu-util']},
    'drivers/misc/mediatek/smi': {'mtk-smi-dbg': ['mtk-smi-dbg']},
    'drivers/misc/mediatek/subpmic': {'extdev_io_class': ['extdev_io_class']},
    'drivers/misc/mediatek/sda': {'irq-dbg': ['irq-dbg']},
    'drivers/rtc': {'rtc-mt6397': ['rtc-mt6397']},
    'drivers/input/keyboard': {n: [n] for n in ['mtk-pmic-keys', 'mtk-kpd']},
    'drivers/ufs': {'ufs-mediatek-mod': ['ufs-mediatek', 'ufs-mediatek-mbrain', 'ufs-mediatek-sysfs', 'ufs-mediatek-mimic']},
    'drivers/usb/mtu3': {'mtu3': 'mtu3_plat mtu3_core mtu3_host mtu3_gadget_ep0 mtu3_gadget mtu3_qmu mtu3_dr mtu3_debugfs mtu3_trace'.split()},
}
KD = 'drivers/pinctrl/mediatek drivers/pinctrl drivers/ufs/core drivers/ufs/host drivers/tty/serial/8250 drivers/mmc/host drivers/iommu drivers/usb/typec drivers/usb/gadget drivers/usb/gadget/function drivers/usb/host kernel'.split()
DD = 'drivers/clk/mediatek drivers/pinctrl/mediatek include drivers/misc/mediatek/include drivers/mmc/host drivers/misc/mediatek/iommu drivers/usb/typec drivers/power/supply drivers/iommu include/soc/mediatek drivers/misc/mediatek/mminfra'.split()
DEFS = ['CONFIG_DEVICE_MODULES_' + n + '_MODULE' for n in ('EINT_MTK', 'MTK_SMI', 'MTK_IOMMU', 'MTK_IOMMU_UTIL')]
DEFS += ['CONFIG_MTK_IOMMU_MISC_MODULE', 'CONFIG_MTK_IOMMU_MISC_DBG_MODULE', 'CONFIG_MTK_IRQ_DBG_MODULE', 'CONFIG_DEVICE_MODULES_USB_MTU3_DUAL_ROLE']

INC = ' '.join([f'-I{D}/include', f'-I{D}/include/uapi',
    '-I$(srctree)/arch/arm64/include', '-I$(objtree)/arch/arm64/include/generated',
    '-I$(srctree)/include', '-I$(objtree)/include',
    '-I$(srctree)/arch/arm64/include/uapi', '-I$(objtree)/arch/arm64/include/generated/uapi',
    '-I$(srctree)/include/uapi', '-I$(objtree)/include/generated/uapi',
    '-include $(srctree)/include/linux/compiler-version.h', '-include $(srctree)/include/linux/kconfig.h'])

shutil.rmtree(W, ignore_errors=True)
top = []
for d, mods in MODS.items():
    name = d.replace('/', '_')
    shutil.copytree(D / d, W / name, ignore=shutil.ignore_patterns('Makefile', 'Kbuild', '*.bazel'))
    flags = [f'-I{D / d}'] + [f'-I{D / x}' for x in DD] + [f'-I{K / x}' for x in KD]
    flags += [f'-D{x}=1' for x in DEFS] + ['-Wno-missing-prototypes']
    lines = ['ccflags-y += ' + ' '.join(flags)]
    for m, objs in mods.items():
        lines.append(f'obj-m += {m}.o')
        if objs != [m]:
            lines.append(f'{m}-y := ' + ' '.join(o + '.o' for o in objs))
    (W / name / 'Kbuild').write_text('\n'.join(lines) + '\n')
    top.append(f'obj-m += {name}/')
(W / 'Kbuild').write_text('\n'.join(top) + '\n')
rc = subprocess.run(['make', '-C', str(K), 'ARCH=arm64', *sys.argv[5:], f'O={O}', f'M={W}',
                         f'LINUXINCLUDE={INC}', 'KBUILD_MODPOST_WARN=1', '-k', '-j4', 'modules']).returncode

# Daftar simbol yang dipakai modul tapi belum disediakan kernel atau modul lain di sini.
import csv, os
have = set()
for f in (O / 'Module.symvers', W / 'Module.symvers'):
    if f.exists():
        have |= {l.split('\t')[1] for l in f.read_text().splitlines()}
nm = os.environ.get('NM', 'llvm-nm')
rows = []
for ko in sorted(W.rglob('*.ko')):
    out = subprocess.run([nm, '-u', str(ko)], capture_output=True, text=True, check=True).stdout
    rows += [(ko.name, l.split()[-1]) for l in out.splitlines() if l.strip() and l.split()[-1] not in have]
with open(W / 'belum_ada.csv', 'w') as f:
    csv.writer(f).writerows([('modul', 'simbol')] + rows)
print(f'{len(list(W.rglob("*.ko")))} modul .ko, {len({s for _, s in rows})} simbol belum ada')
sys.exit(rc)
