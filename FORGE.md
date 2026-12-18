# ArenaMapPort

Bring **Equator, Bay5, Air Pit, Bowl, Iceberg, Chop Shop, Block, Fort and Skybridge from Escape from Tarkov: Arena** into SPT (the nine maps that ship).

## Nine maps, ten atmospheres

- **Equator Day:** clear weather, a fixed noon start and natural lighting.
- **Equator Night:** a rainy midnight variant with neon lights, colored
  chemlights, haze and reflective floors. A natural look is available in settings.
- **Bay5:** the harbor arena with its surrounding scenery, normal time
  progression and dynamic weather.
- **Air Pit:** an abandoned terminal hangar with the furnished main hall and its
  four shops, the passport hall and the apron. Normal time progression with both
  time phases, dynamic weather, and two gates as extractions.
- **Bowl:** the stadium arena with its sunken field, a crashed Mi-26 in the middle, containers, guard
  towers and a gated team pocket at each end. Normal time progression with both time phases, dynamic
  weather, and two gates as extractions. The spectator stands are scenery, and Arena's own grass grows at its walls and lawns (since 0.7.0).
- **Iceberg:** the resort hotel on a rocky canyon, with a rotunda, lobby, atrium, pool hall and cafe
  inside and a street area around it, in Arena's CheckPoint layout: two team pockets behind sliding
  gates at the east and west ends and three capture points between them. The sea below the canyon
  uses the same native water as Bay5's harbor. It uses the server's time of day and weather, as on
  Bay5, and the two gates as extractions. It has no spectator crowd; Arena's own grass grows along its walls and kerbs (since 0.7.0).
- **Chop Shop:** a garage hall with a walled street yard, in Arena's TeamFight layout: a team pocket
  at each end, one capture point and four moving gates, with Arena's own spectator crowd in the
  stands. It uses the server's time of day and weather, as on Bay5 (summer set only, no winter
  look), and the two gates as extractions. It includes a DynamicMaps overview (since 0.7.0); it has no native water.
- **Block:** a residential courtyard between apartment houses (Arena's own name for it; shown in the game as
  "Arena: Block"), in Arena's TeamFight layout: two sealed team pockets about 130 m apart, one behind a rising
  facade gondola and one behind two swinging gate leaves, and one capture point, with Arena's own spectator
  crowd on its balconies. It uses the server's time of day and weather, as on Bay5 (summer set only, no winter
  look), and the two gates as extractions. Arena's grass grows on the lawns of the courtyard. It has
  a DynamicMaps overview including both team pockets and raised routes; it has no lamp flare or native water.
- **Fort:** a fort in Arena's TeamFight layout (Arena's Prison scene family; shown in the game as
  "Arena: Fort"): two team pockets, a north and a south house, each behind a portcullis gate, with Arena's
  sea drawn with the same native water as Bay5's harbor.
  It uses the server's time of day and weather, as on Bay5 (summer set only, no winter look), and the two
  gates as extractions. It has no spectator crowd; Arena's own grass grows on it, its lamps have Arena's own flares, and nine
  invisible border walls from Arena's own level borders keep you in. It has a DynamicMaps overview.
- **Skybridge:** a railway station with its halls, a bridge and glass roof panes (Arena's own Railway
  Station scene family; shown in the game as "Arena: Skybridge"), in Arena's TeamFight layout with two team pockets and
  their gates. It uses the server's time of day and weather, as on Bay5 (summer set only, no winter look), and
  the two gates as extractions. It has no spectator crowd and no native water; Arena's own grass grows on it,
  its lamps have Arena's own flares, and Arena's own area lights give its halls warm accents. It is roofed almost
  everywhere, so rain drops on the screen rarely appear there. It has a DynamicMaps overview.

All nine maps include bot navigation, original environmental audio, material
sounds, room acoustics and decals; Equator and Bay5 also have restored dust, and
Equator, Bay5, Bowl, Chop Shop, Fort and Skybridge original lamp flares (Air Pit, Iceberg and Block have none). Gunshots ring
differently in a big hall than in a small shop: the per-room gunshot reverb is on by default on
all nine maps (its room data is invented; since 0.6.0 the big halls ring weaker and much shorter,
about 2.5 s instead of about 6.5 s at 1500 Hz in the main halls of Equator and Air Pit; approved by the author's ear on 14 November 2026) and can be switched off per map with DeveloperMode
enabled (enable it and restart EFT).

**1.0.1** is a small update to 1.0.0 (two fixes, one precaution and key files for Arena 0.6.3.0.49246; the distribution has the same 486 files; the two DLLs and four key files differ and 480 files are identical). For everybody: until 1.0.0 the picture froze once
for one long frame (about 0.6 to 3 seconds, depending on the map) a few seconds after a raid started, on every map but Bay5 (Bay5 never had the long freeze; its pass already read one copy and takes about 0.4 s); one pass of the mod read its samples one by one from the
graphics card and now reads one copy of the image the mod renders to find out what lies under a roof (the depth photo). Measured on the test host on 12 December 2026 the pass took 126 to 195 ms on those eight maps; a short hitch remains, the picture is unchanged.
The second fix concerns two special cases. On Fort, Iceberg, Bowl, Block and Chop Shop Arena's data gives the indoor zones of the buildings no number, so for everything that asks the
game "is this player inside?" every room counted as outdoors; Equator, Bay5, Air Pit and Skybridge carry numbers and are unchanged. Since 1.0.1 the mod numbers those zones at raid
start, one number per building. You notice it only during SPT's winter event (13 to 31 December by default), when the icy frame in snowfall now ends inside buildings, as on EFT's own
maps (measured on Fort; on the other four maps it follows from the numbers and the game's code), and with AI mods that read the number (SAIN does; read from its code, not measured
in play), which treat rooms there as indoors; the bots' sight does not change (by the game's code and the maps' settings, not measured). The
precaution keeps three bot behaviours of the boss Knight and his two followers, which need building entrance data that no ported map has, off on a ported map (read from
the game's code, not run with one of those bots; no ported map spawns them). The release build's host run (default mode, SAIN 4.5.1, winter season) covered one raid on
each of the nine maps (the floor pass read one copy and took under half a second on each), Fort with bots and snowfall (frost ended indoors and stayed away; SAIN's indoor flag true for a bot in a room, false for one in the open), one
raid on vanilla Factory and the hideout, with no warning or error from the mod (the test host's Arena is 0.6.1.0.48206). The key files: Arena's update 0.6.3.0.49246 added one scene, which renumbered the resource files of every
later scene, and changed the size of three of the files the keys use; with 1.0.0's key files on that build Air Pit, Iceberg, Block and Skybridge do not load (read from the code, not run), and 1.0.1's key files of those four
maps carry one more entry for it after the older ones (nothing changes on Arena 0.6.1 or 0.6.2; the bundles are unchanged). The nine key files unlocked on Arena 0.6.1.0.48206, 0.6.2.0.48473 and one installation of 0.6.3.0.49246,
and all 15 bundle files of the four maps opened through the shipped key files on that installation (17 December 2026). Not covered: the freeze fix compared with 1.0.0 on the release build, an ArenaMode match, an installation
over 1.0.0 in the game (either ZIP), a game start or raid on Arena 0.6.3, Fika. The author asked for the two fixes and has not looked at 1.0.1. Players who already have a complete 1.0.0 can instead take the small update ZIP (about 0.7 MB, a file of the GitHub release), which is only for a complete 1.0.0 installation (its files were compared with the full ZIP's by an extraction check; it was not installed on a real SPT installation or started in the game). The rest of this page describes the maps as of 1.0.0.

Fort and Skybridge are new in 1.0.0. The author looked at Fort by day and at night and found it fine ("Fort bei
Tag & Nacht passt, nachts etwas dunkel aber stimmig, ist nunmal spärlich beleuchtet"; the sentence covers its look as a
whole and names no single item). The author found Skybridge's night too bright at first, set its lamp level to 1.0,
which is now the default, and said it fits ("Skybridge ist nachts etwas hell, habe den Wert auf 1,0 gesenkt und würde
sagen der passt"; that covers its night brightness at that value, not Skybridge by day). The author found the ambient
sounds fine ("Umgebungssounds passen"; no map named), confirmed the names "Arena: Fort" and "Arena: Skybridge" ("Namen
passen"), and found the volume of the gate sounds fine ("tor-lautstärke passt"; no map or single sound named). Both
maps ran on the test host with and without bots, with their gates held and released, and all nine maps ran with bots
in one session (development builds, developer mode on); not checked: single sounds by ear, Skybridge by day, rain on the
screen on Skybridge (it is roofed almost everywhere), the DynamicMaps minimap and peek views, a respawn onto an in-box
marker, Fika, and any ArenaMode match.

New in 1.0.0 on the six older maps that have some (Skybridge has them too): Arena's own area lights (local light
sources that add coloured accents), on by default, no setting, at a cost of about 0.11 to 0.13 ms per frame on
the test host. What changes by eye: a stronger green pool at Equator's capture point; a cool wash on Air Pit's hall
roof and aircraft; a faint cool wash in Iceberg's pool hall and warm lamps at its west entrance; small pools of cool
light at Chop Shop's lab lamps and gate signals that are red while the gates are held and green after the release;
the chandelier rooms of Block lit instead of black; shaded sides on Bowl a little lighter by day. Bay5 has none.
Two deliberate differences from Arena: lights that darken an area are not built (they made walkable places black), and
through a magnifying scope a light beyond its fade distance stays off. The author said "ja ich denke die
lichter passen alle" (30 November 2026; read here as being about the area lights as a whole; it names no map or single light).
The author chose Air Pit's lamp ceiling by eye: the over-bright lamps of its Asian shop, which had glowed as white blobs since
its first release, are now lowered and the author said it looks good at 2.6 ("sieht es gut aus", 30 November 2026; the sentence
names no single material). Iceberg's two candle chandeliers in the gate house at the east spawn have their own ceiling of 2.6, a value
of the developer that the author looked at and found fine ("passt so"; the author found the other Iceberg lamps fine as they
are, "alle anderen passen"). The developer looked at the released maps' lights from a few camera positions only.

Fixes that touch the older maps: the projection decals of Block no longer throw an error line at the end of some raids,
and Iceberg no longer logs a warning line when you stand in some of its sound volumes (neither had a known effect on
picture or sound). With the map pack BEAQO 1.1 installed beside this mod, the selected raid time is respected: BEAQO's copy of
this mod's time-of-day code made the maps with server time start at noon, and could do the same to Equator after a night
selection (the fix is unit-tested and was not run in the game with BEAQO installed).

Block is new in 0.7.0 (Arena's `Arena_Yard`). The author looked at the map and listened to it on 21 November 2026,
night included, and approved it ("sieht gut aus, auch nachts, ist dann halt wie die anderen maps im außenbereich
recht dunkel. hört sich gut an, ambient sounds können etwas lauter sein (gain auf 5, range auf 3)"); the statement
covers the look and the sound as a whole and names no single item, and Block's ambient mix (gain 5 dB, range 3) is the
author's own by ear. The author looked at it again on 22 November 2026 and found it fine ("Block passt"; no single
item named).

Native grass is new in 0.7.0 on Bowl, Iceberg and Block: Arena's own tufts with seed stalks along walls, kerbs and
lawns, on by default (no setting), from a fourth encrypted file per map (the grass code reads no file from your Arena folder; the file opens with the map's key, so the installed
Arena is still required). It has no collision, no footstep or bullet effect, is pressed flat when walked over and sways with the weather's wind, and it cost
about 0.13 to 0.27 ms per frame on the test host (1080p, frame limiter lifted; measured before the sway was added). Rain on the screen is new in 0.7.0 on every map: in rain, in
the open and not under a roof, drops run down the screen (it was missing on every ported map before; under a roof there
are none; no setting). The author has seen the rain drops and found them fine ("Block passt, Regentropfen auch",
22 November 2026); they were checked on the test host on Block and Equator for 0.7.0, and in the open on Fort since
(29 November 2026). The grass first
stood still in the wind; the sway was added at the author's request and checked on the test host by a frame comparison on the
three grass maps, and after it was added the author wrote "ja das Gras passt jetzt" (meaning 'yes, the grass is fine now',
22 November 2026; the sentence names no map, weather or view).

Chop Shop is new in 0.6.0 (Arena's `Arena_AutoService`, shown in the game as "Arena: Chop Shop"). Its
ambient mix is a computed start value; the author listened to the map on 14 November 2026 and asked for no change (the statement was that everything
fits; it names no single item).

Iceberg joined in 0.5.0. Arena's data holds a few lamps far brighter than on any other map, so at
raid start the port lowers the strongest of them to a limit of 4.6 and lifts the dimmest to a floor
of 1.8 (4.8 and 1.9 in 0.5.0; a saved pair of those moves once), and restores the originals when the raid ends (values the author chose by eye; changeable
with DeveloperMode). Its ambient mix is a first choice, not yet listened through.

Since 0.6.0 the six older maps have more Bot spawn rows for mode plugins, and their two exits stand in the team
start areas (Block, Fort and Skybridge have their own Bot rows and two exits in their pockets from the start; Block has 18 Bot rows) with their green flares (a plain raid spawns you a few metres from an 8-second exit;
in the two ArenaMode Team Deathmatch runs on Bowl and Iceberg, ArenaMode hid the extraction and nobody extracted; bots never use exits).
On Air Pit the north gate cannot be reached in a plain raid, because the passport gates stay shut until a mode
plugin opens them. On Iceberg, the first spawn at some start points can stand within 2 m of an exit flare and
look tinted green.

Since 0.4.0 the original animated spectators fill the stands of Equator, Bay5, Air Pit and Bowl, and
since 0.6.0 those of Chop Shop and since 0.7.0 those of Block (six of the nine maps; Iceberg, Fort and Skybridge have none), with spatial crowd calls (one every 4 to 8 seconds) and a quiet crowd
murmur from each group of spectators. Since 0.5.0 the murmur is Arena's own neutral in-match crowd
bed (0.4.0 used its postmatch recording). The crowds can also answer match events: a mode plugin
asks through the `SpectatorCrowd` contract, and one to three original fan clips (70 in all) answer,
and the stands add one of Arena's louder cheering or angry crowd recordings. ArenaMode 0.4.0 and later uses the contract and drives the reactions from its match events; a plain raid
without a mode sends no event, so nothing reacts there. The roar beds are exported 6 dB louder than in 0.5.0 (since 0.6.0);
that level has not been listened to. The crowds use about
0.54 GB of video memory per raid on each crowd map and add about two seconds to raid loading (see
Known limitations).

The gates and vehicles at the team spawn enclosures use Arena's own open positions and,
where Arena has them, its motions (at half their time). They stand open from raid start, or a
mode plugin such as ArenaMode holds them closed and opens them when the fight starts; Air Pit's
passport control stays shut until a mode plugin opens it. A few doors that Arena itself never moves
(three warehouse rollers on Bay5, the FCK shop's roller shutter on Equator) stay shut. Block's two gates are a
rising facade gondola and two swinging leaves. Fort's are two portcullis gates, and Skybridge has gates too (a plain raid parks them open;
the gate sounds play only when a mode plugin holds and releases them).

## Compatibility

Tested with **SPT 4.1.6 / EFT 0.16.9.5-40743**.

Chop Shop, Block, Fort and Skybridge are registered as locations in SPT, but whether and when ArenaMode offers them in its
matches is up to ArenaMode. This project has run no ArenaMode match on Chop Shop, Block, Fort or Skybridge.

Requires an installed **Escape from Tarkov: Arena**, which is sold separately from
Escape from Tarkov. The maps are built from its files, so the server lists them and the
client loads them only when the Battlestate Games launcher's Arena installation is found
and complete (the same way SPT needs an installed Escape from Tarkov); without it the
Arena locations do not appear, and a message at the main menu then names the reason
and what to do. For an installation the launcher did not register, set its
folder in `General / ArenaInstallPath` (client) and in
`SPT_Runtime/user/mods/ArenaMapPort/config/arena-install.json` (server); the check still
runs in full. The map bundles are encrypted with a key derived from the Arena files each map
is built from, so they work only next to your own Arena files: a requirement, not copy
protection (anyone with Arena can decrypt them; the art and audio shipped beside the bundles
are not encrypted). The keys are built for Arena 0.6.1.0.48206 (the key files of Chop Shop, Block, Fort and Skybridge for 0.6.2.0.48473; since 1.0.1 those of Air Pit, Iceberg, Block and Skybridge also carry an entry for Arena 0.6.3.0.49246), and the key files of
the six older maps were checked on 0.6.1.0.48206, 0.6.2.0.48473 and for 0.6.0 the newer hotfixes 0.6.2.0.48598 and 0.6.2.0.48767, byte-identical to 0.6.0's files (Block's on 0.6.1.0.48206, 0.6.2.0.48473 and 0.6.2.0.48767; Fort's and Skybridge's key files were checked on those three builds on 29 November 2026, and 1.0.0's nine key files unlocked on each of the same three builds on 30 November 2026, and 1.0.1's on 0.6.1.0.48206, 0.6.2.0.48473 and one installation of 0.6.3.0.49246 on 17 December 2026 (no game start or raid on 0.6.3); the key files of Equator, Bay5, Bowl and Chop Shop are byte-identical to 0.7.0's); the four older maps also open on 0.6.0.0.47752; Iceberg, Chop Shop, Block, Fort and Skybridge were not checked there;
after an Arena update that changes a map's resource files, that map waits for an updated
ArenaMapPort package with the key for that build (Arena 0.6.3.0.49246 did that to four maps, and 1.0.1 carries their keys); the other maps keep working.

Designed for **ArenaMode**, installed separately. ArenaMapPort provides the
maps; ArenaMode provides its match rules and respawns. No loot or scav raids
are included. Fika compatibility has not been verified.

**DynamicMaps is optional:** overview maps for all nine maps are included and load automatically
from ArenaMapPort's own `dynamicmaps` folder; DynamicMaps' installation stays untouched.
The seven older overviews were opened in game on the test host with DynamicMaps 1.3.0 for 0.7.0, Fort's at five positions and Skybridge's at four on 29 November 2026. The 1.2.1 path was checked
offline against the actual DLL and has not been run in game since the loader changed. Air Pit and Bowl show their
ground floors; their upper spectator areas are omitted. Block combines its connected raised routes
and both team pockets in one overview. Fort and Skybridge have their own overviews.

## Installation

Close EFT and the SPT server, then extract the whole release ZIP into your SPT directory.
Merge both `BepInEx` and `SPT_Runtime`, then restart the server and game. The release's
`.sha256` file lists the checksum of the full ZIP.

The ZIP is about 9.1 GiB. Upgrading from 1.0.0: extract the whole ZIP over the installation the same way (keep `BepInEx/config`); it replaces both DLLs,
the key files of Air Pit, Iceberg, Block and Skybridge and the manifest, nothing has to be deleted and no setting changes; or, only for a complete 1.0.0 installation, extract the small update ZIP `maschine-ArenaMapPort-1.0.1-update-from-1.0.0.zip` (about 0.7 MB, on the GitHub release page; the release notes have the checks) over it the same way, with EFT and the server closed, which gives the same files. Upgrading from 0.7.0: extract the whole ZIP over the installation the same way
(keep `BepInEx/config`); it replaces both DLLs and adds Fort's and Skybridge's files and the area-light data files of seven maps, so take everything from
the ZIP (replacing only the DLLs gives a missing-file warning). The seven older maps' bundles are byte-identical to 0.7.0's, and so are the key files of Equator, Bay5, Bowl and Chop Shop (those of Air Pit, Iceberg and Block carry the added entry for Arena 0.6.3.0.49246).
Upgrading from 0.6.0: extract the whole ZIP over the
installation the same way (keep `BepInEx/config`); it replaces both DLLs and adds Block's files, the grass files of Bowl, Iceberg and Block and
the overview files for Chop Shop and Block, so take everything from the ZIP (replacing only the DLLs gives a missing-file warning and no grass).
Upgrading from 0.5.0: extract the whole ZIP over the installation the same way (keep
`BepInEx/config`). It replaces both DLLs and adds Chop Shop's files; it also replaces the other maps' server data, the crowd
graphs together with the shared texture manifest, Air Pit's changed bundles and the roar recordings, so take everything from the ZIP.
Upgrading from 0.4.0 (or 0.3.0): the same; it also adds Iceberg's files and the crowd reaction clips. The
old postmatch murmur file of 0.4.0 is no longer used and can stay or be deleted. From 0.3.0 it also replaces
the Equator scenes bundle and adds the spectator, gate-sound and score-monitor files.

Updating a development build? Move the old `BepInEx/plugins/ArenaMapPort`
directory outside `BepInEx/plugins` before extracting to avoid duplicate plugins.

## Natural Equator nights

In F12, enable **Appearance / NaturalEquatorNight** before your next raid to
remove the added neon treatment. The time remains midnight and the weather
stays unchanged. Equator Day and the other eight maps are unaffected.

## Known limitations

- The intermittent short static reported during Equator play was fixed in 0.4.0 (a defect in the mod's
  own Equator bundle; the author confirmed in play on 30 October 2026 that it is gone). The Equator
  bundle of 0.3.0 carries the defect, so upgrading from it replaces that bundle.
- EFT's own sound bundle has no impact sounds for the Books and CardBoard prop types, so 39
  Equator props (30 Books: shoes, books, blue cups and a road cone; 9 CardBoard: pizza boxes
  and office folders) and any props of those types on the other maps stay silent when they hit
  something.
- The crowd murmur and the 4-to-8-second pauses between spectator calls date from 0.4.0; the author
  listened to them in play on 30 October 2026 and approved them. The crowd reactions and the cheering
  and angry recordings were heard by the author only in the developer demo (7 November 2026, found
  good), on Equator and Bowl; a plain raid without a mode sends no match events.
- Iceberg has had fewer raids on the test host than the older maps. Its ambient mix, its gate sounds
  and the lamp limits (4.6 and 1.8) are first choices, the 0.6.0 lamp values ran in one Iceberg raid on the
  test host, and it has no spectators and no per-light flares.
- Chop Shop has had raids on the test host with and without bots (no warning), but fewer than the older maps. Its ambient mix
  (computed start values) stays: the author listened to the map on 14 November 2026 and asked for no change (no single item named); the louder roar beds
  have not been listened to; whether a player can climb
  the tribune decks, the rain readback and a raid with ArenaMode from this project are not checked.
- Block has had raids on the test host with and without bots, a gate hold and release, and PMC squads, with no warning, but
  fewer than the older maps. The author approved its look and sound as a whole and looked at it again on 22 November 2026; its gate sounds, crowd calls and reactions
  were not listened to one by one. Not checked: the north gate leaves seen from the north pocket, a long raid with every
  wave, a player at one of its invisible border walls, its sun shadows at the lowest shadow quality, and any ArenaMode match
  (no ArenaMode match ran on it).
- Grass (Bowl, Iceberg, Block, Fort, Skybridge) and the rain drops on the screen (all maps) were checked on the test host only, the drops
  on Block, Equator and, in the open, Fort (29 November 2026; Skybridge is roofed at every place tried). The author has seen the rain drops and the grass with its sway and wrote of them "Block passt, Regentropfen auch" and "ja das Gras passt jetzt" (22 November 2026; neither sentence names a weather or view, the second no map). Not checked: a missing or damaged grass file, a scope view, the lowest
  texture quality, DLSS/FSR, Bowl and Iceberg at night and in rain, the sway at calm weather by eye, and the glasses and wet ground in rain.
- The appended spawn rows and the exits in the team start areas ran in plain raids on all six older maps and in two ArenaMode Team
  Deathmatch runs (Bowl, Iceberg); a respawn onto an in-box marker, other ArenaMode modes with the new rows and the flares seen
  from across a map are not checked.
- The crowds decode 135 shared images into about 0.54 GB of video memory per raid on
  each of the six crowd maps and add about two seconds to raid loading. The GitHub release
  notes explain how to skip a map's crowd.
- Fort and Skybridge ran on the test host in raids with and without bots, with their gates held and released (the gate sounds were
  logged on the test host; separately, the author found the volume of the gate sounds fine, "tor-lautstärke passt", 30 November 2026,
  naming no map), but have had fewer raids than the older maps, and the 1.0.0 release build's own host run
  (default mode, developer mode off) covered each of the nine maps once without bots, Fort once and Skybridge twice with bots, and the hideout. Fort's and Skybridge's look beyond the quoted sentences, single sounds, the grass on them by eye, and any ArenaMode match are not
  checked.
- Arena's area lights were never compared with Arena's own picture; a scope beyond a light's fade distance shows it off, and a shot lamp
  keeps its light. Their look was checked with the in-game developer mode on; with it off (the default) they were built and
  removed without a fault on the 1.0.0 release build's host run, by the log.
- EFT's own `errors.log` (in the game's Logs folder) gets about ten harmless lines per raid on a ported map, EFT's messages about a
  scene without its usual weather and season objects.
- Fika compatibility has not been verified.
