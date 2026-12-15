#!/usr/bin/env python3
"""
nav2_profile.py - SIM ONLY: run the real stack with changed nav2_params.yaml values, without
touching ~/ros2_ws and without colcon build.

How: builds a tiny ament prefix (~/.usv_sim_overlay/<name>) that contains package `usv_bringup`
made of symlinks to the installed package, except config/nav2_params.yaml, which is the installed
file with the profile overrides merged in. start_usv_sim.sh puts that prefix FIRST in
AMENT_PREFIX_PATH for its own processes only, so get_package_share_directory('usv_bringup')
(nav2.launch.py and gnc.launch.py) returns the overlay. Nothing else changes; delete the folder to
undo.

  python3 nav2_profile.py costmap_v2[,lookahead_2] [--root ~/.usv_sim_overlay]
  -> prints the prefix path on stdout (last line)

Profiles: overlay/nav2_profiles/<name>.yaml, nested exactly like nav2_params.yaml; merged in order.
A top-level `_map: {resolution: 0.5}` key replaces maps/empty_map.yaml (the free-space map that sets
the GLOBAL costmap resolution through static_layer) by a generated one with the same extent and origin.
"""
import argparse
import os
import shutil
import sys

import yaml
from ament_index_python.packages import get_package_prefix

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = "usv_bringup"


def merge(base, over, path=""):
    for k, v in over.items():
        if k == "_doc":
            continue
        if isinstance(v, dict):
            if k not in base or not isinstance(base[k], dict):
                raise SystemExit(f"profile key '{path}{k}' not in nav2_params.yaml (typo?)")
            merge(base[k], v, f"{path}{k}.")
        else:
            if k not in base:
                print(f"NOTE: new parameter {path}{k} = {v}", file=sys.stderr)
            else:
                print(f"  {path}{k}: {base[k]} -> {v}", file=sys.stderr)
            base[k] = v


def read_pgm(path):
    data = open(path, "rb").read()
    tok, i = [], 0
    while len(tok) < 4:                      # magic, width, height, maxval (comments skipped)
        while data[i:i + 1].isspace():
            i += 1
        if data[i:i + 1] == b"#":
            while data[i:i + 1] not in (b"\n", b""):
                i += 1
            continue
        j = i
        while not data[j:j + 1].isspace():
            j += 1
        tok.append(data[i:j].decode())
        i = j
    magic, w, h, mx = tok[0], int(tok[1]), int(tok[2]), int(tok[3])
    if magic == "P5":
        first = data[i + 1]
    elif magic == "P2":
        first = int(data[i:].split()[0])
    else:
        raise SystemExit(f"_map: unsupported image {path} ({magic})")
    return w, h, mx, first


def make_map(orig_share, share, spec):
    src_yaml = os.path.join(orig_share, "maps", "empty_map.yaml")
    m = yaml.safe_load(open(src_yaml))
    img = m["image"] if os.path.isabs(m["image"]) else os.path.join(os.path.dirname(src_yaml), m["image"])
    if not img.endswith(".pgm"):
        raise SystemExit(f"_map: only .pgm maps are supported, got {img}")
    w, h, mx, val = read_pgm(img)
    res0, res = float(m["resolution"]), float(spec["resolution"])
    nw, nh = int(round(w * res0 / res)), int(round(h * res0 / res))
    d = os.path.join(share, "maps")
    for f in os.listdir(d):                  # drop the symlinked map files
        if f.startswith("empty_map"):
            os.remove(os.path.join(d, f))
    with open(os.path.join(d, "empty_map.pgm"), "wb") as f:
        f.write(f"P5\n{nw} {nh}\n{mx}\n".encode())
        f.write(bytes([val]) * (nw * nh))
    m["image"] = "empty_map.pgm"
    m["resolution"] = res
    with open(os.path.join(d, "empty_map.yaml"), "w") as f:
        yaml.safe_dump(m, f, sort_keys=False)
    print(f"  _map: {w}x{h} @ {res0} m -> {nw}x{nh} @ {res} m, origin {m['origin']}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profiles")
    ap.add_argument("--root", default=os.path.expanduser("~/.usv_sim_overlay"))
    a = ap.parse_args()
    names = [p for p in a.profiles.split(",") if p]
    orig_prefix = get_package_prefix(PKG)
    if orig_prefix.startswith(a.root):
        raise SystemExit("AMENT_PREFIX_PATH already contains the overlay; open a fresh shell")
    orig_share = os.path.join(orig_prefix, "share", PKG)
    params = yaml.safe_load(open(os.path.join(orig_share, "config", "nav2_params.yaml")))
    map_spec = None
    for n in names:
        f = os.path.join(HERE, "nav2_profiles", n + ".yaml")
        if not os.path.exists(f):
            raise SystemExit(f"no profile {f}")
        print(f"[nav2_profile] {n}:", file=sys.stderr)
        prof = yaml.safe_load(open(f)) or {}
        map_spec = prof.pop("_map", map_spec)
        merge(params, prof)

    pre = os.path.join(a.root, "_".join(names))
    shutil.rmtree(pre, ignore_errors=True)
    idx = os.path.join(pre, "share", "ament_index", "resource_index", "packages")
    os.makedirs(idx)
    open(os.path.join(idx, PKG), "w").close()
    share = os.path.join(pre, "share", PKG)
    # Ağaç gerçek klasörlerle kopyalanır, dosyalar sembolik bağ: `ros2 launch` dosyayı os.walk ile arar
    # ve sembolik bağlı KLASÖRLERE girmez (ilk sürümde 'nav2.launch.py was not found').
    def mirror(src, dst, replace=None):
        for root, _dirs, files in os.walk(src, followlinks=True):
            rel = os.path.relpath(root, src)
            d = os.path.join(dst, rel) if rel != "." else dst
            os.makedirs(d, exist_ok=True)
            for f in files:
                tgt = os.path.join(d, f)
                if replace and os.path.join(rel, f) == replace:
                    continue
                os.symlink(os.path.realpath(os.path.join(root, f)), tgt)
    mirror(orig_share, share, replace=os.path.join("config", "nav2_params.yaml"))
    with open(os.path.join(share, "config", "nav2_params.yaml"), "w") as f:
        f.write(f"# GENERATED by usv_sim nav2_profile.py, profiles: {','.join(names)}\n"
                f"# base: {orig_share}/config/nav2_params.yaml\n")
        yaml.safe_dump(params, f, sort_keys=False)
    if map_spec:
        make_map(orig_share, share, map_spec)
    src_lib = os.path.join(orig_prefix, "lib", PKG)
    if os.path.exists(src_lib):
        mirror(src_lib, os.path.join(pre, "lib", PKG))
    print(pre)


if __name__ == "__main__":
    main()
