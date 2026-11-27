#!/usr/bin/env python3
"""Fix the hidden-SELinux-type lookup of SUSFS (fs/susfs.c), in place.

KernelSU's "SELinux Hide" makes the SELinux types KernelSU added (ksu,
ksu_file, types from module sepolicy rules) look non-existent to apps. SUSFS
keeps those types in a hash table, but up to at least v2.4.0 an entry does not
record which type it stands for and susfs_is_sus_type_rcu() answers "hidden"
for every type that lands in an occupied bucket. With ~4000 types and 1024
buckets a few stock types always collide. On YAAP waffle 20261116 `ksu` and
`isolated_app` share a bucket, so every sandboxed process (browser renderers,
WebView) failed to enter its SELinux domain and no web page would load.

This stores the type value in each entry and compares it on lookup.

If the buggy lookup is no longer in the file (fixed upstream), nothing is
changed. If it is there but the surrounding code is not what this expects, the
script fails rather than leave the bug in.

usage: fix_susfs_sus_type.py <kernel-dir>
"""
import re
import sys

BUGGY_LOOKUP = re.compile(
    r"(hash_for_each_possible_rcu\(SUS_TYPE_HLIST, entry, node, type_value\) \{\n)"
    r"(\t+)return true;\n"
)

# (what, pattern, replacement); each must match exactly once
EDITS = (
    (
        "entry struct",
        re.compile(r"(struct st_susfs_sus_type_hlist \{\n\tstruct hlist_node\s+node;\n)(\};)"),
        r"\1\tu32 type_value;\n\2",
    ),
    (
        "duplicate check in susfs_add_sus_type()",
        re.compile(
            r"(hash_for_each_possible_safe\(SUS_TYPE_HLIST, tmp_entry, tmp_hlist_node, node, type_value\) \{\n)"
        ),
        r"\1\t\tif (tmp_entry->type_value != type_value)\n\t\t\tcontinue;\n",
    ),
    (
        "insert in susfs_add_sus_type()",
        re.compile(r"(\t+)(hash_add_rcu\(SUS_TYPE_HLIST, &new_entry->node, type_value\);\n)"),
        r"\1new_entry->type_value = type_value;\n\1\2",
    ),
    (
        "lookup in susfs_is_sus_type_rcu()",
        BUGGY_LOOKUP,
        r"\1\2if (entry->type_value == type_value)\n\2\treturn true;\n",
    ),
)


def main() -> int:
    path = f"{sys.argv[1]}/fs/susfs.c"
    with open(path, encoding="utf-8", errors="surrogateescape") as f:
        src = f.read()

    if not BUGGY_LOOKUP.search(src):
        print("not applied: susfs_is_sus_type_rcu() no longer has the unconditional match")
        return 0

    for what, pattern, repl in EDITS:
        src, n = pattern.subn(repl, src)
        if n != 1:
            print(f"fix_susfs_sus_type: {what}: expected 1 match in {path}, got {n}", file=sys.stderr)
            return 1

    with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(src)
    print("applied: hidden SELinux types are matched by value, not by hash bucket")
    return 0


if __name__ == "__main__":
    sys.exit(main())
