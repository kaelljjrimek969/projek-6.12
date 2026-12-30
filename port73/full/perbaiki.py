#!/usr/bin/env python3
"""Sesuaikan driver MediaTek dengan API kernel 7.3. Pakai: perbaiki.py <device_modules>"""
import re, sys
from pathlib import Path
D = Path(sys.argv[1])

# strncpy sudah dihapus dari kernel; sediakan versi lokal dengan perilaku yang sama
COMPAT = '''
static __maybe_unused char *x6882_strncpy(char *d, const char *s, size_t n)
{
\tsize_t i;
\tfor (i = 0; i < n && s[i]; i++)
\t\td[i] = s[i];
\tfor (; i < n; i++)
\t\td[i] = '\\0';
\treturn d;
}
#define strncpy x6882_strncpy
'''

def edit(path, fn):
    p = D / path
    old = p.read_text(errors='surrogateescape')
    new = fn(old)
    if new == old:
        sys.exit(f'tidak berubah: {path}')
    p.write_text(new, errors='surrogateescape')

def after_includes(text, add):
    m = list(re.finditer(r'^#include [^\n]*\n', text, re.M))
    # sisipkan setelah include terakhir yang tidak berada di dalam blok #if
    for x in reversed(m):
        head = text[:x.start()]
        if len(re.findall(r'^#\s*if', head, re.M)) == len(re.findall(r'^#\s*endif', head, re.M)):
            return text[:x.end()] + add + text[x.end():]
    sys.exit('tidak ada include')

for f in '''drivers/misc/mediatek/cameraisp/dip/isp_6s/camera_dip.c
drivers/misc/mediatek/cameraisp/src/isp_6s/camera_isp.c
drivers/misc/mediatek/camera_mem/camera_mem.c
drivers/thermal/mediatek/charger_cooling.c
drivers/memory/mediatek/mtk-emi-mpu.c
drivers/memory/mediatek/emi-isu.c
drivers/media/platform/mtk-vcu/mtk_vcu.c
drivers/misc/mediatek/pidmap/pidmap.c
drivers/misc/mediatek/connectivity/common/stp_chrdev_bt.c'''.split():
    hits = [D / f] if (D / f).exists() else list(D.rglob(Path(f).name))
    for h in hits:
        t = h.read_text(errors='surrogateescape')
        if 'strncpy' in t:
            h.write_text(after_includes(t, COMPAT), errors='surrogateescape')

# syscore_ops sekarang menerima void *data dan didaftarkan lewat struct syscore
def syscore(text):
    for name, body in re.findall(r'struct syscore_ops (\w+) = \{(.*?)\};', text, re.S):
        for field, fn in re.findall(r'\.(suspend|resume|shutdown)\s*=\s*(\w+)', body):
            ret = 'int' if field == 'suspend' else 'void'
            text, n = re.subn(rf'(\b{ret}\s+{fn}\s*)\(\s*(?:void)?\s*\)', r'\1(void *data)', text)
            if not n:
                sys.exit(f'fungsi {fn} tidak ketemu')
        text = re.sub(rf'(struct syscore_ops {name} = \{{.*?\}};)',
                      rf'\1\n\nstatic struct syscore {name}_core = {{\n\t.ops = &{name},\n}};', text, flags=re.S)
        text = re.sub(rf'register_syscore_ops\(&{name}\)', f'register_syscore(&{name}_core)', text)
        text = re.sub(rf'unregister_syscore_ops\(&{name}\)', f'unregister_syscore(&{name}_core)', text)
    return text
err = Path(sys.argv[0]).parent
for f in ('mt635x-auxadc.c', 'lpm_dbg_logger.c', 'lpm_module.c'):
    for h in D.rglob(f):
        if 'register_syscore_ops' in h.read_text(errors='ignore'):
            edit(h.relative_to(D), syscore)

edit('drivers/power/supply/sgm41516d.c',
     lambda t: re.sub(r'(\w+)\.of_node = ([^;]+);', r'\1.fwnode = of_fwnode_handle(\2);', t))
for h in D.rglob('tcpc_rt1711h.c'):
    edit(h.relative_to(D), lambda t: after_includes(t, '#include <linux/gpio.h>\n'))

# API ASoC
for h in (D / 'sound/soc').rglob('*.c'):
    t = h.read_text(errors='surrogateescape')
    n = (t.replace('snd_soc_kcontrol_component(', 'snd_kcontrol_chip(')
          .replace('snd_soc_component_get_dapm(', 'snd_soc_component_to_dapm(')
          .replace('SND_SOC_DAIFMT_CBS_CFS', 'SND_SOC_DAIFMT_CBC_CFC')
          .replace('SND_SOC_DAIFMT_CBM_CFM', 'SND_SOC_DAIFMT_CBP_CFP'))
    if n != t:
        h.write_text(n, errors='surrogateescape')
edit('sound/soc/mediatek/mt6789/mt6789-mt6366.c', lambda t:
     re.sub(r'^[ \t]*\.dpcm_(playback|capture) = 1,\n', '', t, flags=re.M)
       .replace('dapm = &rtd->card->dapm;', 'dapm = snd_soc_card_to_dapm(rtd->card);')
       .replace('card = dapm->card;', 'card = snd_soc_dapm_to_card(dapm);')
       .replace('dapm->component', 'snd_soc_dapm_to_component(dapm)')
       .replace('dapm = w->dapm;', 'dapm = w->dapm;'))
edit('sound/soc/mediatek/mt6789/mt6789-afe-pcm.c', lambda t:
     t.replace('.pcm_construct', '.pcm_new').replace('.pcm_destruct', '.pcm_free'))
for h in D.rglob('tcpc_rt1711h.c'):
    edit(h.relative_to(D), lambda t: re.sub(r'devm_gpio_request\(([^,]+),\s*([^,]+),', r'devm_gpio_request_one(\1, \2, GPIOF_IN,', t))
# simbol IIO berada di namespace IIO_CONSUMER; modul harus mengimpornya
for h in D.rglob('*.c'):
    t = h.read_text(errors='surrogateescape')
    if re.search(r'\b(devm_)?iio_(channel_get|channel_release|read_channel_\w+)\(', t) \
            and 'IIO_CONSUMER' not in t:
        h.write_text(t + '\nMODULE_IMPORT_NS("IIO_CONSUMER");\n', errors='surrogateescape')
if len(sys.argv) > 2:
    for h in Path(sys.argv[2]).glob('connectivity/bt/mt66xx/wmt/*.c'):
        t = h.read_text(errors='surrogateescape')
        if 'strncpy(' in t and 'x6882_strncpy' not in t:
            h.write_text(after_includes(t, COMPAT), errors='surrogateescape')
print('perbaikan diterapkan')
