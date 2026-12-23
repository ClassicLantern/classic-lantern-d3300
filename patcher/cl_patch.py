#!/usr/bin/env python3
"""Classic Lantern firmware patcher (Nikon D3300, firmware 1.02).

Usage:
    python3 cl_patch.py D3300_0102.bin [patch.json] [output.bin]

Takes the OFFICIAL, unmodified D3300_0102.bin that you downloaded from Nikon,
checks that it is exactly that file (size and SHA-256), applies the Classic
Lantern changes and checks that the result is exactly the tested build
(size and SHA-256). If either check fails, nothing is written.

The patch file only contains the new bytes. It contains no Nikon code and no
decryption keys. Python 3, no extra packages needed.
"""
import hashlib, json, os, sys

def main():
    if len(sys.argv) < 2:
        print(__doc__); return 2
    src = sys.argv[1]
    here = os.path.dirname(os.path.abspath(__file__))
    pf = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "d3300_102_loader_v1.json")
    patch = json.load(open(pf))
    if patch.get("format") != "classic-lantern-patch-1":
        print("ERROR: unknown patch format"); return 1
    data = bytearray(open(src, "rb").read())
    if len(data) != patch["input"]["size"] or hashlib.sha256(data).hexdigest() != patch["input"]["sha256"]:
        print("ERROR: this is not the official, unmodified", patch["firmware"], "file.")
        print("       Download it again from Nikon and do not rename or edit it.")
        print("       expected SHA-256", patch["input"]["sha256"])
        print("       got      SHA-256", hashlib.sha256(data).hexdigest())
        return 1
    for c in patch["changes"]:
        b = bytes.fromhex(c["bytes"]); o = c["offset"]
        data[o:o + len(b)] = b
    h = hashlib.sha256(data).hexdigest()
    if len(data) != patch["output"]["size"] or h != patch["output"]["sha256"]:
        print("ERROR: the result does not match the tested build. Nothing written."); return 1
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(src)), "patched", "D3300_0102.bin")
    if os.path.abspath(out) == os.path.abspath(src):
        print("ERROR: refusing to overwrite the official file"); return 1
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, "wb").write(data)
    print("OK:", patch["name"])
    print("written:", out)
    print("SHA-256:", h)
    print("Copy it to the root of the card as D3300_0102.bin and run the firmware update from the Setup menu.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
