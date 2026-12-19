# Experiment: the public installer, from Gemian to the desktop

## Record

| Field | Value |
| --- | --- |
| ID | `2026-12-14-gemini-installer` |
| Status | `completed` in emulation; on a Gemini, v2.0.0 failed and the corrected installer passed |
| Subsystem | installer, first start, release |
| Device variant | The author's Wi-Fi Gemini for the [last part](#on-a-real-gemini). Before it, none: a copy of one Wi-Fi Gemini's Gemian in a virtual machine, and the [QEMU model](../2026-12-12-gemini-qemu/README.md) |
| Date(s) | 2026-12-14 |
| Investigator(s) | Julien Etienne |
| Tracking issue | none |

## Question

Does the published way to install the system work from end to end: `gemini-install` in Gemian, the first start
of the card it makes, and the way back? What happens if the power goes in the middle of the first start?

Until the part about the real Gemini, nothing here is hardware evidence. The way `boot2` is selected, the real card, the battery, Wi-Fi and the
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

## On a real Gemini

The same day, on the author's Gemini, with the card of its daily system.

**v2.0.0 does not install.** It erased the card, then `pacman` said "missing required signature" for every
package list. `pacman` looks for a file with `faccessat` and `AT_SYMLINK_NOFOLLOW`. The C library of the
installer's Alpine root passes that to `faccessat2`, a system call of Linux 5.8, and Gemian's 3.18 lacks it, so
no signature file was ever found. The virtual machine ran Gemian's files on a newer kernel and could not show
it. [The fix](https://github.com/ixoo/gemini-pda-arch/commit/cb183a5) is a small library for `pacman` that uses
plain `faccessat`. With it, on the device, a good list and package were accepted, and a changed package and a
changed list refused.

| Step | Result |
| --- | --- |
| Corrected installer in Gemian, 3.18 | Passed, in about 5 minutes. `boot2` read back as `374b1010…`; the card's file system was clean |
| Packages at the first start | 2 minutes 18 seconds, 367 packages |
| Questions and desktop | Reached. systemd's messages were mixed with the notice on the screen |
| State after it | No failed unit, ten processors, Wi-Fi on 5 GHz, battery charging, camera listed. The owner tried sound, camera and Bluetooth |
| `sudo pacman -Syu` | Checked the signatures; nothing to update |

Not tested: `restore`, since `boot2` already held an image of ours and the installer saves only other ones; and
sleep on battery.

**Gemian's clock was in 2094**, so it refused every certificate until it was set by hand. Our kernel had counted
the years of the MT6351's clock from 1900, and the vendor's counts them from 1968: 2026 written as 126 reads as
2094. Setting the clock from Gemian did not change the chip's year.
[Patch 1048](https://github.com/ixoo/gemini-pda-linux/blob/main/patches/v7.3.8/1048-rtc-mt6397-count-the-MT6351-s-year-from-1968.patch)
makes ours count from 1968 too. The emulator's model of the clock had the same mistake.

**The second installation**, that afternoon, was a trial of the next release: the kernel with patch 1048, the
graphical first start below, and packages signed with trial keys.

| Step | Result |
| --- | --- |
| Installer in Gemian | Passed, in under 6 minutes. `boot2` read back as `ce9bce7d…` |
| First try to start, charger in | The boot image refused the card. With the charger in, a Gemini that is switched off starts again in charging mode, in which LK leaves more of the storage writable. The installer had said to leave the charger in; it now says to unplug it |
| Second try | `finish-root` stopped at once: this kernel can't change `delalloc` on a mounted file system. See the power cuts below |
| Third try, card corrected from Gemian | Packages in 2 minutes 42 seconds, the first page 3 minutes 15 seconds after the kernel's start, the desktop less than a minute later |
| State after it | No failed unit, no empty program, ten processors, the clock chip in 2026 |
| Gemian after a restart | The right date from the first line of its log |

The battery's learned values were saved from the old card and put on the new one by hand. For this unit only,
the corrected card also set the clock at the first start, since the chip still held 2094.

## The graphical first start

The text questions became pages, drawn by a Qt program in an Umbriel of its own, and the package step a page
with a bar. In the emulator, with packages built from the working copy:

| Test | Result |
| --- | --- |
| Bar, pages and desktop | Passed, with no boot message on the screen; a few seconds of black between the parts |
| Layout chosen on the page | The next key typed already followed it, as did the rest of the pages |
| Saved | Layout, time zone, Wi-Fi country, user and password |
| Short or refused answers | Each page says what is wrong and stays |
| Pages that fail to load | The text questions, to the desktop |
| Pages that never appear | The text questions, after 90 seconds. The first try stayed black: `firstboot` waited for the log's reader, which the stuck program kept open |
| Power cut on the Welcome page, then on the Keyboard page | The pages start again at the first one, and lead to the desktop |
| After the pages | Noctalia's own welcome, for its look and settings |
| On the real Gemini | Passed, by touch and keys, with the layout changing at once, by the owner's account |

**A cut while the packages install** spoiled a card. At the next start `pacman` said "no usable package
repositories configured": 19 programs in `/usr/bin`, `sed` among them, were empty files. ext4 writes the names
of new files first and their contents some seconds later, and `pacman` does not wait for them. The installer
now makes the card with `nodelalloc`, so that contents come first, and `finish-root` turns that off for the
next start. Four cards were cut, then started again:

| Card | Cut after | Empty programs | Second start |
| --- | --- | --- | --- |
| Without it | 260 s | 1 | Finished |
| With it | 180 s | 0 | Finished |
| With it | 252 s | 0 | Finished |
| With it | 260 s | 0 | Finished |

The first three tests of this fix said nothing: an edit of the card images had failed without a word, and they
still held the old script. The formatting step itself ran in Gemian, on a file.

## The choice of boot partition

The Gemini starts `boot`, `boot2` or `boot3` by the keys held
([LK](https://github.com/ixoo/gemini-pda-mainline/blob/main/docs/hardware/lk.md#choosing-boot-boot2-or-boot3)).
The installer had always written `boot2`, where a Gemini with Android in `boot` may keep the Gemian that the
installer runs from. [It now asks](https://github.com/ixoo/gemini-pda-arch/commit/3881a7e) for `boot2` or
`boot3`, and compares the kernel version in each image with the running one.

| Test | Result |
| --- | --- |
| Recognition, on this Gemini's own images | Gemian, its recovery as another system, ours, an empty and an unreadable one: all right, with dash and busybox |
| Nine combinations of contents and answers, on stand-in files | It went on, or refused, as it should. It refuses the only copy of the running Gemian, and an unreadable partition when Gemian was not found |
| Saving, writing and `restore`, on stand-in files with a stand-in writer | Both partitions came back byte for byte. `restore` left alone a partition that had been given another image since |
| The real Gemian, with each answer, up to the question about erasing the card | Right for all three: Gemian in `boot`, ours in `boot2`, and in `boot3` a Linux 7.1.3 from [a test in July](../2026-07-15-display-console-write/README.md). It refused `boot`. The three partitions read the same before and after |
| A card for `boot3` in the emulated Gemini | The setup names its keys; `gemini-boot` wrote `boot3` and left `boot` and `boot2` as they were |

A start from `boot3` has not been tried on a real Gemini. The boot image stays in its shell if a key is held while
it starts, and `boot3` needs Esc held; whether the kernel then reports Esc is not known.

## v2.1.0, as published

Tag `v2.1.0` is gemini-pda-arch commit `495da7d`, built by [this run](https://github.com/ixoo/gemini-pda-arch/actions/runs/49417459575).

- **Before the tag:** a card with the packages of GitHub's [trial build](https://github.com/ixoo/gemini-pda-arch/actions/runs/49412090117)
  and its boot image (SHA-256 `2902bb69b319...`) went through the first start in the emulated Gemini, to the desktop.
  None of 1,446 programs was empty, the file system was clean, and `gemini-boot` changed `boot2` only.
- **The release build** has the same boot image, byte for byte, and the same files in all nine packages.
- **After publishing,** from the public addresses: the Ed25519 signatures of the installer, the checksums, the list and
  all nine packages, the ML-DSA signatures of the installer and the list, and each package's checksum in the list are
  right. `verify-list` refused a list with one byte changed. The installer's three scripts are those of the tag.

**On the author's Gemini, the same evening,** following the README, from the public addresses:

- Before it, `boot2` was given back the Gemini's own Gemian image, as a new user's Gemini would have it.
- The installer, SHA-256 `103990b28c85...`, read the three boot partitions right (Gemian in `boot` and `boot2`,
  Linux 7.1.3 in `boot3`), took `boot2`, saved it and wrote the boot image `2902bb69b319...` with a full readback,
  in 6 minutes. The card was clean, with `nodelalloc` set for the first start.
- **`restore`, first run on a Gemini:** it put back the saved Gemian, byte for byte. Run again, it changed nothing
  and said so. The new image was then written again.
- **First start:** to the desktop through the pages, with `gemini-base` 93-1 and `gemini-boot` 7.3.8-2. No failed
  unit, the clock and time zone right, the battery's learned values kept, Wi-Fi joined, sound and eight cores up.
  Two files are empty, as in Arch's own packages. The first start's preset errors are the known ones from before
  the root is writable ([arch-root record](../2026-11-06-gemini-arch-root/README.md)).
- **Sleep on battery:** with the lid closed, about 2 min in deep suspend; it woke when the lid opened, and Wi-Fi
  rejoined by itself.

So v2.1.0 works as published on one Wi-Fi Gemini. `boot3` and the 4G model are untried.

## The installer of 2026-12-18

Its files have new names (`flash-boot`). A trial build (workflow run 50444830614: `gemini-base` 96-1, `gemini-boot` 7.3.8-8,
boot image SHA-256 `9938e5129290...`), signed with trial keys, ran from the package server in a virtual Gemian:

- The whole installation ended with 0, in about 6 minutes. `boot2` then held that image; `boot`, `boot3` and two other
  partitions were unchanged.
- `restore` put `boot2` back byte for byte. Run again, it said that there was nothing to put back.
- In the emulated Gemini, the card went through the first start to the desktop, and started again after switching off, with no
  failed unit. One unexpected kernel line: `mt6797-consys: start stopped (-16)`, in both starts. The emulator has no Wi-Fi chip;
  the author's Gemini does not print it with the same image.

## Limits and next step

One Gemini, and one run of most tests. A power cut while `pacman` replaces itself or the C library may still
leave a card that cannot finish; the installer has to be run again then.

Next: all of it by somebody else, on another Gemini.
