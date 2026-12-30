#!/usr/bin/env python3
"""Susun aturan Kbuild untuk modul X6882 memakai penerjemah Bazel dari ramabondanp.
Pakai: rakit.py <dir module_rules.py> <lab> <out> <daftar-modul>"""
import sys, os
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import module_rules as mr
lab, out = Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
tree = mr.load_tree(lab, 'x6871', 'mt6789', 'mt6789.config')
index, rusak = {}, []
for base in (mr.DEVICE, mr.VENDOR):
    for folder, _, files in os.walk(str(lab / base) + '/'):
        if 'BUILD.bazel' not in files: continue
        pkg = base + folder[len(str(lab / base)):].rstrip('/')
        depth = len(tree.current)
        try:
            found = tree.package(pkg)
        except Exception as e:
            del tree.current[depth:]; tree.packages.pop(pkg, None); rusak.append(f'{pkg}: {e!r}'); continue
        for name, (kind, attrs) in found.items():
            if kind == 'module':
                ko = Path(attrs.get('out') or name + '.ko').stem.replace('-', '_')
                index.setdefault(ko, []).append((pkg, name))
alias = {'clk_chk_mt6789': 'clkchk_mt6789', 'pd_chk_mt6789': 'mtk_pd_chk_mt6789'}
def closure(t):
    seen, todo = set(), [t]
    while todo:
        x = todo.pop()
        if x not in seen:
            seen.add(x); todo += tree.dependencies(x)
    return seen
found, tidak = set(), []
for m in Path(sys.argv[4]).read_text().split():
    m = m.replace('-', '_')
    cands = index.get(alias.get(m, m), [])
    cands = sorted(cands, key=lambda t: (not t[0].startswith(mr.DEVICE), any(c in t[0] for c in ('6895', '6897', '6991')), t))
    for t in cands:
        try:
            found |= closure(t); break
        except Exception as e:
            rusak.append(f'{m}: {e!r}')
    else:
        tidak.append(m)
parts = {p for t in found if tree.rule(t, 'module').get('module_type') == 'main' for p in tree.dependencies(t)}
targets = sorted(found - parts)
# buang target yang aturannya gagal disusun
ok = []
for t in targets:
    try:
        mr.rules(tree, t); ok.append(t)
    except Exception as e:
        rusak.append(f'{t[0]}:{t[1]}: {e!r}')
mr.selected = lambda *_: ok
out.mkdir(parents=True, exist_ok=True)
mr.stage(tree, out, 'x6882', set())
(out / 'tidak_ketemu.txt').write_text('\n'.join(tidak) + '\n')
(out / 'rusak.txt').write_text('\n'.join(rusak) + '\n')
print(len(ok), 'target;', len(tidak), 'modul tidak ketemu;', len(rusak), 'catatan')
