#!/usr/bin/env python3
"""Adapt the upstream SUSFS kernel patch to the YAAP sm8650 kernel.

YAAP keeps `struct linux_binprm` on the stack in do_execveat_common()
(`struct linux_binprm bprm;` + fill_bprm()), while the SUSFS patch is written
against the stock GKI code that heap-allocates it (`struct linux_binprm *bprm`).
One hunk in fs/exec.c therefore does not apply. This rewrites the fs/exec.c
section of the patch to the stack form; every other file is passed through
untouched.

The rewrite only happens when the kernel tree really uses the stack form, so a
kernel that goes back to the stock code gets the unmodified patch.

usage: adapt_susfs_patch.py <kernel-dir> <susfs.patch>  > adapted.patch
"""
import sys

REWRITES = (
    ("struct linux_binprm *bprm;", "struct linux_binprm bprm;"),
    ("bprm_execve(bprm, ", "bprm_execve(&bprm, "),
    ("free_bprm(bprm);", "free_bprm(&bprm);"),
)


def main() -> int:
    kernel_dir, patch_path = sys.argv[1], sys.argv[2]
    with open(f"{kernel_dir}/fs/exec.c", encoding="utf-8", errors="surrogateescape") as f:
        stack_bprm = "bprm_execve(&bprm, fd, filename, flags)" in f.read()

    changed = 0
    in_exec = False
    out = []
    with open(patch_path, encoding="utf-8", errors="surrogateescape") as f:
        for line in f:
            if line.startswith("diff --git "):
                in_exec = line.split()[2] == "a/fs/exec.c"
            elif stack_bprm and in_exec and line[:1] in (" ", "+"):
                new = line
                for old, repl in REWRITES:
                    new = new.replace(old, repl)
                if new != line:
                    changed += 1
                    line = new
            out.append(line)

    sys.stdout.write("".join(out))
    print(
        f"adapt_susfs_patch: stack bprm={'yes' if stack_bprm else 'no'}, "
        f"{changed} line(s) rewritten in fs/exec.c",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
