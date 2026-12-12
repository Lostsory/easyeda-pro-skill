#!/usr/bin/env python3
"""
sch_audit.py — Offline geometric netlist extractor, wire-collision detector,
and cross-schematic consistency auditor for EasyEDA Pro (.esch2) sheets.

Zero dependencies (Python 3.8+ standard library).

Usage:
  # Audit a single sheet or a multi-page schematic folder:
  python3 scripts/sch_audit.py path/to/A3总览.esch2
  python3 scripts/sch_audit.py path/to/sch/Schematic1/

  # Compare an overview sheet against a multi-page production schematic:
  python3 scripts/sch_audit.py path/to/A3总览.esch2 --compare path/to/sch/Schematic1/
"""
import argparse
import json
import math
import os
import sys
from collections import defaultdict


def load_esch2(path):
    docs = []
    cur = None
    with open(path, "r", encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            parts = raw.split("||")
            head = json.loads(parts[0])
            body_str = parts[1].rstrip("|") if len(parts) > 1 else ""
            body = json.loads(body_str) if body_str else None
            if head["type"] == "DOCHEAD":
                if cur:
                    docs.append(cur)
                cur = {"lineno": lineno, "head": body, "records": {}}
            else:
                # Apply eventual consistency: higher ticket wins; empty body = deleted
                rid = head.get("id") or f"__noid_{lineno}"
                ticket = head.get("ticket", 0) or 0
                prev = cur["records"].get(rid)
                if prev is None or ticket >= prev[1]:
                    cur["records"][rid] = (lineno, ticket, head, body)
    if cur:
        docs.append(cur)
    return docs


def collect_esch_files(target):
    if os.path.isfile(target):
        return [target]
    out = []
    for root, _, files in sorted(os.walk(target)):
        for fn in sorted(files):
            if fn.endswith(".esch2"):
                out.append(os.path.join(root, fn))
    return out


def transform_point(px, py, cx, cy, rotation, is_mirror):
    x, y = px, py
    if is_mirror:
        x = -x
    rad = math.radians(rotation or 0)
    cos_a = round(math.cos(rad), 6)
    sin_a = round(math.sin(rad), 6)
    rx = x * cos_a - y * sin_a
    ry = x * sin_a + y * cos_a
    return round(cx + rx, 4), round(cy + ry, 4)


def point_on_seg(px, py, x1, y1, x2, y2, eps=1e-3):
    dx, dy = x2 - x1, y2 - y1
    dpx, dpy = px - x1, py - y1
    if abs(dx * dpy - dy * dpx) > eps * max(1.0, math.hypot(dx, dy)):
        return False
    return (min(x1, x2) - eps <= px <= max(x1, x2) + eps) and (
        min(y1, y2) - eps <= py <= max(y1, y2) + eps
    )


def seg_relation(s1, s2):
    x1, y1, x2, y2 = s1
    x3, y3, x4, y4 = s2
    if max(min(x1, x2), min(x3, x4)) > min(max(x1, x2), max(x3, x4)) + 1e-6:
        return None
    if max(min(y1, y2), min(y3, y4)) > min(max(y1, y2), max(y3, y4)) + 1e-6:
        return None
    dx1, dy1 = x2 - x1, y2 - y1
    dx2, dy2 = x4 - x3, y4 - y3
    denom = dx1 * dy2 - dy1 * dx2
    if abs(denom) < 1e-6:
        if abs((x3 - x1) * dy1 - (y3 - y1) * dx1) < 1e-6:
            ox = min(max(x1, x2), max(x3, x4)) - max(min(x1, x2), min(x3, x4))
            oy = min(max(y1, y2), max(y3, y4)) - max(min(y1, y2), min(y3, y4))
            olen = math.hypot(max(0.0, ox), max(0.0, oy))
            return ("COLLINEAR", olen)
        return None
    t = ((x3 - x1) * dy2 - (y3 - y1) * dx2) / denom
    u = ((x3 - x1) * dy1 - (y3 - y1) * dx1) / denom
    if -1e-6 <= t <= 1 + 1e-6 and -1e-6 <= u <= 1 + 1e-6:
        ix, iy = round(x1 + t * dx1, 2), round(y1 + u * dy1, 2)
        e1 = abs(t) < 1e-4 or abs(t - 1) < 1e-4
        e2 = abs(u) < 1e-4 or abs(u - 1) < 1e-4
        if e1 and e2:
            return ("ENDPOINT", (ix, iy))
        if e1 or e2:
            return ("T_JUNCTION", (ix, iy))
        return ("CROSS", (ix, iy))
    return None


def analyze_target(target):
    files = collect_esch_files(target)
    symbols = {}
    devices = {}
    pages = []

    for fp in files:
        for doc in load_esch2(fp):
            dtype = doc["head"].get("docType")
            duuid = doc["head"].get("uuid")
            active_recs = [
                (ln, h, b)
                for (ln, _, h, b) in sorted(doc["records"].values(), key=lambda x: x[0])
                if b is not None
            ]
            if dtype == "SYMBOL":
                parts = {}
                pins_by_id = {}
                pin_attrs = defaultdict(dict)
                for _, h, b in active_recs:
                    rt, rid = h["type"], h.get("id")
                    if rt == "PART":
                        parts[rid] = {"id": rid, "bbox": b.get("BBOX"), "pins": []}
                    elif rt == "PIN":
                        pid = b.get("partId")
                        p = {"id": rid, **b}
                        pins_by_id[rid] = p
                        if pid in parts:
                            parts[pid]["pins"].append(p)
                    elif rt == "ATTR" and b.get("parentId"):
                        pin_attrs[b["parentId"]][b.get("key")] = b.get("value")
                for pid, pinfo in parts.items():
                    for p in pinfo["pins"]:
                        p["attrs"] = pin_attrs.get(p["id"], {})
                    symbols[pid] = {"uuid": duuid, "part": pinfo}
            elif dtype == "DEVICE":
                for _, h, b in active_recs:
                    if h["type"] == "META":
                        devices[duuid] = b
            elif dtype == "SCH_PAGE":
                pages.append((os.path.basename(fp), active_recs))

    components = {}
    net_to_pins = defaultdict(set)
    issues = []

    for fname, recs in pages:
        comps = {}
        comp_attrs = defaultdict(dict)
        no_connect = set()
        wires = {}
        wlines = defaultdict(list)
        wattrs = defaultdict(list)

        for ln, h, b in recs:
            rt, rid = h["type"], h.get("id")
            if rt == "COMPONENT":
                comps[rid] = (ln, b)
            elif rt == "WIRE":
                wires[rid] = (ln, b)
            elif rt == "LINE" and b.get("lineGroup"):
                wlines[b["lineGroup"]].append((ln, b))
            elif rt == "ATTR":
                parent = b.get("parentId", "")
                if b.get("key") == "NO_CONNECT" and b.get("value") == "yes":
                    no_connect.add(parent)
                elif parent in comps:
                    comp_attrs[parent][b.get("key")] = b.get("value")
                else:
                    wattrs[parent].append(b)

        segs = []
        for wid in wires:
            nets = [a.get("value") for a in wattrs[wid] if a.get("key") == "NET"]
            net = nets[0] if nets else f"__UNNAMED_{wid}"
            for lln, l in wlines[wid]:
                s = (
                    round(l["startX"], 4),
                    round(l["startY"], 4),
                    round(l["endX"], 4),
                    round(l["endY"], 4),
                )
                segs.append((s, wid, net, lln))

        # 1. Check wire-to-wire collisions & near-misses across different nets
        for i in range(len(segs)):
            s1, w1, n1, ln1 = segs[i]
            for j in range(i + 1, len(segs)):
                s2, w2, n2, ln2 = segs[j]
                if n1 == n2:
                    continue
                rel = seg_relation(s1, s2)
                if rel and rel[0] in ("COLLINEAR", "T_JUNCTION", "ENDPOINT"):
                    issues.append(
                        f"[ERROR][{fname}:L{ln1}/L{ln2}] Conflicting nets touching ({rel[0]} {rel[1]}): "
                        f"'{n1}' ({w1} {s1}) <-> '{n2}' ({w2} {s2})"
                    )
                else:
                    for p1 in ((s1[0], s1[1]), (s1[2], s1[3])):
                        for p2 in ((s2[0], s2[1]), (s2[2], s2[3])):
                            d = math.hypot(p1[0] - p2[0], p1[1] - p2[1])
                            if 0 < d < 10:
                                issues.append(
                                    f"[WARN][{fname}:L{ln1}/L{ln2}] Near-miss endpoints (dist={d:.1f} < 10): "
                                    f"'{n1}' at {p1} vs '{n2}' at {p2}"
                                )

        # 2. Extract components & pin connections
        for cid, (cln, c) in comps.items():
            attrs = comp_attrs[cid]
            des = attrs.get("Designator")
            if not des:
                continue
            dev_attr = attrs.get("Device")
            dev_uuid = dev_attr
            if not dev_uuid:
                dn = c.get("attrs", {}).get("DeviceName")
                if dn:
                    try:
                        dev_uuid = json.loads(dn).get("uuid")
                    except (ValueError, TypeError, AttributeError):
                        dev_uuid = None
            if not dev_attr:
                issues.append(
                    f"[INFO][{fname}:L{cln}] {des} has empty page-level ATTR['Device'] (DeviceName uuid={dev_uuid})"
                )

            dev_meta = devices.get(dev_uuid, {}).get("attributes", {})
            sym = symbols.get(c.get("partId"))
            pin_map = {}
            if sym:
                for p in sym["part"]["pins"]:
                    pnum = str(p["attrs"].get("Pin Number", ""))
                    pname = str(p["attrs"].get("Pin Name", ""))
                    wx, wy = transform_point(
                        p["x"], p["y"], c["x"], c["y"], c.get("rotation", 0), c.get("isMirror", False)
                    )
                    matched = set()
                    for s, _, net, _ in segs:
                        if point_on_seg(wx, wy, *s):
                            matched.add(net)
                    is_nc = f"{cid}-{p['id']}" in no_connect
                    if len(matched) > 1:
                        issues.append(
                            f"[ERROR][{fname}:L{cln}] Pin {des}.{pnum}({pname}) shorted to multiple nets: {sorted(matched)}"
                        )
                    if matched and is_nc:
                        issues.append(
                            f"[ERROR][{fname}:L{cln}] Pin {des}.{pnum}({pname}) marked NO_CONNECT but wired to {sorted(matched)}"
                        )
                    if not matched and not is_nc:
                        issues.append(
                            f"[WARN][{fname}:L{cln}] Pin {des}.{pnum}({pname}) is floating without NO_CONNECT flag"
                        )
                    net_val = min(matched) if matched else ("NC" if is_nc else "FLOAT")
                    pin_map[pnum] = (pname, net_val)
                    if matched:
                        net_to_pins[net_val].add(f"{des}.{pnum}")

            components[des] = {
                "file": fname,
                "device_uuid": dev_uuid,
                "mpn": attrs.get("Manufacturer Part") or dev_meta.get("Manufacturer Part", ""),
                "lcsc": attrs.get("Supplier Part") or dev_meta.get("Supplier Part", ""),
                "pins": pin_map,
            }

    for net, pins in sorted(net_to_pins.items()):
        if len(pins) < 2:
            issues.append(f"[WARN] Single-pin dead net '{net}': {sorted(pins)}")

    return components, net_to_pins, issues


def main():
    ap = argparse.ArgumentParser(description="Audit EasyEDA Pro .esch2 schematics.")
    ap.add_argument("target", help="Path to an .esch2 file or schematic folder")
    ap.add_argument("--compare", help="Optional second .esch2 file or folder to diff against")
    ap.add_argument("--show-netlist", action="store_true", help="Print full extracted netlist")
    args = ap.parse_args()

    comps, nets, issues = analyze_target(args.target)
    print(f"=== Target: {args.target} ({len(comps)} components, {len(nets)} active nets) ===")
    if args.show_netlist:
        for n in sorted(nets):
            print(f"  {n:<18}: {', '.join(sorted(nets[n]))}")

    non_info = [x for x in issues if not x.startswith("[INFO]")]
    info_cnt = len(issues) - len(non_info)
    for item in non_info:
        print(" ", item)
    if info_cnt:
        print(f"  [INFO] {info_cnt} components have empty page-level ATTR['Device'] (summary-only sheet pattern).")
    if not non_info:
        print("  No geometric collisions, floating pins, or dead nets found.")

    exit_code = 1 if any(x.startswith("[ERROR]") for x in issues) else 0

    if args.compare:
        c2, n2, iss2 = analyze_target(args.compare)
        print(f"\n=== Compare Target: {args.compare} ({len(c2)} components, {len(n2)} active nets) ===")
        for item in [x for x in iss2 if not x.startswith("[INFO]")]:
            print(" ", item)
        if any(x.startswith("[ERROR]") for x in iss2):
            exit_code = 1

        s1, s2 = set(comps.keys()), set(c2.keys())
        if s1 != s2:
            print(f"  [DIFF ERROR] Component mismatch! Only in first: {sorted(s1-s2)}, Only in second: {sorted(s2-s1)}")
            exit_code = 1
        diffs = 0
        for des in sorted(s1 & s2):
            if comps[des]["device_uuid"] != c2[des]["device_uuid"]:
                print(f"  [DIFF ERROR] {des} Device UUID: {comps[des]['device_uuid']} vs {c2[des]['device_uuid']}")
                diffs += 1
            if comps[des]["pins"] != c2[des]["pins"]:
                for pnum in sorted(set(comps[des]["pins"]) | set(c2[des]["pins"])):
                    if comps[des]["pins"].get(pnum) != c2[des]["pins"].get(pnum):
                        print(f"  [DIFF ERROR] {des}.{pnum}: {comps[des]['pins'].get(pnum)} vs {c2[des]['pins'].get(pnum)}")
                        diffs += 1
        if diffs == 0 and s1 == s2:
            print("  [OK] 100% component, device UUID, and pin-net parity between both schematics.")
        else:
            exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
