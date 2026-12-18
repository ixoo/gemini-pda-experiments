# Experiment: deep SPM suspend as the station's daily suspend on MT6797

## Record

| Field | Value |
| --- | --- |
| ID | `2026-11-30-mt6797-deep-suspend-daily` |
| Status | `running`: deep SPM suspend is the station's daily suspend since gemini-base 75 (2026-12-07); overnight on image 143 about 60 mA average (8.28 h asleep, 49 re-sleeps); about 47 mA asleep on images 154 and 155 with CPU0 powered down, 1 mA less with the A53 rail at its floor, gap to D3's 41-45 mA not traced; suspends after SODI hung 5 times of 10 with CPU0 kept powered and returned 14 of 14 with it powered down, so `gemini-sodi` is on again since 2026-12-12; 0879's CPU0 timer backstop never fired, so recovery is unproven; a timer wake now idles back to sleep with Noctalia 5.7.0-1.1 |
| Subsystem | System suspend, SPM `mem` program, `mt6797-spm-sleep` module, s2idle, systemd sleep |
| Device variant | Named Gemini PDA development unit, mainline station on boot2, card-32 Arch root |
| Date(s) | 2026-11-30 to 2026-12-12 |
| Investigator(s) | Julien Etienne |
| Tracking issue | none; [roadmap](https://github.com/ixoo/gemini-pda-mainline/blob/main/docs/ROADMAP.md) section 2, Power |

## Question or hypothesis

Can the vendor's SPM `mem` suspend program (Route A, S1 in the
[cpuidle record](../2026-11-07-mt6797-cpuidle/README.md#s1-implementation-2026-11-08))
serve as the station's unattended daily suspend, how much does it draw over
a night, and does it coexist with the SODI idle state?

This record was split out of the cpuidle record on 2026-12-10; the
observations below were moved unchanged. In them, "above" refers to the
cpuidle record (S1, D3) and to the "Suspend stall" entry, now in the
[SODI record](../2026-11-13-mt6797-sodi-idle/README.md#daily-use-the-path-its-risks-and-a-soak-proposed-2026-11-24).

## Summary

- **s2idle never froze the tick.** The 2026-11-24 "suspend stall" was a
  journald read-time artefact; the real defect is that s2idle never
  suspended timekeeping, because CPUs 1-7 have no cpuidle driver and
  CPU0's states had no `->enter_s2idle`.
- **Deep SPM suspend is the daily suspend.** 0873 re-sleeps after a PCM
  timer period with no wakeup pending; gemini-base 75 (2026-12-07) makes
  `deep` the default. The first real sleeps measured on the station
  followed, with USB, Wi-Fi, Bluetooth and CPUs 0-7 back.
- **Draw.** Overnight on image 143: about 60 mA average over 8.28 h with
  49 timer re-sleeps. Five 600 s windows on 2026-12-09: about 54 mA,
  unchanged within about ±1 mA by `pmic_modes` or unloading the camera,
  sensor, touch, haptic, LED, decoder, Bluetooth and FM groups. The gap to
  D3's 41-45 mA is not traced; the display, GPU and audio drivers and D3's
  other differences are untested. On 2026-12-12, with CPU0 powered down and
  the awake part left out, seven 600 s windows drew 46.3-47.8 mA; holding the
  A53 rail at its floor saved 1.0 mA on average, too little for a sleep hook.
- **SODI then deep suspend hangs.** Idle suspends after SODI residency
  returned 0 of 3, then 1 of 2 in a console capture; every suspend without
  SODI residency returned. The hang
  lies between the CPU step and the resume (a watchdog-kept console
  record). With CPU0 powered down at entry (1041, the default since
  2026-12-11), 14 of 14 suspends after SODI returned, one of 9.79 h, against 5
  hangs of 10 with it kept powered. `gemini-sodi` is unmasked since
  2026-12-12.
- **0879's CPU0 timer backstop (image 145):** 4 of 4 idle suspends after
  8,946 SODI entries returned on the PCM timer, and the backstop never
  fired, so it is shown to leave normal suspends alone but not to recover
  a hang.
- **A timer wake goes back to sleep** since Noctalia 5.7.0-1.1 re-arms its
  idle behaviours on resume
  ([arch-root record](../2026-11-06-gemini-arch-root/README.md#the-roots-first-full-upgrade-and-noctalia-570-noctalia-570-11-owner-2026-12-09)).

## Observations

**The suspend stall was a log artifact; s2idle never froze (custodian,
image 140, boot `66234876`, 2026-11-30 and 2026-12-07).** This withdraws
the "Suspend stall" entry and its correction above (2026-11-24).

- **Observation.** Every stall figure came from journal timestamps
  (`journalctl -o short-monotonic` or wall time). journald stamps a
  kernel line when it reads it, and it read the sync line only after the
  wake. The kernel's own timestamps (`dmesg`, `_SOURCE_MONOTONIC_TIMESTAMP`)
  show the sync finishing 0.12 s after "PM: suspend entry" on 2026-11-30
  (journal: 46 min) and 0.04 s after it on 2026-12-07 (journal: 3 min).
  An ftrace of that suspend (`workqueue:*`, `sched:*`, `timer:*`, `ipi:*`)
  shows `pm_fs_sync_work_fn` queued, its kworker woken on CPU4 by IPI and
  run within 50 µs.
- **SODI.** The 2026-11-30 suspend was on a cold boot whose SODI usage
  stayed 0, so the boot-with-SODI-never-entered check is done; there was
  no stall to discriminate.
- **The real defect.** After every suspend, `CLOCK_BOOTTIME` minus
  `CLOCK_MONOTONIC` stayed 0.0 s, and no `timekeeping_freeze` trace event
  fired, so timekeeping was never suspended. The station sat in the
  s2idle loop with ticks running until the lid or a key woke it; it slept
  in the sense of user space being frozen, not in power. This held with
  CPUs 0-7 online (2026-11-30, 2026-12-07) and with CPU0 alone
  (2026-12-07, 30 min, 1191 `arch_timer` interrupts).
- **Why, from the 7.1 source.** `tick_freeze()` suspends timekeeping only
  when every online CPU has entered it (`kernel/time/tick-common.c:519-541`).
  It is called from `enter_s2idle_proper()`, which runs only for a state
  with an `->enter_s2idle` callback (`drivers/cpuidle/cpuidle.c:100`,
  `:166`). CPUs 1-7 have no cpuidle driver and take `default_idle_call()`
  (`kernel/sched/idle.c:196-199`), and neither of CPU0's states in
  `mt6797-spm-sleep` has `->enter_s2idle`.
- **Consequences.** gemini-base 73's pre hook (bring CPUs back) fixed
  nothing and can be dropped. "Suspend saves little" on the trip card is
  this defect. Also measured: radio power-off alone with a 1 s logger kept every
  timer on schedule for 305 s (2026-12-07), which only showed the radios
  are not involved.
- **Ways forward, not decided.** The SPM `mem` suspend (`deep`, S1 above;
  about 41-45 mA on D3, with the USB, thermal and charger-wake fixes
  0681, 0683, 0685 and 0686 in the series) is the measured low-power path;
  its PCM wake timer (`timer_sec`, 1-600 s) wakes it at least every 10 min,
  so systemd needs a re-suspend after a timer wake with the lid closed.
  Or give s2idle a frozen tick: an `->enter_s2idle` on the WFI state
  and a WFI-only cpuidle device for CPUs 1-7.

Raw traces private (`artifacts/card-32/66234876/`).

**Deep SPM suspend as the station's suspend (custodian, 2026-12-07).**
Owner's choice after the correction above: the SPM `mem` path, with s2idle
fixed as a fallback.

- **0873** (module): when only the PCM timer ends a `mem` period (`r12`
  `0x1`) and no wakeup is pending, `spm_enter()` runs the program again
  before any device resumes (`timer_resleep`, default on). **0874**
  (module): the WFI state gets `->enter_s2idle`, so s2idle can freeze the
  tick with CPU0 alone. Both compile with W=1 and no warning; checkpatch
  reports only the missing sign-off.
- **Image 141** (boot2 `3f70c5d2…`): image 140 with only
  `mt6797-spm-sleep.ko` changed (`46112b33…` to `da60ba74…`), from Buildbox
  package `6af43a25…` at `6a71b1150`, whose `Image.gz` matches image 140's.
  The module cannot be swapped live (its cpuidle owner reference), and
  `/usr/lib/modules` is filled from the boot image, hence an image. Written
  by `flash-boot2` from the station, verified by full readback.
- **Deep on image 140** (boot `66234876`, runtime `MemorySleepMode=deep`,
  `timer_sec=600`): one lid close of about 3 minutes entered `deep`,
  returned on the lid (`r12=0x40`), and BOOTTIME moved 190 s ahead of
  MONOTONIC: the first real sleep measured on this station. USB answered
  at the replug (the November defect stays fixed), Wi-Fi rejoined,
  Bluetooth came back.
- **0873 on image 141** (boot `15fab5b5`, `timer_sec=60`): one lid close of
  about 5.5 minutes: `wake: after 5 timer periods slept again`, then one
  resume on the lid, BOOTTIME 335 s ahead of MONOTONIC, Wi-Fi, Bluetooth
  and CPUs 0-7 back, taint 0.
- **Not measured:** the draw (the cable was back before the counter was
  read; D3's 41-45 mA stands), 0874's s2idle freeze, a long or
  overnight deep suspend, and the Wi-Fi `-110` at the sleep hook.
- **gemini-base 75 installed** (`28433900…`, from `6a5ed7df`, image 141,
  boot `15fab5b5`): with nothing set by hand, one lid close of about
  11 minutes entered `deep`, slept again after 1 timer period (600 s),
  resumed once on the lid; BOOTTIME gained another 671 s on MONOTONIC;
  Wi-Fi, Bluetooth and CPUs 0-7 back, taint 0. Deep suspend is the
  station's daily suspend.
- **Overnight deep suspend on image 143** (boot `56315b76`, gemini-base
  76, cable out, `timer_sec=600`, `timer_resleep` on, the consys default
  that leaves the WLAN firmware running at unload): one lid close from
  02:48 to 11:06 UTC on 2026-12-08. `wake: after 49 timer periods slept
  again`, then one resume on the lid (`r12=0x40`); BOOTTIME gained
  29,797 s on MONOTONIC (8.28 h asleep of 8.29 h), `suspend_stats` 2
  passed, 0 failed. The fuel gauge `charge_now` fell 500,410 µAh
  (`charge_counter` the same), capacity 98 % to 84 %: **about 60 mA
  average** over the night. Not like for like with D3's 41-45 mA: D3 had
  the radios unloaded, CPUs 1-7 offline and windows of 60-300 s; image 143
  suspends with 68 modules loaded (display, GPU, camera, touch, sensors,
  Bluetooth, audio) and `pmic_modes` off. The skipped WLAN stop is not the
  cause: the CONSYS unload switches VCN33-WIFI, CONN, VCN28 and VCN18 off on
  every path (read in source). Which loaded driver costs the difference is
  not measured.
- **Draw by driver group on image 143** (boot `94113c70`, 2026-12-09,
  owner-approved, cable out, lid open, idle inhibited): five deep suspends
  started over Wi-Fi, each woken by the PCM timer after 600 s
  (`timer_resleep` off). A script on the station read the fuel gauge just
  before `systemctl suspend` and as soon as BOOTTIME moved, so each window
  holds about 4 s awake (604 s wall, 600.4 s asleep).

  | Run | Change | Δcharge (µAh) / wall (s) | Average |
  | --- | --- | --- | --- |
  | R0 | none (68 modules) | 9,129 / 605 | 54.3 mA |
  | R1 | `pmic_modes=Y` | 9,112 / 604 | 54.3 mA |
  | R2 | camera, sensors, touch, haptic, LED, decoder unloaded | 8,920 / 604 | 53.2 mA |
  | R3 | R2 plus Bluetooth, FM and `rfcomm` unloaded | 9,039 / 604 | 53.9 mA |
  | R4 | all reloaded | 9,050 / 604 | 53.9 mA |

  Every run resumed with no error; the unloads and reloads logged nothing.
  Analysis: none of these groups, and not the PMIC sleep modes, explains
  the gap to D3's 41-45 mA; the spread is within about ±1 mA. The
  overnight 60 mA is about 6 mA above these windows, which may be the 49
  timer wakes (not measured separately). Still untested: the display, GPU
  and audio drivers (held by the session), and D3's other differences
  (CPUs 1-7 offline before suspend, the hand-staged vendor program).
- **A hang after the draw test** (boot `94113c70`, image 143): the idle
  auto-suspend that followed, 8 min after `cpus-dark` (screen off, CPUs
  1-7 offline, SODI enabled), began a deep suspend at 2,432 s and never
  returned; the journal ends at `PM: suspend entry`. Found about 20 h
  later at 25 % (95 % before): about 120 mA average, so it hung partway
  and then drew more. No pstore record. The WLAN stop was skipped, so no
  HIF register write preceded this hang.
- **0878 on the station** (image 144, boot2 `26496364…`, boot `7299efc7`,
  2026-12-09, owner-approved): image 143 with only `mt6797-spm-sleep.ko`
  changed (`953fbf60…`). With `reserve_pct=99` and `timer_sec=60` the
  driver logged `suspend: battery wake after 60 s`, the PCM timer woke it
  (`r12=0x1`) and the station woke fully, as designed. The next idle
  auto-suspend (screen off and `cpus-dark` 8 min earlier) hung; neither
  the lid nor the power key woke it.
- **Which part of the idle path** (boots `9e520f02` and `1f882f0d`, cable
  out, every suspend woken by the 60 s battery period):

  | Before the deep suspend | Suspends | Came back |
  | --- | --- | --- |
  | Screen on, CPUs 0-7 online | 2 | 2 |
  | Screen on, CPUs 1-7 offline, SODI disabled | 3 | 3 |
  | Screen on, CPUs 1-7 offline, SODI enabled, 300 s idle (SODI entered 0 times) | 3 | 3 |
  | Natural idle: screen off, `cpus-dark`, SODI enabled, 8 min, idle suspend | 1 | 0 |
  | Natural idle as above with SODI disabled (`gemini-sodi` stopped) | 1 | 1 |

  With the 94113c70 and 7299efc7 hangs, idle suspends after SODI
  residency stand at 0 of 3; every suspend without SODI residency
  returned (9 of 9 here, plus the draw test's 7 and the overnight lid
  suspend). Analysis: the hang follows time in the SODI idle state before
  a deep suspend; CPU hotplug and the panel being off are cleared by the
  rows above. The single no-SODI natural idle is one run. Owner decision
  (2026-12-09): `gemini-sodi` is masked on the station until the SODI to
  deep-suspend handoff is fixed.
- **Where the hang stops** (boot `40530f56`, image 144, 2026-12-09,
  owner-approved, cable out, natural idle, SODI enabled, 15 s battery
  period). For this boot the TOPRGU watchdog was released from Linux by a
  magic close and a temporary `systemd-sleep` hook armed it for 31 s
  before each suspend and disarmed it after, with `console_suspend` off and
  console log level 8, so a hang ends in a warm reset that keeps the
  ramoops console record. A self-test first confirmed that a watchdog reset
  keeps the record (read back through Gemian). Round 1: SODI entered 2,081
  times, then the idle suspend returned on its timer. Round 2: the idle
  suspend hung and the watchdog reset the station. The record ends at
  `Disabling non-boot CPUs ...` with CPUs 1-7 already offline from
  `cpus-dark`; every device had suspended and the driver had logged its 15 s
  battery period. In a returning suspend nothing is printed between that
  line and `Enabling non-boot CPUs ...`. Analysis: the hang lies between
  the CPU step and the resume, that is in `syscore_suspend`, the program
  run in `spm_enter` or `syscore_resume`; the most likely reading is that
  the deep program did not return after SODI residency, since the suspend
  scenario, unlike a SODI period, has no CPU0 timer backstop. Not yet
  shown which. The hook was removed and `gemini-sodi` masked again
  afterwards.
- **A timer wake stays awake** (same boot): after round 1's timer wake the
  session lit the screen and its idle behaviours did not fire again, so
  the station stayed awake with the screen on until a key press. With 0878
  a battery-period wake on its own therefore does not lead back to a
  suspend.
- **0879 on the station** (image 145, boot2 `a3aa6824…`, image 144 with
  only `mt6797-spm-sleep.ko` changed to `e5e70edb…`; boot `ab49b33c`,
  2026-12-09, owner-approved, cable out). Same setup as the capture above
  (SODI enabled through sysfs for this boot, 15 s battery period, watchdog
  hook, console kept): four natural-idle rounds, 8,946 SODI entries in all,
  and four idle suspends, each returned by the PCM timer (`returned=1
  backstop=0 r12=0x1`). The backstop never fired and nothing hung. With
  the two hangs in four earlier idle suspends, this does not yet show
  whether 0879 recovers a hang; it shows the backstop leaves normal
  suspends alone. SODI disabled and the hook removed afterwards;
  `gemini-sodi` stays masked.

**The RTC alarm as a deep-suspend wake (2026-12-10 to 11).** On image 148 (boot
`135084ab`, cable out) a 40 s RTC alarm fell about 37 s into a deep suspend that
ran 310 s (`timer_out` `0x009b11e9`) and ended on a key (`r12=0x40`, `raw=0x40`):
the alarm did not wake the SPM [O]. The PCM-timer battery wake was not involved:
it programs the SPM timer, not the RTC. On boot `c5534ac6` (cable in, owner away)
two attempts were refused before sleeping, first by CONSYS (`-16`, Wi-Fi on, from
a direct `echo mem`) and then by `bq25890_suspend` (`-16`, cable in); the station
came back each time with its settings restored. The first attempt's alarm then
fired while awake and the RTC interrupt counted it (0 to 1) [O]. In the PMIC's
interrupt chip, the RTC's `enable_irq_wake` in its suspend runs the bus-sync
that rewrites `INT_CON` with every enabled line, so the RTC stays unmasked during
sleep like CHRDET, which does wake deep sleep [O, source]. So the alarm works
awake and is not masked in the PMIC; why it does not end an SPM sleep is open.
The draft [wake-order patch](https://github.com/ixoo/gemini-pda-linux/blob/main/patches/upstream-4d7d9486/mt6351/0010-mfd-mt6397-order-wake-masks-after-child-suspend.patch)
is a valid cleanup but not this bug. Next: one cable-out deep suspend with a 20 s
alarm and re-sleep off (script kept privately), reading the RTC and PMIC
interrupt counts and the wake line.

**Cable-out run (image 151, boot `27c21806`, 2026-12-11, owner-approved).** On
battery at 100%, the same script (20 s alarm, `timer_resleep` off) was started
through `systemctl suspend`. More than 12 minutes later the station answered
neither SSH nor ping over Wi-Fi, past the SPM period of at most 600 s; USB was
unplugged [O]. Whether it is still asleep, awake without Wi-Fi or hung is not
known yet; the owner is away from the device. Next: replug USB (CHRDET wakes a
deep sleep) and read the kernel log's wake line before anything else.

Result, read after the owner replugged USB: the station was still asleep. One
deep suspend, entered at 174.5 s, returned (`returned=1`, backstop 0) after
32,177 s (8.9 h) of sleep, woken by the cable (`r12=0x40`, the PMIC EINT;
`pm_wakeup_irq` 25); taint 0 [O]. The 20 s RTC alarm did not end it; the RTC
interrupt counted once only after the wake, and the PMIC's twice [O]. So with the
cable out too, an armed RTC alarm does not wake a deep suspend (2 of 2) [O].

The 10-minute bound assumed above was wrong: the script set `timer_sec` to 60,
but [1035](https://github.com/ixoo/gemini-pda-linux/blob/main/patches/v7.3.8/1035-soc-mediatek-mt6797-spm-sleep-wake-from-a-long-suspe.patch)
replaces the PCM period with the battery estimate whenever a fuel-gauge reading
exists, here "battery wake after 153028 s" (42 h) [O]. A test that needs a short
backstop must set `reserve_pct` or `sleep_ma` so the estimate is short, not only
`timer_sec`. The fuel gauge read 3,579,618 uAh before and 3,468,011 uAh a few
minutes into charging afterwards, which would mean only about 13-16 mA asleep;
that disagrees with every 600 s window and the 60 mA overnight reading, so the
gauge probably does not count during deep suspend [I]. It is not a draw
measurement.

Next for the RTC: the alarm must reach the SPM as a wake event. Compare the
suspend's wake mask (SRC2 `00f1001f` and the PCM event vector) with the vendor
flow's RTC wake source, and whether the PMIC's EINT line carries an RTC alarm
during SPM sleep, before another device run.

## Analysis

- Deep suspend sleeps for real on this station (BOOTTIME advances), and
  0873's re-sleep keeps a lid-closed night asleep across the PCM timer's
  600 s cap.
- The 600 s windows rule out the driver groups tried and the PMIC sleep
  modes as the cause of the gap to D3. The overnight figure's extra 6 mA
  may be the 49 timer wakes; that is not measured.
- The hang follows time in the SODI idle state before a deep suspend; CPU
  hotplug and the panel being off are cleared by the table above. Its most
  likely reading is that the deep program does not return after SODI
  residency, since the suspend scenario has no CPU0 timer backstop; which
  of `syscore_suspend`, `spm_enter` and `syscore_resume` stops is not shown.
- 0879's four clean idle suspends after SODI are too few, against the
  earlier hangs, to separate "fixed" from "not reached".

## Conclusion

`inconclusive` so far. Confirmed for this unit on images 141-145: deep SPM
suspend works as the daily suspend with SODI masked, at about 54-60 mA.
On images 152 and 154, with CPU0 powered down at entry, it also returned
after SODI, 7 of 7 times; the owner unmasked SODI on 2026-12-12, and image 155
then returned 7 of 7 times, at about 47 mA asleep. Not
established: why it draws more than D3, whether a rarer hang after SODI
remains, and whether 0879 recovers one.

## Follow-up

- Trace the gap to D3's 41-45 mA: the display, GPU and audio drivers, the
  hand-staged vendor program. The A53 rail is ruled out as its main cause.
- Watch daily use for a hang after SODI, now that `gemini-sodi` is unmasked;
  mask it again on the first one.
- s2idle with a frozen tick (0874) is not measured.

## SODI-then-suspend hang: offline analysis and test proposal (prepared 2026-12-11)

Offline only: no device access, no build on Buildbox. Sources: the module as
built (the v7.3.8 series through 1036, which is 0879 in `patches/proposals`),
the decoded `pcm_suspend` and `pcm_sodi` listings, the vendor's driver, and the
private console and journal captures of the boots named above. [O] marks an
observation, [I] an inference.

### What a SODI period leaves for the next suspend

- **The suspend's own set-up** [O, source]. `spm_run()` saves 18 SPM words, the
  16 event vectors, the ten `WFI_EN` words and the 32 PMIC-wrapper slot words
  before every run and puts them back after it, and before each kick it writes
  again everything the vendor's sequence writes: PCM reset, `PCM_CON0`/`CON1`,
  `SW_INT` clear, IM pointer and fetch, `r0` and `r7` from `POWER_ON_VAL0/1`,
  vectors, `AP_STANDBY_CON`, the request and mask words, `WFI_EN`, timer, wake
  mask, IRQ mask, pause masks, `SW_FLAG`, `SW_RSV_0`. The suspend never reuses
  IM (`reused=0`, fetch settled at 0 µs, in every log).
- **What `pcm_sodi` writes outside that set** [O, listings]: `SW_DEBUG` (the
  suspend program clears it at `0x406`), `PASR_DPD_0` (restored),
  `CPU_EXT_BUCK_ISO` (only on its CPU power-down path; the suspend print reads
  `2` after every suspend, with and without SODI), the CG handler's
  `AP_STANDBY_CON` bits 24, 25 and 27 (restored, then rewritten at the kick),
  and `PCM_EVENT_VECTOR_EN`. The rest (TOPCKGEN `0x10000004/44/48`, APMIXED
  `0x1000cf38/cf4c`, `0x10229004/8`, `0x100a4034`/`0x100a0020`, I2C6, the
  `I2C_APPM` gate) the suspend program writes too, or the module restores.
  With flag 9 set, SODI does not touch the VSRAM_L words `0x10001f9c/fa0`.
- **`PCM_EVENT_VECTOR_EN` is the one SPM word a SODI period leaves different**
  [O]. It survives the PCM reset and neither the vendor's driver nor the module
  writes it. After SODI a suspend starts with `0xc0c0` (vectors 6, 7, 14, 15),
  after a suspend with `0xf3f3`, after boot with `0`. With S1's flags (bit 10
  clear) `pcm_suspend` skips its own clear at `0x419` and sets `0xf3f3` only at
  `0x477`, so the stale enable is live through the entry wait (`0xd00f0000`).
- **Every other logged field is the same with and without SODI** [O]: in the
  `wake:` lines of boots 94113c70, 9e520f02, 1f882f0d, 7299efc7, 40530f56 and
  ab49b33c, `fsm`, the three infra gate words, `clk_cfg_0`, `r12_ext`, `ext`,
  `r13`, `debug`, `event`, `isr`, `pc`, `dummy1`, `pasr_dpd_0`, `r6`,
  `src2_mask`, the IM state, `val0`, `val1`, `r0` and `r7` match.
- **Not visible to the module** [I]: CPU-side state. Each SODI period powers
  CPU0, MP0, MP_TOP and MCUSYS down through PSCI `CPU_SUSPEND` `0x1010000` and
  the secure firmware brings them back; the suspend keeps all of them powered.
  CPU0's operating point at the kick is not logged anywhere. The wake line's
  `cpu pdn 1` in suspends is misprinted from the SODI scenario's flags; S1
  runs with flag bit 0 set, CPU0 powered [O, source].
- **Against the vendor flow** [O, source]: the module's reset and
  initialisation match the vendor's step for step. The vendor also hands off a
  resident program first (`r1` 1, never the case on mainline), clones edge
  interrupts into SYS_CIRQ for suspend and sets other VCORE flags. The material
  difference is the CPU entry: the vendor's suspend flags do not include
  `DIS_CPU_PDN`, so its suspend powers CPU0 and the cluster down through PSCI
  like its SODI; WFI with CPU0 powered is a legacy build option there. The
  module's S1 sets bit 0 and keeps CPU0 powered in WFI.

### The counts again

- Suspends that began with the SODI program's vector enable, so after SODI
  residency, returned at least 7 times [O]: boot 40530f56 round 1, the four on
  image 145 (ab49b33c), and one each on 01b6074c and 56315b76, the last two
  outside the natural-idle tally. Four hung (94113c70, 7299efc7, 9e520f02,
  40530f56 round 2), all idle-triggered after at least 8 min with CPU0 alone.
  For idle-triggered suspends after SODI that is 4 hung of 9 [O].
- Without SODI residency and with CPU0 alone, 7 of 7 returned (rows 2, 3 and 5
  of the table above). Against the 5 of 9 that returned after SODI, all four
  hangs would fall on the SODI side by chance about 7 % of the time [I,
  Fisher's exact test]. So SODI residency probably matters, but the split
  alone does not prove it, and no SPM register shows how.
- Suspends that began with `0xf3f3`, a superset of `0xc0c0`, returned at least
  11 times (94113c70, 9e520f02) [O].

### Ranked hypotheses

1. **The S1 entry's own hazard, made likelier by SODI** [I]. S1 keeps CPU0
   powered and coherent in WFI while the program pauses the bus masters.
   `pcm_suspend` uses deep idle's pause masks (`0x6ff00b07`, `0xfe00f000` at
   `0x43c`/`0x43f`), which include bit 25. In SODI periods this exact entry
   hung at low operating points, at the first kick at 221 MHz, with deep
   idle's masks too (variant 8), and bit 25 alone carries the hazard
   (D5ap-D5aw); the PSCI power-down entry removed it (D6a, D6h). For: the hang
   lies in the program step; CPU0 prints nothing once inside, as in the SODI
   hangs, where even the CNTP backstop could not wake CPU0 (D5i); the vendor
   never runs this entry in suspend; every hang followed a long idle with CPU0
   alone. Against: the same idle with SODI off returned 1 of 1, CPU0 alone with
   the screen on 6 of 6, and image 145 4 of 4. How SODI would raise the odds is
   open: CPU0's operating point at the kick (never logged), or cluster and
   MCUSYS state as the firmware restores it after its power-down. It predicts
   that a hang under 1036 leaves no `backstop=1` line, and that the PSCI entry
   removes the hang.
2. **Other CPU-side state after the firmware's power cycles** [I], such as the
   redistributor, the CPU interface or MCUCFG settings as restored, which stops
   CPU0 resuming from WFI rather than the pause. For: SODI matters and no SPM
   word differs. Against: nothing direct; no read of MCUCFG or the CCI after
   SODI exists. The same test answers it as hypothesis 1, since the PSCI entry
   power-cycles the cluster through the path SODI already uses.
3. **The DRAM path after SODI's self-refresh entries** [I]. SODI, with the
   display pair masked, takes DRAM into self-refresh in CG mode in most
   entries; the suspend program's PDN-mode handlers then take the PHY and
   MEMPLL down. A step left half-done would stall CPU0's first fetch. Against:
   both programs drive the same `r7` handshakes and read-modify-write
   `0x1000cf4c`; the SODI exit undoes self-refresh under the right condition
   (program session); memory stayed intact over 864 entries (D7e). The PSCI
   test does not touch it, so a hang there points here next.
4. **The stale vector enable `0xc0c0`** [O, I]. Live through the entry wait,
   but `0xf3f3` enables the same four vectors and more, and returned at least
   11 times; a `0xc0c0` start returned at least 7 times. Low.
5. **An SPM register outside the saved set** [I]. The listings leave none that
   the suspend program reads before writing, apart from the vector enable, and
   the logged state is identical. Low.

### Proposed test T-PDN: the suspend with CPU0 powered down

[`1041`](https://github.com/ixoo/gemini-pda-linux/blob/main/patches/v7.3.8/1041-soc-mediatek-mt6797-spm-sleep-optionally-power-CPU0-.patch)
(module only, the owner's code) adds `sleep_cpu_pdn`, off by default and read
at each suspend. When set, the suspend program runs with flag bit 0 clear and
CPU0 takes the same PSCI cluster power-down as the SODI idle state, as the
vendor's suspend does. The syscore step has already run `cpu_pm_enter()` in a
suspend, so it is not called twice. The wake line now reports this run's
entry, and `prepare` logs CPU0's rate once cpufreq is suspended. It builds
with `W=1` and no warning against the station's 7.3.8 tree, and checkpatch
`--strict` is quiet. A build without `CONFIG_CPU_IDLE` was not possible
(other options select it). Its refusal message still says `sodi pdn`.

- **Hypothesis (predeclared).** Ranks 1 and 2: the hang belongs to S1's
  CPU-kept-powered entry. With CPU0 powered down through PSCI, an idle suspend
  after SODI residency returns as often as one without.
- **Unique observation.** Whether idle-triggered deep suspends after SODI
  residency return with the PSCI entry, with `cpu pdn 1 ret 0`, `returned=1`
  and the PCM-timer `r12` in each wake line, and the CPU0 rate at each.
- **Set-up.** The station's current image with only `mt6797-spm-sleep.ko`
  changed (the module cannot be swapped live), as for images 141, 144 and 145.
  Boot setup as on ab49b33c: cable out, battery above 60 %, SODI enabled
  through sysfs for this boot only (`gemini-sodi` stays masked), the watchdog
  hook for 31 s around each suspend, `console_suspend` off, log level 8,
  `reserve_pct=99` for a 15 s battery period, `timer_resleep` off.
- **Steps.**
  1. Control: one screen-on suspend with `sleep_cpu_pdn=1` and no SODI
     residency. It must return with `cpu pdn 1 ret 0`.
  2. Up to six natural-idle rounds (screen off, `cpus-dark`, idle suspend after
     8 min) with `sleep_cpu_pdn=1`. A round counts only if the `sodi_idle`
     entered count rose by at least 500 since the last one. Read the SODI
     count, the `suspend:` lines and the `wake:` lines after each.
  3. Afterwards: `sleep_cpu_pdn=0`, SODI disabled, the hook removed, parameters
     back to 600 s and 5 %, `console_suspend` and the log level restored.
- **Decision branches.**
  - Control and 6 of 6 rounds return: under the hang rate so far (4 of 9) the
    chance of that is about 3 %. Take the PSCI entry as the suspend's default
    in a follow-up, measure its draw (the cpuidle record's S2 estimate was
    10-20 mA saved), soak it overnight, then propose unmasking `gemini-sodi`.
  - A round hangs (watchdog reset, console record ends at the CPU step):
    ranks 1 and 2 are out for that round's entry. Preserve the console record
    first. Next: one read-only module change that logs MCUCFG, APMIXED and the
    SPM words above at each kick, with and without SODI, for rank 3.
  - The control does not return or is refused (`-EBUSY`, `ret` not 0,
    `returned=0`): the entry itself needs work; nothing about the hang
    follows. Restore S1.
  - Any round with CPU0 above 1500 MHz is reported but still counts; the
    rate list is kept for rank 1's question about the operating point.
- **Stop conditions.** The first hang or refused suspend; any Oops, warning or
  taint; Wi-Fi, USB or CPU bring-up failing after a resume; battery below
  40 %; two hours from the first suspend; any write not listed below. No
  retry after a hang without a new review.

**Run predeclared (image 152, owner: "Run the SODI test", 2026-12-11).** 1041 is in
the station series (`cec6ea1e6`); package `2962cd1f…` differs from image 151's only
in `mt6797-spm-sleep.ko` (`88bb16bf…`), with the same Image, config and device trees.
Image 152 is image 151 with that package: boot2
`d07db4e84c9e4c894803e0fd44c21a4a8bb89f06b372c2959f1c6c553e36fc51`, 13,133,824
bytes. Image 151 stays the fallback. A root script (kept privately) runs the
control and the rounds above with the stop conditions above, relying on Noctalia's
own idle suspend after each timer wake, and restores every setting at its end.

**Run (image 152, boot `84a420e0`, 2026-12-11, owner-approved, cable out).**
Boot2 read back `d07db4e8…`; the new module exposed `sleep_cpu_pdn`; battery 94 %
to 90 %; taint 0 throughout [O].

- Control (screen on, SODI disabled): `cpu pdn 1 ret 0`, `returned=1`, PCM timer
  `r12=0x1` after 15 s, CPU0 at 221 MHz [O].
- Six natural-idle rounds, each after 3,029 to 3,114 new SODI entries (18,466 in
  all): every idle suspend returned on the timer, `cpu pdn 1 ret 0`,
  `backstop=0`, the same `fsm`, gate words and wake words as the control; CPU0
  at 221 MHz in five and 338 MHz in one; kick to first WFI 6.5-10.1 us. No warning,
  no refused suspend; Wi-Fi came back after every round [O].
- Seven suspends in all, seven returned; every setting restored, SODI disabled
  again, the watchdog hook removed; `gemini-sodi` stays masked [O].

Analysis: under the earlier rate (4 hangs in 9 idle suspends after SODI) six
returns in a row had about a 3 % chance, so the PSCI entry very probably removes
the hang, as ranks 1 and 2 predicted [I, strong]. Not yet shown: the draw with
this entry, an overnight soak, and behaviour at higher CPU0 rates. Next, per the
branch above: make the PSCI entry the suspend's default in a follow-up, measure
its draw in the A/B windows, soak it overnight, then propose unmasking
`gemini-sodi`.

**A fifth hang, without the power-down (same boot).** After the run restored
`sleep_cpu_pdn=0` and disabled SODI, Noctalia's next idle suspend, about 10 min
later and the first with CPU0 kept powered after those 18,466 SODI entries, did not
return: the journal ends at `PM: suspend entry (deep)` after CONSYS unloaded, and
neither a key nor the cable woke it; the owner forced a power-off [O]. Nothing
reached pstore (`console_suspend` was back on). This is the earlier pattern (now
5 hangs of 10 idle suspends after SODI with CPU0 kept powered, 0 of 7 with it
powered down) [O]. So the SODI residency leaves the kept-powered entry at risk even
once SODI is disabled again [I].

**Default (owner: "Yes, do it", 2026-12-11).** gemini-base's `spm-sleep.conf` now
sets `sleep_cpu_pdn=1`; the same file was installed over gemini-base 78's on
card-32 ahead of the next package. `gemini-sodi` stays masked until the draw and an
overnight soak with the power-down. Draw A/B (four 600 s windows, 0/1/0/1) is
staged; not run yet, since the cable was in and the display stalled on the
recovery boot `dde57b52` (see the M4U record).

**Draw A/B (image 152, boot `a26b3470`, 2026-12-11, cable out, 90 %).** The
default was active (`sleep_cpu_pdn=Y` from the installed conf) [O]. The display
stalled on this boot too, after a clean `poweroff` (taint 512 from the first-modeset
warning), so the four windows ran with the panel dark; both settings share that
state. Four 600 s deep suspends, each returned, `charge_counter` and `charge_now`
agreeing to one step [O]:

| Window | `sleep_cpu_pdn` | Slept | Fall | Average |
| --- | --- | --- | --- | --- |
| 1 | 0 | 600.4 s | 11,437 uAh | 68.6 mA |
| 2 | 1 | 600.4 s | 10,804 uAh | 64.8 mA |
| 3 | 0 | 600.5 s | 15,156 uAh | 90.9 mA |
| 4 | 1 | 600.4 s | 10,367 uAh | 62.2 mA |

The power-down draws no more than the kept-powered entry: 3.8 mA less in the clean
pair, and both of its windows sit below both of the other's [O]. Window 3 is an
unexplained outlier [O]. All four read higher than the 54 mA windows before (the
stalled display, the battery state and the awake seconds inside each window are
not separated) [I]. The default stays; next is an overnight soak with it, then
the proposal to unmask `gemini-sodi`. A previous run on this boot stopped after one
window on its own taint check and an unexecutable snapshot helper; it measured
nothing.

**Overnight soak with the power-down (predeclared 2026-12-11, 20:55 EST).**
Image 154 (boot `95ad870c`), cable out, 88 %, lid open, `sleep_cpu_pdn=Y` by
default, `timer_sec=600`, `timer_resleep=Y`, `reserve_pct=5`. SODI is enabled for
this boot only, through cpuidle `state1/disable`; `gemini-sodi` stays masked.
Noctalia's own idle path runs it: screen off and `cpus-dark` at 120 s, suspend at
600 s, re-sleeps in the kernel. A logger on the station (`ovn.sh`, under
`systemd-run`) runs only while the station is awake. It logs the suspend and wake
lines, the SODI count and the gauge. It stops and disables SODI again on any
kernel `WARNING`, oops or failed suspend, a taint, the battery under 30 %, a
charger, or after 14 h.

- **Hypothesis.** With CPU0 powered down at entry, idle suspends after SODI
  residency return all night, as T-PDN's 7 of 7 did, with draw comparable to the
  8.28 h run on image 143 (about 60 mA, SODI masked).
- **Unique observation.** A night of natural idle with SODI on, which last
  hung 5 of 10 times with CPU0 kept powered.
- **Branches.** Alive in the morning with every SODI-then-suspend entry
  returned: propose unmasking `gemini-sodi` in gemini-base. Dead in the morning:
  the power-down does not cover the overnight path. Keep SODI masked and go back
  to the watchdog-kept console hook with short suspends. A hang leaves no console
  record, because the watchdog hook cannot be armed across suspends that last
  hours. A logger stop: read its reason first.

**Overnight soak, result (boot `95ad870c`, 2026-12-11 20:53 to 2026-12-12 06:50
EST).** The station was alive in the morning on the same boot, taint 0, no failed
suspend, the logger still running [O]. The night was one suspend, not many:

- SODI had 2,221 entries and 454 s of residency; neither count moved after the
  wake, so all of it came before the suspend [O].
- One idle suspend, entered with CPU0 at 806 MHz (221 and 338 MHz in T-PDN's
  rounds), slept 35,233 s (9.79 h, `timer_out` `0x44d062ec`) without a timer wake
  (`loops=0`) and returned on the owner's key press: `cpu pdn 1 ret 0`,
  `returned=1`, `backstop=0`, `r12=0x40` [O].
- The predeclaration expected 600 s timer wakes and re-sleeps. That was wrong:
  with a gauge reading, the suspend sleeps for the battery estimate (132,268 s
  here), and `timer_sec` applies only without one. So the night tested one entry
  and one long sleep, not repeated entries [O].
- Draw: 3,118,287 to 2,655,674 uAh from the entry to 10 s after the wake, 462.6 mAh,
  **about 47 mA average** asleep. The 8.28 h night on image 143 gave about 60 mA,
  but the image, the CPU entry and the M4U and display state all differ, so the
  13 mA is not attributed to the power-down [O, with I for the attribution].

Analysis: every SODI-then-suspend entry returned, so the predeclared branch is met,
but by a single entry, which the old hang rate would pass about half the time.
Counting only suspends after SODI residency, the power-down is now at 7 returns of
7 (T-PDN's six rounds and this one), against 5 hangs of 10 with CPU0 kept powered:
about 4 % by chance (Fisher's exact test) [I]. The "0 of 7" above included T-PDN's
control, which had no SODI before it; the like-for-like count was then 0 of 6.
Seven returns still allow a hang rate up to about 35 % (95 % bound) [I]. Whether to
unmask `gemini-sodi` now or after more rounds was the owner's decision.

**Unmasked (owner: "Unmask now", 2026-12-12).** The soak's logger had stopped at
06:52 EST when the charger went in, and had disabled SODI again [O]. The only mask
was card-32's own: gemini-base already ships the service enabled. After
`systemctl unmask` and `start`, `gemini-sodi` is active, pulled in by
`multi-user.target`, and cpuidle `state1/disable` reads 0; taint 0 [O]. Not yet
checked: that it comes up at a boot. SODI now depends on `sleep_cpu_pdn=1`: with
CPU0 kept powered, suspends after SODI hung 5 times of 10. gemini-base 79,
installed on card-32 the same day, carries that setting; 78 does not. After any
hang, mask the service again.


1. Commit the patch into the v7.3.8 series and push it (standing approval
   covers reviewed module code).
2. A Buildbox build of the station profile, and an image with only the module
   changed.
3. `flash-boot2` of that image from the station (standing approval), then
   `poweroff` and the owner's boot2 selection.
4. Temporarily reversing the 2026-12-09 decision for one boot: SODI enabled
   through sysfs, not unmasked.
5. The watchdog release and the temporary `systemd-sleep` hook (as on
   40530f56), removed afterwards.
6. Runtime parameter writes: `sleep_cpu_pdn`, `reserve_pct`, `timer_resleep`,
   `console_suspend`, the console log level, the cpuidle state's `disable`.
7. **The new firmware path:** PSCI `CPU_SUSPEND` `0x1010000` inside a system
   suspend, with the program powering infra down as well. SODI takes this call
   thousands of times an hour (8,946 entries in four rounds on ab49b33c), but
   never in a suspend; the cpuidle record left S2
   to the owner's decision.
8. After a hang: the warm reset lands in Gemian; a bounded read-only Gemian
   read of the console record, and the owner's boot2 selection.

## Wi-Fi after a battery-timer wake: diagnosis (prepared 2026-12-11)

Offline, from the kept card-32 journals and the gemini-base scripts; no device
access. The case is the 0878 self-wake on image 144 (boot `7299efc7`,
2026-12-09), the only resume after which Wi-Fi did not come back. Supplicant
and network-manager lines are summarized, not quoted.

**What the hooks did** [O]. Both halves of `sleep-radios` ran on that wake as
on every other resume. Pre: iwd and Bluetooth stopped, the mac module
detached with the firmware kept, CONSYS unloaded (`WLAN stop=-125`, the
skip default), then `PM: suspend entry (deep)`. The PCM timer ended the
suspend (`battery wake after 60 s`, `r12=00000001`). Post: the three Wi-Fi
modules loaded again, the WMT negotiation and common init completed
(285/285), the firmware started and answered its capability query (status 0),
the record and regulatory configuration returned 0, phy1 registered, and
Bluetooth and FM came back. iwd was started again about 1.2 s before the
phy appeared, as at boot.

**What went wrong** [O]. iwd saw the new phy without its default
interface, then reported that bringing an interface up failed with
"Operation not supported". 60 ms later it noted `wlan0`, and networkd
began configuring `wlan0`, but iwd made no further attempt: no scan, join or
authentication line in the kernel log for the next 590 s, until the idle
suspend that hung. Neither line appears anywhere else in the kept card-32
journals.

**Not the timer wake** [O]. Counting every iwd restart by `sleep-radios` in
the kept card-32 journals: 33 resumes on 12 boots, 32 rejoined (a kernel
`associated` line before the next suspend). 16 of them were battery-timer
wakes on images 144 and 145 (boots `9e520f02` 8, `ab49b33c` 4, `5c29d61f` 2,
`40530f56` 1, `1f882f0d` 1), and the 7 draw-test resumes on image 143 (boot
`94113c70`) all rejoined. So "after a battery-timer wake" describes the one
failing case, not its cause.

**Causes, ranked.**

1. **A start-up race between iwd and the driver** [I, strongest]. In the
   mac driver, `mt6797_mac_add_interface()` returns `-EOPNOTSUPP` until
   CONSYS calls its `scan_ready`, which comes after `ieee80211_register_hw()`
   (where cfg80211 announces the phy and mac80211 creates `wlan0`), the
   record load and the TX-status check [O, source: 0568, 0569]. The module
   had just been reloaded, so neither `closing` nor `first_error` could be
   set. An iwd that is already running acts on the phy as a hotplug event,
   and the interface up iwd requested fell inside that window of a few tens
   of milliseconds. iwd does not retry a failed first up. Every boot and
   every resume start iwd before the phy exists (`wifi-start` returns once
   `modprobe` does, before the firmware runs), so all 33 resumes and every
   boot faced the race, and this one lost it.
2. **iwd's fallback interface refused** [I, weaker, same fix]. Finding no
   default interface, iwd may have created its own interface. The driver
   accepts a single station interface with the permanent address, so it
   could also have refused that interface. The summarized lines cannot
   separate this from 1. Both follow from iwd acting before the netdev
   exists.
3. **Ruled out** [O]. The post hook not running; the firmware or WMT start
   (status 0 throughout); networkd raising the link (`ActivationPolicy=manual`,
   no link up after the resume); rfkill (`systemd-rfkill` masked, nothing
   logged); the timer wake itself (above).

**Prepared fix, shipped in gemini-base 79, untested** (2026-12-12).
[`wifi-start`](https://github.com/ixoo/gemini-pda-mainline/blob/cd7503205315b1aa4f125ff8af2c4b310dda3e98/experiments/2026-11-06-gemini-arch-root/gemini-base/wifi-start) now
returns only once a netdev with `phy80211` exists (at most 10 s, then
`on-no-netdev` and exit 0), plus 1 s. iwd starts after it on both paths: at
boot through `gemini-wifi.service` (`Before=iwd.service`), and after a
suspend through `sleep-radios`, which loads Wi-Fi first and starts iwd last
(its header comment is updated). iwd then finds `wlan0` when it starts, the
path a plain `systemctl restart iwd` with `wlan0` present already takes
(gemini-base 76). The margin is many times the logged time from phy
registration to the end of the configuration. Cost: the post hook, and so
the thaw of the session, takes about 1.5-2 s longer, and at boot iwd and
Bluetooth start about 2 s later. ShellCheck and `sh -n` pass. The real fix
belongs to the driver: no announced netdev should refuse an up during
start-up. Either register the hardware only after the record load and the
TX-status check, or let `add_interface` accept and wait as it does for
`restart_pending` (0884). Prepared below.

**Driver fix, tested by module reload** (2026-12-12; result below).
[1043](https://github.com/ixoo/gemini-pda-linux/blob/main/patches/v7.3.8/1043-wifi-mt6797-let-the-interface-come-up-before-the-att.patch)
takes the second way, without the wait [O, source]:

- `start`, `add_interface` and `config` accept an up before the attach is done. They cannot
  wait for it: they run under RTNL, which the attach needs. Registering later is not
  possible either, since the configuration reads the channel limits that registration
  computes. The up sends nothing to the firmware.
- A scan that arrives early is held and submitted once the firmware is ready. Accepting the
  up alone would have moved the failure to iwd's first scan, which iwd does not retry when
  refused (noted in `mt6797_mac_hw_scan()`).
- A failure in the attach's last step now closes the layer, so the next up or scan asks for
  a firmware restart (at most one every 30 s) where the up used to be refused.
- The same window after an in-place firmware restart is covered.

On boot `95ad870c` the window was at most about 10 ms at the boot and 2 ms after the first
resume, from the record load to the last TX-status line [O].

Checked before the test: a VM build with `W=1` and lock checking configured, without a
warning, and `checkpatch --strict`. Not checked: sparse (the VM's copy is too old) and
lockdep at run time. Its mac and CONSYS modules must be loaded together.

**Candidate: image 155** (built 2026-12-12). Package `70ce745d…` of
`mt6797-a53-station-dvfs` from commit `ee2e1f79f`, with image 154's parent RAM root, tools
and board tree (`1022250e…`): boot2
`ce03f656fc732066522c0c023bfb6dde09ebb1e1cf6211f0e3a28ed0d2d638c6`, 13,133,824 bytes. The
package differs from image 154's only in `mac.ko` (`99fc2080…`) and `mt6797-consys.ko`
(`d5f29879…`); the kernel and every device tree are identical [O]. Image 154 is the fallback.

The station keeps its modules on a tmpfs [O], so the two files can replace image 154's on a
running station without a boot, and a power-off undoes it. Test that way first, over USB,
since the reload drops Wi-Fi; Bluetooth uses CONSYS and unloads with it.

**Test (predeclared 2026-12-12, boot `95ad870c`).** Waiting for a race that was lost once
in 33 resumes proves little in ten reloads, so
[`wifi-early-open.py`](scripts/wifi-early-open.py) forces it: it raises `wlan0` the moment
the interface exists, then requests a scan at once. Nine reloads, then a tenth that puts
image 154's modules back:

1. *control*, two: image 154's modules, iwd stopped, the forced up;
2. *forced*, three: the new modules, the same, with iwd started after the scan;
3. *iwd*, four: the new modules, loaded under a running iwd, nothing forced.

- **Hypothesis.** The control's early up is refused with `EOPNOTSUPP`; the new modules
  accept it, hold the scan and complete it, and every reload joins.
- **Unique observation.** The error of the first up, and the line `WLAN attach done with
  the interface up` with `scan-held`.
- **Branches.**
  - Control refused, forced accepted with the line and a completed scan, all joined: the
    fix works in the window it is for.
  - Control not refused: the helper misses the window, and the forced arm shows only what
    its own line says.
  - The up is accepted but `scan-held` is 0 each time: the open is covered and the held
    scan is not exercised.
  - A refusal, a scan that does not complete, or no join on the new modules: the fix is
    wrong or incomplete; keep the journal, no second run before a diagnosis.
- **Stops.** Any of those failures, a kernel warning, a taint, a module that does not
  unload, the battery under 30 %. Image 154's modules go back however it ends.

**Result (2026-12-12, boot `95ad870c`, over USB, on the charger): the fix works in the
window it is for.** All nine reloads joined, with taint 0 and no kernel warning [O].

| Arm | Modules | First up | Scan held | Joined |
| --- | --- | --- | --- | --- |
| control | image 154's | refused with `EOPNOTSUPP`, 2 of 2 | - | 2 of 2, the helper having retried |
| forced | 1043 | accepted, 3 of 3, with the new line | 1 of 3, completed | 3 of 3 |
| iwd | 1043 | iwd's own came after the window | - | 4 of 4 |

- The control reproduces the failure: the same early up that 1043 accepts is refused twice
  by the old modules. iwd, which does not retry, stays down there.
- The held scan was exercised once at load. In the other two the scan came after the attach
  was done.
- None of the four plain reloads under iwd fell in the window, so they show only that the
  normal path still works.
- Not exercised: a failed attach, and a cancel or a stop while a scan is held. The line
  after a firmware restart appeared 3 of 3, where the interface simply stays up.
- Image 154's modules were put back (hashes checked); Wi-Fi, Bluetooth and SODI are active.

Two earlier runs stopped in the control arm on faults of the script and never loaded the new
modules: its warning filter matched `debug=0`, and the helper was late, first because it
started after `modprobe` returned, then because an ioctl by name makes the kernel look for a
module each time. The old modules were put back after each. The script here is the third.

**Seen on the way, not fixed by 1043** [O]. When iwd takes an interface that is already up,
it closes the lifetime and the firmware restarts. A scan during that restart, about 2 s, is
refused, and the next one came about 8 to 15 s after the restart began, on both module sets.
Wi-Fi joins, late.

gemini-base 79's wait can go once image 155 has booted well. It costs about 1.5-2 s per
resume and does no harm meanwhile.
**Done in [gemini-base 83](../2026-11-06-gemini-arch-root/README.md)** (2026-12-12), which so needs image 155 or later.

**Image 155 installed** (2026-12-12). Written to boot2 from the station with
`flash-boot2`; the full readback matches `ce03f656…`, predecessor image 154 `d280e84e…` [O].
Boot `95ad870c` keeps running image 154 until the next power-off.

First boot, predeclared:

- **Hypothesis.** Image 155 boots as image 154 did. On gemini-base 79, `gemini-sodi` starts
  by itself and Wi-Fi joins with `wifi-start`'s wait.
- **Unique observation.** `suspend-draw.py boot` on the first boot with both, and the module
  hashes `99fc2080…` and `d5f29879…`.
- **Branches.** All as expected: image 155 becomes the daily image and the fallback stays
  154. Wi-Fi does not join: read the driver's and iwd's lines before restarting anything. No
  boot, or a display stall: go back to image 154. The boot also counts towards image 154's
  six for the display drain, since the kernel and `mediatek-drm.ko` are the same.

**First boot `5bec6f96` (image 155, 2026-12-12): as expected** [O]. The module hashes match.
`suspend-draw.py boot`: `gemini_sodi` active by itself, `sodi_disabled` 0, `sleep_cpu_pdn` Y,
taint 0, no failed unit, no kernel warning; Wi-Fi joined, iwd started 1.9 s after the phy,
nothing refused. No `did not drain`, vblank or flip line, and OVL0's interrupts count, so the
drained display is at 2 of 2 boots on this kernel. This is also gemini-base 79's and the SODI
unmask's first boot. Image 155 becomes the daily image, image 154 the fallback.

**Test.** A 1-in-33 race has no cheap decisive test. One proposal: with the
package installed, confirm in the journal of each resume (and boot) that iwd
logs its start after the phy is registered, and that neither the
no-default-interface nor the interface-up error line appears. Over the
station's normal deep-suspend use, about 50 resumes with a join after each
and no such line make a recurrence unlikely at the observed rate, without a
proof. Each resume costs one join under the existing rejoin rules. If the
race recurs before the package is installed, a recovery to try is
`systemctl restart iwd` while `wlan0` exists [I]. If the netdev is gone,
`iw phy <phy> interface add wlan0 type managed` first, as in the
gemini-base 65 note in the arch-root record.

Evidence: private, under `artifacts/card-32/` (`7299efc7/journal-hang.txt`
and the other boots named above).

## The 54 vs 41-45 mA gap: difference list and A/B plan (prepared 2026-12-11)

Offline, from the records, the manifests and series at both commits, and the
kept captures; no device access. "D3" is the T2 windows of
[D3 item 1](../2026-11-08-cpu-power-test-plan/README.md#d3-item-1-s1-as-the-stations-suspend-2026-11-08)
(boot2 `1f201b4e…` from `5ed802b4`, boot `1d20d160`, 2026-11-08). "Now" is
R0 above (image 143, boot `94113c70`), plus other card-32 captures where
named. No regulator or power-domain summary was taken just before a deep
suspend on either side, so rail states below come from source or inference.
Captures, private: `artifacts/station-work-94/item1/`,
`artifacts/station-work-95/item4/`, `artifacts/card-32/94113c70/`,
`artifacts/card-32/56315b76/`, `artifacts/card-32/bl/` (boot `4b7955ba`, a
clock summary taken unplugged and blanked just before a lid suspend).

### Difference table

| Area | D3 | Now | Basis |
| --- | --- | --- | --- |
| Kernel | 7.1.3, `mt6797-a53-station-dvfs`, 847-patch series | 7.3.8, the same profile plus the decoder fragment, 1,040-patch series; image 148 adds M4U and SMI at boot, image 151 is the `-m4u-splash` profile | [O] manifest, series |
| Command line | `maxcpus=8`, `clk_ignore_unused`, consoles on ttyS0 and tty1 | identical | [O] both boot logs |
| Root and userspace | RAM root (busybox init, one test script); eMMC data partition mounted read-write; the microSD enumerated at SDR104 but not mounted | card-32 Arch root on the microSD; systemd, journald, iwd, networkd, UPower, the graphical session; frozen during the sleep | [O] |
| Modules at suspend | 24: display (mediatek-drm, panel, MMSYS, DSI PHY, MM clocks), audio (AFE, codec, amplifier, machine), lid, AW9120, haptic, `mt6797-spm-sleep`; radios unloaded by hand | 68: all of D3's plus the A53 DVFS stack (DA9214 and VSRAM regulators, `clk-mt6797-mcusys`, `cpufreq-dt`, `mtk-cci-devfreq`), GPU (MFG clock, RT5735, Panfrost), camera, sensors, touch, decoder, `mt6797-gate-unused`, Bluetooth and FM; radios unloaded by `sleep-radios` | [O] initcall lists |
| A53 rail at entry | no cpufreq: the boot state on a fresh D3 boot, LL 897 MHz, CCI 630 MHz, VPROC1 1000 mV (DA9214 `0xd7` `0x46`), VSRAM_L 1100 mV | schedutil on every policy. Before a card-32 lid suspend the CCI PLL ran at 884 MHz, the L PLL at 1703 MHz and the LL PLL at 481 MHz [O]; `vproc1` read 1,140,000 µV after a card-root suspend (station-work-127, [DVFS record](../2026-11-08-mt6797-a53-dvfs/README.md#i2c6-lost-after-s2idle-image-126)) [O]. No `opp-suspend` in the board tree, so cpufreq leaves the last point at suspend [O, source]; an inactive policy's request stays on the shared rail, as 0961 records for VPROC2 [I] | as stated |
| CPUs at program entry | CPU1-7 offlined by hand before; CPU0 alone | offlined by the suspend's own hotplug; CPU0 alone (the module's precondition) | [O]; the same PSCI `CPU_OFF` either way [I] |
| A72s | module not loaded, CPU8-9 never online | the same at boot (`a72-at-boot` off); VPROC2 has an 880 mV floor in the tree (0961); its state in the sleep is not read on either side | [O], [I] |
| SPM program, flags | the hash-pinned `pcm_suspend.bin`, flags `000d02b1`, timer 300 s | the same hash and flags, timer 600 s; `r6=fd0d02b1` | [O] |
| SPM wake read-back | `r12_ext=000020a0 ext=0002aaaa misc=00080000 r13=00060000 idle=000001f7 debug=000000ff event=90100000 isr=00000018` | identical | [O] |
| Masks | wake `0xffffffbe`, `SPM_SRC_MASK` `0x10aa007e`, `SPM_SRC2_MASK` `0x00f1001f` (S11, S12, S16) | SRC2 logged as `00f1001f`; the others unchanged in the suspend path | [O] SRC2; [I] others, from the series |
| PMIC sleep modes | off (T2 off a, off b) | off (R0); R1 with them on changed nothing | [O] |
| Infra gates before the sleep | cg0/1/2 `00001800` `02020014` `050402e7` | `03eff900` `02464816` `25fe36ff`, with `mt6797-gate-unused` loaded | [O]; a set status bit is a gated clock, so more are gated now [I]; not a cost |
| Clocks awake, pre-suspend | the D3-family boot state (station-work-95, A0) | the same set plus the three A53 PLLs (DVFS), VDECPLL and the camera gates; MFGPLL prepared on both | [O] |
| GPU rail | GPU drivers not loaded; the VGPU buck as the loader left it | RT5735 bound; Panfrost keeps VGPU and the GPU LDOs on while loaded and has no MT6797 rail-off at suspend (0663's note) | [I, source] |
| Display at entry | `fb0` blanked, no compositor | compositor; R0-R4 ran with the lid open and idle inhibited, so the panel was probably lit at entry | [O] procedure, [I] |
| microSD in the sleep | inserted, initialised, never written; VMCH always on (0580); VMC off at suspend | the root; 0950/0951 drop VMCH for 100 ms at suspend and take it back for card detect, so the card sleeps powered but uninitialised; resume re-initialises it | [O] series and tree; card current [I] |
| eMMC | data partition read-write | every partition read-only | [O]; suspended either way |
| Wi-Fi, CONSYS | unloaded by hand; the firmware stopped at unload (the default then); CONN `0x112` | unloaded by the hook with the firmware left running (0889 default); CONN off (precondition); VCN33-WIFI, CONN, VCN28, VCN18 off at unload | [O] CONN; [O, source] rails |
| Bluetooth, FM, GNSS | not loaded | unloaded by the hook | [O] |
| USB | gadget bound, cable out, D+ dropped and PHY down at suspend | cable out; role none on VBUS loss (0981, 0982), controller already runtime-suspended (`mtu3` suspend returned in 2 µs) | [O] |
| Audio | loaded, card suspended with the system | the same | [O] |
| Measurement | `charge_counter` on the vendor's 17-bit slice (103 µAh steps); 300.75 s windows with about 0.7 s awake (CPU0 alone); 81-86 %, 4.09-4.13 V; four back-to-back windows fell 44.6 to 40.9 mA | `charge_now` and `charge_counter` on the whole counter with its fraction, same units (0903); 604-605 s wall for 600.4 s asleep, so about 3.6 s awake per window (radio unload and reload, CPUs 0-7, session thaw); 95-98 %, 4.00-4.06 V | [O] logs; units [O, source] |

### Ranked candidates

1. **The A53 rail during the sleep: +4 to +10 mA** [I, moderate]. The
   program's "CPU stays powered" path keeps CPU0, the LL cluster, MCUSYS and
   the CCI powered on VPROC1 and their SRAMs on VSRAM_L, and with no
   VPROC/VSRAM DVS and flag bit 9 it leaves both rails where Linux left them.
   D3 slept at the boot state, 1000 and 1100 mV. Now schedutil and the CCI
   devfreq set them, the CCI at 884 MHz and L at 1703 MHz before a suspend and
   1140 mV read after one; an L policy whose CPUs went offline keeps its last
   request on the shared rail. Leakage rises steeply with voltage; the S1-era
   estimate put CPU0, LL, MCUSYS and the CCI at 10-20 mA of D3's 42 mA, so
   about 140 mV more can plausibly cost several mA. It also fits the R windows:
   the leaf drivers unloaded there are not on this path. Item 3's VSRAM_L at
   1200 mV cost about 18 mA awake.
2. **The window's awake part: +1.5 to +3 mA** [I, arithmetic]. 3.6 s awake at
   300-600 mA inside a 604 s window adds 1.8-3.6 mA; D3's 0.7 s at about
   270 mA inside 300.75 s adds 0.6 mA. On this reading R0's asleep current is
   about 51-53 mA. The prepared Wi-Fi fix above lengthens the post hook by
   about 2 s, which adds to it.
3. **GPU rail and LDOs left on: +0.5 to +3 mA** [I, weak]. Not loaded on D3.
   MFGPLL was prepared on both, so only the VGPU buck and the GPU LDOs differ.
4. **The microSD sleeping powered but uninitialised, after the root's writes:
   0 to +2 mA** [I, weak]. Both sides keep VMCH on in the sleep, so the card
   is powered on both; the state it sleeps in and any housekeeping after
   writes differ.
5. **The display's state at entry: 0 to +2 mA** [I, weak]. The same drivers
   suspend it on both sides; only the entry path (lit and under the compositor
   versus blanked by fbcon) differs.
6. **Drift and battery state: about ±1-2 mA** [O, a confound, not a cause].
   D3's four windows fell about 1.2 mA each; they ran at 81-86 % against
   95-98 % now.
7. **The WLAN firmware not stopped before CONN goes off: 0 to +1 mA** [I,
   weak]. The rails it could hold are switched off on every unload path in
   source.

Ruled out or equal on both sides: the program, its flags, wake read-back and
masks [O]; `pmic_modes` [O, R1]; the camera, sensor, touch, haptic, LED,
decoder, Bluetooth and FM groups [O, R2-R3]; the command line [O]; audio
(loaded on both) [O]; the infra gates (more gated now) [O]; the A72s (off on
both) [O]; USB (cable out, controller down on both) [O, I]. Candidates 1 and 2
together span about 6-13 mA, which covers the 9-13 mA gap without the others.

### A/B plan: 600 s windows

Replaced on 2026-12-12 by the [revised plan](#revised-plan-and-test-script-predeclared-2026-12-12).

Common to every window, as in R0-R4: cable out, lid open, idle inhibited,
started over Wi-Fi by a script on the station that reads the gauge just
before `systemctl suspend` and as soon as BOOTTIME moves; `timer_sec=600`,
`timer_resleep` off, `gemini-sodi` masked. Each change runs base, change,
base, so drift shows. Before each window the script also reads, read-only:
the regulator, clock and power-domain summaries from debugfs, `vproc1` and
`vsram` microvolts, every policy's and the CCI devfreq's current frequency,
the panel's DPMS state and `card_off_ms`. A change counts when both pairs
move the asleep figure by 2 mA or more (1 mA for 3-5). Stops as for R0-R4: a
wake other than the timer, a resume error or `WARNING`, the battery under
30 %. Keep every wake line.

| # | One change | How, without a reboot | What decides it | Approvals |
| --- | --- | --- | --- | --- |
| A0 | none, on the live image (148 and 151 add M4U and SMI at boot) | none | the new baseline; if it is not about 54 mA, later figures are compared with it, not with R0 | standing device-test authority after the custodian's review; the owner unplugs the cable |
| A1 | window length: 300 s, 600 s, 300 s, 600 s, state unchanged | `timer_sec` parameter | the slope (Q600 − Q300)/300 s is the asleep current; the intercept is the per-window cost. Correct R0 and D3 by it | as A0 |
| A2 | the A53 floor before the suspend | with CPUs 0-7 still online: every policy's `scaling_max_freq` to `cpuinfo_min_freq`, the CCI devfreq's `max_freq` to its lowest; wait until `vproc1` reads its floor; restore after | 3 mA or more lower: a gemini-base sleep hook that caps before and restores after (no image), later an `opp-suspend` in the next image batch. Under 1 mA: candidate 1 is out | ordinary cpufreq and devfreq limits within the approved A53 DVFS work; as A0 |
| A3 | the microSD keeps its power and state | `card_off_ms` to 0 before, back to 100 after | 1 mA or more lower: weigh the card's suspend state against 0950's recovery | none new: D3's behaviour; as A0 |
| A4 | screen off at entry | the session's DPMS off (the screen-off step, not `cpus-dark`) before the suspend, as D3's blanked `fb0` | 1 mA or more lower: blank first in the sleep path | as A0 |
| A5 | GPU group out | stop the graphical session, unload Panfrost, RT5735 and the MFG clock, blank fbcon; after, `hw-load gpu` and restart the session | 1 mA or more lower: switch VGPU off at suspend in Panfrost's MT6797 ops (a module, iterated by unload and load) | the owner's agreement: it interrupts the session |
| A6 | the WLAN firmware stopped at unload | `unload_wlan_stop=1` for the window | 1 mA or more lower: revisit 0889 | the owner's explicit agreement: two deep-suspend hangs followed this path before 0889 (since tied to SODI residency, not proven); with the watchdog-kept console hook |
| A7 | only if more than 3 mA remains after A1-A6: D3's state on today's image | RAM root by a key held at boot; D3's procedure (CPU0 alone, radios out, `fb0` blanked, no DVFS stack) | 41-45 mA there: the card root's state or userspace holds the rest; about 54 mA: the kernel or image | a power-off and the owner's key at boot; no boot2 write |

Order: A0, A1, A2, A3, A4, then A5-A7 only as needed: about 15 windows,
roughly 3 h on battery at about 55 mA, so start at 80 % or more. A2-A4 add no
polling or wakeups; their fixes are one-shot writes in the sleep path. The
overnight excess over these windows (about 6 mA) is separate: 0873's
re-sleeps resume no device, so A1's per-window cost does not measure it.

### Revised plan and test script (predeclared 2026-12-12)

The plan above assumed CPU0 kept powered, SODI masked and a lit panel. The station now
powers CPU0 down at entry, has SODI on, and suspends from a dark screen, so the A/B plan
is replaced by the one below.

- **A0 and A1 are answered.** The 9.79 h sleep gives the asleep current directly: about
  47 mA, with one wake's overhead spread over 35,233 s [O]. The 600 s windows on image 152
  read 62-65 mA with the same entry, but on a stalled display and with the awake part of
  each window counted [O]; how much each added is not separated [I]. Against D3's
  41-45 mA, the gap left is about 2-6 mA, and D3's own windows include a little awake
  time [I].
- **A2, the A53 floor, is the one question worth a run.** Read on the station with the
  screen dark, CPUs 1-7 offline and the charger in (boot `95ad870c`) [O]:

  | State | `vproc1` | `vsram_l` | CCI |
  | --- | --- | --- | --- |
  | as found | 1200 mV | 1200 mV | 988 MHz |
  | policies and the CCI capped at their lowest | 860 mV | 1100 mV | 234 MHz |
  | caps removed, dark again | 910 mV | 1100 mV | 416 MHz |

  So the rail stays near wherever the last activity left it, up to 340 mV above the floor,
  for as long as the station is dark. Candidate 1 stands, though the power-down may
  already have removed much of its leakage [I].
- **A3, `card_off_ms=0`, is dropped.** It stops the real power cycle of the card that now
  holds the root, for at most about 2 mA.
- **A4 is the normal state now.** A5 to A7 stay as written, only if the gap still matters,
  each with the agreement it names.

[`suspend-draw.py`](scripts/suspend-draw.py) runs seven 600 s windows: base, floor, base,
floor, base, floor, base. Each waits for the session's own idle path (screen off at 120 s,
`cpus-dark`, SODI), then suspends on the SPM timer (`reserve_pct=99`, `timer_resleep=N`).
The charge comes from the kernel's line at entry and from the first moment after the wake,
so the radio unload and reload fall outside it. After each wake it checks that Wi-Fi
rejoined and that iwd started after the phy. About 1.5 h and 5 % of the battery.

- **Hypothesis.** Holding the A53s and the CCI at their lowest point before a suspend
  lowers the asleep current by 2 mA or more. gemini-base 79's `wifi-start` rejoins after
  every wake.
- **Unique observation.** Each floor window against the mean of the base windows beside it,
  with `vproc1` read before each; the first suspends on gemini-base 79; seven more
  suspends after SODI.
- **Branches.**
  - The mean saving is 2 mA or more and all three agree in sign: add a sleep hook to
    gemini-base that sets the floor before a suspend and restores it after.
  - Under 1 mA, with base windows entered at least 100 mV above the floor: candidate 1 is
    out.
  - Between the two, or base windows that happened to enter near the floor: inconclusive;
    compare draw with `vproc1` over all seven before planning more.
  - Wi-Fi does not rejoin: the run stops with the state kept. Read iwd's and the driver's
    lines before any restart of iwd.
  - The station does not come back: the power-down does not fully cover SODI. Force it
    off, mask `gemini-sodi` at the next boot. No console record is kept.
- **Stops.** The charger, the battery under 30 %, a taint, a failed suspend, a kernel
  warning, a wake other than the timer (so any key), Wi-Fi not back in 90 s. Every
  setting is restored however it ends.
- **Checked so far.** Against a simulated station: the full run and ten early stops, each
  with every setting restored. On the station: the charger refusal and its restore, the
  `boot` mode, and the caps set and removed. Not checked: a real window, since the charger
  was in.

To run, with the cable out and the station left alone:

```sh
sudo systemd-run --unit=suspend-draw python3 /var/tmp/suspend-draw.py run
```

The log is `/var/tmp/suspend-draw.log`. Afterwards a `poweroff`, the owner's boot2
selection, and `sudo python3 /var/tmp/suspend-draw.py boot`: it must show `gemini_sodi`
active, `sodi_disabled` 0, `sleep_cpu_pdn` Y, taint 0, Wi-Fi joined with `iwd_after_phy_s`
above 0 and no refusal.

### A5, the GPU's supply (predeclared 2026-12-13; owner agreed to the closed session)

Panfrost keeps VGPU and the GPU LDOs on while loaded, a suspend included, though the GPU's
domains are off [source]. Unloading it turns VGPU off, then the LDOs, so the RT5735 and MFG clock
modules stay loaded here: A5 as written above also unloads them.

- **Run:** session stopped, panel blanked through `fb0`, CPU0 alone, SODI on, cable out. One 600 s
  window with Panfrost unloaded, then one with it loaded again. Same boot, no flash. It follows the
  A72 window of the [all-cores record](../2026-11-01-mt6797-all-cores/README.md), on that boot.
- **Why a pair:** the closed session may change the draw by itself, so the windows of the running
  desktop do not serve as the base.
- **Stop:** VGPU not reported off after the unload, or on after the load; any stop of
  `suspend-draw.py`. The GPU and the session come back however it ends.

| Result | Meaning | Next |
| --- | --- | --- |
| 1 mA or more lower with the GPU out | The supply costs that asleep | Two more windows, then VGPU and the LDOs off at suspend in the MT6797 ops |
| Less than 1 mA apart | Within the spread of single windows | Leave it |

**Result** (2026-12-13, boot `f1948c32`, image 158, gemini-base 87, A72 driver not loaded): 46.2 mA with
Panfrost unloaded and VGPU off, 46.9 mA with both back [O]. 0.7 mA apart, so it is left alone. Both
windows slept 600.4 s with no taint, Wi-Fi rejoined, and the GPU and the session came back.

### Result of the A53 floor run (2026-12-12, boot `5bec6f96`, image 155)

10:40 to 12:07 EST, gemini-base 79-1, cable out, battery 94 to 91 % at the windows'
starts [O]. Every window slept 600.4 s and woke on the SPM timer (`r12=1`).

| Window | Kind | `vproc1` | CCI | CPU0 at entry | Charge used | Draw asleep |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | base | 1200 mV | 988 MHz | 1014 MHz | 7944 µAh | 47.63 mA |
| 2 | floor | 860 mV | 234 MHz | 221 MHz | 7719 µAh | 46.28 mA |
| 3 | base | 1200 mV | 988 MHz | 1547 MHz | 7975 µAh | 47.82 mA |
| 4 | floor | 860 mV | 234 MHz | 221 MHz | 7723 µAh | 46.31 mA |
| 5 | base | 1200 mV | 988 MHz | 897 MHz | 7817 µAh | 46.87 mA |
| 6 | floor | 860 mV | 234 MHz | 221 MHz | 7731 µAh | 46.35 mA |
| 7 | base | 1200 mV | 988 MHz | 897 MHz | 7802 µAh | 46.78 mA |

`vproc1` and the CCI were read in the dark just before the suspend; CPU0's clock is the
kernel's own line at entry.

- **The floor saves 1.44, 1.04 and 0.47 mA, 0.98 mA on average** [O]. That is just under
  the 1 mA branch, with every base window 340 mV above the floor, so **candidate 1 is
  out** as the cause of the gap, and no sleep hook is added. All three pairs agree in sign,
  so a small saving is probably real [I]: about 2 % of the asleep draw.
- **The floor windows agree within 0.07 mA; the base windows spread over 1.04 mA** [O].
  The two that entered with CPU0 at 897 MHz drew about 0.9 mA less than the two at 1014
  and 1547 MHz. The rail at entry may therefore have been below the 1200 mV read earlier
  in those two; it was not read at entry [I].
- **The asleep current is about 47 mA as the station suspends today**, the same as the
  9.79 h sleep gave [O]. The gap to D3 is about 2-6 mA and is still not traced.
- **gemini-base 79 rejoined Wi-Fi after 7 of 7 wakes**, with iwd started 1.8-2.2 s after
  the phy and no refusal [O].
- **Seven more suspends after SODI, all returned**: 14 of 14 with CPU0 powered down [O].
  SODI was entered 59 to 85 times in the 15 s before each.
- Taint 0, no failed suspend, no kernel warning and no display stall line. The timer
  settings and the CCI limit read back as before, as did CPU0-3's limit; CPU4-7 were
  offline, so theirs was restored without an error but not read back [O].

The `boot` check passed on this same boot, so no further restart is needed for it.

## Gemian and this system side by side (2026-12-14)

The same Gemini, on battery with the cable out, lid open, Wi-Fi joined, full backlight and an idle desktop.
First Gemian (3.18.41+), then the trial of the next public release (7.3.8, `gemini-base` 93, balanced
profile). Both scripts waited a minute, read the current every 5 s in the two awake phases, and took the
draw from the PMIC's charge counter.

| Phase | Gemian | This system |
| --- | --- | --- |
| Screen on, 3 min | 435 mA (22 mAh in 182 s); samples 455 mA | 467 mA; samples 467 mA |
| Screen off and awake, 3 min | 139 mA (7 mAh in 181 s); samples 194 mA | 62 mA; samples 62 mA |
| Asleep | 38 mA (6 mAh in 524 s, 7 mAh in 688 s) | 48 mA (20.5 mAh in 1531 s) |

- **Precision:** Gemian's counter shows whole mAh, so its first two figures are good to about 20 mA and the
  third to about 3 mA. Ours shows the fraction. Gemian's samples with the screen off are higher than its
  counter; reading them may wake it.
- **Screen on:** no difference beyond that precision.
- **Screen off and awake:** this system draws less than half. It ran on CPU0 alone with SODI, as in daily use
  on battery after two idle minutes.
- **Asleep:** Gemian draws about 10 mA less. This system unloads Wi-Fi; Gemian keeps its connectivity block's power domain on
  ([how deep each sleep program gets](#how-deep-each-sleep-program-gets-2026-12-16-gemian-31841-against-boot-ad53d8d4)). Both use
  the SPM suspend program. What the 10 mA are is open.
- **Not compared:** how soon each one goes to sleep by itself, other brightness levels, and work of any kind.

The RTC alarm set for 1200 s did not end the deep suspend, as in the two earlier tries. The sleep ended after
1531 s, most likely by a key.

## The 10 mA against Gemian: what the vendor's kernel sets for a suspend (offline, 2026-12-14)

From the vendor's kernel source and a kept Gemian boot log, with no device access. "Ours" is the
v2.1.0 kernel.

- **The vendor's expected power-chip state in a suspend.** The vendor's power checker carries a
  61-register table of MT6351 values for a suspend. Among them: VMODEM (`0x062C` bit 0) and VMD1
  (`0x0640` bit 0) disabled, with hardware sleep control off (`CON9` bit 8); VSRAM_MD enabled;
  VCORE, VS1, VS2 and VGPU enabled under hardware sleep control; VMCH, VEMC, VCN18, VCN28, VCN33,
  VSIM1/2, VIBR, VGP3, VBIF28, VXO22, VSRAM_PROC and VMC with their enable and control bits clear;
  VA18, VIO18, VIO28, VUSB33, VA10 and VDRAM on under hardware control (`CON0` `0x0006`); VTCXO28,
  VRF18, VRF12 and VMIPI with `0x0808`. It is the vendor's reference for a phone without a card or
  a running modem, not a reading of Gemian [source].
- **The modem's supplies.** The vendor's kernel switches VMODEM, VMD1 and VSRAM_MD on only to start
  the modem and off when it stops it [source]. Our device tree does not describe them, so Linux never
  touches them, and they stay as the loaders leave them; neither our state nor the loaders' is
  known [I]. Gemian runs the modem (its MD1 CCCI is live), so on Gemian they are on, under hardware
  sleep control, as the July register reading shows [O].
- **The clock buffers.** Gemian's log shows the 26 MHz clock coming from the RF chip, not the
  power chip (`afcdac=0x2a80008, SPM_BSI_EN_SR=0x2a80008`) [O], so the vendor's power-chip
  clock-buffer setup does not run there [source]. The value it writes, `SPM_BSI_EN_SR`, is copied
  by the suspend program to `0x10229008` at the start of its sleep sequence [O, program listing].
  Ours never writes it. That register looks like the RF crystal's frequency correction, so it
  is not expected to change the draw [I].
- **Why this points away from the radios.** Gemian sleeps at 38 mA with its modem running and,
  by the vendor's design, Wi-Fi still connected [I; neither was checked during the 2026-12-14 run].
  The 10 mA is therefore more likely in the power chip's or the SoC's own sleep state than in a
  radio [I].

The table can only be compared with our values once they are read, and the release kernel has no
debugfs. Next: read those 61 registers and the three modem supplies on our system, read-only and
awake with the screen dark, then on Gemian through the vendor's read path. Every register that
differs from Gemian's becomes one change for a 600 s window.

### Our supplies, read (2026-12-14, boot `ad53d8d4`, v2.1.0)

Read-only from `/sys/class/regulator`, awake, on battery, CPUs 0-7 online, Wi-Fi joined. The script is a
loop over each regulator's `name`, `state`, `microvolts` and `num_users`.

- **The modem's supplies are off:** VMODEM, VMD1 and VSRAM_MD are disabled [O]. That candidate is out.
- **On with no user, and expected off by the vendor's reference:** VXO22 (2.2 V) and VBIF28 (2.8 V) [O].
  Both are LDOs that the loaders leave on and that Linux does not describe [I]. With no load, an LDO costs
  its quiescent current, well under 1 mA [I].
- **On for a reason:** VMCH and VMC (the microSD root); vcn28, vcn18 and vcn33-wifi (Wi-Fi, which the
  sleep hook unloads, taking these supplies off); vio18, vproc1, vsram_l and the RT5735's vgpu [O].
- **On with no user and expected on by the reference:** VCORE, VIO28, VA10, VDRAM, VS1, VS2, VSRAM_PROC
  and VTCXO24 (the RF chip's crystal) [O]. Whether each one is under hardware sleep control is not
  visible in sysfs.
- **MT6351's own VGPU buck** is on at 1.21875 V with no user, while the GPU runs from the RT5735 [O].
  The July reading had it under software control [O], so it probably keeps that voltage in a suspend,
  where the reference expects hardware sleep control [I].

No supply that is on here explains 10 mA by itself [I]. What is left needs the sleep-control bits (a
read-only module) or a comparison of how deep each system's sleep program gets.

### How deep each sleep program gets (2026-12-16, Gemian 3.18.41+ against boot `ad53d8d4`)

One suspend on Gemian, on battery, lid open, Wi-Fi joined, read from its kernel log afterwards [O]. Both
systems run `pcm_suspend_v20`. The program sets one `SPM_SW_DEBUG` bit per handler it runs, and the kernel
reports it as `debug_flag`.

| Field | Gemian | This system (v2.1.0) |
| --- | --- | --- |
| `debug_flag` | `0x1fff` | `0x10ff` |
| Flags (`SPM_SW_FLAG`) | `0x150030` | `0x0d02b0` |
| `r13` | `0x10060104` | `0x00060000` |
| `r12_ext` | `0xa0a0` | `0x20a0` |
| `raw_ext_sta` | `0x6aaa9` | `0x2aaaa` |
| `wake_misc` | `0x10000` | `0` |
| `idle_sta`, `event_reg`, `isr` | `0x1f7`, `0x90100000`, `0x18` | the same |

- **Handlers [O, names from the vendor's kernel]:** both run CPU power-down (bit 12) and the 26 MHz,
  infra, APSRC and VRF18 sleep and wake handlers (bits 0-7). Only Gemian runs DDREN sleep and wake
  (bits 8-9) and the NFC clock-buffer off and on (bits 10-11).
- **Flags [O]:** Gemian sets `EN_NFC_CLOCK_BUF_CTRL` (bit 20); we don't, which accounts for bits 10-11
  missing [I]. We set three it doesn't: `DIS_MD_INFRA_PDN` (7), `DIS_VPROC_VSRAM_DVS` (9, which keeps
  the program away from the A72 buck on I2C6, on purpose) and bit 19, which the vendor marks unused.
- **DDREN [I]:** its sleep event is armed in both. Why ours never runs it is [below](#why-ddren-never-runs-2026-12-17).
- **Gemian keeps more on [O]:** its kernel warned `SYS_CONN is on` and reported `SYS_MD1: on` at the
  suspend. So the power domains of its connectivity block (Wi-Fi, Bluetooth, GPS) and of its modem stay
  on asleep, and it still draws about 10 mA less. That points the gap at the sleep program's setup, not at
  the radios [I].
- **Limits:** one suspend on each side. Gemian's woke after a few seconds on a PMIC interrupt (a key and
  charger-detect report at resume, with the cable out), not on its 120 s alarm, so it did not show its
  draw. The handlers had all run before that wake [O].

### Flag 20 set (2026-12-16, boot `df2b4336`)

One suspend from the station with `EN_NFC_CLOCK_BUF_CTRL` (bit 20) added to the program's flags,
through a test-only `sleep_nfc_ckbuf=1` option (patch 1049 in gemini-pda-linux, loaded by hand, never at
boot). Charger out, display and seven cores off, Wi-Fi up, 56 % at the start.

- **Handlers [O]:** `debug_flag` came back `0x00001cff`, and `r6` `0xfd1d02b0` carries bit 20. The NFC
  clock-buffer off and on handlers (bits 10-11) now run. DDREN (bits 8-9) is the only handler Gemian runs
  that ours still doesn't.
- **Draw [O]:** 50.1 mA over 28,752 s asleep (2,021,202 to 1,622,271 µAh by the fuel gauge). The 1,200 s
  alarm did not end it; a key press did, after eight hours. The returned wake had no backstop, and the
  station came back on the same boot.
- **Reading [I]:** no saving. 50 mA against 48 mA earlier is within what two runs at different charge
  levels can differ by, so turning the NFC output off is not the 10 mA. The flag stays off; patch 1049
  stays as a test option.

### Why DDREN never runs (2026-12-17)

Read from the decoded suspend program, against the vendor's register and event definitions [O, from the
listing]; what it means for the draw is [I].

- **Vectors:** the low byte of each event vector is the event it waits on. EV9 is APSRC sleep (extended
  event 5), EV15 DDREN sleep (13), EV14 DDREN wake (12).
- **Arming:** before its wait the program arms APSRC sleep, VRF18 sleep and DDREN sleep together (event
  mask `0x20a0`). Each handler re-arms the mask when it finishes.
- **The APSRC sleep handler goes further than the DDREN one.** It does an EMI clock-off handshake and
  puts DRAM in self-refresh as the DDREN one does, then also powers down both DRAM PHY channels (unless
  `DIS_DDRPHY_PDN` is set; we leave it clear), changes `SPM_PLL_CON` and sets an infra clock-gate bit. Afterwards it arms only APSRC wake and the VRF18 pair (`0x58` or
  `0x90`), so DDREN sleep can't fire any more.
- **The DDREN handlers are the shallower path.** The program reaches them only when DDREN drops while
  something still holds APSRC, as Gemian's running modem can.
- **Ours took the deeper path:** `SW_DEBUG` bit 5 is written only after the EMI handshake was acknowledged.
  A timeout skips that write and sets `SPM_CPU_WAKEUP_EVENT`, which would have ended the suspend at once. So
  in our suspends DRAM was in self-refresh, with its PHY powered down.
- **Our request masks match the vendor's suspend table:** `SPM_SRC_REQ` `0x40`, `SPM_SRC_MASK` `0x10aa007e`,
  `SPM_SRC2_MASK` `0x00f1001f`.

- **Measured at wake [O]:** in all four suspends with this log, three on boot `ad53d8d4` and the flag-20 one
  on `df2b4336`, the raw extended event status was `0x2aaaa`. Its DDREN-sleep bit (13) is set and its
  DDREN-wake bit (12) clear. `PCM_REG13` was `0x00060000`, so the modem, second-modem and connectivity
  DRAM-enable requests (bits 12, 28 and 4) were all low. Gemian's showed `MD2_DDR_EN` (bit 28) high.

So nothing holds DDREN, and there is nothing to fix there [I]. Gemian's extra handler bits come from its modem
holding APSRC, not from a deeper sleep. The 10 mA gap is not in which handlers the program runs.

### The RTC alarm and the PMIC interrupt (2026-12-17, boots `534fc6fe` and `0f341f73`)

On battery, with the release image and the sleep module loaded by hand.

- **Awake [O]:** a 10 s alarm fired on time. The RTC interrupt counted once and the PMIC's EINT 176 with it.
- **Asleep [O]:** alarms of 60 s and 30 s, set before `systemctl suspend`, did not end the suspend (1,021 s
  and 106 s of sleep). Each time the RTC interrupt counted once, right after the resume. Each sleep ended
  on a key: `r12=0x40`, `raw=0x40` and `pm_wakeup_irq` 25, the keyboard expander (`aw9523`, EINT 10). A press of
  the power button also woke it through IRQ 25. The PMIC's power-key interrupts were handled after the
  resume.
- **Against the vendor's kernel [O, source]:** the PMIC line is the same, GPIO 262, which is EINT 176,
  level-high, with no hardware debounce on either side. Both drivers put every EINT in the CPU's domain at
  init. The vendor's EINT driver leaves its masks alone in a suspend, and ours unmasks 176 as a wake
  source. The PMIC's interrupt clock is on in ours as in the vendor's (`TOP_CKPDN_CON2` bit 11 clear).
- **The SPM wake mask is not the cause [O]:** our suspend lets only the PCM timer and EINT through (`0x41`),
  and the vendor's lets about 17 sources through. [1052](https://github.com/ixoo/gemini-pda-linux/blob/main/patches/v7.3.8/1052-soc-mediatek-mt6797-spm-sleep-let-a-test-widen-the-s.patch)
  adds `sleep_wake_src`, with its default unchanged. On boot `0f341f73`, 60 s alarms did not end a
  suspend with `0x00420041` (secure EINT and SYS_CIRQ added) or with `0x0f47c5c7` (the vendor's set without
  CONN2AP). Both sleeps ran about three minutes and ended on a key, with `r12` and `raw` both `0x40`.
- **The PCM timer is not meant to end a suspend:** `timer_resleep` re-runs the program when only the timer
  woke it, until the battery estimate runs out (about 42 h on these boots).

So the alarm fires in the PMIC, but nothing reaches the SPM's wake inputs from the PMIC's line during the
sleep [I]. The cable wake of 2026-12-11 above also logged `pm_wakeup_irq` 25, so it may have come through
the keyboard expander, not the PMIC [I]. No deep suspend has yet been shown to end on EINT 176.

`srclken_hw` (1051) set on boot `534fc6fe`: three suspends entered and resumed normally [O]. Its draw is
not measured. The battery was at 100%, where the gauge holds `charge_now` at full: it read 3,579,618 uAh
before and after a 1,021 s sleep [O].

Next: find out whether the PMIC drives EINT 176 at all while the SPM sleeps. Log the EINT controller's
status for 176 when the program returns, before Linux handles it, after an alarm that fell during the
sleep. Also check whether a PMIC interrupt ends a SODI idle period.

**EINT 176 at the return (boot `6e514921`, [1053](https://github.com/ixoo/gemini-pda-linux/blob/main/patches/v7.3.8/1053-soc-mediatek-mt6797-spm-sleep-log-the-PMIC-EINT-at-a.patch)).**
A 60 s alarm was set, with the PCM timer ending the suspend at 120 s (`timer_sec=120`, `timer_resleep=0`,
`reserve_pct=100`), so no key touched any EINT [O].

- The suspend ran the full 120 s (`timer_out` `0x003c008a`). The alarm at 60 s did not end it [O].
- At the return `r12` was `0x41`, the timer and EINT, with `raw=0x40`. EINT port 5 read `00010000` (176
  latched) with mask `fffeffff` (176 unmasked) [O]. `pm_wakeup_irq` was 191, the PMIC's EINT, and the RTC
  interrupt counted once [O].

So the PMIC's line was high by the time the program returned, and once latched it reached the SPM's EINT
input. During the sleep it did not end the wait, while the keyboard's EINT 10 does [O]. The likely reading
is that EINT 176, which has no hardware debounce, is only latched once the clocks come back at the timer
wake, while debounced EINTs (0 to 15) latch during the sleep [I, not shown].

Either way, a timer wake sees a fired alarm: `r12` is then more than the timer, so `timer_resleep` does not
send it back to sleep [O]. Ending the PCM period at the armed RTC alarm would make alarms wake a suspend [I].

**The fix: wake at the armed alarm (boot `3b1fc094`, [1054](https://github.com/ixoo/gemini-pda-linux/blob/main/patches/v7.3.8/1054-soc-mediatek-mt6797-spm-sleep-wake-at-an-armed-RTC-a.patch)).**
In `.prepare`, after the alarm timers have set the RTC, the module reads the earliest armed RTC timer. It
ends the PCM period a second after it. With the default settings (`timer_resleep` on, battery estimate
149,246 s) and a 60 s alarm set through `wakealarm`, the module logged "RTC alarm in 57 s". The suspend
returned by itself after 57.0 s (`timer_out` `0x001c8089`) with `r12=0x41` and EINT 176 latched. It woke
fully (`pm_wakeup_irq` 191, the PMIC's EINT), and the RTC interrupt counted once [O]. One run; alarms set
through systemd timers (`WakeSystem=`) go through the same RTC timer list but are untested.

**`srclken_hw` against the fuel gauge (boot `3b1fc094`, 1054 loaded, on battery at 95-97%).** Three 1,200 s
sleeps through the usual script, each ended by the armed alarm with no key (1,198, 1,199 and 1,203 s) [O]:

| `srclken_hw` | `charge_now` over the sleep | `charge_counter` over the sleep |
| --- | --- | --- |
| on | rose 23 mAh (read as −65 mA) | not logged |
| on | fell 63 mAh (read as 190 mA) | 197 uAh in 1,203 s (0.6 mA) |
| off | fell 15.6 mAh (49.9 mA over the run) | 15,627 uAh in 1,203 s (46.8 mA) |

With it off the MT6351's coulomb counter runs through a deep suspend, and `charge_now` agrees with it.
With it on the counter stops for the sleep, and `charge_now` jumps at the wake by tens of mAh either way
[O]. So letting the PMIC follow SRCLKEN does put it to sleep, its fuel gauge with it [I]. This gauge can't
measure that sleep's draw. The saving needs a long run read from `charge_now` after rest, or an external
meter.

**Overnight with `srclken_hw` on (2026-12-17 to 18, boot `3b1fc094`).** One sleep of 38,126 s (10.59 h), ended
by a key, cable out, no alarm set [O]:

| | `charge_now` | `charge_counter` |
| --- | --- | --- |
| Before, after a minute with the screen off | 3,376,162 uAh | -85,146 |
| At the wake | 3,002,199 uAh | -85,344 |
| 301 s later, awake at about 290 mA | 3,016,111 uAh | -109,918 |

- **The counter stopped again:** it moved 198 uAh in the whole night [O].
- **The draw is 32 to 35 mA by voltage [I]:** the fall to the wake gives 35.3 mA. The later reading, with the
  24.6 mAh counted since added back, gives 31.7 mA. At the 46.8 mA counted with `srclken_hw` off, the night
  would have used 496 mAh, not 336 to 374.
- **How good that is:** with the counter stopped, the driver takes the charge from the battery voltage, in whole
  percents (36 mAh, 3.4 mA over this night). The three such readings on this boot were off by about 40 mAh from what was
  expected, so the night's figure is good to perhaps 6 mA. A saving is likely, its size is not settled.

**Gemian's 38 mA has a doubt of its own.** It is 13 mAh of whole-mAh counter steps over two sleeps of 524 s
and 688 s, which include about 12 s awake each. The vendor's kernel sets the same SRCLKEN bits at boot, and
here they stop the counter. Gemian's counter did move [O], so it did not stop for the whole sleep, but nobody
checked that it ran all the time. If it paused, Gemian draws more than 38 mA and the gap is smaller [I].

**An alarm seems to wake Gemian on time.** Its second sleep was set to end 676 s ahead and ended after about
675 s [O, from the script's log]. So the missed alarm is probably not a hardware limit of EINT 176, and the
debounce explanation above is weaker for it [I]. 1054 works around the cause, it does not remove it.

**The gauge's own clock over a suspend (2026-12-18, boot `3b1fc094`).** The MT6351 gauge counts its running
time next to the charge (`FG_NTER`, `0x0cac` to `0x0cb0`), at 16 ticks a second awake. Read with
[1050](https://github.com/ixoo/gemini-pda-linux/blob/main/patches/v7.3.8/1050-soc-mediatek-add-a-read-only-MT6351-register-reader.patch)
around two alarm-ended suspends of 300 s, on battery [O]:

| `srclken_hw` | Elapsed | Gauge clock | Charge counter |
| --- | --- | --- | --- |
| off | 301.9 s | 4,826 ticks, 301.6 s | 4,085 uAh, 48.7 mA |
| on | 301.7 s | 56 ticks, 3.5 s | 358 uAh |

With it off the gauge ran the whole time, so the 47 to 50 mA figures measured that way stand. With it on it
ran only for the few seconds awake around the sleep. Those seconds cost about 0.36 mAh, so the sleep alone
with it off is about 45 mA [I]. The same reading on Gemian would show whether its 38 mA counts the whole
sleep.

**The alarm wake in the v2.1.1 trial (2026-12-18, boot `9043ecb6`).** The boot image of
[trial build 50304380519](https://github.com/ixoo/gemini-pda-arch/actions/runs/50304380519) (gemini-boot
7.3.8-3, image `54e0b231`, kernel commit d964300), with its own sleep module and default options, on
battery [O]:

| Sleep | Alarm set by | Ended |
| --- | --- | --- |
| 08:47:36 | `wakealarm` in sysfs, 60 s | by itself, 08:48:35 |
| 08:49:54 | a systemd timer with `WakeSystem=` | by a key, 40 s early; no result |
| 08:52:00 | the same | by itself, 08:52:59; the timer's job ran at 08:53:00 |
