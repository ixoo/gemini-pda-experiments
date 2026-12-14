# Experiment: the public installer, from Gemian to the desktop, without a Gemini

## Record

| Field | Value |
| --- | --- |
| ID | `2026-12-14-gemini-installer` |
| Status | `completed` in emulation; not run on a Gemini |
| Subsystem | installer, first start, release |
| Device variant | None. A copy of one Wi-Fi Gemini's Gemian in a virtual machine, and the [QEMU model](../2026-12-12-gemini-qemu/README.md) |
| Date(s) | 2026-12-14 |
| Investigator(s) | Julien Etienne |
| Tracking issue | none |

## Question

Does the published way to install the system work from end to end: `gemini-install` in Gemian, the first start
of the card it makes, and the way back? What happens if the power goes in the middle of the first start?

Nothing here is hardware evidence. The way `boot2` is selected, the real card, the battery, Wi-Fi and the
firmware's use are all untested by it.

## Setup

| Part | What |
| --- | --- |
| Installer | [gemini-pda-arch](https://github.com/ixoo/gemini-pda-arch) at `8bc3cc3` |
| Boot image | boot2 SHA-256 `374b10103c604254d965c48164ac631f53f5d252deeda717626f9a1e47824282`, kernel from gemini-pda-linux at `de0da9a`, profile `mt6797-a53-release` |
| Gemian | The partition backup of the author's Gemini, private, behind a QEMU eMMC with the same partition names. Its own userspace, on an Arch Linux kernel with a device tree that says MT6797 |
| Card | An empty 8 GB image behind a QEMU SD card |
| First start | [`try-root.py`](https://github.com/ixoo/gemini-pda-qemu/blob/main/try-root.py), with the same card image |

Gemian's own 3.18 kernel did not run. The installer reads and writes only block devices, files and mounts, and
its file system options are chosen for 3.18, but that choice is not tested here.

## Results

| Test | Result |
| --- | --- |
| Refusals: no "yes", a wrong ERASE, `restore` with nothing saved, a wrong argument | Each stops with its reason and changes nothing |
| Installation, packages from a local server | Passed, in 7 minutes. `boot2` was saved, then held the new image. The sums of `boot`, `recovery`, `lk` and `boot3` did not change |
| `gemini-install restore` | Passed. `boot2` was again what it held before, byte for byte |
| First start, power cut after 200 s, in the middle of the packages | The file system was clean, but every later start failed: pacman's record of one package was half written. Fixed, below |
| The next start of that same card, with the fix | Passed: the packages, the questions, the desktop, an orderly power-off, and nothing unexpected in the kernel's or systemd's messages |
| Installation again, everything from the published release | Passed, in 8 minutes, with the release's `gemini-installer.tar.gz` and Gemian's own `curl` |
| First start without an interruption | Passed, in about 15 minutes with the questions |
| State after it | No failed unit, root locked, the archive's `alarm` user gone, SSH masked |
| Update from the published packages | `pacman -Sy` and a reinstalled `gemini-boot` passed. `sudo gemini-boot` refused an eMMC with no `boot2`; on one given a `boot2` it wrote and verified the image, and left the disk and its partitions read-only as before |

## What it found

1. `finish-root` used `/dev/fd`, which the kernel's own `/dev` lacks. The first start stopped at once. It now
   makes the link.
2. A power cut during the first start left a card that could never finish. A start that finds an earlier one
   unfinished now drops incomplete package records and installs again everything that was downloaded, since
   files written just before the cut may be empty too.
3. The setup questions refused the name of a user that an interrupted run had already made. They now go on
   with it.

A mistake of the test itself: ending QEMU with a kill signal loses writes that its SD card had already
reported as done, and damages the card's file system in a way that no power cut does. The cut above is QEMU's
`quit` command, which keeps them.

## Addition, the same day: signatures

[gemini-pda-arch](https://github.com/ixoo/gemini-pda-arch) at `3ded177`, released as v2.0.0, with the same boot
image. The package list has an Ed25519 signature for `pacman` and an ML-DSA-87 one, post-quantum, for
`verify-list`. Each forged repository differs from the good one in one way. "Broken" stands for an Ed25519 key
that somebody has worked out: a test key that the system was told to trust.

| Repository | `gemini-install` in Gemian | `pacman` in the installed system |
| --- | --- | --- |
| Good | Installs. The card wants signatures from then on | Installs; the hook runs first |
| One byte of a package changed | Refused, checksum | Refused, checksum |
| The list's signature missing | Refused | Refused |
| Signed by another key of the same name | Not tried | Refused, unknown key |
| Broken key, the list and a package changed | Refused by the ML-DSA check | Refused by the ML-DSA check |
| Broken key, only the package changed | Refused, size | Refused, checksum |

The second and third rows' tests in Gemian ran just before the ML-DSA check was added; `pacman` refuses those before it.
After each refusal in Gemian, `boot2` had the sum it had before. Gemian's own GnuPG 2.1 accepted the installer's signature,
and refused a changed installer. The signing script refused to work with a key missing or wrong.

The published v2.0.0, downloaded from GitHub in Gemian as the README says, verified and installed in 6 minutes.

The first start of the signed card reached the desktop. The test typed the password before `passwd` asked for it,
so its setup questions were answered in a second start, after the test was stopped; `try-root.py` waits longer
now. That start's only unexpected message was about the journal of the one that was stopped.

A system with the first release's gemini-base 91 and `SigLevel = Never` updated to 92, got the key and the
setting, and checked its next update both ways.

A refused list stays on the disk, and the hook then stops every installation, also of other packages, until
`pacman -Sy` has fetched a good one.

## Limits and next step

One run of each, on one Gemian. A power cut while pacman replaces itself or the C library can still leave a card
that cannot finish; the installer has to be run again then.

Next: the same on a real Gemini with a spare card, then by somebody else on another one.
