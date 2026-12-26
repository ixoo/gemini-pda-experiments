# Experiment: faster GPS fixes from kept orbits

## Record

| Field | Value |
| --- | --- |
| ID | `2026-12-26-gemini-gnss-kept-orbits` |
| Status | `running` (offline result in; the outdoor comparison waits for the owner) |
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
satellites are tracked and timed.

## Provenance and environment

- Daemon: gemini-pda-arch `1bf462c`, `gnss-mt6797d` 3. Kernel and boot image unchanged
  for this: `7.3.8-5-gemini-a53-release` (gemini-boot 7.3.8-10).
- Captures: private, under the owner's `artifacts/`; they hold position and stay there.

## Safety assessment

The daemon writes one file, `/var/lib/gnss-mt6797/orbits.json` (systemd
`StateDirectory`), holding satellite ephemerides only: the satellites' public broadcast,
no position, time of a fix or device identity. A missing, stale or unreadable file means
a cold start, as before. The comparison switches the GPS radio on and off; it is the
owner's request and runs only when started.

## Associated code

- [`gnss-mt6797d`](https://github.com/ixoo/gemini-pda-arch/blob/main/packages/gnss-mt6797d/gnss-mt6797d):
  `--orbits FILE` (default above, `""` keeps none); logs `N orbits kept from the last run`
  and `first fix after S s`, counted from the setup frames.
- [`test-offline.py`](https://github.com/ixoo/gemini-pda-arch/blob/main/packages/gnss-mt6797d/test-offline.py):
  two new checks, below.
- [`ttff-compare`](ttff-compare): the outdoor comparison, `sudo sh ttff-compare [PAIRS]`.
  It alternates a start with the orbits file deleted and a start right after with it,
  each to the first fix or 300 s, and prints times only.

## Offline result (2026-12-26)

- `test-offline.py` with the retained T4 host capture and step 6's outdoor capture: all
  13 checks pass. New: 7 orbits kept and fresh at the capture's start, none 3 h later;
  the replayed first fix came at read 106 with them, 158 without.
- The 2026-12-13 run replayed twice: cold, first fix at 192 s; with the orbits that run
  ended with, at 110 s. Fix times agree with the capture's clock within 0.6 s both ways.
- Missing, garbage and 3-hour-old files load no orbit.

This replays the same bytes, so the satellites were found at the same times; a real
restart can find them later or sooner. Next-day starts are not helped: ephemerides
older than 2 h are dropped.

## Outdoor comparison

Waiting for the owner.

## Not shown

TCXO calibration (H2) on this path; downloaded broadcast orbits for starts after more
than 2 h; GLONASS and BeiDou, which the daemon does not use.
