#!/usr/bin/env python3
"""Check that a rebuilt kernel still fits the ROM's kernel modules.

With CONFIG_MODVERSIONS every module records the CRC of each symbol it imports
(its __versions section) and the kernel refuses the module when a CRC differs.
This compares those records, taken from the ROM's own .ko files, with the CRCs
of the rebuilt kernel (vmlinux.symvers).

usage: check_module_crcs.py <vmlinux.symvers> <dir-with-.ko-files>...

Always exits 0; the verdict is the last line:
  RESULT: ok          every CRC a ROM module expects from vmlinux matches
  RESULT: mismatch    at least one differs -> that module would not load
  RESULT: unverified  no module with CRC records was found
"""
import os
import struct
import sys

VERSION_ENTRY = 64  # struct modversion_info: unsigned long crc; char name[56]


def sections(data):
    """Yield (name, offset, size) for each section of a 64-bit little-endian ELF."""
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise ValueError("not a 64-bit little-endian ELF")
    shoff = struct.unpack_from("<Q", data, 0x28)[0]
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 0x3A)
    raw = []
    for i in range(shnum):
        name, _type, _flags, _addr, off, size = struct.unpack_from("<IIQQQQ", data, shoff + i * shentsize)
        raw.append((name, off, size))
    str_off = raw[shstrndx][1]
    for name, off, size in raw:
        end = data.index(b"\0", str_off + name)
        yield data[str_off + name:end].decode("ascii", "replace"), off, size


def read_module(path):
    """Return ({imported symbol: crc}, {exported symbol names}) of one .ko."""
    with open(path, "rb") as f:
        data = f.read()
    wants, exports = {}, set()
    for name, off, size in sections(data):
        if name == "__versions":
            for pos in range(off, off + size - VERSION_ENTRY + 1, VERSION_ENTRY):
                crc = struct.unpack_from("<Q", data, pos)[0] & 0xFFFFFFFF
                sym = data[pos + 8:pos + VERSION_ENTRY].split(b"\0", 1)[0].decode("ascii", "replace")
                if sym:
                    wants[sym] = crc
        elif name == "__ksymtab_strings":
            # exported names (and their namespaces), NUL separated
            exports.update(s.decode("ascii", "replace") for s in data[off:off + size].split(b"\0") if s)
    return wants, exports


def main():
    symvers_path, dirs = sys.argv[1], sys.argv[2:]
    have = {}
    with open(symvers_path, encoding="ascii", errors="replace") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2:
                have[parts[1]] = int(parts[0], 16)

    modules = []
    for d in dirs:
        for root, _dirs, files in os.walk(d):
            modules += [os.path.join(root, n) for n in files if n.endswith(".ko")]
    modules.sort()

    wants_by_module, module_exports, unreadable = {}, set(), 0
    for path in modules:
        try:
            wants, exports = read_module(path)
        except (OSError, ValueError, struct.error, IndexError) as e:
            unreadable += 1
            print(f"skip {path}: {e}")
            continue
        module_exports |= exports
        if wants:
            wants_by_module[path] = wants

    compared, mismatches, unresolved = set(), {}, {}
    for path, wants in wants_by_module.items():
        mod = os.path.basename(path)
        for sym, crc in wants.items():
            if sym in have:
                compared.add(sym)
                if have[sym] != crc:
                    mismatches.setdefault((sym, crc, have[sym]), []).append(mod)
            elif sym not in module_exports:
                unresolved.setdefault(sym, []).append(mod)

    print(f"kernel exports: {len(have)}")
    print(f"modules found: {len(modules)}, with CRC records: {len(wants_by_module)}, unreadable: {unreadable}")
    print(f"distinct vmlinux symbols compared: {len(compared)}, differing: {len(mismatches)}")
    if "module_layout" in compared:
        print("module_layout (struct module layout) was among them")
    if unresolved:
        # exported by neither vmlinux nor a scanned module: usually a module from another partition
        print(f"symbols provided by neither vmlinux nor a scanned module: {len(unresolved)}")
        for sym, mods in sorted(unresolved.items())[:20]:
            print(f"  {sym} (wanted by {', '.join(sorted(set(mods))[:3])})")
    for (sym, want, got), mods in sorted(mismatches.items())[:60]:
        users = sorted(set(mods))
        more = f" +{len(users) - 3} more" if len(users) > 3 else ""
        print(f"  MISMATCH {sym}: modules expect 0x{want:08x}, kernel has 0x{got:08x} ({', '.join(users[:3])}{more})")

    if not compared:
        print("RESULT: unverified")
    elif mismatches:
        print("RESULT: mismatch")
    else:
        print("RESULT: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
