# Final audit before 1.0.0: developer tools outside developer mode, and the logging (2026-11-30)

## The request and the user's answers of that day

The lead's report of 2026-11-30 had ended with four open points: (1) look at Iceberg's two chandeliers at 2.6, (2) should EFT's scope rule of the area-light
fade be built, (3) listen to the gates, (4) the word for the release texts and the version. The user's answer (2026-11-30, German; the lines joined by " / "):

"1. passt so / 2. lohnt sich das? war mir zumindest bisher nie aufgefallen / 3. tor-lautstärke passt / da es vermutlich die vorerst letzte version sein wird: schau auch noch mal drüber ob irgendwelche entwicklerwerkzeuge außerhalb des entwicklermodus laufen und ob im logging irgendwas aufgeräumt werden sollte. ansonsten würde ich sagen ist das ganze release bereit."

What each part covers, and nothing more:

1. **"passt so"** (to point 1): the author looked at Iceberg's two spawn chandeliers at the local emission cap 2.6 and finds them fine. No time of day is
   named. 2.6 stays the lead's start value; it is no longer "not seen by the author".
2. **"lohnt sich das? war mir zumindest bisher nie aufgefallen"** (to point 2): a question back, not a decision. The author has not noticed the missing scope
   rule. The lead answered in the session that it is not worth it (it matters only when a magnifying optic looks at an area light beyond its fade distance;
   sight lines on these maps are short; it would add per-frame code right before the release) and decided: **EFT's scope rule of the fade stays unmodelled in
   1.0.0**, a known deviation. A decision of the lead, reported to the user.
3. **"tor-lautstärke passt"** (to point 3): the author listened to the gates and their VOLUME fits. No map and no single sound is named; nothing about timing
   or single clips. It closes the open listening item for the gates' loudness as a whole. Which maps' gates the author heard is not stated; the lead reads the
   sentence as covering the rows without a mixer group too (Iceberg, Fort, Skybridge at 0 dB). No gain was changed.
4. **"ansonsten würde ich sagen ist das ganze release bereit"**: apart from the audit below, the author calls the whole release ready. The lead takes it as
   the word to PREPARE release 1.0.0 (umbrella S10, S11, S12 and the cut). It is not taken as the publication word: the scan, the upload, the tag, the push
   and the GitHub release wait for an explicit go.

The task: "schau auch noch mal drüber ob irgendwelche entwicklerwerkzeuge außerhalb des entwicklermodus laufen und ob im logging irgendwas aufgeräumt werden
sollte", for what is probably the last version for a while.

## How it was done

Workflow `v1-final-audit` (read-only, 39 agents): six auditors went through all 174 client files (every logging, gating, hook and per-frame part read; the pure Unity-free models and a few large build and
teardown regions were grep-checked or skimmed, not read line by line); five specialists took the configuration surface in player mode, everything that runs per frame or per call, the two real host logs
of the day (developer mode, Debug enabled), the server, shared and crypto code with the shipped files, and the question of player-mode evidence; every
candidate finding went to an adversarial verifier (26 verified: 18 kept, several of them the same finding from two auditors; 8 dropped), a critic looked for
gaps (two more), a planner ranked. 30 lesser notes were not verified. Then workflow `v1-final-audit-fixes` (five implementers with disjoint files, one
integrator who built and ran the suite, three adversarial reviewers, one fixer, a final gate run), and the lead read the whole diff.

## What is clean (no change)

- The hotkeys F7 to F10 (light-culling probe, rain-cover readback, Lighting Lab snapshot, scene inspector), NoiseProbe, ReverbPulse, the spatial probe, the
  bot spawn probes, the reaction demo, the per-object dumps and the GPU readbacks are installed or run only with `DeveloperOptions.Enabled`, also when an
  archived key says "on". There is no key polling in the client outside developer mode (the four hotkeys and NoiseProbe's mark key sit behind the gate).
- A healthy client start logs two Info lines (the Arena installation, the version and map summary) and nothing at Warning or Error; a healthy raid logs
  nothing at Info or above (seven raids on four maps (Iceberg three times, Air Pit twice, Fort, Skybridge) and the hideout in the day's GPU-2 and MASCHINE11 logs: 0 Warning, 0 Error
  from the mod; the five other maps are in none of those logs). In developer mode with Debug enabled the mod
  writes about 125 lines at start and 270 to 430 lines (72 to 99 KB) per raid; nothing repeats per frame or per second.
- No line carries a key or Arena file content. Full paths appear in the Warning and Error lines of real faults and in the Arena Info line: kept, they are what
  support needs.
- The public configuration has exactly four entries; nothing saves the tuning configuration in player mode (the compaction rewrites the archive file only to merge non-public keys it finds in the public file); the developer-mode latch is read once.

## What was changed

Every item is the smallest change (a gate, a level, a guard) and has a source pin or a test. No config key, default, Bind count or public member changed; the description of `Weather (test)/Weather` gained one sentence ("Ignored outside DeveloperMode.").

**False alarms a player on a clean install could see (now Debug):**

- `EffectsControllerRepairs.cs`: four once-per-process Warnings fired on every ported map at the first hit, bleed, flash or stun, one of them with a
  NullReferenceException text. The Cam2 fallback camera of the ported maps never carries EyeBurn, GrenadeFlashScreenEffect, BloodOnScreen or FastBlur: a
  designed gap. The three skip lines are Debug with the `[RaidFix]` tag ("... by design"). The finalizer on `OnPlayerDamaged` still swallows every exception;
  it logs once at Debug when the exception is a NullReferenceException and `_blur` or `_bloodOnScreen` is null on the instance (read through two cached
  field handles), and keeps its once-per-process Warning for anything else, also when the check itself fails.
- `PhysicsPropSoundRepairs.cs`: the Warning for a prop type without an impact SoundBank (Books, CardBoard: the documented limitation) is Debug; the Warning
  for a failing `SetupSoundBank` stays.
- `LightingLab.cs`: `[LightingLab] E: 0 material(s) matched ...` (developer advice) is Debug. It did not fire in the day's logs.

**Developer tools and comparison switches that an archived key could switch on for a player (now behind `DeveloperOptions.Enabled` at the place of use).**
None of them acts on a clean install; the shared developer configuration holds all of them at their defaults.

- `Spawns/SpawnGateHold` (the test hold; `SpawnGates.IsHeld` and the auto-release in `Watch`): a mode plugin's own hold request is untouched.
- `Monitors/Demo` (the scripted score cycle; `ScoreMonitorView.TickDemo`): a stale demo claim is still released.
- `Map (<key>)/GrassDrawing`, `GrassArt`, `GrassUpload` (developer A/B keys; `NativeGrassRepairs.Reflag`): outside developer mode the shipped values count
  (draw, Pack, SetPixelData). `Grass` and `GrassWind` stay honoured.
- `Decals/HideProjectorDecals` ("Diagnostic option"; `DecalRepairs`).
- `RainCoverLab (<key>)/DrawTransform` and `CoverAll` (experiments; `RainCoverRepairs`): all three reads go through two helpers, so the draw and the
  photo-carries-cover answer of the rain drops cannot drift apart. `FullyIndoorCover` is untouched.
- `Weather (test)/Weather`: gated in `WeatherTestOverride.ModeForSelection` (the only place a player could meet it: Equator at night with the neon rain off);
  the `Mode` property still returns the configured value.

**Tidy:**

- `BallisticTwinRepairs.cs`: the per-object path list (up to 40 lines per raid) only in developer mode; the counts line stays.
- `SainLocationShim.cs`: the Warning for a throwing location setter is once per process (it would have repeated at every SAIN tick; a hypothetical case).
- `EquatorNightNeon.cs`: the "inactive" state string was built ten times a second on Equator by day and then dropped as a duplicate; it is built only when its
  inputs changed.
- Server: nine Info lines `[ArenaMapPort] <map> is available in location selection.` at every start became one:
  `[ArenaMapPort] 9 maps are available in location selection: Arena: Equator, ...`, or `N of 9 maps are available ...` when a map failed (its own failure line
  stays), or none when no map registered. The outcomes behind the status route are unchanged.

New tests: `FalseAlarmLogSourcePinTests`, `DeveloperSwitchGatePinTests`, `DebugTidySourcePinTests`, additions in `SpawnGateModelTests`,
`ScoreMonitorSourcePinTests`, `NativeGrassSourcePinTests`, `MapWeatherRuntimeTests`, `FixedRaidTimeSelectionTests`, `MapRegistrationOutcomeTests`;
`PhysicsPropSoundLifecycleTests` expects no Warning for the missing bank. One reviewer removed the gate from an in-memory copy of the source for SpawnGates, DecalRepairs,
RainCoverRepairs, NativeGrassRepairs and BallisticTwinRepairs and re-evaluated the pins' own string logic in a script: each pin fails without its gate (the xunit
tests were not run against mutated files; the ScoreMonitorView and WeatherTestOverride gates were read, not mutated). The first full run of the suite had one
failing NEW pin (a regex that could not cross a semicolon inside the pinned text), corrected by the integrator. Gates: client `-c Release -p:ArenaMapPortDllOnly=true` and server builds `0 Warnung(en)`, `0 Fehler`;
`Bestanden! Fehler: 0, erfolgreich: 4247, übersprungen: 0, gesamt: 4247` (4,226 before); `validate_map_descriptors.py` OK;
`DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted` (the lead's run of `validate_distribution.py` after rebuilding both DLLs); dist 486 files.

## What was left as it is, and why

- **The Lighting Lab levers and the Tier-2 wetness keys:** they are read from the archive in player mode too, but Equator Night's shipped look is a Lighting
  Lab value (`AmbientOverride = Custom`); gating them would change a released look. Their hotkeys are gated.
- **`NativeMultiFlare.Update`:** it allocates per lamp per frame (a closure and an enumerator; about 10 KB per frame on Fort by estimate, never measured as a
  hitch). A loop rewrite of a released feature right before the release was not taken; offered to the user as a follow-up.
- **EFT's own `errors.log`** (the game's `Logs` folder, not the BepInEx log) gets about ten lines per raid on a ported map. Read by the lead from the test
  host's Logs folder for the lead's three processes of the day (13 plain raids on eight of the nine maps): per raid two `WeatherObstacle.Instance is null`, one
  each of `SeasonsMaterialsFixer.Instance is null`, `ImpostorsRenderer.Instance is null`, `Invalid windSettings` and `New spatial system created, some
  modules may not work properly!`, two plus two SpawnPointMarker sync lines (`... will be deleted` / `... will be added`), and in most raids `JetMaterial ==
  null` and `Invalid switch from Status:AutumnLate to AutumnLate` (the counts are in ignored `work/tmp/v1-audit/lead/eft-errors-log.md`). They are EFT's messages about a scene
  without those singletons or about spawn rows that live only in the backend data; none reaches the BepInEx log (0 in the day's logs), and removing one would
  need an IL patch on a vanilla method that runs on every map. One sentence for the release note instead.
- Paths in Warning and Error lines; the untagged startup lines of `Plugin.cs` (pinned texts); the Debug blocks that appear twice because EFT calls
  `CreateFromScene` twice; the main-thread time of the IndoorFloorSmoothness classification (a known trap); `ArenaMapRaid.CurrentMap`.
- A census test "every tool key is gated": each fix has its own pin; the general rule is in AGENTS.md.

## Two things reported to the user

- The shared developer configuration holds `Audio diagnostics/NoiseProbe = Capture`: the capture probe of the Equator noise hunt runs on the author's
  machine in developer mode in every raid. Not a player matter; the author may set it to Off (the lead does not edit that file).
- **Player-mode host evidence is old:** GPU-2 on 2026-10-10 (two maps) and a startup on the user's vanilla install on 2026-10-21 (client 0.3.0). Every later
  run had developer mode on. The test host's configuration folder is shared with the author's PC and a player-mode start compacts it, so the lead does not
  switch it. Offered: the release build goes to `D:\SPT41vanilla` (its own configuration, developer mode off), the user plays one raid there and the lead
  reads the log. Until then "player mode" stands on the code reading, the truth tables of the reviewers and the pins.

## Not checked

- Nothing of this section has run on a host yet: at the time of writing another session was running an ArenaMode test on GPU-2. The Debug-versus-Warning
  branch of the `OnPlayerDamaged` finalizer, the server's summary line and the developer-mode half of the gates (the test hold and the demo still work with
  developer mode on) are for the next host run; the player-mode half cannot be run on that host at all.
- A flash or stun grenade on a ported map; a player with an archive that holds one of the gated keys; the SAIN setter failure.

## The full Python suite on `5a8b83d` (the emission follow-up commit)

Started 11:16:21, ended 12:23:51, the checkout at that commit and clean at both ends: `Ran 4326 tests in 4027.474s`, `FAILED (errors=2, skipped=92)`. Both
errors are `numpy ... ArrayMemoryError: Unable to allocate 22.7 MiB` in `test_yard_bake_inputs.RegionModelTests`, raised while the 39 agents of the audit
ran beside the suite (the lead's reading of the cause); the lead reran the module alone afterwards: `OK`. No test failed an assertion. The clean full run belongs to the release tree (umbrella S12),
with nothing running beside it.

## 2026-11-30 (afternoon) - Correction after the first host run: the hit-overlay Warnings were not false alarms

The section "What was changed" above lists four `EffectsControllerRepairs` Warnings as false alarms "on every ported map at the first hit, bleed, flash or
stun". **That finding was wrong, and the change was taken back** (the file is again what 0.7.0 shipped; the pins of `FalseAlarmLogSourcePinTests` now say
that the four lines STAY Warnings).

- **What the host showed** (GPU-2, 14:10 to 14:35, release build `1.0.0+b30baec`, developer mode on): in a Fort raid with bots the player was shot dead
  (`last death: ... (AKS-74UN, Chest)`), and the log holds no line of `EffectsControllerRepairs` at all, neither the new Debug lines nor a Warning. The
  camera dump of that raid lists the camera's components: `... FastBlur(off) DeathFade(off) BloodOnScreen ... EffectsController ... GrenadeFlashScreenEffect(off)
  EyeBurn(off) ...`. The ported maps' camera is the donor camera (`WeatherRig.UseDonorCameraPrefabForCurrentMap()`), and it carries all four overlays.
- **Why the audit went wrong:** the class comments of the file describe the early state, when the ported maps ran on EFT's bare fallback camera ("Cam2"),
  which has none of these components. The auditor and its verifier read the code and those comments, called the guards a designed permanent gap and marked
  it "MEASURED"; nobody looked at a log. With the donor camera the guards are fallbacks: they fire only when that camera is missing, and then a
  once-per-process Warning is exactly right. Months of bot raids with `warnings 0` had said the same.
- **What stays from section A:** the Warning for a prop type without an impact SoundBank (Books, CardBoard: a documented gap) is Debug, and the Lighting
  Lab advice line is Debug. Every other change of the audit stays as described.
- **Texts:** the sentence about "no false-alarm Warning at the first hit, bleed, flash or stun" is removed from README, FORGE, CHANGELOG, the release note
  and the package README text.
- **Rule for a later audit** (also in AGENTS.md): a claim about what a player's log contains is checked against a real log before it becomes a change.

Checked in the same host run, on that build: the server's summary line (`14:09:39.583 [ArenaMapPort] 9 maps are available in location selection: Arena:
Equator, Arena: Bay 5, Arena: Air Pit, Arena: Bowl, Arena: Iceberg, Arena: Chop Shop, Arena: Block, Arena: Fort, Arena: Skybridge`); with developer mode on,
the test hold still holds and releases (`[SpawnGates] navmesh probe: every probed gate sealed (2 probed)`, then
`released (developer test hold, 30.1 s after the raid timer started)`) and the monitor demo still claims (`[Monitors] claimed by 'developer-demo'`); nine
plain raids, two raids with bots and the hideout with 2 Info lines and 0 Warning or Error lines of the mod. The full account of that run and of the run on
the final build is in [release-preparation-20261130.md](release-preparation-20261130.md).

## 2026-12-03 - The default mode on a host

The audit's statements about the default mode rested on code reading, truth tables and source pins (no host could run it: GPU-2 shares its configuration
folder with the author's PC). On 2026-12-03 the user wrote that the mod's configuration files were deleted; GPU-2's configuration folder held none, and the release build
`1.0.0+481c018` ran there with developer mode off: four public settings, two Info lines at the start and no Warning or Error of the mod in nine plain raids, three bot raids and the
hideout; no developer camera dump, no `[NoiseProbe]` and no `[BotSpawn]` line; F7, F8, F9 and F10 without any log line (their on-screen side was not looked at); six diagnostic Harmony
patches fewer than in developer mode (the `BotSpawnProbe`). What that run could NOT show, because the host then held no developer archive: that a switch left on
in an old developer configuration is ignored (the six groups of section B); that stays with the pins. Record:
[release-preparation-20261130.md](release-preparation-20261130.md), section "2026-12-03 - A fourth build".
