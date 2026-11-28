# YAAP kernel for OnePlus 12 with BakaSU + SUSFS

The stock kernel of [YAAP](https://yaaprom.org) for the OnePlus 12 (waffle), rebuilt with KernelSU
([BakaSU](https://github.com/Baka-SU/BakaSU)) and
[SUSFS](https://gitlab.com/simonpunk/susfs4ksu) compiled in.

SUSFS cannot be added as a loadable module (LKM): it patches core kernel code, and KernelSU has to
be built in with it. That is why this is a kernel to flash and not an LKM.

Unofficial and not affiliated with YAAP, BakaSU or SUSFS. Flashing a kernel can leave the phone
unable to boot until the stock one is flashed back; you do this at your own risk.

## Release files

Each release is one zip, `boot-waffle-<date>-bakasu<ver>-susfs<ver>.zip`. Unpack it to get:

| File | Use |
| --- | --- |
| `boot-waffle-<date>-bakasu<ver>-susfs<ver>.img` | the kernel, flash to `boot` |
| `ksu_module_susfs-<ver>.zip` (Optional) | SUSFS userspace module, same version as the kernel side |
| `BUILD-INFO.txt` | exact sources, check result, SHA-256 checksums |

## Flash

### 1. Check that the release fits your ROM build

```sh
adb shell uname -r
```

The output must be the version in the `ROM kernel:` line of the release notes
(for example `6.1.192-@f3d5a9fa`). If it differs, the release is for another build.

### 2. Only if you are rooted with a KernelSU LKM: restore the original `init_boot`

If you rooted by patching with a KernelSU module (ksupatcher, or "patch" in a KernelSU manager),
the patch is in `init_boot`. Remove it, or the old module is loaded on top of the built-in
KernelSU:

```sh
fastboot flash init_boot stock/init_boot.img
```

Skip this step if the phone is not rooted. Installed modules and granted apps are kept either way;
they live on the data partition.

### 3. Flash the kernel

```sh
# optional: boot it once without writing it; skip if the bootloader refuses "fastboot boot"
fastboot boot boot-waffle-<date>-bakasu<ver>-susfs<ver>.img
```

If it boots and Wi-Fi, Bluetooth, touch, fingerprint and charging work, flash it:

```sh
fastboot flash boot boot-waffle-<date>-bakasu<ver>-susfs<ver>.img
```

### 4. Install the SUSFS module

In the manager: Modules → install from storage → `ksu_module_susfs-<ver>.zip`, then reboot.
The kernel only provides the ability to hide things; this module (or another SUSFS module made for
the same SUSFS version) tells it what to hide. As shipped, its scripts are mostly a template.

## Going back

```sh
fastboot flash boot stock/boot.img
```

## After a ROM update

An OTA replaces `boot` with the new build's stock kernel, so root and SUSFS are gone until you
flash the release made for that build. Do not flash an older release onto a newer ROM build.

## Credits

- [YAAP](https://github.com/yaap)
- [BakaSU](https://github.com/Baka-SU/BakaSU)
- [KernelSU](https://github.com/tiann/KernelSU)
- [simonpunk](https://gitlab.com/simonpunk/susfs4ksu)
