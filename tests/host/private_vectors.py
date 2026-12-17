#!/usr/bin/env python3
"""Turn a private Flipper pack manifest into test vectors for test_frame.

Usage: private_vectors.py MANIFEST SECRETS_YAML OUT
Reads the remote identity from secrets.yaml (proflame_serial, proflame_ecc_*)
and writes one line per manifest entry. Output goes under private/ and is
never committed; nothing is printed.
"""
import json, re, sys

manifest, secrets, out = sys.argv[1:4]
vals = {}
for line in open(secrets):
    m = re.match(r'\s*(proflame_\w+)\s*:\s*"?([0-9a-fA-Fx]+)"?', line)
    if m:
        vals[m.group(1)] = m.group(2)
ident = " ".join(vals[k] for k in ("proflame_serial", "proflame_ecc_c1", "proflame_ecc_d1",
                                  "proflame_ecc_c2", "proflame_ecc_d2"))
with open(out, "w") as f:
    for e in json.load(open(manifest)):
        s = e["state"]
        payload = re.sub(r"[^0-9a-fA-F]", "", e["payload"])
        f.write(f'{s["power"]} {s["flame"]} {s["fan"]} {s["light"]} {s["aux"]} {s["secondary"]} '
                f'{s["cpi"]} {s["thermostat"]} {ident} {payload}\n')
