#!/usr/bin/env python3
"""Masukkan driver panel X6882 ke tree kernel. Pakai: tambah.py <root_tree>"""
import pathlib, shutil, sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
NAME = "panel-x6882-ft8725-txd-boe-120hz"
OLD = "panel-itel-ft8057s-dpt-ctc-vdo-120hz"
dm = root / "kernel_device_modules-6.12"
panel = dm / "drivers/gpu/drm/panel"

shutil.copy(here / f"{NAME}.c", panel)
shutil.copy(here / "x6882_ft8725_seq.h", panel)

with open(panel / "BUILD.bazel", "a") as f:
    f.write(f'''
define_mgk_ddk_ko(
    name = "{NAME}",
    srcs = ["{NAME}.c", "x6882_ft8725_seq.h"],
    header_deps = [
        "//kernel_device_modules-{{}}/drivers/gpu/drm/mediatek/mediatek_v2:ddk_public_headers".format(kernel_version),
    ],
    ko_deps = [
        "//kernel_device_modules-{{}}/drivers/gpu/drm/mediatek/mediatek_v2:mtk_panel_ext".format(kernel_version),
        "//kernel_device_modules-{{}}/drivers/gpu/drm/mediatek/mediatek_v2/v1:mediatek_drm_v1".format(kernel_version),
    ],
)
''')

# sisipkan baris baru tepat setelah baris milik panel itel
for p in [dm / "kernel/kleaf/mgk_64.bzl", *(root / "rs4/sets" / n for n in
          ("vendor_boot.list", "vendor_boot.load", "vendor_boot.load.recovery"))]:
    lines = p.read_text().splitlines(True)
    i = next((i for i, l in enumerate(lines) if OLD in l), None)
    if i is None:
        sys.exit(f"baris acuan tidak ada di {p}")
    lines.insert(i + 1, lines[i].replace(OLD, NAME).replace("# itel RS4", "# X6882"))
    p.write_text("".join(lines))
    print("ok", p.relative_to(root))
