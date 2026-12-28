# Experiment: PDALinux 4G end-user integration

## Record

| Field | Value |
| --- | --- |
| ID | `2026-12-25-pdalinux-4g-enduser` |
| Status | `running` — 4G data from a fresh install works on one Gemini 4G (X25) with Rakuten Mobile and IIJmio, on Linux 7.3.8; the port to 7.4 is built, not booted; battery s2idle and a Wi-Fi-only unit remain |
| Subsystem | MT6797 MD1 modem release integration, calibration service, connection CLI, sleep policy |
| Device variant | Gemini 4G (X25), Wi-Fi-only regression to check |
| Date(s) | 2026-12-25 to 2026-12-28 |
| Investigator(s) | Repository maintainer with agent assistance |
| Tracking issue | none |

## Question or hypothesis

Can the Gemini 4G (X25) LTE data path brought up manually on the
`mt6797-a53-modem` profile be integrated into the normal PDALinux release so
that a fresh install uses the unit's own stock calibration read-only, connects
from `gemini modem connect`, survives reboot, and suspends safely without
redistributing firmware, calibration or partition images?

## Provenance and environment

- Kernel: Linux `7.3.8`, release profile `mt6797-a53-release`.
- Kernel changes: release series `patches/series-a53-release` =
  `series-a53-station` + patches `1058`–`1077`;
  `configs/gemini-a53-release-modem.fragment`; release `CONFIG_CMDLINE` gains
  `mtk_mt6797_ccci.requested_radio_policy=10`.
- Distribution changes in `gemini-pda-arch`:
  - `packages/gemini-base/gemini-modem-calibration` +
    `.service`: read-only `nvdata`/`protect1`/`protect2` mount, tmpfs copy and
    provider registration, once per boot, no calibration logging.
  - `packages/gemini-base/mt6797-modem.py` + `modem-connect`,
    `modem-disconnect`, `modem-status`, `gemini-modem.service`: saved profile
    in `/etc/gemini/modem.json` (0600), `gemini modem` CLI, boot reconnect.
  - `packages/gemini-base/gemini-modem-sleep`: select s2idle for a sleep cycle
    when the modem was started in this boot; restore previous mode after.
- Release kernel build: managed local build succeeded on 2026-12-25 with
  `KERNEL_PROFILE=mt6797-a53-release BUILD_MODULES=1`; package at
  `~/artifacts/gemini-pda/linux-7.3.8-gemini-1073bb801ebefda914ddb35056c49afa2b26703bc689c4c79473d3273aeaa294`
  (`repository_dirty=true`, parent commit `f5edb73...`).
- Host tests: Python syntax/profile redaction unit test, shell syntax,
  manifest-series validation, release profile config merge with `olddefconfig`,
  and an x86_64 Arch container check of the `gemini-base` PKGBUILD.
- Cross-build environment on this x86_64 rootless-Docker host:
  `card/build-packages-container.sh` builds a buildx host-tools image, extracts
  static `qemu-aarch64` from `multiarch/qemu-user-static`, registers it in the
  privileged builder container's private binfmt_misc, and runs the normal
  `card/build-packages.sh` in an Arch Linux ARM aarch64 chroot. A local
  `gemini-pda-linux` checkout is exposed through a git `insteadOf` rewrite for
  commits not pushed yet.
- Verified real target package build: `gemini-base 98-1 aarch64`
  (`repo/gemini-base-98-1-aarch64.pkg.tar.xz`, sha256
  `2ed34424fc81cbb561cd0fec9122407c68d1d78d4d96c13d6a14a1fb3652b2af` in
  the first isolated run); packaged ELF is ARM aarch64 and contains the new
  modem files/services. The kernel package itself comes from the native cross
  build; no fresh install was performed for this record yet.
- Prebuilt kernel packaging mode added to `packages/linux-gemini/PKGBUILD` and
  the container wrapper (`PREBUILT_LINUX=...`), so `linux-gemini` is packaged
  from the managed x86_64 cross artifact without compiling the kernel under
  QEMU. Full subset build verified:
  `PREBUILT_LINUX=<artifact> card/build-packages-container.sh CACHE OUT linux-gemini gemini-boot gemini-base`
  (rc=0):
  - `linux-gemini-7.3.8-5-aarch64.pkg.tar.xz` sha256
    `9f4a9374e4ab3f668121740a6dc191de1d6ea4046624d3533ea44567e0710983`
  - `gemini-boot-7.3.8-10-any.pkg.tar.xz` sha256
    `b51453ffc1d0b7c90f47c68610d7f883cca00dd9a07203a86939a715cfeec540`
  - `gemini-base-98-1-aarch64.pkg.tar.xz` sha256
    `fb165503c65aaf8692b559a76284b5d2f3de6cee1d6e5fc4db57faeef1fa2759`
  - public boot image `boot2-padded.img` sha256
    `23c04d5aefcaef6373cfa4fb5b3735acaef542bf1776306475ba0d91f4951cf9`,
    `station.json` records Image.gz `7debd183...` and release
    `7.3.8-gemini-a53-release`; compose-station public modem-config assertions
    passed, and the kernel config packaged has `requested_radio_policy=10`.
- The bring-up before this record is summarised in
  [gemini-pda-linux `docs/MODEM_BRINGUP.md`](https://github.com/ixoo/gemini-pda-linux/blob/main/docs/MODEM_BRINGUP.md).

## Safety assessment

Host-side preparation is read-only with respect to the device. The new
calibration service mounts the stock partitions with `ro,noload,nosuid,nodev,noexec`,
never writes them, copies the unit's own calibration to tmpfs only, and leaves
no calibration copy on the SD card. The connection CLI does not log or print
the saved password. Modem cold start remains one attempt per boot with no
in-boot retry loop. Stop conditions on device tests remain `MD1 WDT irq`,
`MT6797_CCCI_TERMINAL_FAILURE`, Oops, WARNING, BUG, panic, hang or abnormal
heat/power.

## Associated code

- `gemini-pda-linux`: `kernel/manifest.json`,
  `patches/series-a53-release`, `configs/gemini-a53-release-modem.fragment`,
  `configs/gemini-a53-release.fragment`, `docs/MODEM_BRINGUP.md`,
  `docs/KERNEL_WORKFLOW.md`, `README.md`.
- `gemini-pda-arch`: `image/compose-station.py`, `card/build-packages.sh`,
  `packages/gemini-base/PKGBUILD` and the seven new modem helper/service files,
  `card/build-packages-container.sh`, `card/build-packages-container-inner.sh`,
  `card/build-packages-container.Dockerfile`, `packages/linux-gemini/PKGBUILD`,
  `packages/gemini-boot/PKGBUILD`, `README.md`.
- `gemini-pda-mainline`: `docs/HARDWARE_SUPPORT.md`.

## Procedure

Host checks performed:

1. `gemini-pda-linux`: `./scripts/validate-manifest-series`;
   `./scripts/test-manifest-series-invariant`.
2. `gemini-pda-arch`: shell syntax for new scripts, Python parse and unit test
   for AT parsing, profile mode 0600 and password redaction in status.
3. `gemini-pda-experiments`: update and check the generated index.

Device checks still required (fresh install / boot):

1. Build the release kernel and packages, compose the public boot image,
   install to a fresh SD card and boot.
2. Confirm calibration registration is automatic, `/dev/wwan0at0` appears, and
   `/run/gemini/modem-status` reports the expected state without calibration
   details in logs.
3. From Terminal run `sudo gemini modem connect --apn rakuten.jp`, then verify
   `gemini modem status`, DNS/ping/HTTP, disconnect/reconnect, reboot reuse,
   and IIJmio CHAP SIM change.
4. Suspend with lid/RTC: confirm s2idle while modem active, deep while modem
   off/Wi-Fi-only, and no modem latch on resume.
5. Failure cases: absent calibration/Wi-Fi-only no-op, missing SIM, wrong APN;
   confirm no boot loop, Wi-Fi/desktop usable, clear status.
6. Update `gemini-pda-arch/packages/linux-gemini/PKGBUILD` `_commit` after the explicit
   commit is made.

## Observations

Host results are recorded in [`results/host-checks.txt`](results/host-checks.txt).
The release kernel built and its artifact/config/cmdline were verified:

- Image `sha256` `f265581d7ecaa2c6f30da002f2a2776c8b09e7268f74908958bb2841569edd3f`
- Image.gz `sha256` `7debd183e27924402d35c4b12b9aca9915b55b0377e9fc366595d0148e2cf809`
- station-m4u DTB `sha256` `da75da6f11a7c574c1ca0fb7dd623fe06b710028f633748909605df0e8beb647`
- `kernel.config` has `CONFIG_LOCALVERSION="-gemini-a53-release"`, the
  `mtk_mt6797_ccci.requested_radio_policy=10` cmdline, WWAN/IPv6 and the MD1
  cold owner / fs provider / CCCI built in.
- `gemini-base` PKGBUILD built with makepkg in an x86_64 Arch container and
  packaged the new modem calibration helper/service, CLI wrappers, daemon
  service and sleep hook with expected paths/modes/wanted symlinks.
- `linux-gemini` PKGBUILD points at kernel commit
  `61291f416eb638080dca27d82f3d5aa16b5c9fef`. A normal source build can still
  compile under an arm64 host; the prebuilt mode is for the managed x86_64
  cross build and produces `linux-gemini` only (not the headers split package).
- **2026-12-27 real-device fresh-install validation on Gemini 4G (X25)**:
  - Flashed release boot image to `p22` (`boot`) via recovery + direct readback
    (this unit's LK hardcodes `boot` and enters recovery on side-key; no `boot2`/`boot3`
    selection). Fresh Arch microSD completed `finish-root` (21/21).
  - Found and fixed six real-device bugs:
    1. `1072` DTB patch had `output-enable;` on `md1_sim_pins/pins-clk-rst`,
       causing `mt6797-md1-cold-owner` `-524` (`-ENOTSUPP`) and missing `/dev/wwan0at0`.
    2. `mt6797-modem.py`: `daemon()` signature mismatch (`TypeError`).
    3. `mt6797-modem.py`: `cmd_status()` lacked non-blocking `Lock`, colliding
       with `AT+CFUN=1`.
    4. `sleep.conf` + `gemini-modem-calibration`: `MemorySleepMode=deep` rejected
       `systemctl suspend` while modem active; updated `50-gemini.conf` to
       `deep s2idle` and generated `/run/systemd/sleep.conf.d/60-gemini-modem.conf`.
    5. `mt6797-modem.py` + `mt6797-modem-connect.py`: waited for `+CPIN: READY`
       + 2 s settle after `AT+CFUN=1` (avoids `SIM busy` before `AT+EGTYPE=4`)
       and restricted `--auth` to firmware-supported `0/1/2`.
    6. `mt6797-modem.py`: added `stop_check` so `systemctl stop gemini-modem.service`
       completes in ~1 s instead of blocking 90 s, and added SIM/CSQ to `status`.
  - **Passed on device (Rakuten Mobile 44011)**: automatic boot calibration
    (`calibration-registered` -> `at-port-ready`), `/dev/wwan0at0`, HS1 v2/HS2,
    zero calibration/password leaks in journal, zero kernel errors; `gemini modem connect`,
    `gemini-modem.service` daemon reconnect, `disconnect` -> saved-profile `connect`,
    IPv4 + default route + `systemd-resolved` carrier DNS, `ping 1.1.1.1` 3/3 0% loss,
    DNS resolution, HTTP 301, HTTPS 200; `systemctl suspend` entered `s2idle`
    (`mask=0x570057`), safely aborted by `bq25890` USB charger guard, resumed cleanly
    with LTE maintained.
  - **IIJmio Type A (KDDI 44051)**: profile save (`0600`, password redacted) and
    SIM ready (`SPN=KDDI`, `HPLMN=440-51`) verified; indoor desk signal on the only
    supported KDDI band here (Band 41, as X25 lacks Band 18/26) was marginal
    (`-103..-112 dBm`, SINR `0..-17` vs `-94 dBm` / SINR `+67` on 2026-12-25),
    leaving registration at `CEREG stat=3`.
  - **Final rebuilt release artifacts**:
    - Kernel artifact:
      `~/artifacts/gemini-pda/linux-7.3.8-gemini-85a9c68dcc25cbb298abea1c990533a0330fcd8a868e2552357072ca2d8aa392`
      (`Image.gz` `7debd183...`, DTB `3df78f34...`).
    - Arch packages (`/tmp/opencode/arch-build-out-final/repo/`, `rc=0`):
      `linux-gemini-7.3.8-5-aarch64.pkg.tar.xz` (`028014da...`),
      `gemini-boot-7.3.8-10-any.pkg.tar.xz` (`c5175ac5...`),
      `gemini-base-98-1-aarch64.pkg.tar.xz` (`463ebbcd...`),
      `boot2-padded.img` (`02713349...`).

### 2026-12-28: 4G next to Wi-Fi, and in daily use

Same Gemini, Linux 7.3.8, boot images `gemini-boot` 7.3.8-10.3 to 10.5. Patch numbers are those of the
7.3.8 series; the 7.4 number is in brackets.

- **Wi-Fi stopped working once the modem driver was built in.** The modem owner claimed all of INFRACFG, and
  CONSYS then failed with `-EBUSY`. With 1078 (1085) both run.
- **Sending over 4G stalled** at about 2 KB/s while receiving was fine. The PMIC kept switching off VPA, the supply of
  the modem's transmit amplifier. Setting `BUCK_VPA_EN_OC_SDN_SEL`, as the vendor kernel does, brought back 14 of
  14 large pings, after 0 of 14. With 1083 (1090), after a power-off and three reconnects, sending ran at 100 to
  230 KB/s at -93 to -100 dBm. One cell at -110 dBm still gave 4 to 8 KB/s, with the supply on. What raises the
  over-current flag is not known.
- **Changing the SIM** between Rakuten Mobile and IIJmio with the system running worked without a restart, once
  the settings were kept for each SIM.
- **Wi-Fi fixes found on the way,** which do not need the modem: joining on radar channels, 1080 (1087); the group key's
  renewal, 1081 (1088), eleven renewals, nine of them on one link of five hours; and sending at once on a quiet link,
  1082 (1089), a ping's reply after two idle seconds in 5 ms instead of about 955 ms.

### 2026-12-28: the port to Linux 7.4

All 26 patches are ported as 1065 to 1090. The release
profile builds with its modules and device trees, with the same three compiler warnings as without the patches, and
the Wi-Fi driver of the station profile compiles without any. The kernel, boot image and `gemini-base` packages build
from that kernel in an x86_64 container; the first run stopped when the emulated Alpine step crashed (QEMU,
segmentation fault), and a repeat without changes passed. The device tree nodes of the modem have no bindings yet, so
the schema checks were not run. **No 7.4 kernel with these patches has been booted.**

On gemini-pda-linux main the modem patches are 1081 to 1103: the Wi-Fi fixes 1087 and 1089 came in first as 1079
and 1080, and 1088 was left out because 1066 renews the group key already. A Wi-Fi-only Gemini's bootloader
hands over the same `ccci,modem_info_v2` as the 4G's, MD1 loaded with flags 5 and no error (read on one with
7.4.0-3, 2026-12-28), so the kernel can't tell the models apart. Patch 1104 leaves the modem's device tree nodes
disabled, and gemini-pda-arch gives a Gemini 4G a boot image that turns them on, chosen by `/etc/gemini/model`.
A Wi-Fi-only Gemini also has `md/` trees in nvdata, so without that the calibration service would have tried
to start its modem.

## Analysis

The steps that failed on the device were in the integration (a pin setting, the service's lock and stop handling, the
sleep mode, the claim on INFRACFG, one PMIC bit), not in the modem's start or its data path.

## Conclusion

`partial` — on one Gemini 4G (X25) with Linux 7.3.8, a fresh install registers the unit's own calibration at boot,
connects with Rakuten Mobile and IIJmio, reconnects after a restart, and carries data next to Wi-Fi. Not shown:
anything on 7.4, a completed s2idle on battery, and a Wi-Fi-only unit.

## Follow-up

- Boot the 7.4 port on a Gemini 4G, and repeat the connection, Wi-Fi and suspend checks.
- Boot the same image on a Wi-Fi-only unit: the modem must stay off, and nothing else may change.
- Write the missing device tree bindings of the modem's nodes.
