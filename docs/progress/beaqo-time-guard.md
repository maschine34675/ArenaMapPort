# Time of day next to BEAQO 1.1 - 2026-12-03

BEAQO 1.1 (Sankese's map pack, BepInEx GUID and Harmony id `com.sankese.CWMapPort`, source gitlab.com/Sankese/BEAQO-1.1) carries a copy of our
`TimeOfDayRepairs` prefix on `InitWeather`. With both mods installed, our server-time maps started at 12:00 whatever time was selected, and Equator
started at 12:00 whenever BEAQO's prefix ran after ours. This record holds the finding, the fix on branch `fix/beaqo-time-guard`, its checks and what
is open. **Nothing is merged, deployed or pushed, and the cut of 1.0.0 is untouched.** (State when this record was written; the branch was merged into 1.0.0 later
the same day, see the last section.)

**Whose word this rests on.** The collision came up in the ArenaMode session while BEAQO 1.1 was put on ArenaMode's default whitelist (ArenaMode
record `docs/reports/2026-11/BEAQO-11-REVIEW-20261130.md`). The lead explained it and offered the fix in ArenaMapPort; the user, 2026-12-03:
"ja, setz das in ArenaMapPort um".

## The finding (source and decompile read, nothing run with BEAQO installed)

- `BaseLocalGame<EftGamePlayerOwner>.InitWeather` (`_decompiled/EFT/BaseLocalGame.cs:489-499`) picks the start time in this order: random when
  `IsRandomTime`, else a `_specialTimeResolver` entry for the location id, else the CURR/PAST branch from the backend time. Vanilla seeds the
  resolver for `factory4_day` and `factory4_night` only.
- BEAQO's copy (`src/CWMapPort/CWMapPort.Client/TimeOfDayRepairs.cs`, identical to ours apart from namespace and comments) gates on the `arena_`
  prefix but looks the map up in its own registry, which holds only its own maps (`ArenaMapRegistry.All`: `cw_old_sawmill`, `dz_deadzone`,
  `nk_nuketown_desolated`, `nkr_nuketown_russia`, `shp_shipment` and the 27 Contractors maps, none of them `arena_*`). For every one of OUR maps it
  therefore takes the legacy branch: its hidden `TimeOfDay/Enabled` defaults to true (bound with `BrowsableAttribute.No`, no migration turns it off)
  and its `ArenaFixedHour` defaults to 12, so it sets `IsRandomTime = false` and seeds `_specialTimeResolver[<our id>] = today 12:00`.
- Our prefix, on a server-time map (all except Equator), only cleared `IsRandomTime`/`IsRandomWeather` and returned; the foreign entry stayed, and
  `InitWeather` took it before the CURR/PAST branch. Result: Bay5, AirPit, Bowl, Iceberg, Chop Shop, Block, Fort and Skybridge always at noon, the
  sky clock then advancing from noon.
- On Equator our prefix seeds 12:00 or 00:00 itself (indexer assignment). Both prefixes are patched at Harmony's default priority, where the one
  patched later runs later; when that was BEAQO's, a night selection started at noon while the Equator night profile was active.
- BEAQO's own maps are not affected by either prefix (none starts with `arena_`).

## The fix

- `TimeOfDayRepairs.PrefixPatch()` is the one definition of the prefix: `after = { "com.sankese.CWMapPort" }` and `priority = Priority.Last`.
  `HarmonyPatches.InstallTimeOfDayFix` installs it, and the runtime tests patch through it. "after" orders us behind BEAQO at any priority;
  `Priority.Last` orders us behind any other copy at a normal priority. An id in "after" that is not loaded is ignored by Harmony.
- `Apply`, server-time branch: `DropForeignStartTime` removes a resolver entry for the map id and logs it at Debug (`[TimeOfDay] <id>: dropped the
  start time HH:mm another mod set; the selected server time applies.`). Vanilla never seeds an `arena_*` id and this class never seeds a server-time
  map, so any entry there is foreign. The dictionary belongs to the raid's game instance: no configuration or saved value changes.
- Equator needs no new code: running last, its own seed overwrites the foreign one.
- No key, default or player text changes. The prefix still never throws into EFT's load chain (the drop runs inside the existing try/catch).

## Checks (on the branch, worktree `D:\ArenaMapPort-BeaqoTimeGuard`)

- Client `dotnet build -c Release -p:ArenaMapPortDllOnly=true` with `tools/tests/DynamicMapsNoStage.targets` (a worktree has no `work/`): 0 warnings,
  0 errors.
- `dotnet test ArenaMapPort.Server.Tests -c Release` with the same no-stage targets and `ARENAMAPPORT_WORK_DIR`, `..._SPATIAL_AUDIO_DIR`,
  `..._GATE_SOUNDS_DIR`, `..._EXTRACT_ROOT` on the primary checkout's `work/` (read only): 4,268 tests, 4,264 passed, 4 skipped (the Arena-data pins,
  `ARENAMAPPORT_ARENA_DATA` not set), 0 failed. The release record's 4,247 plus the 21 new cases.
- New cases in `MapWeatherRuntimeTests` (production prefix through `PrefixPatch`, the existing `BaseLocalGame` double with backend time 04:18:53):
  - `AForeignStartTimeOnAServerTimeMapIsDropped`: every released server-time map, CURR and PAST, with today 12:00 already in the resolver; the
    raid starts at the selected server time (04:18:53 or 16:18:53) and the entry is gone (16 cases).
  - `OurPrefixRunsAfterAForeignCopyOfIt`: a stand-in for BEAQO's legacy branch patched under its Harmony id after ours at the default priority (the
    shipped case), before ours, after ours at `Priority.Last`, and under another id after ours at the default priority; Bay5 PAST starts at 16:18:53
    and Equator PAST at 00:00 with the night profile in every row (4 cases).
  - `TheGameInstallsThePrefixThroughItsOrderedDefinition`: the patch definition's method, "after" and priority, and a source pin that
    `InstallTimeOfDayFix` patches through `PrefixPatch()` (1 case).
- Six hand mutants against `MapWeatherRuntimeTests` (55 cases), all killed: the drop call removed (20 failures), `resolver.Remove` removed (20),
  "after" removed (2), `Priority.Last` removed (2), the installer patching a plain `HarmonyMethod` (1), the drop limited to CURR (12). The
  restored source passed 55 of 55 again.
- No other plugin seeds the resolver for our ids: of every plugin DLL under `D:/SPT41/BepInEx/plugins` and the Fika bed's
  `D:/SPT41Fika/BepInEx/plugins` (Fika included), only our client names `_specialTimeResolver` (searched as UTF-8 and UTF-16).

## Not verified

- Nothing ran in the game. A native check needs BEAQO 1.1 installed next to ArenaMapPort (its LFS download is about 4.7 GB); the user put in-game
  tests with BEAQO for later (ArenaMode session, 2026-11-30). What it would show: a Bay5 raid at a selected time starts at that time with BEAQO
  installed, and the Debug line above appears once.
- The ordering in the game's Harmony. The tests run HarmonyX 2.16.1, the client compiles against HarmonyX 2.7.0 (BepInEx.Core 5.4.21), and the
  game's `BepInEx/core/0Harmony.dll` is HarmonyX 2.9.0. The compile proves that `HarmonyMethod.after`, `priority` and `Priority.Last` exist on that
  line; that 2.9.0 sorts the two prefixes as 2.16.1 does was not observed.

## Open

- **Release placement (the user's decision).** The branch starts at `f240c5f` (the records commit of the 1.0.0 preparation). Into 1.0.0: merge into
  `feature/v1.0.0`, then a new build commit, the gates, a host run and a new cut, because the cut ZIP holds the client DLL of `b0a7c8a`. Otherwise
  1.0.1 after the publication of 1.0.0. The CHANGELOG line goes in with that decision ("Fixed: with BEAQO 1.1 installed, the maps with server time
  started at noon and Equator could start at noon after a night selection").
- **Second collision, seen in the source and not changed here.** Both mods transpile `BloomAndFlares.OnRenderImage`: BEAQO's `MuzzleFlareMask`
  is ours apart from the namespace, and neither has a map gate. The transpiler that runs second finds no native flare seed any more (`count` 0),
  logs `[Flare] expected one native flare seed, found 0; muzzle exclusion disabled` as a Warning and installs nothing; the copy that ran first masks
  the muzzle flashes for every map with the same code. So the visible result should not change, but with BEAQO patched first the Warning is ours
  (once per session, when our copy patches). A fix would recognise a call site another copy already rewrote and log at Debug instead.
- **For Sankese** (only if the user wants to write): the copy of `TimeOfDayRepairs` acts on every `arena_*` id; gating it on BEAQO's own registry
  would end the collision from his side.

## 2026-12-03 - Merged into 1.0.0

User, 2026-12-03 (the ArenaMapPort session): "außerdem müsste der branch noch für 1.0.0 gemerged werden: fix/beaqo-time-guard". The branch (`7b1f36f`) was
fast-forwarded into `feature/v1.0.0`; the release placement of the section "Open" is thereby decided (1.0.0, not 1.0.1). The CHANGELOG entry, the release
note's bullet, one sentence each in README, FORGE and the package README text and the known limitation about the second overlap (the muzzle-flare mask)
are in the commit after the merge, which is the new build commit of 1.0.0: the cut of `b0a7c8a` is superseded, and the build, the gates, the host run and the
cut are made again ([release-preparation-20261130.md](release-preparation-20261130.md) gets the section for it). Every text says that the fix is unit-tested
and was not run in the game with BEAQO installed. The second overlap stays unchanged: its Warning is known from reading the sources only, and a claim
about what a player's log contains is checked against a real log before it becomes a change (the rule of 2026-11-30).

The build commit is `481c018`. On its host run without BEAQO (GPU-2, 2026-12-03, default mode) HarmonyX patched `InitWeather` "with 1 prefixes", this
mod's, through `PrefixPatch()`; each of the twelve raids logged its `[TimeOfDay]` line (Equator `selected=CURR start=12:00`, the eight server-time maps
`native server time and weather`) and none logged `dropped the start time`: without a foreign copy nothing changes, as designed. The fix itself stays
unverified in the game until BEAQO is installed beside the mod.

Released with 1.0.0 on 2026-12-03 (the user's word that evening). The branch `fix/beaqo-time-guard` and its worktree were removed on the same word. The
in-game check next to BEAQO 1.1 and the second overlap stay open as described above.
