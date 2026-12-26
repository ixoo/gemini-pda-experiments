# Experiment: faster GPS fixes from kept and downloaded orbits

## Record

| Field | Value |
| --- | --- |
| ID | `2026-12-26-gemini-gnss-kept-orbits` |
| Status | `completed` (offline and one outdoor comparison; release pending) |
| Subsystem | GNSS host daemon `gnss-mt6797d` |
| Device variant | Project Gemini, one unit |
| Date(s) | 2026-12-26 |
| Investigator(s) | Julien Etienne |
| Tracking issue | Not yet assigned |

## Question or hypothesis

The owner wants faster fixes. The [nvdata map](../2026-12-26-gemini-nvdata-map/README.md)
proposed (H2) feeding the unit's TCXO record `ML4A_000` to the GNSS daemon.

**Why not H2 first.** That record was an input of Gemian's `mnld`/`libmnl` engine.
[`gnss-mt6797d`](https://github.com/ixoo/gemini-pda-arch/tree/main/packages/gnss-mt6797d)
replaces that engine, and where `libmnl` passes the oscillator offset to the DSP is
not mapped ([driver notes](https://github.com/ixoo/gemini-pda-mainline/blob/main/docs/hardware/gemini-gnss-driver.md)),
so there is no place to put it yet. And a calibration only narrows the frequency
search, which was not the slow part: in the owner's
[2026-12-13 outdoor run](../2026-11-10-gemini-gnss-daemon/README.md#open-sky-the-first-position-on-mainline-and-google-maps-2026-12-13),
replayed from its private capture, three GPS satellites were tracked by 17 s and had
complete orbits by 42 s. The fourth was tracked at 77 s and its orbit was complete at
192 s, the first fix.

**Hypothesis.** Keeping the decoded ephemerides and using them at the next start, while
they are within their 2 h fit, removes the orbit wait: a restart then fixes once four
satellites are tracked and timed. Downloading current ephemerides at start does the same
for a start after any pause, when the Gemini is online (the owner chose this,
2026-12-26, "if internet is available").

## Provenance and environment

- Daemon: gemini-pda-arch `b707197`, `gnss-mt6797d` 4. Kernel and boot image unchanged
  for this: `7.3.8-5-gemini-a53-release` (gemini-boot 7.3.8-10).
- Captures: private, under the owner's `artifacts/`; they hold position and stay there.

## Safety assessment

The daemon writes one file, `/var/lib/gnss-mt6797/orbits.json` (systemd
`StateDirectory`), holding satellite ephemerides only: the satellites' public broadcast,
no position, time of a fix or device identity. A missing, stale or unreadable file means
a cold start, as before. The comparison switches the GPS radio on and off; it is the
owner's request and runs only when started.

The download is off unless `/etc/conf.d/gnss-mt6797` says `GNSS_ASSIST=on`. The source
is BKG's merged broadcast file from the IGS real-time streams,
`igs.bkg.bund.de/root_ftp/IGS/BRDC/YYYY/DDD/BRDC00WRD_S_YYYYDDD0000_01D_MN.rnx.gz`,
renewed every 15 minutes, public, no account, about 1.1 MB. BKG sees the device's
address and when its GPS starts, nothing about position. It runs in the background; any
failure is logged and the start goes on without it.

## Associated code

- [`gnss-mt6797d`](https://github.com/ixoo/gemini-pda-arch/blob/main/packages/gnss-mt6797d/gnss-mt6797d):
  `--orbits FILE` (default above, `""` keeps none) and `--assist on|off|URL`; logs
  `N orbits kept from the last run`, `N orbits downloaded, M used` and `first fix after S s`,
  counted from the setup frames.
- [`test-offline.py`](https://github.com/ixoo/gemini-pda-arch/blob/main/packages/gnss-mt6797d/test-offline.py):
  three new checks, below.
- [`ttff-compare`](ttff-compare): the outdoor comparison, `sudo sh ttff-compare [ROUNDS]`.
  Each round starts the GPS three ways: no orbits (file deleted, no download), right
  after with the orbits that start kept, and file deleted with a download. Each runs to
  the first fix or 300 s; it prints times only. It sets the download per start with a
  runtime drop-in it removes at the end.

## Offline result (2026-12-26)

- `test-offline.py` with the retained T4 host capture and step 6's outdoor capture: all
  14 checks pass. New: 7 orbits kept and fresh at the capture's start, none 3 h later;
  the replayed first fix came at read 106 with them, 158 without.
- The 2026-12-13 run replayed twice: cold, first fix at 192 s; with the orbits that run
  ended with, at 110 s. Fix times agree with the capture's clock within 0.6 s both ways.
- Missing, garbage and 3-hour-old files load no orbit.
- Download: BKG's file for 2026-12-14 gave 32 fresh GPS ephemerides at the capture's
  start. The eight satellites decoded on air in that run have the same orbits from it:
  positions and clocks agree to under a millimetre 10 minutes after toe. Replayed with
  only the downloaded orbits, the first fix came at 110 s, like the kept ones. A live
  download from the Mac took 1.8 s and gave 32; a bad URL logs the HTTP error. A
  RINEX round trip of the decoded orbits is a new `test-offline.py` check.

This replays the same bytes, so the satellites were found at the same times; a real
restart can find them later or sooner. Without a download, a start more than 2 h after
the last is cold: older ephemerides are dropped.

## Outdoor comparison (2026-12-26)

Boot `0c8342b6`, kernel `7.3.8-5-gemini-a53-release`, `gnss-mt6797d` 4-1 (trial run
52003268547), `GNSS_ASSIST=on`. The owner put the Gemini outdoors under open sky, on
home Wi-Fi, battery at 91 %. The custodian started `ttff-compare 3` over SSH as a
transient unit under `systemd-inhibit --what=sleep:idle:handle-lid-switch`, which ended
with it. 20:38 to 20:45 UTC, one place, the device still. Times are the daemon's
"first fix after", counted from the setup frames.

| Round | No orbits | Kept orbits | Downloaded orbits |
| --- | --- | --- | --- |
| 1 | 49 s | 23 s (4 kept) | 14 s (32 downloaded) |
| 2 | 44 s | 24 s (4 kept) | 21 s (32 downloaded) |
| 3 | 49 s | 48 s (4 kept) | 20 s (32 downloaded) |
| Median | 49 s | 24 s | 20 s |

Every start fixed; each download succeeded. The kept file held only 4 orbits, those the
cold start before it had completed in under a minute, so round 3's kept start waited for
a fifth satellite's orbit as a cold start would. Downloaded orbits cover every
satellite, and were the fastest and steadiest.

The cold starts took 44 to 49 s here, against 192 s on 2026-12-13 with the same cold-start
code, so conditions at each place and time made that difference, not this change; each
run is one place and one unit. The setup frames and DSP boot before the count add about 1 s.
Positions were not read or kept.

## Not shown

TCXO calibration (H2) on this path; a search list ordered by visibility, which the
downloaded orbits and a kept position would allow (stock does it); GLONASS and BeiDou,
which the daemon does not use.
