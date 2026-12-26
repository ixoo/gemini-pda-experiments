# Experiment: the nvdata store, what it holds and who reads it

## Record

| Field | Value |
| --- | --- |
| ID | `2026-12-26-gemini-nvdata-map` |
| Status | `completed` (offline analysis of the owner's private 2026-07-15 partition backup and the retained Gemian 2019 userspace; no device access, no write) |
| Subsystem | MediaTek NVRAM storage: `nvdata`, `nvram` (BinRegion), `proinfo`, `nvcfg`, `protect1`/`protect2`; consumers in Gemian's Android userspace |
| Device variant | Project Gemini (Gemian `3.18.41+`, MT6797X), one unit |
| Date(s) | 2026-12-26 |
| Investigator(s) | Julien Etienne |
| Tracking issue | Not yet assigned |

## Question

What is stored in `nvdata` and its companion partitions, which records are
per-unit identity or calibration and which are compiled defaults, which
Gemian/Android component reads each one, and what does mainline need from
any of it?

The per-block RE records of 2026-10-04 and the Wi-Fi contract work already
own several pieces: the Wi-Fi record format and its default comparison
([wifi contract](../2026-09-05-mt6797-wifi-contract/CALIBRATION_APPLICABILITY.md)),
the Bluetooth init script and address precedence
([Bluetooth audio RE](../2026-11-01-gemini-bluetooth-audio-re/README.md#f2-the-android-fw-init-script-is-eight-commands-fed-by-nvram)),
the GNSS TCXO record read by `mnld`
([GNSS RE F19](../2026-11-01-gemini-gnss-re/README.md#userspace-behaviour)) and the
modem's file server ([cellular RE](../2026-10-04-gemini-cellular-re/README.md)).
They are cited, not repeated. This record adds the whole-partition map and the
items nobody had placed yet.

## Inputs

- The private partition backup of
  [2026-07-14-mmc-partition-backup](../2026-07-14-mmc-partition-backup/README.md)
  (`artifacts/device-partitions/20260715T020041Z/` in the owner's checkout):
  `nvdata` (`p6`, 32 MiB ext4), `nvcfg` (`p5`), `protect1`/`protect2`
  (`p8`/`p9`), `nvram` (`p19`, 5 MiB raw) and `proinfo` (`p12`, 3 MiB raw).
  They were copied into a private scratch area, read with `debugfs`, and a
  journal replay on a copy (`e2fsck -fy`) changed no file. Image hashes stay
  private with the backup's manifest.
- The retained Gemian 2019 userspace (`artifacts/device-userspace/gemian-2019/`):

  | File | SHA-256 |
  | --- | --- |
  | `vendor/lib64/libcustom_nvram.so` | `9935dc14703788746c7a690ec14073f0a98ec7930a06702748420b47a0ddb67d` |
  | `vendor/lib64/libnvram.so` | `7ee7280eba16e7abad639e5a2c2f60fdc8ca8be7b5f57571ba6101449ddcc70f` |
  | `vendor/lib64/libfile_op.so` | `88540a7370cad359df0ae9f8a6bae2a1c2e3e088d2260a342354b7c65a07fc0c` |
  | `vendor/lib64/libhwm.so` | `0b6f7a82f5077aac7109037029ab73e65f76b500c1a84315677276bf681ff50c` |
  | `vendor/lib64/libbluetooth_mtk.so` | `bc8b255bb2a396e500b6db46e32d336383fb250e0823879e9e3cf4701884a7cc` |
  | `vendor/lib64/libaudiocustparam.so` | `0face170d40984bcf1a3232626ec118f90e725864dff66e71e833a389701d606` |
  | `vendor/lib64/libcam.hal3a.v3.nvram.so` | `8a8bf8f68cb13bff11b92fa3fd533ff63578b1ff05a439a34ff57fd282d95b22` |
  | `vendor/bin/nvram_daemon` (ARM32) | `1e1e62dd5a33a47f3bd48abe032fec8eba52ff0c92ac30cbe5efd2ba21c25838` |
  | `vendor/bin/ccci_fsd` (ARM32) | `688e9f4d3bca872b8d6db883fa4b268e57e40e212fe4d6cdc292da3c8b836cdf` |
  | `vendor/bin/mnld` | `ecae74f8a03094dc95a91878b13e924215b9e21c9173aa3153735c55641f2d71` |
  | `vendor/bin/meta_tst` | `335e054037f4fb2ebf91ed6ff9feebb020daf101e774338b8b5602367d10ce83` |

- The retained `lk` image (strings only).

Tools: `debugfs`/`e2fsck` 1.47, `llvm-objdump`, `readelf`, `strings`,
pyelftools, and [`nvdata_map.py`](nvdata_map.py) from this directory.

**Privacy.** The partitions hold the Wi-Fi MAC, the Bluetooth address, the
IMEI (encrypted in the modem store, plaintext in `proinfo`), the factory
barcode and per-unit modem RF calibration. None of those values, and no
record byte, hash or checksum, is in this repository. The map below gives
names, sizes, offsets, formats and "equal to the compiled default or not".
[`results/redacted-report.json`](results/redacted-report.json) is the script's
output for this unit and carries no value.

## Part 1: verified facts

### Where the data lives

- **F1. Six partitions make up the NVRAM store.**

  | Partition | Size | Format | Content on this unit |
  | --- | --- | --- | --- |
  | `nvdata` (`p6`) | 32 MiB | ext4, last mounted on `/nvdata` | All AP records, the modem's file store, and an `AllMap`/`AllFile` backup copy (F3–F6) |
  | `nvram` (`p19`) | 5 MiB | raw "BinRegion" | A second copy of `AllMap`/`AllFile` plus two log blocks (F7) |
  | `proinfo` (`p12`) | 3 MiB | raw | `PRODUCT_INFO` record at offset 0 (F8) |
  | `nvcfg` (`p5`) | 8 MiB | ext4 | Empty directories `ppl/` and `sensor/` only |
  | `protect1` (`p8`) | 8 MiB | ext4 | `md/MP0D_000` (4 B), `md/ST33A004` (2060 B), `md/ST6TA001` (728 B), `md3/MT01_000` (4 B) |
  | `protect2` (`p9`) | 12.5 MiB | ext4 | `md/ST33B004` (2060 B), `md/ST6TB001` (728 B): the B halves of the `protect1` pair |

- **F2. On Gemian, `/data/nvram` *is* `nvdata`.** Every vendor path is
  `/data/nvram/...`; `nvram_daemon` runs `cp fstab* -f /data/nvram/` at start,
  and `nvdata` holds `fstab.mt6797` written 2026-07-14, the day before the
  backup, so the two names are the same file system. `ccci_fsd` maps
  `/protect_f` and `/protect_s` to `protect1` and `protect2`.

### The nvdata tree

- **F3. Top level.** `APCFG/` (AP records, F4), `media/` (audio records),
  `md/` and `md3/` (modem stores, F6), `md_cmn/` (empty), `AllMap`
  (143,132 B), `AllFile` (1,947,576 B), `RestoreFlag` (4 B, `0x12345678`; `libfile_op`
  names it with `BackupFlag` and the `AllMapCheck`/`AllFileCheck` files), `fstab.mt6797`
  (3,546 B, a copy of Gemian's fstab, F2). Owners: root/`1000`, `media/`
  `1013:1005`, `md_cmn/` `1001:1001`. 1,217 files in all.

- **F4. The AP record table is compiled into `libcustom_nvram.so`.** Two
  arrays, `g_akCFG_File` (51 entries) and `g_akCFG_File_Custom` (25), of
  112-byte entries: path `char[70]`, version `char[4]`, then at `+76` record
  size, record count and default kind (`int32` each), and at `+88` a pointer to
  the compiled default (an ABS64 relocation to a named symbol). The LID is the
  index across both arrays (`iCustomBeginLID` 51, `iNvRamFileMaxLID` 76).
  `FILE_VER` on the unit (77 × 74-byte entries: header `NVRAM_VER_INFO`, then
  name `char[70]` + version `char[4]`) matches the library table entry by
  entry, so this library is the one that wrote the store.

- **F5. Each AP file is the record plus a 2-byte trailer `0xaa, check`.**
  The check adds even-indexed bytes and XORs odd-indexed ones, 8 bits, as
  modelled in [`wifi_nvram_storage.py`](../2026-09-05-mt6797-wifi-contract/scripts/wifi_nvram_storage.py)
  from `NVM_ComputeCheckNo`. Every AP and `media/` file on this unit passes,
  except `FILE_VER`, which has no trailer. Only 19 of the 76 AP LIDs exist as
  files: the library creates a file from its default the first time a client
  opens it, and nothing on Gemian ever opened the other 57.

  | LID | File | Record | Present | Compared with the compiled default |
  | --- | --- | --- | --- | --- |
  | 0 | `APCFG/APRDCL/FILE_VER` | 4 × 936 | yes | version list (F4) |
  | 1 | `APCFG/APRDEB/BT_Addr` | 64 | yes | no compiled array (built by `nvram_bt_default_value`); BD address in bytes 0–5 (F10) |
  | 2 | `APCFG/APRDCL/AUXADC` | 76 | yes | **identical** to `stADCDefualt` (nine values of 1000, then ten zeros) |
  | 3–8, 22–24, 26–50 | `media/CAMERA_*` (35 files) | 4 KiB–160 KiB | **no** | — |
  | 9, 10, 11, 19, 20, 21 | `UART`, `FACTORY`, `BWCS`, `MD_Type`, `EXT_MD_Type`, `SDIO` | 4–4096 | **no** | — |
  | 12, 13, 18 | `APCFG/APRDCL/HWMON_ACC`, `HWMON_GYRO`, `HWMON_PS` | 12 each | yes | no default; **all zero** |
  | 14 | `APCFG/APRDEB/OMADM_USB` | 16 | yes | identical |
  | 15, 16, 17 | `media/Voice_Recognize_Param`, `Audio_AudEnh_Control_Opt`, `Audio_VOIP_Param` | | yes | identical |
  | 25 | `APCFG/APRDCL/MD_SBP` | 24 | yes | identical |
  | 52 | `APCFG/APRDEB/GPS` | 52 | yes | identical to `stGPSConfigDefault` (`/dev/stpgps`, 26 MHz TCXO) |
  | 55 | `APCFG/APRDEB/WIFI` | 512 | yes | differs only in bytes 5–9, inside the MAC field `[4,10)`; same result as the [earlier comparison](../2026-09-05-mt6797-wifi-contract/CALIBRATION_APPLICABILITY.md) |
  | 56 | `APCFG/APRDEB/WIFI_CUSTOM` | 4 | yes | identical (zero) |
  | 59, 64, 65, 66, 75 | `media/Sph_Dual_Mic`, `Audio_ver1_Vol_custom`, `Audio_Hd_Record_Param`, `Audio_Hd_Record_Scene_Table`, `AUDIO_FUNC_SWITCH_Param` | | yes | identical |
  | 68 | `media/VibSpk_CompFlt` | 1260 | yes | **144 bytes differ**, in the first 0xea bytes and at 0x4e8 (filter coefficients; see H4) |
  | 61 | `APCFG/APRDEB/PRODUCT_INFO` | 1024 | not in `nvdata` | lives in `/dev/pro_info` (F8) |
  | other `media/Audio_*` | 12 LIDs | | **no** | — |

- **F6. The modem stores are opaque to the AP.** `md/NVRAM/` holds
  `CALIBRAT/` (919 files, 1.84 MB; prefixes `EL`, `EA`, `AV`, `UL`, `MT`,
  `ET`, `HM`, `ER`, `EN`, `EB` …), `NVD_DATA/` (177 files), `NVD_CORE/` (2),
  `NVD_IMEI/MP0B_001` (120 B) and an empty `IMPORTNT/`; `md3/NVRAM/` (the C2K
  modem) holds `CALIBRAT/` (91, mostly `MF*`) and `NVD_IMEI/` (3 `MC*`). Modem
  files do not use the AP trailer: none of the 1,193 ends in it (3 pass the
  check byte alone, by chance). The IMEI
  record has no zero byte and high entropy, and the plaintext IMEI from
  `proinfo` occurs nowhere in `nvdata`, `protect1` or `protect2`: the modem
  stores it encrypted. Nine `NVD_DATA` files carry 2026-07-14 times, so the
  modem was running and writing network state under Gemian then. Apart from
  those, `fstab.mt6797` and three AP files rewritten that day (`BT_Addr`,
  `AUXADC`, `MD_SBP`, all with unchanged content per F7), the tree carries
  the factory time.

### The backups

- **F7. `nvram` (`p19`) is the BinRegion, an exact second copy of the
  backed-up set.** Layout: `u32 AllMap size, u32 AllFile size, 0xffffffff`,
  `AllMap` at `0xc`, `AllFile` at `0x40000`, a further `AllMap` copy near
  `0x420000` behind the marker `dd cc bb aa`, then two 128 KiB blocks counted
  from the end (`nvram_misc_log_block_offset` 2 = `0x4c0000`,
  `nvram_check_exist_block_offset` 1 = `0x4e0000`), both starting `{{ZZ`. The
  misc log records two `BackupToBinRegion_all` runs: one with the RTC at its
  2010 reset value and one in late 2018. `AllMap` is a 52-byte header and
  1,022 entries of 140 bytes (`u32 flags = 7, u32 offset, u32 size,
  char[128] path`); the sizes sum to `AllFile`. The set is the 14 AP LIDs in
  `aBackupToBinRegion` that exist (`FILE_VER`, `BT_Addr`, `WIFI`,
  `WIFI_CUSTOM`, `GPS`, `AUXADC`, the three `HWMON_*`, `MD_SBP`), the modem's
  `CALIBRAT` and `NVD_IMEI` (917 + 1) and the C2K's (91 + 3). All 1,022
  entries are byte-identical to the live files, and the `nvram` copy is
  identical to `nvdata`'s `AllMap`/`AllFile`. `NVD_DATA`, `NVD_CORE` and
  `media/` are **not** backed up.

- **F8. `proinfo` holds `PRODUCT_INFO` (LID 61) at offset 0.**
  `g_new_nvram_lid` redirects LID 61 to `nvram_new_partition_name` =
  `/dev/pro_info`. In the 1024-byte record only two runs are non-zero: 63
  printable characters at `0x0` (the factory barcode; `aRecordCallerList`
  names `Barcode` and `IMEI`) and 8 bytes at `0x40` that are packed BCD with
  one `0xF` filler nibble, the shape of a 15-digit IMEI. The rest of the 3 MiB
  partition is zero.

### Who reads what on Gemian

- **F9. `nvram_daemon` replays calibration into the kernel at boot.** It
  waits for `NVM_Init`, sets `service.nvram_init`, then: opens the AUXADC LID
  and writes it to `/dev/mtk-adc-cali` by `ioctl`; reads `WIFI` and logs
  `ucSupport5GBand`/`ucEnable5GBand`; reads `WIFI_CUSTOM`, `PRODUCT_INFO` and
  `BT_Addr` (it logs every `ap_nvram_btradio_struct` field: BDAddr, Voice,
  Codec, Radio, Sleep, BtFTR, TxPWOffset, CoexAdjust); and through `libhwm`
  reads `HWMON_ACC`, `HWMON_GYRO` and `HWMON_PS` and pushes them with
  `gsensor_set_cali`, `gyroscope_set_cali` and `alsps_set_cali` on
  `/dev/gsensor`, `/dev/gyroscope` and the ALS/PS node. On this unit the
  three sensor records are zero and AUXADC is the compiled default, so those
  pushes carry no per-unit value.

- **F10. Consumers by record.**

  | Record | Reader on Gemian | Kernel path |
  | --- | --- | --- |
  | `WIFI` (MAC, 5 GHz flags, power tables) | gen3 WLAN driver; `nvram_daemon` for the band property; `meta_tst` for factory writes | already read by mainline's `mac` module from `/nvdata` ([firmware doc](https://github.com/ixoo/gemini-pda-mainline/blob/main/docs/hardware/firmware.md)) |
  | `BT_Addr` (BD address at 0–5, radio and offset fields after it) | `libbluetooth_mtk.so` (`bt_read_nvram`, HCI `0xFC1A`/`0xFC79`), `nvram_daemon` | none |
  | `GPS` | `mnld` | none |
  | `md/NVRAM/CALIBRAT/ML4A_000` (16 B + 2) | `mnld` reads it directly as TCXO calibration (`co`, `c1`, `initU`, `lastU`) | none |
  | `/nvcfg/almanac.dat` | `mnld` | absent on this unit |
  | `AUXADC` | `nvram_daemon` | `/dev/mtk-adc-cali` ioctl |
  | `HWMON_*` | `nvram_daemon` via `libhwm` | sensor cali ioctls |
  | `media/*` | `libaudiocustparam.so` (speech, VoIP, HD record, gain, volume, compensation filters) | none, AFE parameters via the HAL |
  | `media/CAMERA_*`, `/nvcfg/camera` | `libcam.hal3a.v3.nvram.so`, factory CCT via `meta_tst` | none; none exist on this unit |
  | `md*/`, `protect_f`, `protect_s`, BinRegion restore | `ccci_fsd` serves them to the modem over `/dev/ccci*_fs`; `libnvram` restores from the BinRegion on a clean boot | CCCI |
  | `PRODUCT_INFO` | `nvram_daemon`, `meta_tst` | none found |

  In the ML4A record, `c1`, `initU` and `lastU` are non-zero on this unit and
  `co` is zero.

- **F11. Identity summary.** Per-unit identity lives in four places: the
  Wi-Fi MAC (`WIFI` bytes 4–9), the BD address (`BT_Addr` bytes 0–5, same
  IEEE OUI as the Wi-Fi MAC and not the controller's placeholder
  `00:00:46:02:79:01`), the IMEI (encrypted in `md/NVRAM/NVD_IMEI`,
  plaintext BCD in `proinfo`) and the barcode (`proinfo`). Mainline Wi-Fi logs
  already show the MAC from `WIFI` bytes 4–9 in stored order (checked
  privately against retained kernel logs).

- **F12. Per-unit calibration the AP side could use is limited to
  `ML4A_000`.** Wi-Fi, GPS, AUXADC, sensor and every present audio record
  except `VibSpk_CompFlt` equal compiled defaults or zero. No camera record
  exists. The modem's `CALIBRAT` set (1,010 files) is per-unit RF calibration,
  but only the modem firmware reads it.

## Part 2: hypotheses, ranked by value per device minute

"Gemian read" means one bounded, read-only session on the stock system under
a fresh owner approval. Nothing here writes a partition.

1. **H1. Mainline Bluetooth gets the unit's address from `BT_Addr` bytes 0–5
   in stored order (F10, F11).** The controller answers with the shared
   placeholder ([Bluetooth record](../2026-11-02-gemini-bluetooth/README.md)), so a boot unit that
   reads `/nvdata/APCFG/APRDEB/BT_Addr` (or the card's private copy, as for
   `WIFI.storage`), checks the `0xaa`/check trailer and runs
   `btmgmt public-addr` gives each unit its own address. Stored order is the
   display order: bytes 0–2 equal the Wi-Fi MAC's OUI in its stored order.
   Test: a Gemian read of `hciconfig hci0` compared privately with the
   file; then one mainline boot with the unit, checking `bluetoothctl show`.
   Confidence: high. It is the only identity item mainline is missing.
2. **H2. `ML4A_000` is the unit's TCXO calibration, and feeding it to the
   GNSS daemon shortens a cold start (F10, F12).** Test: two cold starts each
   with and without the record's `c1`/`initU`/`lastU` in the
   [GNSS daemon](../2026-11-10-gemini-gnss-daemon/README.md), same sky.
   Confidence: medium on the meaning (the field names come from `mnld`'s
   logs), low on a measurable gain.
3. **H3. A second Gemini differs from this one only in the four identity
   items, the modem `CALIBRAT`/`NVD_*` stores and `ML4A_000`.** If so, a
   release image needs no per-unit data beyond the MAC and BD address. Test:
   run `nvdata_map.py` on a second unit's dump (a community volunteer) and
   compare the redacted reports. Confidence: medium-high from the default
   comparison.
4. **H4. `VibSpk_CompFlt` was written from a different build's default, not
   tuned per unit.** Its file time is the factory time, like the rest. Test:
   the H3 comparison; same bytes on two units means a build default. Low
   value: mainline audio does not read it.
5. **H5. LK's `androidboot.serialno` does not come from `proinfo`.** LK
   carries the `pro_info` and `nvram` partition names, but no reader was
   traced. Test: a Gemian read of `/proc/cmdline`, compared privately with the
   barcode. Low value for mainline.

## H1 result: the unit's own address (2026-12-26)

**Change.** [Patch 1058](https://github.com/ixoo/gemini-pda-linux/blob/main/patches/v7.3.8/1058-Bluetooth-btmt6797-take-the-address-from-the-unit-s-.patch)
(gemini-pda-linux `f2846c8`): at each setup `btmt6797` loads
`mediatek/mt6797/BT_Addr.storage` (nvdata's `BT_Addr`, 66 bytes), checks the
`0xaa`/check trailer, refuses zero, group and the two placeholder addresses, and
sends bytes 0–5, reversed into `bdaddr_t`, with `0xFC1A`. Without a usable record
the controller keeps its placeholder. gemini-pda-arch `796bf74`: the installer
copies the record beside `WIFI.storage`; linux-gemini 7.3.8-5 and gemini-boot
7.3.8-10 carry the kernel (trial run 51991925886, not released).

**Deployment.** On the owner's card, before: kernel `7.3.8-4-gemini-a53-release`,
`hci0` answered with the placeholder. The record was copied once from `nvdata`
(`p6`, already read-only, mounted `ro,noload`, unmounted after; 66 bytes, mode
0600). `gemini-boot` 7.3.8-10 was installed with `pacman -U`; its hook wrote
boot2 through `flash-boot` with a verified readback. Clean power-off; the owner
selected boot2.

**Observation.** Boot `0c8342b6`, kernel `7.3.8-5-gemini-a53-release`. The
controller's address equals record bytes 0–5 in stored (display) order, before
and after power-on; its OUI equals the Wi-Fi MAC's. No record warning in the
kernel log. A 12 s classic inquiry (`btmgmt find -b`) started and found no
discoverable device; a default `find` is refused with "Not Supported", as
expected with LE hidden (patch 0700). Bluetooth was left powered off. Values
compared on the device and never printed.

**Owner's test, same boot.** The owner re-paired the headset (paired before
under the placeholder) and played audio over Bluetooth: it worked, by the
owner's report.

**Not shown.** The installer path on a fresh card, and a second unit. Cards
installed before this change get no record from an update.

## Consequences for mainline (no changes applied here)

- Keep `nvdata` read-only. The BinRegion (F7) can restore the backed-up AP
  LIDs and the modem calibration on Gemian, but not the modem's `NVD_DATA`
  or the audio records, and a lost IMEI or calibration cannot be recreated
  without the factory.
- Wi-Fi: nothing new; mainline already reads the record, and its only
  per-unit field is the MAC.
- Bluetooth: add the address step of H1.
- GNSS: optionally read `ML4A_000` (H2).
- Sensors, AUXADC, camera and audio need nothing from `nvdata`.
- Cellular: the modem needs the whole `md*/`, `protect1/2` and BinRegion set
  served as `ccci_fsd` does; that stays with the
  [cellular record](../2026-10-04-gemini-cellular-re/README.md).

## Validation

- `debugfs` listings of all four ext4 partitions; the journal replay on a
  copy changed no file.
- `python3 -I nvdata_map.py --tree … --lib libcustom_nvram.so --binregion
  nvram.img --proinfo proinfo.img` reproduces
  [`results/redacted-report.json`](results/redacted-report.json).
- Consumer facts come from strings, dynamic symbols and the disassembly of
  `NVM_ComputeCheckNo`, plus the decompiled `mnld` already in the private
  GNSS research.
