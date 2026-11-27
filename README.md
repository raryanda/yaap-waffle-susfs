# YAAP waffle kernel with BakaSU + SUSFS

GitHub Actions workflow that rebuilds the kernel of a YAAP OnePlus 12 (waffle) ROM build with
KernelSU ([BakaSU](https://github.com/Baka-SU/BakaSU)) and
[SUSFS](https://gitlab.com/simonpunk/susfs4ksu) compiled in, and repacks it into that ROM's `boot.img`.

SUSFS cannot be a loadable module: it patches core kernel code, and KernelSU has to be built in
with it. So the result is a boot image to flash, not a `kernelsu.ko`.

## Run it

1. Push this folder to a GitHub repository (public repositories get free Actions minutes).
2. Actions → **Build YAAP waffle kernel (BakaSU + SUSFS built in)** → **Run workflow**.
   With the defaults it builds for the newest YAAP waffle OTA. If the phone runs an older build,
   put that build's OTA zip URL in `ota_url`.
3. Download the artifact when the run finishes.

The image only fits the exact ROM build it was made for (the file name carries the ROM date).

## What the build does

- Reads the kernel commit out of the ROM's own `boot.img` and checks out that commit of
  `yaap/kernel_oneplus_sm8650`.
- Checks out the real Oplus drivers and devicetrees (`yaap/kernel_oneplus_sm8650-modules`,
  `-devicetrees`, as of the ROM's build time) next to the kernel, where the kernel's symlinks
  expect them.
- Applies the SUSFS kernel patch. `scripts/adapt_susfs_patch.py` adjusts the one hunk in
  `fs/exec.c` that does not fit YAAP's kernel.
- Fixes a SUSFS bug (`scripts/fix_susfs_sus_type.py`): with KernelSU's "SELinux Hide" on, SUSFS
  also hid stock SELinux types that share a hash bucket with a KernelSU type. On this ROM that
  hit `isolated_app`, so no browser or WebView could load a page. `BUILD-INFO.txt` says whether
  the fix was applied.
- Builds with the ROM's config fragments and the ROM's clang, plus `CONFIG_KSU=y` and
  `CONFIG_KSU_SUSFS=y`.
- Checks the result against the ROM: same kernel release string, and for every symbol the ROM's
  own modules (from the OTA's `vendor_boot` and `vendor_dlkm`) import from the kernel, the same
  CRC (`scripts/check_module_crcs.py`). On a CRC mismatch the run fails and the image is named
  `DO-NOT-FLASH-…`; if no module could be read, `BUILD-INFO.txt` says `unverified`.

## Artifact contents

| File | Use |
| --- | --- |
| `boot-waffle-<date>-bakasu<ver>-susfs<ver>.img` | the new kernel, flash to `boot` |
| `stock-boot-<date>.img` | the ROM's original `boot`, to go back |
| `stock-init_boot-<date>.img` | the ROM's original `init_boot`, to remove the LKM patch |
| `ksu_module_susfs-<ver>.zip` | SUSFS userspace module, same version as the kernel side |
| `BUILD-INFO.txt`, `MODULE-CRC-CHECK.txt`, `kernel.config` | exact sources, check result, checksums |

## Flash

The BakaSU manager app must be at least as new as the version code in `BUILD-INFO.txt`.

```sh
adb reboot bootloader
# remove the LKM patch that ksupatcher installed (it lives in init_boot on this device)
fastboot flash init_boot stock-init_boot-<date>.img
# try the new kernel once without writing it; skip if the bootloader refuses "fastboot boot"
fastboot boot boot-waffle-<date>-bakasu<ver>-susfs<ver>.img
```

If it boots, Wi-Fi/touch/fingerprint/charging work and the BakaSU manager shows root and SUSFS,
make it permanent:

```sh
adb reboot bootloader
fastboot flash boot boot-waffle-<date>-bakasu<ver>-susfs<ver>.img
fastboot reboot
```

Then install `ksu_module_susfs-<ver>.zip` as a module in the manager. SUSFS hides nothing until
it is configured.

To go back: `fastboot flash boot stock-boot-<date>.img`.

## After a ROM update

An OTA replaces `boot` with the ROM's stock kernel. Run the workflow again for the new build and
flash the new image. If the ROM moves to a different clang, the run stops and says which values
to update (`clang_commit`, `CLANG_BUILD`, `r596125`).
