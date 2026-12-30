#!/usr/bin/env python3
"""Keluarkan target yang gagal compile dari out/rules/Kbuild supaya sisanya bisa ditautkan.
Pakai: buang.py <out> <log>"""
import re, sys
from pathlib import Path
out, log = Path(sys.argv[1]), Path(sys.argv[2]).read_text(errors='ignore')
kb = out / 'rules/Kbuild'
bad = set()
for m in re.finditer(r'\*\*\* \[[^\]]*Makefile\.build:\d+: ([^\]:]+)\] (?:Error|Terminated)', log):
    bad.add(m[1].split('/out/obj/')[-1].split('/')[0])
for m in re.finditer(r"No rule to make target '([^']+)'", log):
    bad.add(m[1].split('/out/obj/')[-1].split('/out/src/')[-1].split('/')[0])
lines = kb.read_text().splitlines()
keep = [l for l in lines if l.split('+= ')[1].split('/')[0] not in bad]
kb.write_text('\n'.join(keep) + '\n')
gone = sorted({l.split('+= ')[1].split('/')[0] for l in lines} - {l.split('+= ')[1].split('/')[0] for l in keep})
with open(out / 'gagal.txt', 'a') as f: f.write(''.join(g + '\n' for g in gone))
print('dibuang:', len(gone), ' '.join(gone))
