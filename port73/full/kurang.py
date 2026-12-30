#!/usr/bin/env python3
"""Simbol yang dipakai modul tapi tidak disediakan kernel inti maupun modul lain.
Pakai: kurang.py <dir-ko> <Module.symvers inti> [dir-source-inti]"""
import sys, csv, subprocess, os, re
from pathlib import Path
kos = sorted(Path(sys.argv[1]).rglob('*.ko'))
nm = os.environ.get('NM', 'llvm-nm')
have, need = set(), {}
p = Path(sys.argv[2])
if p.is_file():
    have |= {l.split('\t')[1] for l in p.read_text().splitlines()}
if len(sys.argv) > 3:
    o = subprocess.run(['git', '-C', sys.argv[3], 'grep', '-hoE', r'EXPORT_(TRACEPOINT_|PER_CPU_)?SYMBOL[_A-Z]*\([A-Za-z0-9_]+'], capture_output=True, text=True).stdout
    have |= {l.split('(')[1] for l in o.split()}
    have |= {'__tracepoint_' + x for x in have} | {x for x in ()}
for ko in kos:
    for l in subprocess.run([nm, str(ko)], capture_output=True, text=True, check=True).stdout.splitlines():
        a = l.split()
        if a[-2] == 'U': need.setdefault(a[-1], set()).add(ko.name)
        if a[-1].startswith('__ksymtab_'): have.add(a[-1][10:])
skip = ('_dev_', 'bpf_trace_run', 'param_ops_', 'param_array_ops', '__SCK__tp_func_', '__SCT__tp_func_')
miss = sorted(s for s in need if s not in have and not s.startswith(skip))
w = csv.writer(sys.stdout); w.writerow(('simbol', 'modul'))
for s in miss: w.writerow((s, ' '.join(sorted(need[s])[:5])))
print(f'{len(kos)} modul, {len(miss)} simbol belum ada', file=sys.stderr)
