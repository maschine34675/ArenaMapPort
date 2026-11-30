// ArenaMapPort.Shared — multimap generalization (docs/progress/multimap-generalize.md).
//
// One record per ported Arena location, replacing the ~15-file literal duplication the
// hardcoding audit found (every constant Client/Server/Editor/tooling needs to address one
// map's bundles/scenes/identity, in one place). ArenaEquatorLocation.cs is intentionally left
// completely UNCHANGED by this file — every Equator field below is read directly off that
// class's own consts/statics rather than re-declared as a second literal, so byte-for-byte
// drift between the two is structurally impossible (not just guarded by a unit test).
using System;
using System.Collections.Generic;

namespace ArenaMapPort.Shared
{
    /// <summary>
    /// Everything a ported Arena location needs to be served, gated, registered and
    /// displayed — one instance per map key. See docs/progress/multimap-generalize.md §1 for
    /// the full field-by-field rationale.
    ///
    /// A plain class with a constructor, not a C# 9 positional record: ArenaMapPort.Client
    /// targets netstandard2.1, which has no System.Runtime.CompilerServices.IsExternalInit —
    /// `init` accessors (which a positional record's compiler-generated properties use) fail to
    /// compile there (CS0518) without a polyfill. Plain get-only properties avoid the whole
    /// question; nothing here needs record value-equality or `with`-expressions.
    /// </summary>
    /// <summary>
    /// exfils-stage2 (docs/progress/exfils-stage2.md) — one exfiltration point the client authors at runtime
    /// (the ported scenes ship no ExfiltrationPoint components; EFT only carries name/timing/eligibility of an
    /// exit from the server, never a position). Name must equal the base.json <c>exits[].Name</c> the server mod
    /// ships (tools/maps/&lt;key&gt;.exits.json is the single source; a unit test keeps this table in step).
    /// Position is the authored floor point (NavMesh-sampled at runtime), Size the trigger box in metres.
    /// </summary>
    public sealed class ArenaExitDescriptor
    {
        public string Name { get; }
        public float X { get; }
        public float Y { get; }
        public float Z { get; }
        public float SizeX { get; }
        public float SizeY { get; }
        public float SizeZ { get; }
        public float RotationY { get; }

        public ArenaExitDescriptor(string Name, float X, float Y, float Z,
            float SizeX = 4f, float SizeY = 3f, float SizeZ = 4f, float RotationY = 0f)
        {
            this.Name = Name;
            this.X = X;
            this.Y = Y;
            this.Z = Z;
            this.SizeX = SizeX;
            this.SizeY = SizeY;
            this.SizeZ = SizeZ;
            this.RotationY = RotationY;
        }
    }

    /// <summary>What the raid-start opening does with an OpenedBarriers entry (ArenaMapDescriptor.GateRoleOf).</summary>
    public enum ArenaGateRole
    {
        Plain,  // switched off at raid start, never offered to SpawnGates
        Start,  // offered to SpawnGates: held closed only while a mode plugin holds the gates
        Held,   // closed at raid start in every mode, sealed for bots, opened only by SpawnGates.Release
    }

    /// <summary>
    /// One invisible wall the client raises at raid start (AuthoredBorderRepairs): a vertical box from (X0, Z0) to
    /// (X1, Z1) spanning MinY..MaxY on the movement layer. AirPit's set follows Arena's own TeamFight outline (the
    /// LevelBorder polygon of its culling bake), with the north edge pulled onto the passport-hall facade line.
    /// Mirrors the map sidecar's "authored_borders" (AirPitMapTests.AuthoredBordersMatchTheSidecar).
    /// </summary>
    public sealed class ArenaBorderDescriptor
    {
        public string Name { get; }
        public float X0 { get; }
        public float Z0 { get; }
        public float X1 { get; }
        public float Z1 { get; }
        public float MinY { get; }
        public float MaxY { get; }

        public ArenaBorderDescriptor(string Name, float X0, float Z0, float X1, float Z1, float MinY, float MaxY)
        {
            this.Name = Name;
            this.X0 = X0;
            this.Z0 = Z0;
            this.X1 = X1;
            this.Z1 = Z1;
            this.MinY = MinY;
            this.MaxY = MaxY;
        }
    }

    /// <summary>
    /// One oriented, invisible solid wall the client raises at raid start from the map's tracked border sidecar
    /// (LevelBorderBoxRepairs, <see cref="ArenaMapDescriptor.LevelBorderBoxes"/>): a BoxCollider of the world size
    /// (<see cref="SizeX"/>, <see cref="SizeY"/>, <see cref="SizeZ"/>) centred at the world position (<see cref="CenterX"/>,
    /// <see cref="CenterY"/>, <see cref="CenterZ"/>) and turned by the unit quaternion (<see cref="RotationX"/>,
    /// <see cref="RotationY"/>, <see cref="RotationZ"/>, <see cref="RotationW"/>). Yard's 104 rows are Arena's own layer-29 border cubes of its
    /// Scripts scene, which no package imports (tools/extract/extract_level_borders.py writes them to tools/maps/yard.borders.json and
    /// prints this literal with --csharp). Unlike <see cref="ArenaBorderDescriptor"/> (thin movement-layer walls along a polygon) a box
    /// keeps the cube's own shape and sits on the LevelBorder layer, which is what a kept cube is. Mirrors the sidecar's "rows" number for
    /// number, in row order (validate_map_descriptors.py, YardMapTests).
    /// </summary>
    public sealed class ArenaBorderBox
    {
        public float CenterX { get; }
        public float CenterY { get; }
        public float CenterZ { get; }
        public float SizeX { get; }
        public float SizeY { get; }
        public float SizeZ { get; }
        public float RotationX { get; }
        public float RotationY { get; }
        public float RotationZ { get; }
        public float RotationW { get; }

        public ArenaBorderBox(float CenterX, float CenterY, float CenterZ, float SizeX, float SizeY, float SizeZ,
            float RotationX, float RotationY, float RotationZ, float RotationW)
        {
            this.CenterX = CenterX;
            this.CenterY = CenterY;
            this.CenterZ = CenterZ;
            this.SizeX = SizeX;
            this.SizeY = SizeY;
            this.SizeZ = SizeZ;
            this.RotationX = RotationX;
            this.RotationY = RotationY;
            this.RotationZ = RotationZ;
            this.RotationW = RotationW;
        }
    }

    /// <summary>
    /// The empty cells of a ceiling lamp lattice that LampFillRepairs fills at raid start with copies of one authored
    /// template lamp: <see cref="TemplatePath"/> is the hierarchy path of the template (root scene object first, as
    /// <c>BoothDoorRepairs.FindByPath</c> reads it), <see cref="Y"/> the world height of every copy and
    /// <see cref="Cells"/> the flat list x0, z0, x1, z1, ... of their world positions. A flat float array keeps the
    /// registry literal short; <see cref="Count"/>, <see cref="CellX"/> and <see cref="CellZ"/> read it as pairs.
    /// AirPit's passport hall is the only user. Mirrors the map sidecar's "lamp_fill"
    /// (AirPitMapTests.LampFillMatchesTheSidecar).
    /// </summary>
    public sealed class ArenaLampFillDescriptor
    {
        public string TemplatePath { get; }
        public float Y { get; }
        public float[] Cells { get; }

        /// <summary>Number of cells. A trailing unpaired value is not a cell (the consistency tests refuse an odd array).</summary>
        public int Count => Cells.Length / 2;

        public float CellX(int index) => Cells[2 * index];

        public float CellZ(int index) => Cells[2 * index + 1];

        /// <summary>Name of the copy for cell <paramref name="index"/>; "(fill 0)" doubles as the idempotence marker.</summary>
        public static string CloneName(string templateName, int index) => templateName + " (fill " + index + ")";

        public ArenaLampFillDescriptor(string TemplatePath, float Y, float[] Cells)
        {
            this.TemplatePath = TemplatePath;
            this.Y = Y;
            this.Cells = Cells;
        }
    }

    /// <summary>
    /// One node an Arena gate moves (tools/maps/&lt;stem&gt;.doors.json, docs/progress/door-poses.md): the closed pose it
    /// has in the scene and the open END pose of Arena's own animation. <see cref="Barrier"/> is the path of the gate's
    /// root (an OpenedBarriers entry; Equator's booth doors are not barriers, their path is the assembly root under
    /// SPAWN_DOORS or Respawn_2; a LAMP GROUP is no barrier either: Equator's EXIT_LIGHT_EMISSIVE and AirPit's BUS_LIGHT carry
    /// switch rows only, DoorPoseModel.LampBarriers), <see cref="Part"/> the barrier root's direct child (the object BoothDoorRepairs switches
    /// off; "" = the barrier root itself moves: Bay5's rollers), <see cref="Node"/> the transform path below the part that
    /// is animated ("" = the part itself). Positions and euler angles are LOCAL to the node's parent (Unity localPosition
    /// / localEulerAngles).
    ///
    /// Source: <see cref="SourceClip"/> (a Mecanim clip, Bowl: the angles are the clip's raw values, multi-turn spins
    /// included, meant to be interpolated component-wise as Quaternion.Euler of a lerped triple),
    /// <see cref="SourceDotAnimator"/> (Arena's DOTween script: the targets are absolute local values, rotations are
    /// meant to be interpolated as a quaternion slerp between Quaternion.Euler(ClosedEuler) and Quaternion.Euler(OpenEuler))
    /// or <see cref="SourceBorrowed"/> (Arena authors no motion for this gate, the neighbour's is used).
    /// <see cref="Seconds"/> is Arena's own duration, unscaled. <see cref="Ease"/> maps the elapsed fraction k of the
    /// duration to the fraction of the path: smoothstep k*k*(3-2k) (the client's stand-in for Bowl's clips), linear k,
    /// inOutQuint (DOTween: k2 = 2k; k2 &lt; 1 ? 0.5*k2^5 : 0.5*((k2-2)^5 + 2)) or curve (Unity AnimationCurve of
    /// <see cref="Curve"/>: a flat array of time, value, inSlope, outSlope per key on a 0..1 timeline, cubic Hermite between
    /// neighbouring keys with the left key's out slope and the right key's in slope; null for the other eases) or outBack
    /// (DOTween Ease.OutBack with its default overshoot constant 1.70158: (k-1)^2 * ((s+1)(k-1) + s) + 1; it passes 1 at
    /// k = 0.370, peaks at 1.1 at k = 0.580 and settles on exactly 1 at k = 1, so the node overshoots its open pose by a
    /// tenth of the travel; Yard's construction cradle, DotAnimator ease number 27).
    /// <see cref="At"/> is null, or the WORLD position of the barrier root instance the pose is for (the same hierarchy
    /// path occurs twice: Equator's two unnumbered Door_Sliding_Respawn, Bay5's two Gates_Depot_Frame); it matches an
    /// instance within <see cref="AtTolerance"/>. Mirrors the sidecar's "poses" number for number (DoorPoseSidecarTests,
    /// validate_map_descriptors.py).
    ///
    /// A SWITCH row (<see cref="IsSwitch"/>, AirPit's passport lamps RED / GREEN, 2026-10-24; the exit lamps of Equator and AirPit, 2026-10-25) does not move its node: it
    /// sets the node's active state, <see cref="ClosedActive"/> while the gate is closed (the node's state in the scene) and
    /// <see cref="OpenActive"/> once it is open. Its closed and open transforms are the node's scene transform on both
    /// sides, <see cref="Seconds"/> is Arena's duration word (0), <see cref="Ease"/> is linear and unused. The two switch
    /// parameters are the constructor's last optional ones (named arguments in the registry), so every transform row is
    /// unchanged. A part NAME may repeat among one barrier's direct children (AirPit's 16 passport leaves reuse 6 names): the
    /// lookup returns every row of the name and the client picks the rows of a node by the closed position
    /// (DoorPoseModel.SelectRowsForNode, within <see cref="ClosedPositionTolerance"/>).
    /// </summary>
    public sealed class ArenaDoorPose
    {
        public const string SourceClip = "clip";
        public const string SourceDotAnimator = "dotanimator";
        public const string SourceBorrowed = "borrowed";
        public const string EaseSmoothstep = "smoothstep";
        public const string EaseLinear = "linear";
        public const string EaseInOutQuint = "inOutQuint";
        public const string EaseCurve = "curve";
        public const string EaseOutBack = "outBack";

        /// <summary>The overshoot constant of <see cref="EaseOutBack"/>: DOTween.defaultEaseOvershootOrAmplitude (1.70158), read
        /// from EFT's DOTween.dll. The sidecar stores no overshoot field; the ease name IS this constant.</summary>
        public const float OutBackOvershoot = 1.70158f;

        /// <summary>A barrier root closer than this (metres) to <see cref="At"/> is the instance the pose is for.</summary>
        public const float AtTolerance = 0.05f;

        /// <summary>Rows that share a part (and node) name are told apart by the closed local position: a node whose local
        /// position lies within this many metres of <see cref="ClosedPosition"/> takes the row (AirPit's passport leaves).</summary>
        public const float ClosedPositionTolerance = 0.05f;

        public string Barrier { get; }
        public string Part { get; }
        public string Node { get; }
        public string Clip { get; }
        public float Seconds { get; }
        public float[] ClosedPosition { get; }
        public float[] ClosedEuler { get; }
        public float[] OpenPosition { get; }
        public float[] OpenEuler { get; }
        public string Source { get; }
        public string Ease { get; }
#nullable enable
        public float[]? Curve { get; }
        public float[]? At { get; }

        /// <summary>Switch rows only (null on a transform row): the node's active state while the gate is closed / once it is
        /// open. Both are set or both are null (the validators and the sidecar tests pin that).</summary>
        public bool? ClosedActive { get; }
        public bool? OpenActive { get; }
#nullable restore

        /// <summary>Is this row a switch (SetActive) rather than a transform pose?</summary>
        public bool IsSwitch => ClosedActive.HasValue;

        /// <summary>Number of keys of <see cref="Curve"/> (4 floats each); 0 when there is none.</summary>
        public int CurveKeyCount => Curve == null ? 0 : Curve.Length / 4;

        /// <summary>Is this pose for the barrier root instance at the world position (x, y, z)? A pose without <see cref="At"/>
        /// is for every instance of its path.</summary>
        public bool AppliesTo(float x, float y, float z)
        {
            if (At == null) return true;
            float dx = At[0] - x, dy = At[1] - y, dz = At[2] - z;
            return dx * dx + dy * dy + dz * dz <= AtTolerance * AtTolerance;
        }

#nullable enable
        public ArenaDoorPose(string Barrier, string Part, string Node, string Clip, float Seconds,
            float[] ClosedPosition, float[] ClosedEuler, float[] OpenPosition, float[] OpenEuler,
            string Source = SourceClip, string Ease = EaseSmoothstep, float[]? Curve = null, float[]? At = null,
            bool? ClosedActive = null, bool? OpenActive = null)
#nullable restore
        {
            this.Barrier = Barrier;
            this.Part = Part;
            this.Node = Node;
            this.Clip = Clip;
            this.Seconds = Seconds;
            this.ClosedPosition = ClosedPosition;
            this.ClosedEuler = ClosedEuler;
            this.OpenPosition = OpenPosition;
            this.OpenEuler = OpenEuler;
            this.Source = Source;
            this.Ease = Ease;
            this.Curve = Curve;
            this.At = At;
            this.ClosedActive = ClosedActive;
            this.OpenActive = OpenActive;
        }
    }

    /// <summary>
    /// One Arena TV prop whose <c>ArenaMonitorHolder</c> shows a mode's timer, score or alive count (tools/maps/&lt;stem&gt;.monitors.json, written by
    /// tools/extract/extract_score_monitors.py; docs/progress/score-monitors.md). <see cref="Path"/> is the PROP's hierarchy path (the holder's parent,
    /// "TV/Arena_Home_theater (3)") inside <see cref="Scene"/> (Equator's two DesignStuff scenes repeat the same paths). <see cref="At"/> is the holder's
    /// WORLD position in the scene data, the canvas centre: it tells apart a path that repeats inside one scene (Bowl's two "... SCORE" props) and is
    /// checked against the loaded prop (<see cref="AppliesTo"/>). <see cref="ArenaType"/> is the holder's raw type word: 0 timer, 1 score, 2 alive
    /// (confirmed by Bowl's prop names), 6 final score and 7 player board (inferred), 10 unknown; what the port draws for a word is
    /// <c>ScoreMonitorLayout.FaceOf</c>, and the sidecar's <c>face</c> says the same. <see cref="ActiveInScene"/> is the prop's activity in the imported scene
    /// data: only an active prop gets a screen (AirPit's two team-box screens and Bowl's inactive base set stay dark). The sidecar also carries the
    /// template name, the confirmed flag, the prop scale, the canvas size and the reader's side; the client reads those from the prop itself.
    /// </summary>
    public sealed class ArenaScoreMonitor
    {
        /// <summary>A prop whose mount point lies closer than this (metres) to <see cref="At"/> is the prop the row is for.</summary>
        public const float AtTolerance = 0.05f;

        public string Scene { get; }
        public string Path { get; }
        public float[] At { get; }
        public int ArenaType { get; }
        public bool ActiveInScene { get; }

        /// <summary>Is a prop whose <see cref="ArenaScoreMonitorMount"/> point stands at the world position (x, y, z) the one this row is for?</summary>
        public bool AppliesTo(float x, float y, float z)
        {
            float dx = At[0] - x, dy = At[1] - y, dz = At[2] - z;
            return dx * dx + dy * dy + dz * dz <= AtTolerance * AtTolerance;
        }

        public ArenaScoreMonitor(string Scene, string Path, float[] At, int ArenaType, bool ActiveInScene)
        {
            this.Scene = Scene;
            this.Path = Path;
            this.At = At;
            this.ArenaType = ArenaType;
            this.ActiveInScene = ActiveInScene;
        }
    }

    /// <summary>
    /// One row of a local emission cap (2026-11-30, docs/progress/iceberg-release.md "Local emission cap"):
    /// a NODE of the imported scene data named by <see cref="Scene"/> and the hierarchy <see cref="Path"/>. Arena repeats sibling names (Iceberg's two
    /// spawn chandeliers share one path), so <see cref="At"/> is the node's WORLD position in the scene data and tells the candidates apart
    /// (<see cref="AppliesTo"/>, within <see cref="AtTolerance"/> metres). Mirrors the sidecar's <c>local_emission_caps[].objects[]</c>.
    /// </summary>
    public sealed class ArenaLocalEmissionObject
    {
        /// <summary>A node whose world position lies closer than this (metres) to <see cref="At"/> is the node the row is for.</summary>
        public const float AtTolerance = 0.05f;

        public string Scene { get; }
        public string Path { get; }
        public float[] At { get; }

        /// <summary>Is a node that stands at the world position (x, y, z) the one this row is for?</summary>
        public bool AppliesTo(float x, float y, float z)
        {
            float dx = At[0] - x, dy = At[1] - y, dz = At[2] - z;
            return dx * dx + dy * dy + dz * dz <= AtTolerance * AtTolerance;
        }

        public ArenaLocalEmissionObject(string Scene, string Path, float[] At)
        {
            this.Scene = Scene;
            this.Path = Path;
            this.At = At;
        }
    }

    /// <summary>
    /// A group of objects whose emissive slots are capped at their own emission LEVEL (the units of <see cref="ArenaMapDescriptor.EmissionCap"/>),
    /// below the map's cap: the shared material of such an object is used by many other lamps, so the cap is applied per renderer slot, never to the
    /// material. <see cref="Name"/> (letters and digits, starts with a letter, unique per map) becomes part of the developer key
    /// <c>Lighting (&lt;key&gt;)/EmissionCap&lt;Name&gt;</c>. Mirrors the sidecar's <c>local_emission_caps</c>.
    /// </summary>
    public sealed class ArenaLocalEmissionCap
    {
        public string Name { get; }
        public float Cap { get; }
        public IReadOnlyList<ArenaLocalEmissionObject> Objects { get; }

        public ArenaLocalEmissionCap(string Name, float Cap, ArenaLocalEmissionObject[] Objects)
        {
            this.Name = Name;
            this.Cap = Cap;
            this.Objects = Objects ?? new ArenaLocalEmissionObject[0];
        }
    }

    /// <summary>
    /// The one pose every <c>ArenaMonitorHolder</c> has below its TV prop (49 of 49 holders of the five maps agree; the sidecars' <c>mount</c> block):
    /// prop-local position and rotation (quaternion x, y, z, w), the uniform local scale and the canvas rect in canvas pixels, pivot in the middle. The
    /// canvas is readable from the prop's +X side (its forward, local +Z, is the prop's -X). World size = prop scale x <see cref="Scale"/> x rect.
    /// </summary>
    public static class ArenaScoreMonitorMount
    {
        public static readonly float[] Position = { 0f, 0f, 0.369285f };
        public static readonly float[] Rotation = { -0.5f, 0.5f, 0.5f, -0.5f };
        public const float Scale = 0.00054f;
        public const float Width = 1930f;
        public const float Height = 1163f;
        public const float PivotX = 0.5f;
        public const float PivotY = 0.5f;
    }

    public sealed class ArenaMapDescriptor
    {
        public string Key { get; }                 // "arena_equator" / "arena_bay5" — LocationTable key, base.json Id
        public string IdField { get; }              // 24-hex MongoId, minted once, never regenerated (desyncs profiles/insurance)
        public string PresetBundleKey { get; }      // served key, e.g. "maps/arena_equator_preset.bundle"
        public string PresetAssetName { get; }      // e.g. "arena_equator.scenespreset.asset" — base.json Scene.rcid
        public string ScenesBundleKey { get; }      // served key, e.g. "arena_equator/arena_equator_scenes.bundle"
        public string NavMeshBundleKey { get; }     // served key, e.g. "arena_equator/arena_equator_navmesh.bundle"
        public string ScriptsSceneName { get; }     // authored-fresh Scripts scene, loaded first/Single
        public string[] AllSceneNames { get; }      // load/rcid order, ScriptsSceneName first
        public string[] BackgroundSceneNames { get; } // loaded visual scenery, excluded from navigation/cover bounds
        public string InfiltrationName { get; }     // SpawnPointMarker.Infiltration value — must be unique per map
        public string LocaleName { get; }
        public string LocaleDescription { get; }
        public int IconX { get; }
        public int IconY { get; }
        public string DbBaseJsonPath { get; }       // path under ArenaMapPort.Server/db/ this map's base.json lives at
        public ArenaExitDescriptor[] Exits { get; } // exfils-stage2 — runtime-authored exits (empty = raid ends by timer only)
        public string[] OpenedBarriers { get; }     // hierarchy paths of static scene objects whose non-frame parts are deactivated
                                                    // at raid start (Arena's round barriers that close a spawn area); empty = none
        // Spawn gates (SpawnGates.cs, 2026-10-17). StartGates: the OpenedBarriers a mode plugin may hold closed through
        // SpawnGates (offered to it before the raid-start opening switches them off); empty = every opened barrier is
        // offered (Equator, Bay5). HeldGates: OpenedBarriers that stay CLOSED at raid start in every mode, sealed for
        // bots by SpawnGates' carvers from the NavMesh install on, and opened only by SpawnGates.Release (AirPit's
        // passport control, the north team box's gate). Both are subsets of OpenedBarriers, so the bake leaves them out.
        public string[] StartGates { get; }
        public string[] HeldGates { get; }
        // Bowl (2026-10-18, docs/PLAN-BOWL.md): Arena bounds the stadium with 354 layer-29 LevelBorder cubes and
        // has no data polygon, so the cubes are the only play-area bound. true keeps them: MapBorderRepairs leaves
        // their colliders enabled (its RemoveTeamFightBorders key defaults to false for this map) and BakeNavMesh
        // treats layer 29 as physical (the map's navmesh_bake_layers must list 29). Equator, Bay5 and AirPit keep
        // false: their TeamFight walls open at raid start and the bake drops layer 29.
        public bool KeepLevelBorders { get; }
        // Door poses (2026-10-22 Bowl, 2026-10-23 Equator and Bay5, docs/progress/door-poses.md): the open END pose of every
        // node Arena's gates move (Bowl: Mecanim clips; Equator and Bay5: the DotAnimator script, with the duration and the
        // ease), so the raid-start opening can park a gate part in its open position instead of hiding it. Empty = the
        // map's barriers are hidden as before. Mirrors tools/maps/<stem>.doors.json. Look poses up with DoorPosesOf /
        // DoorPosesOfBarrier; where a hierarchy path repeats they need the barrier root's world position.
        public ArenaDoorPose[] DoorPoses { get; }
        // Score monitors (2026-10-25, docs/progress/score-monitors.md): the TV props of Arena's design scenes whose ArenaMonitorHolder shows a mode's
        // timer, score or alive count. The client draws its own face on every ACTIVE row's prop while a mode plugin has claimed the monitors
        // (ScoreMonitors); empty = the map has none. Mirrors tools/maps/<stem>.monitors.json.
        public ArenaScoreMonitor[] ScoreMonitors { get; }
        // Emission cap (2026-10-31, docs/progress/iceberg-release.md "Per-map emission cap"): the ceiling on the original effective emission level of
        // the map's own emissive materials (EmissionCapRepairs: Standard-family _EmissionColor max RGB, p0 emissive _EmissionPower x
        // _EmissionVisibility x _EmissiveColor max RGB), applied once per raid after the scenes loaded. 0 = off (Equator, Bay5, Bowl, Chop Shop, Block, Fort, Skybridge: the
        // strongest emissive material among them is Bay5's 4.13 by the package census of 2026-11-30, under the normal bloom; Iceberg 4.6, Air Pit 2.6 since 2026-11-30); the developer key `Lighting (<key>)/EmissionCap` defaults to this
        // value. Mirrors tools/maps/<stem>.json emission_cap (absent = 0); the Editor never reads it.
        public float EmissionCap { get; }
        // Emission floor (2026-11-01, docs/progress/iceberg-release.md "Emission floor"): the lower bound of the same band; EmissionCapRepairs lifts a
        // lamp whose original level lies between EmissionCapModel.LiftMinimum (0.25) and this value onto it, so one threshold bloom suits every lamp.
        // 0 = off (the four released maps); the developer key `Lighting (<key>)/EmissionFloor` defaults to it. Mirrors tools/maps/<stem>.json
        // emission_floor (absent = 0); the Editor never reads it.
        public float EmissionFloor { get; }
        // Local emission caps (2026-11-30, docs/progress/iceberg-release.md "Local emission cap"): groups of listed objects whose emissive slots are
        // capped per renderer at the group's own level, below the map's cap (Iceberg: the two spawn chandeliers, whose material 157 floor lamps share).
        // Never null; empty = none (every map but Iceberg). Mirrors tools/maps/<stem>.json local_emission_caps; the Editor never reads it.
        public IReadOnlyList<ArenaLocalEmissionCap> LocalEmissionCaps { get; }
        // PLAN-AIRPIT item 8 — Editor-side NavMesh bake inputs. The client never reads them; they live here so the one
        // per-map table stays complete and tools/maps/<key>.json cannot drift (validate_map_descriptors.py and the xunit
        // mirror tests). All empty for Equator and Bay5, whose bake is unchanged.
        public string[] NavMeshBakeExclusions { get; } // hierarchy paths whose subtree is dropped from the NavMesh bake sources
        public ArenaBorderDescriptor[] AuthoredBorders { get; } // invisible walls raised at raid start (empty = none)
                                                       // but stays active at runtime (colliders Arena's own bake walks through)
        // Oriented solid walls from the map's border sidecar (PLAN-YARD item 10 part 2, LevelBorderBoxRepairs): Arena's own layer-29 cubes of a Scripts scene the
        // package does not import, raised at raid start as invisible LevelBorder-layer BoxColliders. Empty = none (every released map). Mirrors
        // tools/maps/<stem>.borders.json "rows"; the Editor never reads it (the bake takes the kept package cubes only).
        public ArenaBorderBox[] LevelBorderBoxes { get; }
        public float[] BakeBounds { get; }             // [min_x, max_x, min_y, max_y, min_z, max_z] of the bake volume; empty = renderer union
        public int[] NavMeshBakeLayers { get; }        // layers the bake may collect from; empty = every layer but Water
        public string[] RestoredShadowCasterRoots { get; } // exact active LOD roots with source-disabled shadow proxies to restore
        public string[] DistantShadowCasterPaths { get; } // active shadow proxies missing native LOD registration
        public bool DistantShadowTwoSided { get; }        // true: the enrolled proxies are cloned onto the native two-sided shadow shader (Equator's soffits); false: Arena's own material stays
        public string[] PuddleWaterMaterialNames { get; } // exact imported water-puddle material names; excludes oil decals
        // Puddle footsteps (PuddleFootstepRepairs, docs/progress/puddle-footsteps-all-maps.md): the repair turns a native ground
        // result of Concrete/Asphalt into the Puddle set inside the visible mask of the listed water materials. PuddleExtraSurfaces
        // names further BaseBallistic.ESurfaceSound members (as text, this project does not reference EFT) that may be replaced
        // the same way; empty = exactly Concrete/Asphalt (Bay5, Equator, Air Pit). Bowl lists "Soil": its whole field is one
        // Bowl_floor_BALLISTIC_soil collider, so with the Concrete/Asphalt rule alone its puddles would stay silent.
        public string[] PuddleExtraSurfaces { get; }
        // PLAN-AIRPIT item 11 — the per-map allow-list of ShaderRebind's fallback table: Arena shader names this map's
        // materials may be rebound to an SPT substitute (client ShaderStandinPolicy owns the original -> substitute rows,
        // the switches and the AirPit texture work). Empty = the map never substitutes (Equator and the parked maps).
        public string[] ShaderFallbackNames { get; }
        public bool InheritIndoorFloorDetails { get; } // small floor pieces inherit their supporting structural floor's classification
        public ArenaNeonFixture[] NeonFixtures { get; } // optional authored night installation
        public ArenaNightAccent[] NightAccents { get; } // decorative colored chemlights
        public int? FixedDayHour { get; }
        public int? FixedNightHour { get; }
        public bool UsesFixedStartTimes => FixedDayHour.HasValue && FixedNightHour.HasValue;
        public bool UsesServerTime { get; } // native advancing backend time, CURR/PAST and backend weather
        public bool HasTimeSelection => UsesFixedStartTimes || UsesServerTime;
        // Native sea water (NativeWaterRepairs, docs/progress/bay5-water.md and iceberg-release.md "native sea water"): the map has a staged
        // water/<key>/ package (water.json plus the four raw texture mip chains, tools/extract/extract_water.py) that replaces the unlit SimpleWater4
        // placeholder of its one empty-material Sea/Plane mesh with EFT's own deferred water renderer. Mirrors tools/maps/<stem>.json
        // has_native_water; the packages are the explicit WATER_MAP_KEYS of validate_distribution.py. Bay5 (the harbor), Iceberg and Prison (the sea).
        public bool HasNativeWater { get; }
        // Native grass (NativeGrassRepairs, docs/progress/native-grass.md; shipped as the additional bundle bundles/<key>_grass.bundle, 2026-11-21): the map has Arena
        // grass (placement file and the shared art) packed into a staged grass bundle, which EFT's GPUInstancer renders at raid time. Mirrors tools/maps/<stem>.json
        // has_native_grass; the maps are the explicit NATIVE_GRASS_MAP_KEYS of validate_map_descriptors.py (Bowl, Iceberg, Yard, Prison, Railway Station). The map's Grass scene is the one
        // name ending in "_Grass" in AllSceneNames (validate_map_descriptors holds that there is exactly one).
        public bool HasNativeGrass { get; }
        // Area lights (NativeAreaLights, docs/progress/native-arealights.md): the map has a staged arealights/<key>/arealights.json (Arena's active area lights, exported by
        // tools/extract/extract_arealights.py) that the client builds through EFT's own AreaLight class at raid time. Mirrors tools/maps/<stem>.json has_area_lights; the maps are the explicit
        // AREALIGHT_MAP_KEYS of validate_map_descriptors.py (every released map but Bay5 and Fort, which have none in their imported scenes).
        public bool HasAreaLights { get; }
        /// <summary>The scene that holds the grass holder: the one entry of <see cref="AllSceneNames"/> ending in "_Grass"; null when the map has no native grass or lists none.</summary>
#nullable disable // null is the documented answer; the client compiles this file with nullable off, the server with it on (CS8603 otherwise)
        public string GrassSceneName
        {
            get
            {
                if (!HasNativeGrass || AllSceneNames == null)
                {
                    return null;
                }
                foreach (var name in AllSceneNames)
                {
                    if (name != null && name.EndsWith("_Grass", StringComparison.Ordinal))
                    {
                        return name;
                    }
                }
                return null;
            }
        }
#nullable restore
        /// <summary>The staged grass bundle of a native-grass map: bundles/&lt;key&gt;_grass.bundle (the grass pack, an AMPB container in a release).</summary>
        public string GrassBundleFileName => Key + "_grass.bundle";
        public string SunScene { get; }
        public string[] SunPaths { get; }
#nullable enable
        public ArenaDustDescriptor? Dust { get; } // exact source dust owner; null leaves other maps untouched
        public ArenaLampFillDescriptor? LampFill { get; } // empty ceiling-lamp cells filled at raid start; null = none (AirPit only)
#nullable restore

        // Parameter names are PascalCase (unusual for a C# constructor) so every call site below
        // can pass them as named arguments matching the property names 1:1 — this reads like the
        // positional-record syntax this class replaced (see class doc comment for why it isn't
        // actually a record) without needing the properties' own names duplicated a third time.
        public ArenaMapDescriptor(
            string Key,
            string IdField,
            string PresetBundleKey,
            string PresetAssetName,
            string ScenesBundleKey,
            string NavMeshBundleKey,
            string ScriptsSceneName,
            string[] AllSceneNames,
            string InfiltrationName,
            string LocaleName,
            string LocaleDescription,
            int IconX,
            int IconY,
            string DbBaseJsonPath,
#nullable enable
            ArenaExitDescriptor[]? Exits = null,
            string[]? OpenedBarriers = null,
            string[]? BackgroundSceneNames = null,
            string[]? RestoredShadowCasterRoots = null,
            ArenaDustDescriptor? Dust = null,
            int? FixedDayHour = null,
            int? FixedNightHour = null,
            string? SunScene = null,
            string[]? SunPaths = null,
            string[]? PuddleWaterMaterialNames = null,
            string[]? PuddleExtraSurfaces = null,
            string[]? DistantShadowCasterPaths = null,
            bool DistantShadowTwoSided = false,
            bool InheritIndoorFloorDetails = false,
            ArenaNeonFixture[]? NeonFixtures = null,
            ArenaNightAccent[]? NightAccents = null,
            bool UsesServerTime = false,
            string[]? NavMeshBakeExclusions = null,
            float[]? BakeBounds = null,
            int[]? NavMeshBakeLayers = null,
            string[]? ShaderFallbackNames = null,
            ArenaBorderDescriptor[]? AuthoredBorders = null,
            ArenaLampFillDescriptor? LampFill = null,
            string[]? StartGates = null,
            string[]? HeldGates = null,
            bool KeepLevelBorders = false,
            ArenaDoorPose[]? DoorPoses = null,
            ArenaScoreMonitor[]? ScoreMonitors = null,
            float EmissionCap = 0f,
            bool HasNativeWater = false,
            float EmissionFloor = 0f,
            ArenaBorderBox[]? LevelBorderBoxes = null,
            bool HasNativeGrass = false,
            bool HasAreaLights = false,
            ArenaLocalEmissionCap[]? LocalEmissionCaps = null)
#nullable restore
        {
            this.Key = Key;
            this.IdField = IdField;
            this.PresetBundleKey = PresetBundleKey;
            this.PresetAssetName = PresetAssetName;
            this.ScenesBundleKey = ScenesBundleKey;
            this.NavMeshBundleKey = NavMeshBundleKey;
            this.ScriptsSceneName = ScriptsSceneName;
            this.AllSceneNames = AllSceneNames;
            this.InfiltrationName = InfiltrationName;
            this.LocaleName = LocaleName;
            this.LocaleDescription = LocaleDescription;
            this.IconX = IconX;
            this.IconY = IconY;
            this.DbBaseJsonPath = DbBaseJsonPath;
            this.Exits = Exits ?? new ArenaExitDescriptor[0];
            this.OpenedBarriers = OpenedBarriers ?? new string[0];
            this.StartGates = StartGates ?? new string[0];
            this.HeldGates = HeldGates ?? new string[0];
            this.KeepLevelBorders = KeepLevelBorders;
            this.DoorPoses = DoorPoses ?? new ArenaDoorPose[0];
            this.ScoreMonitors = ScoreMonitors ?? new ArenaScoreMonitor[0];
            this.EmissionCap = EmissionCap;
            this.EmissionFloor = EmissionFloor;
            this.LocalEmissionCaps = LocalEmissionCaps ?? new ArenaLocalEmissionCap[0];
            this.NavMeshBakeExclusions = NavMeshBakeExclusions ?? new string[0];
            this.AuthoredBorders = AuthoredBorders ?? new ArenaBorderDescriptor[0];
            this.LevelBorderBoxes = LevelBorderBoxes ?? new ArenaBorderBox[0];
            this.BakeBounds = BakeBounds ?? new float[0];
            this.NavMeshBakeLayers = NavMeshBakeLayers ?? new int[0];
            this.BackgroundSceneNames = BackgroundSceneNames ?? new string[0];
            this.RestoredShadowCasterRoots = RestoredShadowCasterRoots ?? new string[0];
            this.DistantShadowCasterPaths = DistantShadowCasterPaths ?? new string[0];
            this.DistantShadowTwoSided = DistantShadowTwoSided;
            this.Dust = Dust;
            this.LampFill = LampFill;
            this.FixedDayHour = FixedDayHour;
            this.FixedNightHour = FixedNightHour;
            this.UsesServerTime = UsesServerTime;
            this.HasNativeWater = HasNativeWater;
            this.HasNativeGrass = HasNativeGrass;
            this.HasAreaLights = HasAreaLights;
            this.SunScene = SunScene ?? string.Empty;
            this.SunPaths = SunPaths ?? new string[0];
            this.PuddleWaterMaterialNames = PuddleWaterMaterialNames ?? new string[0];
            this.PuddleExtraSurfaces = PuddleExtraSurfaces ?? new string[0];
            this.ShaderFallbackNames = ShaderFallbackNames ?? new string[0];
            this.InheritIndoorFloorDetails = InheritIndoorFloorDetails;
            this.NeonFixtures = NeonFixtures ?? new ArenaNeonFixture[0];
            this.NightAccents = NightAccents ?? new ArenaNightAccent[0];
        }

        public bool IsBackgroundScene(string sceneName) =>
            System.Array.IndexOf(BackgroundSceneNames, sceneName) >= 0;

        /// <summary>How the raid-start opening treats the OpenedBarriers entry <paramref name="path"/>: Held = stays
        /// closed until SpawnGates.Release; Start = offered to SpawnGates (held closed only on a mode plugin's Hold),
        /// which every opened barrier is when StartGates is empty; Plain = switched off at raid start, never offered.</summary>
        public ArenaGateRole GateRoleOf(string path)
        {
            if (System.Array.IndexOf(HeldGates, path) >= 0) return ArenaGateRole.Held;
            if (StartGates.Length == 0 || System.Array.IndexOf(StartGates, path) >= 0) return ArenaGateRole.Start;
            return ArenaGateRole.Plain;
        }

        /// <summary>The poses of one gate part (the barrier path and the part name BoothDoorRepairs sees) that hold for EVERY
        /// instance of the barrier path (<see cref="ArenaDoorPose.At"/> == null), in sidecar order: the part itself first
        /// (Node == ""), then the animated nodes below it. Empty when Arena animates nothing there. A pose with an
        /// <c>At</c> is only returned by the overload that names the barrier root's world position.</summary>
        public ArenaDoorPose[] DoorPosesOf(string barrier, string part) => Select(barrier, part, false, 0f, 0f, 0f);

        /// <summary>The poses of one gate part of the barrier root instance standing at the world position (x, y, z): the poses
        /// without an <c>At</c> and those whose <c>At</c> lies within <see cref="ArenaDoorPose.AtTolerance"/> of it. Use this
        /// where a hierarchy path repeats (Equator's booth doors, Bay5's depot gates). part "" = the barrier root itself.</summary>
        public ArenaDoorPose[] DoorPosesOf(string barrier, string part, float x, float y, float z) => Select(barrier, part, true, x, y, z);

        /// <summary>Every pose of a barrier (any part) that holds for every instance of the path, in sidecar order. Non-empty
        /// means Arena animates something of this barrier: its parts without a pose of their own are structure that stays.</summary>
        public ArenaDoorPose[] DoorPosesOfBarrier(string barrier) => Select(barrier, null, false, 0f, 0f, 0f);

        /// <summary>Every pose of the barrier root instance at the world position (x, y, z), any part, in sidecar order.</summary>
        public ArenaDoorPose[] DoorPosesOfBarrier(string barrier, float x, float y, float z) => Select(barrier, null, true, x, y, z);

#nullable enable
        private ArenaDoorPose[] Select(string barrier, string? part, bool positioned, float x, float y, float z)
#nullable restore
        {
            var result = new List<ArenaDoorPose>();
            foreach (ArenaDoorPose pose in DoorPoses)
            {
                if (pose.Barrier != barrier) continue;
                if (part != null && pose.Part != part) continue;
                if (positioned ? !pose.AppliesTo(x, y, z) : pose.At != null) continue;
                result.Add(pose);
            }
            return result.ToArray();
        }

        // Physical bundle filenames are always the served key's basename — never stored
        // separately, never allowed to drift from the served key (the exact trap
        // NavMeshInstaller.cs and Plugin.cs each independently fell into for Equator, pre-
        // generalization — see docs/progress/multimap-generalize.md).
        public string ScenesBundleFileName => ScenesBundleKey.Substring(ScenesBundleKey.LastIndexOf('/') + 1);
        public string NavMeshBundleFileName => NavMeshBundleKey.Substring(NavMeshBundleKey.LastIndexOf('/') + 1);
        public string PresetBundleFileName => PresetBundleKey.Substring(PresetBundleKey.LastIndexOf('/') + 1);
    }

    /// <summary>
    /// Every registered map, in map-select/registration order. Add a new location by adding one
    /// entry here (plus its tools/maps/&lt;key&gt;.json twin for the Python/Editor side) — no
    /// other file needs a new per-map literal.
    /// </summary>
    public static class ArenaMapRegistry
    {
        /// <summary>
        /// Equator's descriptor — every field copied verbatim off <see cref="ArenaEquatorLocation"/>'s
        /// own consts/statics (not re-declared), so this record can never itself introduce drift.
        /// </summary>
        public static readonly ArenaMapDescriptor Equator = new(
            Key: ArenaEquatorLocation.Key,
            HasAreaLights: true, // exported area lights (tools/extract/extract_arealights.py); see NativeAreaLights
            IdField: ArenaEquatorLocation.IdField,
            PresetBundleKey: ArenaEquatorLocation.PresetBundleKey,
            PresetAssetName: ArenaEquatorLocation.PresetAssetName,
            ScenesBundleKey: ArenaEquatorLocation.ScenesBundleKey,
            NavMeshBundleKey: ArenaEquatorLocation.NavMeshBundleKey,
            ScriptsSceneName: ArenaEquatorLocation.ScriptsSceneName,
            AllSceneNames: ArenaEquatorLocation.AllSceneNames,
            InfiltrationName: "ArenaEquator", // SpawnInfiltrationRepairs' pre-generalization literal
            LocaleName: "Arena: Equator",
            LocaleDescription: "The Equator shopping mall from EFT Arena. Ground floor playable; the upper rings are scenery.",
            IconX: 788, IconY: 521,
            DbBaseJsonPath: "arena_equator/base.json",
            Exits: new[]
            {
                // exfils-stage2 — ground-floor edges beyond the player spawns (Usec/All spawn north at z 38–49,
                // Bear south at z -33.5); mirrors tools/maps/equator.exits.json, guarded by
                // BaseJsonTests.Exits_DescriptorMirrorsSidecar. Human-readable names double as locale keys.
                // Host test 1 (20.09.): the floor ends at z ≈ 49.6 / -44; the spawn booths are NavMesh islands
                // (physically open), and a box within 5 m of a spawn point would extract a fresh spawn — so the
                // gates sit on the far side of each spawn zone, 10 m from the nearest spawn.
                // 2026-10-23 (docs/progress/equator-booth-spawns.md): the player spawns now stand on Arena's own markers INSIDE
                // the booths (north z 45.4 and 48.6, south z -39.1), so the boxes share the booths with them. The nearest spawn
                // point is 2.6 m outside a box (Usec, North Gate) and EFT places a player on the point itself, so nobody starts
                // inside a trigger; walking out through the door crosses a box in well under its 8 s.
                // 2026-11-12 (spawn-count change, rule R3; the "beyond the player spawns" and "10 m from the nearest spawn" sentences
                // above are history): each box is centred inside its booth's initial spawn-bound footprint (equator.modes.json), so the
                // green signal flare marks the team's spawn area in ArenaMode's team modes, where extraction is disabled. Consequence
                // (R4): a plain-raid player spawns at least 2.5 m from the box edge and can extract within 8 s. No exit moved.
                new ArenaExitDescriptor("Equator North Gate", 2.0f, 0.1f, 46.0f),
                new ArenaExitDescriptor("Equator South Gate", 5.0f, 0.1f, -44.0f),
            },
            // No opened barriers (2026-10-23, user, docs/progress/equator-booth-spawns.md). Until then the roller shutter
            // "SBG_Arena_Equator/SOO_LOD0/equator_roller_shutters_02 (9)" at (-9.7, 0, 36.0) was opened because the Usec
            // spawn (-11.7, 48.6) stood inside the FCK hall behind it. Arena never opens it (LevelBorder (83) walls it off;
            // all 20 of its spawn markers lie in the two booths), so the shutter is a baked wall again, the spawns sit on
            // Arena's own markers behind the booth doors and the FCK hall is outside the play area. The booth doors are not
            // barriers: BoothDoorRepairs opens them by the name of their leaves (DoorPoses below).
            Dust: new ArenaDustDescriptor("Arena_Equator_Lighting", "EQUATOR_DUST", 0.09f, 0.03f, 1, 1.0f,
                2.280590057373047f, 1.6160001754760742f, 3.3339996337890625f,
                31.478260040283203f, 5.016374111175537f, 48.85846710205078f),
            FixedDayHour: 12,
            NeonFixtures: ArenaNeonLayout.Equator,
            NightAccents: ArenaNeonLayout.EquatorAccents,
            InheritIndoorFloorDetails: true,
            FixedNightHour: 0,
            SunScene: "Arena_Equator_Lighting",
            SunPaths: new[] { "FAKE_SUN", "FAKE_SUN_VOLUME" },
            PuddleWaterMaterialNames: new[]
            {
                // Both are the original water decals of the mall floor (Decal/Water Deferred Decal, 17 + 21 active quads in
                // Arena_Equator): "puddle indoor static" (a fixed water level) and the rain-driven "puddle" (USERAIN, global
                // _WaterLevel). Equator has no oil decal. Mirrors tools/maps/equator.json (2026-10-25).
                "70f045bb011600e7",
                "0877f2335044042e",
            },
            DistantShadowCasterPaths: new[]
            {
                // Original active ceiling proxies lack LOD membership required by EFT DistantShadow.
                // Floor 04 already has it. Keep original apertures, materials and meshes.
                "SBG_Arena_Equator/SOO_LOD0/STRUCTURES/Floors/equator_floor_01/equator_floor_01_SHADOW_LOD0",
                "SBG_Arena_Equator/SOO_LOD0/STRUCTURES/Floors/equator_floor_02/equator_floor_02_SHADOW_LOD0",
                "SBG_Arena_Equator/SOO_LOD0/STRUCTURES/Floors/equator_floor_03/equator_floor_03_SHADOW_LOD0"
            },
            DistantShadowTwoSided: true, // the soffit faces point only down; the original back-face-culling shadow shader cannot block the sun from above
            // Arena's sliding booth doors (2026-10-23, tools/maps/equator.doors.json, docs/progress/door-poses.md "DotAnimator"):
            // the four assemblies under SPAWN_DOORS (their DotAnimator end poses; the two unnumbered ones are told apart by
            // the world position of their root) plus the fifth door under Respawn_2, which Arena gives no motion (borrowed).
            // Since 2026-10-25 the sidecar's first eight rows are the exit lamps (a LAMP GROUP, EXIT_LIGHT_EMISSIVE: switch rows
            // only, no opened_barriers entry): the two Point lights of each of the four green emergency-exit lamps are off in the
            // scene and on once the gates are open (Arena's DotAnimator, duration 0; door-poses.md "Exit lamps").
            DoorPoses: new[]
            {
                new ArenaDoorPose("EXIT_LIGHT_EMISSIVE", "emergency_exit_light_emissive (1)", "emergency_exit_light 1/Point light", "DotAnimator", 0.0f,
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("EXIT_LIGHT_EMISSIVE", "emergency_exit_light_emissive (1)", "emergency_exit_light 1/Point light (1)", "DotAnimator", 0.0f,
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("EXIT_LIGHT_EMISSIVE", "emergency_exit_light_emissive (2)", "emergency_exit_light 1/Point light", "DotAnimator", 0.0f,
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("EXIT_LIGHT_EMISSIVE", "emergency_exit_light_emissive (2)", "emergency_exit_light 1/Point light (1)", "DotAnimator", 0.0f,
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("EXIT_LIGHT_EMISSIVE", "emergency_exit_light_emissive (4)", "emergency_exit_light 1/Point light", "DotAnimator", 0.0f,
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("EXIT_LIGHT_EMISSIVE", "emergency_exit_light_emissive (4)", "emergency_exit_light 1/Point light (1)", "DotAnimator", 0.0f,
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("EXIT_LIGHT_EMISSIVE", "emergency_exit_light_emissive (5)", "emergency_exit_light 1/Point light", "DotAnimator", 0.0f,
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("EXIT_LIGHT_EMISSIVE", "emergency_exit_light_emissive (5)", "emergency_exit_light 1/Point light (1)", "DotAnimator", 0.0f,
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("SBG_Arena_Equator/SOO/Respawn_2/Door_Sliding_Respawn (3)", "Door_Sliding_Respawn_L", "", "borrowed from SPAWN_DOORS/Door_Sliding_Respawn (1)", 5.0f,
                    new[] { 0.683f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 2.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "borrowed", "inOutQuint", null, new[] { -3.753f, 0.048f, -45.87f }),
                new ArenaDoorPose("SBG_Arena_Equator/SOO/Respawn_2/Door_Sliding_Respawn (3)", "Door_Sliding_Respawn_R", "", "borrowed from SPAWN_DOORS/Door_Sliding_Respawn (1)", 5.0f,
                    new[] { -0.686f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -2.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "borrowed", "inOutQuint", null, new[] { -3.753f, 0.048f, -45.87f }),
                new ArenaDoorPose("SPAWN_DOORS/Door_Sliding_Respawn", "Door_Sliding_Respawn_L", "", "DotAnimator", 5.0f,
                    new[] { 0.717f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 2.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, new[] { -4.328f, 0.048f, 40.02f }),
                new ArenaDoorPose("SPAWN_DOORS/Door_Sliding_Respawn", "Door_Sliding_Respawn_R", "", "DotAnimator", 5.0f,
                    new[] { -0.709f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -2.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, new[] { -4.328f, 0.048f, 40.02f }),
                new ArenaDoorPose("SPAWN_DOORS/Door_Sliding_Respawn", "Door_Sliding_Respawn_L", "", "DotAnimator", 5.0f,
                    new[] { 0.709f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 2.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, new[] { 4.535f, 0.048f, 40.02f }),
                new ArenaDoorPose("SPAWN_DOORS/Door_Sliding_Respawn", "Door_Sliding_Respawn_R", "", "DotAnimator", 7.0f,
                    new[] { -0.722f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -2.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, new[] { 4.535f, 0.048f, 40.02f }),
                new ArenaDoorPose("SPAWN_DOORS/Door_Sliding_Respawn (1)", "Door_Sliding_Respawn_L", "", "DotAnimator", 5.0f,
                    new[] { 0.711f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 2.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, new[] { -4.46f, 0.048f, -35.045f }),
                new ArenaDoorPose("SPAWN_DOORS/Door_Sliding_Respawn (1)", "Door_Sliding_Respawn_R", "", "DotAnimator", 5.0f,
                    new[] { -0.722f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -2.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, new[] { -4.46f, 0.048f, -35.045f }),
                new ArenaDoorPose("SPAWN_DOORS/Door_Sliding_Respawn (2)", "Door_Sliding_Respawn_L", "", "DotAnimator", 5.0f,
                    new[] { 0.714f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 2.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, new[] { 4.403f, 0.048f, -35.045f }),
                new ArenaDoorPose("SPAWN_DOORS/Door_Sliding_Respawn (2)", "Door_Sliding_Respawn_R", "", "DotAnimator", 5.0f,
                    new[] { -0.706f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -2.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, new[] { 4.403f, 0.048f, -35.045f }),
            },
            // Score monitors (2026-10-25, tools/maps/equator.monitors.json, docs/progress/score-monitors.md): the 11 TV props of the two design scenes,
            // 7 in Arena_Equator_DesignStuff (three on the west atrium wall, two on the east one, a score screen in each booth) and 4 in
            // Arena_Equator_TeamFight_DesignStuff (two final-score boards, two player boards). All 11 are active; the two player boards (type 7)
            // get no face and stay dark.
            ScoreMonitors: new[]
            {
                new ArenaScoreMonitor("Arena_Equator_DesignStuff", "TV/Arena_Home_theater", new[] { -17.848f, 10.3089f, -1.496f }, 1, true),
                new ArenaScoreMonitor("Arena_Equator_DesignStuff", "TV/Arena_Home_theater (1)", new[] { -17.848f, 10.3089f, 3.25f }, 0, true),
                new ArenaScoreMonitor("Arena_Equator_DesignStuff", "TV/Arena_Home_theater (2)", new[] { -17.848f, 10.3089f, 7.75f }, 2, true),
                new ArenaScoreMonitor("Arena_Equator_DesignStuff", "TV/Arena_Home_theater (3)", new[] { 17.265f, 10.3699f, -1.343f }, 2, true),
                new ArenaScoreMonitor("Arena_Equator_DesignStuff", "TV/Arena_Home_theater (4)", new[] { 17.265f, 10.3191f, 7.6757f }, 0, true),
                new ArenaScoreMonitor("Arena_Equator_DesignStuff", "TV/Arena_Home_theater (5)", new[] { 0.104f, 2.2133f, 40.6855f }, 1, true),
                new ArenaScoreMonitor("Arena_Equator_DesignStuff", "TV/Arena_Home_theater (6)", new[] { 0.551f, 2.2275f, -35.133f }, 1, true),
                new ArenaScoreMonitor("Arena_Equator_TeamFight_DesignStuff", "TV/Arena_Home_theater (5)", new[] { 17.6673f, 11.568f, 4.027f }, 7, true),
                new ArenaScoreMonitor("Arena_Equator_TeamFight_DesignStuff", "TV/Arena_Home_theater (6)", new[] { 27.177f, 12.3886f, 1.612f }, 6, true),
                new ArenaScoreMonitor("Arena_Equator_TeamFight_DesignStuff", "TV/Arena_Home_theater (7)", new[] { -18.334f, 11.7685f, 1.362f }, 7, true),
                new ArenaScoreMonitor("Arena_Equator_TeamFight_DesignStuff", "TV/Arena_Home_theater (8)", new[] { -26.405f, 12.7166f, 4.903f }, 6, true),
            });

        /// <summary>
        /// Bay5 (TeamFight) descriptor. Extracted, built and registered (docs/progress/bay5-port.md)
        /// — db/arena_bay5/base.json exists on disk alongside Equator's. ArenaMapPortMod.OnLoadAsync's
        /// per-map try/catch still applies (mirrors Equator's own independence), so a future bad/
        /// missing base.json for either map still can't block the other's registration.
        /// </summary>
        public static readonly ArenaMapDescriptor Bay5 = new(
            Key: "arena_bay5",
            IdField: "f4f851a5fee201ad20a257dc", // sha1("arenamapport:arena_bay5:v1")[:24], mint-once
            PresetBundleKey: "maps/arena_bay5_preset.bundle",
            PresetAssetName: "arena_bay5.scenespreset.asset",
            ScenesBundleKey: "arena_bay5/arena_bay5_scenes.bundle",
            NavMeshBundleKey: "arena_bay5/arena_bay5_navmesh.bundle",
            ScriptsSceneName: "Arena_Bay5_Scripts",
            AllSceneNames: new[]
            {
                "Arena_Bay5_Scripts", "Arena_Bay5_Main", "Arena_Bay5_Light",
                "Arena_Bay5_DesignStuff", "Arena_Bay5_TeamFight",
                "Arena_Bay5_TeamFight_DesignStuff", "Arena_Bay5_DEPOT",
                "Arena_Bay5_WAREHOUSE", "Arena_Bay5_HANGAR",
                "Arena_Bay5_Background",
            },
            BackgroundSceneNames: new[] { "Arena_Bay5_Background" },
            // Scene load order matches docs/SPEC.md §B.WP3 step 3's ordering rule, extracted and
            // built per docs/progress/bay5-port.md — still worth a playtest-confirm against the
            // real in-game load order, but no longer an unvalidated proposal.
            InfiltrationName: "ArenaBay5",
            LocaleName: "Arena: Bay 5",
            LocaleDescription: "The Bay 5 harbour depot from EFT Arena: container yard, hangar, warehouse and depot.",
            IconX: 469, IconY: 92,
            DbBaseJsonPath: "arena_bay5/base.json",
            // 2026-11-12: one exit per team pocket, the box INSIDE the pocket (the green flare marks the spawn area in team modes);
            // see tools/maps/bay5.exits.json. Host-checked on GPU-2 2026-11-12 (docs/progress/spawn-rows-and-pocket-exits.md): both exits authored 0.0 m from these positions, flares seen; not checked: a respawn onto an in-box marker.
            Exits: new[]
            {
                new ArenaExitDescriptor("Bay5 North Loading Bay", 137.0f, -2.84f, 51.0f),
                new ArenaExitDescriptor("Bay5 South Container Lane", 50.0f, -3.78f, -2.5f),
            },
            OpenedBarriers: new[]
            {
                // Every gate Arena moves (2026-10-23, user: "alle Tore aufmachen"; docs/progress/equator-booth-spawns.md): the
                // three warehouse rollers (Door_01 (2), (4) and One_man_Door) and the two depot gates. Door_01 (3) is NOT here
                // (user decision 2026-10-24): Arena authors no motion and no sound for it and a tarp with a carton stack stands in
                // its doorway, so it stays shut like Door_01 and Door_01 (1) (a baked wall again). The depot path exists TWICE as
                // sibling objects (go 821 at world (50.574, -3.895, 7.525) and go 822 at (69.045, -3.883, -6.317)) and is listed
                // ONCE: the client and the bake open every instance of a path (DoorPosesOf(barrier, part, x, y, z) tells them
                // apart by `at`).
                "WAREHOUSE_DOORS (1)/Bay5_Warehouse_Gate_Door_01 (2)",
                "WAREHOUSE_DOORS (1)/Bay5_Warehouse_Gate_Door_01 (4)",
                "WAREHOUSE_DOORS (1)/One_man_Door",
                "OLD_WAREHOUSE_DOORS/Gates_Depot_Frame",
            },
            RestoredShadowCasterRoots: new[]
            {
                // Source level84 object25426: all three ShadowsOnly children are inactive,
                // while the visible LODs have casting Off. User report 2026-09-23 06:43.
                "SBG_Arena_Bay5_Main/SOO/PROPS/Military_sandbag_barrier_03",
                // Adjacent source object25415 has the same inactive shadow proxies (2026-09-28).
                "SBG_Arena_Bay5_Main/SOO/PROPS/Military_sandbag_barrier_03 (1)",
            },
            PuddleWaterMaterialNames: new[]
            {
                // Original "puddle indoor static" material; oil decals share the shader but are not water.
                "70f045bb011600e7",
            },
            // All six rows of the fallback table, as shipped (behind the legacy MaterialFixes/EnableShaderFallbacks
            // switch, default off, plain shader swap). Mirrors tools/maps/bay5.json (ShaderStandinPolicyTests).
            ShaderFallbackNames: new[]
            {
                "Custom/WorldTriplanarFresnelPro",
                "ANGRYMESH/PBR Rocks/PBR BlendTopDetail (Legacy)",
                "Cloth/ClothShader",
                "Cloth/ClothShader_backface",
                "Custom/Billboard_FogSheet_Simple",
                "p0/Reflective/Bumped Specular SMap Baked",
            },
            Dust: new ArenaDustDescriptor("Arena_Bay5_Light", "DUST", 0.07f, 0.04f, 1, 0.0f,
                99.63274383544922f, -1.5299997329711914f, 30.428937911987305f,
                52.685890197753906f, 12.275176048278809f, 42.59858703613281f),
            UsesServerTime: true,
            // The harbor's Sea/Plane (water/arena_bay5, 2026-09-28; mirrors tools/maps/bay5.json has_native_water).
            HasNativeWater: true,
            // Arena's roller gates and depot gates (2026-10-23, tools/maps/bay5.doors.json): the DotAnimator end poses of the
            // warehouse rollers (the whole root lifts, part "") and the swing of both depot gates' leaves (told apart by the
            // world position of the Gates_Depot_Frame root). Seven rows; Door_01 (3) has none (shut, 2026-10-24).
            DoorPoses: new[]
            {
                new ArenaDoorPose("OLD_WAREHOUSE_DOORS/Gates_Depot_Frame", "Gates_Depot_Door_L", "Gates_Depot_Door_L_Leaf", "DotAnimator", 7.0f,
                    new[] { 2.377f, -0.112f, 0.282f }, new[] { 0.0f, 0.0f, 3.8f },
                    new[] { 2.377f, -0.112f, 0.282f }, new[] { 0.0f, 0.0f, 162.432f },
                    "dotanimator", "curve", new[] { 0.0f, 0.0f, 2.0f, 2.0f, 0.4f, 0.79929f, 0.89601f, 0.89601f, 1.0f, 1.0f, 0.0f, 0.0f }, new[] { 50.574f, -3.895f, 7.525f }),
                new ArenaDoorPose("OLD_WAREHOUSE_DOORS/Gates_Depot_Frame", "Gates_Depot_Door_R", "Gates_Depot_Door_R_Leaf", "DotAnimator", 7.0f,
                    new[] { -2.432f, -0.115f, 0.282f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -2.432f, -0.115f, 0.282f }, new[] { 0.0f, 0.0f, -141.759f },
                    "dotanimator", "curve", new[] { 0.0f, 0.0f, 2.0f, 2.0f, 0.4f, 0.8f, 0.88513f, 0.88513f, 1.0f, 1.0f, 0.0f, 0.0f }, new[] { 50.574f, -3.895f, 7.525f }),
                new ArenaDoorPose("OLD_WAREHOUSE_DOORS/Gates_Depot_Frame", "Gates_Depot_Door_L", "Gates_Depot_Door_L_Leaf", "DotAnimator", 7.0f,
                    new[] { 2.377f, -0.112f, 0.282f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 2.377f, -0.112f, 0.282f }, new[] { 0.0f, 0.0f, 138.837f },
                    "dotanimator", "curve", new[] { 0.0f, 0.0f, 2.0f, 2.0f, 0.4f, 0.80016f, 0.99404f, 0.99404f, 1.0f, 1.0f, 0.0f, 0.0f }, new[] { 69.045f, -3.883f, -6.317f }),
                new ArenaDoorPose("OLD_WAREHOUSE_DOORS/Gates_Depot_Frame", "Gates_Depot_Door_R", "Gates_Depot_Door_R_Leaf", "DotAnimator", 7.0f,
                    new[] { -2.432f, -0.115f, 0.282f }, new[] { 0.0f, 0.0f, -2.042f },
                    new[] { -2.432f, -0.115f, 0.282f }, new[] { 0.0f, 0.0f, -98.974f },
                    "dotanimator", "curve", new[] { 0.0f, 0.0f, 2.0f, 2.0f, 0.4f, 0.80194f, 0.88599f, 0.88599f, 1.0f, 1.0f, 0.0f, 0.0f }, new[] { 69.045f, -3.883f, -6.317f }),
                new ArenaDoorPose("WAREHOUSE_DOORS (1)/Bay5_Warehouse_Gate_Door_01 (2)", "", "", "DotAnimator", 4.0f,
                    new[] { 9.822f, 0.13f, -27.705f }, new[] { -90.0f, -90.0f, 0.0f },
                    new[] { 9.822f, 3.222f, -27.705f }, new[] { -90.0f, -90.0f, 0.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("WAREHOUSE_DOORS (1)/Bay5_Warehouse_Gate_Door_01 (4)", "", "", "DotAnimator", 4.0f,
                    new[] { -6.227f, 0.124f, -21.562f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { -6.227f, 3.213f, -21.562f }, new[] { -90.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("WAREHOUSE_DOORS (1)/One_man_Door", "", "", "DotAnimator", 4.0f,
                    new[] { -6.076f, 0.15f, 0.858f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -6.076f, 3.323f, 0.858f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
            },
            // Score monitors (2026-10-25, tools/maps/bay5.monitors.json, docs/progress/score-monitors.md): the 8 TV props of
            // Arena_Bay5_TeamFight_DesignStuff (3 timers, 2 scores, 3 alive counts), all active.
            ScoreMonitors: new[]
            {
                new ArenaScoreMonitor("Arena_Bay5_TeamFight_DesignStuff", "TV/Arena_Home_theater (5)", new[] { 105.79f, 10.3899f, -16.741f }, 0, true),
                new ArenaScoreMonitor("Arena_Bay5_TeamFight_DesignStuff", "TV/Arena_Home_theater (7)", new[] { 67.183f, 5.1336f, 24.203f }, 0, true),
                new ArenaScoreMonitor("Arena_Bay5_TeamFight_DesignStuff", "TV/Arena_Home_theater (9)", new[] { 130.5764f, 1.8432f, 71.0636f }, 1, true),
                new ArenaScoreMonitor("Arena_Bay5_TeamFight_DesignStuff", "TV/Arena_Home_theater (14)", new[] { 61.788f, 5.3759f, 67.848f }, 0, true),
                new ArenaScoreMonitor("Arena_Bay5_TeamFight_DesignStuff", "TV/Arena_Home_theater (16)", new[] { 98.159f, 6.8189f, -14.178f }, 2, true),
                new ArenaScoreMonitor("Arena_Bay5_TeamFight_DesignStuff", "TV/Arena_Home_theater (18)", new[] { 61.1756f, 4.1859f, 44.536f }, 2, true),
                new ArenaScoreMonitor("Arena_Bay5_TeamFight_DesignStuff", "TV/Arena_Home_theater (22)", new[] { 113.448f, 2.3362f, 35.697f }, 2, true),
                new ArenaScoreMonitor("Arena_Bay5_TeamFight_DesignStuff", "TV/Arena_Home_theater (24)", new[] { 67.63f, -1.1154f, -10.065f }, 1, true),
            });

        // Source scene selection: tools/extract/plans/airpit.json. Identity is permanent.
        public static readonly ArenaMapDescriptor AirPit = new(
            Key: "arena_airpit",
            HasAreaLights: true, // exported area lights (tools/extract/extract_arealights.py); see NativeAreaLights
            IdField: "b7ed175254b3c9dce8653ae5",
            PresetBundleKey: "maps/arena_airpit_preset.bundle",
            PresetAssetName: "arena_airpit.scenespreset.asset",
            ScenesBundleKey: "arena_airpit/arena_airpit_scenes.bundle",
            NavMeshBundleKey: "arena_airpit/arena_airpit_navmesh.bundle",
            ScriptsSceneName: "Arena_AirPit_Scripts",
            AllSceneNames: new[] { "Arena_AirPit_Scripts", "Arena_AirPit_ShootOut", "Arena_AirPit_ShootOut_Light", "Arena_Airpit_DesignStuff", "Arena_Airpit_TeamFight", "Arena_Airpit_TeamFight_DesignStuff", "Arena_Airpit_Main_hall", "Arena_Airpit_Light" },
            InfiltrationName: "ArenaAirPit",
            LocaleName: "Arena: Air Pit",
            LocaleDescription: "The Air Pit airport terminal from EFT Arena: a large hall with an airliner inside, passport lanes to the north and a bus apron to the south. Ground floor and mezzanine are the main play space.",
            // Original Arena screenshot pin, converted to native 0..1000 anchors.
            // Provenance and the other measured maps: tools/maps/selection/markers.json.
            IconX: 792,
            IconY: 212,
            DbBaseJsonPath: "arena_airpit/base.json",
            Exits: new[]
            {
                // Mirrors tools/maps/airpit.exits.json (AirPitMapTests.ExitTransformsMatchTheSidecarAndServerEligibility).
                // 2026-11-12 (rule R3, tools/maps/airpit.exits.json): one box per team pocket so that the green signal flare marks the
                // team's start in ArenaMode's team modes (extraction is disabled there). North: the middle of the north pocket, behind the
                // HELD passport gates, so unreachable in a plain raid until a mode plugin releases them. South: at the pocket mouth, the box's
                // south edge 0.4 m north of the spawn-bound edge (the one listed exception, stated on the box's nearest edge, at most 1 m outside the
                // footprint: no in-pocket box keeps the south Player rows 2.5 m from its edge). During a developer gate hold neither team can walk
                // to its exit (the south box stands north of the closed BUS_DOORS); a plain raid reaches only the south one.
                // Host-checked on GPU-2 2026-11-12 (docs/progress/spawn-rows-and-pocket-exits.md): authored 0.1 / 0.0 m from here; North Gate is unreachable in a plain raid by design (held passport gates).
                new ArenaExitDescriptor("Air Pit North Gate", -12.5f, 0.1f, 77.0f),
                new ArenaExitDescriptor("Air Pit South Gate", -9.5f, 0.1f, -62.0f),
            },
            OpenedBarriers: new[]
            {
                // The two gate groups of Arena's TeamFight round start (GateEntity roots in
                // Arena_Airpit_TeamFight_DesignStuff). Single-segment root paths: BoothDoorRepairs.FindByPath and
                // BakeNavMesh.ResolveHierarchyPaths resolve a bare name to the scene root itself. Neither root has a
                // frame-named object, so every direct child is a gate part and every collider below is left out of
                // the bake. BUS_DOORS: 6 bus-door assemblies sealing the south spawn pocket (opened at raid start unless
                // held); PASSPORT_CONTROL_DOORS: 16 lane turnstiles sealing the north spawn pocket plus the GREEN/RED
                // lane-light groups; PASSPORT_CONTROL_EMISSIVE: the 18 red lane sheets (held gates, see below).
                // Mirrors tools/maps/airpit.json (AirPitMapTests.OpenedBarriersAndBakeInputsMatchTheSidecar).
                "BUS_DOORS",
                // PASSPORT_CONTROL_DOORS + PASSPORT_CONTROL_EMISSIVE are the HeldGates (2026-10-17, the original north
                // team box): the 16 lane turnstiles (1.09 x 1.35 m, eight lanes at z 66.3 and 69.1) stay closed at
                // raid start in every mode and open only on SpawnGates.Release, together with the 18 red lane sheets.
                // Since package v8 the furnished passport booth row (Arena_Airpit_Main_hall PASSPORT_CONTROL, layer-18
                // colliders x -31.35..8.37, z 66.0..69.4) fills the floor between the lanes, so the turnstiles are the
                // only way through (host raid 5 of 2026-10-12 saw open floor there on package v6). 2a1e0ce's "the
                // closed passport control is the north limit" stays true for plain raids; SpawnGates' carvers now keep
                // bots out of the meshed pocket instead of the bake box. The north player and bot spawns stay south of
                // the gate line (tools/maps/airpit.bots.json).
                "PASSPORT_CONTROL_DOORS",
                "PASSPORT_CONTROL_EMISSIVE",
                // The two metal-detector portals in the z 50.5 facade between the passport hall and the main hall
                // (host raid 1, 2026-10-12): each Prison_Metal_Fence_01 gate holds an active closed fence and two
                // inactive swung-open halves (_PART_L/_PART_R), i.e. a gate Arena closes for ShootOut and opens for
                // TeamFight. With them closed the whole north spawn field plus the east wing is sealed from the hall
                // for players and bots alike (the only NavMesh route ran through a shop shutter). Deactivating the
                // direct children leaves the portal frame standing; the open halves stay inactive.
                "SBG_Arena_AirPit_ShootOut/SOO/Prison_Metal_Fence_01 (2)",
                "SBG_Arena_AirPit_ShootOut/SOO/Prison_Metal_Fence_01 (3)",
                // The six closed shop shells of the ShootOut build: the furnished shops of Arena_Airpit_Main_hall carry the
                // rolled-up shutters, so BoothDoorRepairs opens these at raid start and the bake leaves them out.
                "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/Airport_Shop_BS_closed_closed",
                "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/DonB_Ramen_closed",
                "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/DonB_Ramen_closed (1)",
                "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/TH_Roll_door_01_closed",
                "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/TH_Roll_door_02_closed",
                "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/TH_Roll_door_03_closed",
                // Three white blockout panels (layer Default, 12.7-14 x 3.3 x 0.16 m, BoxCollider) that the ShootOut
                // build lays over the south-west shop's three roll-door lines on top of the shells. Arena's bake mask
                // never saw them (layer 0), so the NavMesh runs through while the player collides (host raid 2026-10-13,
                // F10 at (-44, -7.5) facing south). With the furnished shop they go the way of the shells.
                "SBG_Arena_AirPit_ShootOut/SOO/Cube (10) Group",
            },
            // Only the bus doors are a start gate a mode plugin may hold; the portal fences, shop shells and blockout
            // panels are plain openings that must not come back during a hold. The passport control is the held gate.
            StartGates: new[] { "BUS_DOORS" },
            HeldGates: new[] { "PASSPORT_CONTROL_DOORS", "PASSPORT_CONTROL_EMISSIVE" },
            // Puddle footsteps (2026-10-25): "Airpit_puddle_white" (static, 14 active quads) and the rain-driven "puddle" (USERAIN,
            // 26 active quads). The third water material of the extract, "City_puddle_atlas_OUTDOOR" (823c859e2c5d11bc), has only
            // two inactive runway decals off the map and stays out. Mirrors tools/maps/airpit.json.
            PuddleWaterMaterialNames: new[] { "1b8546c701e1d1dc", "0877f2335044042e" },
            // No NavMeshBakeExclusions: the four bake-only cutters of 2026-10-11 (DonB_Ramen_closed x2,
            // TH_Roll_door_01_closed, fence_ema_01_white (18)) let the NavMesh run through shutters that stay solid;
            // host raid 1 walked the player into the DonB_Ramen shutter at (-46.2, 0, 43.4). Every solid is baked.
            // Play space: the AABB of the authored borders below (Arena's TeamFight outline, x -56.8..36.2,
            // z -82.5..83.6), y -2..8 = ground floor plus wing mezzanine (user decision 2026-10-11, 4.3). From
            // 2026-10-12 (2a1e0ce) to 2026-10-17 the box ended at z 70 to keep bots out of the north spawn pocket;
            // the original north team box (SPAWN_BOUND_FIGHTER z 69.16..85.16) needs the pocket meshed, so the box is
            // the outline's AABB again and the held passport gate seals the pocket for bots instead. The 2026-10-11
            // box (x -80..56, z -96..92) baked 7 m of the dark entrance hall and strips of runway and forecourt
            // (host raids 1-4, 2026-10-12); z 83 stops 0.5 m past the facade-gap wall (z 82.5).
            BakeBounds: new[] { -57.0f, 37.0f, -2.0f, 8.0f, -83.0f, 83.0f },
            // Arena's own NavMeshSurface layer mask (decoded from the three AI scenes, mask 0x40042A00):
            // DoorLowPolyCollider, Terrain, Triggers, LowPolyCollider, TransparentCollider. EFT's movement test mask
            // (LayersMaskController.PlayerCollisionTestMask) is LowPolyCollider + DoorLowPolyCollider + Terrain; the
            // HighPolyCollider (12) meshes are the ballistic layer. The owner rule of BakeNavMesh.NonPhysicalLayerReason
            // still drops non-trigger boxes left on the Triggers layer (AirPit has none).
            NavMeshBakeLayers: new[] { 9, 11, 13, 18, 30 },
            // Invisible walls (AuthoredBorderRepairs, 2026-10-12). Arena bounds its TeamFight area by a data polygon
            // (`ExcludeLevelBorders` in the culling scene, 12 vertices; every NavMesh vertex and anchor lies inside),
            // not by colliders: the passport-hall facade has a 32 m opening (x -28..4 at z 82.5) into the unlit
            // entrance hall, and the apron opens onto the runway. The ShootOut LevelBorder cubes all lie inside the
            // outline and stay removed. The north edge is pulled from the polygon's (-32.4, 88.3)-(-2.2, 89.9)-
            // (8.8, 83.6) onto the facade line so the wall sits in the doorway; it is what closes the unlit entrance
            // hall (host raid 5: F10 from the spawn hits 'north-facade-gap' at 23.7 m). Mirrors tools/maps/airpit.json.
            AuthoredBorders: new[]
            {
                new ArenaBorderDescriptor("north-west-approach", -33.86f, 74.16f, -28.5f, 82.5f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("north-facade-gap", -28.5f, 82.5f, 4.6f, 82.5f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("north-east-jog", 4.6f, 82.5f, 8.84f, 83.6f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("east-upper", 8.84f, 83.6f, 36.24f, 41.15f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("east", 36.24f, 41.15f, 36.24f, -48.3f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("south-east", 36.24f, -48.3f, 1.44f, -70.11f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("south-pocket-east", 1.44f, -70.11f, 0.0f, -81.96f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("south", 0.0f, -81.96f, -21.03f, -82.54f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("south-pocket-west", -21.03f, -82.54f, -26.22f, -72.6f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("south-west", -26.22f, -72.6f, -56.03f, -41.66f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("west", -56.03f, -41.66f, -56.81f, 44.28f, -1.0f, 12.0f),
                new ArenaBorderDescriptor("north-west", -56.81f, 44.28f, -33.86f, 74.16f, -1.0f, 12.0f),
            },
            // Passport-hall ring lamps (LampFillRepairs, user decision 2026-10-13: "the map is our own interpretation anyway;
            // fill the ceiling, it looks broken; only the lamps that are lit now stay lit, all additional ones OFF").
            // Arena 0.6.0 level37 authors 45 `Airport_lamp_02` units on a 17 x 9 lattice over the passport hall (pivots at
            // y 6.83; columns x -36.95 .. 13.81, rows z 56.44 .. 83.01); the dense ceiling of the older build is gone. The
            // 82 cells below are the lattice cells that hold no authored lamp, lie 3.0 m or more from every one and sit
            // fully under the flat ceiling plane of airport_passport_control (the 26 cells at the curved flanks and the
            // north edge stay empty). (-30.37, 73.13) is filled on the user's decision (2026-10-13 midday) although its
            // 1.28 m lamp disc dips 0.13 m into the shaft of the round column Airport_column_02 at (-32.44, 73.18): the
            // mirrored column at (10.05, 73.34) has the lattice cell (7.42, 73.13) filled right beside it and the user
            // judged that look fine. Each cell gets a copy of the authored dark lamp (`_off` emissive material), one row
            // of the lattice per group, x then z. Mirrors tools/maps/airpit.json (AirPitMapTests.LampFillMatchesTheSidecar).
            LampFill: new ArenaLampFillDescriptor(
                "SBG_Airpit_Light/OO/Airport_lamp_02/Airport_lamp_02_disabled",
                6.83f,
                new[]
                {
                    // row z 56.44: 12 cell(s)
                    -33.65f, 56.44f, -30.37f, 56.44f, -27.29f, 56.44f, -24.13f, 56.44f,
                    -17.87f, 56.44f, -14.71f, 56.44f, -11.57f, 56.44f, -8.43f, 56.44f,
                    -5.21f, 56.44f, 1.11f, 56.44f, 7.42f, 56.44f, 10.64f, 56.44f,
                    // row z 59.72: 12 cell(s)
                    -36.95f, 59.72f, -33.65f, 59.72f, -27.29f, 59.72f, -21.01f, 59.72f,
                    -17.87f, 59.72f, -14.71f, 59.72f, -11.57f, 59.72f, -8.43f, 59.72f,
                    1.11f, 59.72f, 4.28f, 59.72f, 10.64f, 59.72f, 13.81f, 59.72f,
                    // row z 63.13: 11 cell(s)
                    -33.65f, 63.13f, -30.37f, 63.13f, -27.29f, 63.13f, -24.13f, 63.13f,
                    -17.87f, 63.13f, -14.71f, 63.13f, -8.43f, 63.13f, -5.21f, 63.13f,
                    -2.14f, 63.13f, 1.11f, 63.13f, 4.28f, 63.13f,
                    // row z 66.38: 11 cell(s)
                    -33.65f, 66.38f, -30.37f, 66.38f, -24.13f, 66.38f, -21.01f, 66.38f,
                    -14.71f, 66.38f, -8.43f, 66.38f, -5.21f, 66.38f, -2.14f, 66.38f,
                    7.42f, 66.38f, 10.64f, 66.38f, 13.81f, 66.38f,
                    // row z 69.70: 7 cell(s)
                    -27.29f, 69.7f, -17.87f, 69.7f, -14.71f, 69.7f, -11.57f, 69.7f,
                    -5.21f, 69.7f, 1.11f, 69.7f, 10.64f, 69.7f,
                    // row z 73.13: 10 cell(s)
                    -30.37f, 73.13f, -24.13f, 73.13f, -21.01f, 73.13f, -17.87f, 73.13f,
                    -11.57f, 73.13f, -8.43f, 73.13f, -5.21f, 73.13f, 1.11f, 73.13f,
                    4.28f, 73.13f, 7.42f, 73.13f,
                    // row z 76.47: 7 cell(s)
                    -30.37f, 76.47f, -27.29f, 76.47f, -24.13f, 76.47f, -17.87f, 76.47f,
                    -2.14f, 76.47f, 4.28f, 76.47f, 7.42f, 76.47f,
                    // row z 79.76: 7 cell(s)
                    -30.37f, 79.76f, -17.87f, 79.76f, -14.71f, 79.76f, -5.21f, 79.76f,
                    -2.14f, 79.76f, 1.11f, 79.76f, 7.42f, 79.76f,
                    // row z 83.01: 5 cell(s)
                    -21.01f, 83.01f, -14.71f, 83.01f, -11.57f, 83.01f, -5.21f, 83.01f,
                    -2.14f, 83.01f,
                }),
            // PLAN-AIRPIT item 11: the four Arena shader names AirPit's materials use that SPT does not ship (fog sheet,
            // both cloth shaders, the mountain rock). Behind MaterialFixes/AirPitShaderStandins (default on). Mirrors
            // tools/maps/airpit.json (ShaderStandinPolicyTests).
            ShaderFallbackNames: new[]
            {
                "Custom/Billboard_FogSheet_Simple",
                "Cloth/ClothShader",
                "Cloth/ClothShader_backface",
                "ANGRYMESH/PBR Rocks/PBR BlendTopDetail (Legacy)",
            },
            // Time policy (user decision 2026-10-11, PLAN-AIRPIT 4.2): Bay5-style native server time with the ordinary
            // CURR/PAST choice, an advancing sky and backend weather. No fixed hours, no sun (the map has no
            // Directional light). Night is uncertified until a host look-test (509 of 813 lights are saved off).
            // Mirrors tools/maps/airpit.json (FixedRaidTimeWeatherTests).
            UsesServerTime: true,
            // Arena's own gate motions (2026-10-24, tools/maps/airpit.doors.json, docs/progress/door-poses.md "AirPit"; thirty
            // rows, in the sidecar's order). BUS_DOORS: the three front-row bus assemblies (Arena authors no clip and no duration;
            // its sound level 39 carries sound players for exactly these three, but no bus clip is installed) open to the pose the
            // STATIC back row already stands in, hinge and leaf of each door, 3.0 s
            // (the port's seconds). PASSPORT_CONTROL_DOORS: the 16 turnstile leaves turn about 90 degrees about the vertical
            // axis in Arena's 1.7 s (InOutQuint); their names repeat (6 names for 16 leaves), so the client picks the rows of a
            // leaf by the closed position; RED / GREEN carry the switch rows of the lamp flip (RedFog off, GreenFog on, the
            // ClosedActive / OpenActive arguments). Since 2026-10-25 thirty-six rows: BUS_LIGHT (between the two) is a LAMP
            // GROUP of switch rows only, the two Point lights of each of the bus's three green exit lamps (off in the scene, on
            // once the gates are open, duration 0).
            DoorPoses: new[]
            {
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors", "Apron_bus_MAZ_door_L_01_part_01", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { -0.129f, 0.729f, 2.152f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -0.129f, 0.729f, 2.152f }, new[] { 0.0f, 0.0f, 127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors", "Apron_bus_MAZ_door_L_01_part_01/Apron_bus_MAZ_door_L_01", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { 0.01f, -0.404f, -1.78f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.076f, -0.328f, -1.78f }, new[] { 0.24f, -0.181f, -127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors", "Apron_bus_MAZ_door_L_02_part_01", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { -0.129f, -0.728f, 2.152f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -0.129f, -0.728f, 2.152f }, new[] { 0.0f, 0.0f, -127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors", "Apron_bus_MAZ_door_L_02_part_01/Apron_bus_MAZ_door_L_02", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { 0.01f, 0.403f, -1.78f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.076f, 0.328f, -1.78f }, new[] { 0.0f, 0.0f, 127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors (1)", "Apron_bus_MAZ_door_L_01_part_01", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { -0.129f, 0.729f, 2.152f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -0.129f, 0.729f, 2.152f }, new[] { 0.0f, 0.0f, 127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors (1)", "Apron_bus_MAZ_door_L_01_part_01/Apron_bus_MAZ_door_L_01", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { 0.01f, -0.404f, -1.78f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.076f, -0.328f, -1.78f }, new[] { 0.24f, -0.181f, -127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors (1)", "Apron_bus_MAZ_door_L_02_part_01", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { -0.129f, -0.728f, 2.152f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -0.129f, -0.728f, 2.152f }, new[] { 0.0f, 0.0f, -127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors (1)", "Apron_bus_MAZ_door_L_02_part_01/Apron_bus_MAZ_door_L_02", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { 0.01f, 0.403f, -1.78f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.076f, 0.328f, -1.78f }, new[] { 0.0f, 0.0f, 127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors (2)", "Apron_bus_MAZ_door_L_01_part_01", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { -0.129f, 0.729f, 2.152f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -0.129f, 0.729f, 2.152f }, new[] { 0.0f, 0.0f, 127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors (2)", "Apron_bus_MAZ_door_L_01_part_01/Apron_bus_MAZ_door_L_01", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { 0.01f, -0.404f, -1.78f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.076f, -0.328f, -1.78f }, new[] { 0.24f, -0.181f, -127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors (2)", "Apron_bus_MAZ_door_L_02_part_01", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { -0.129f, -0.728f, 2.152f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -0.129f, -0.728f, 2.152f }, new[] { 0.0f, 0.0f, -127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_DOORS", "Apron_bus_MAZ_doors (2)", "Apron_bus_MAZ_door_L_02_part_01/Apron_bus_MAZ_door_L_02", "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's", 3.0f,
                    new[] { 0.01f, 0.403f, -1.78f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.076f, 0.328f, -1.78f }, new[] { 0.0f, 0.0f, 127.0f },
                    "borrowed", "inOutQuint", null, null),
                new ArenaDoorPose("BUS_LIGHT", "emergency_exit_light_emissive", "emergency_exit_light 1/Point light", "DotAnimator", 0.0f,
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("BUS_LIGHT", "emergency_exit_light_emissive", "emergency_exit_light 1/Point light (1)", "DotAnimator", 0.0f,
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("BUS_LIGHT", "emergency_exit_light_emissive (1)", "emergency_exit_light 1/Point light", "DotAnimator", 0.0f,
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("BUS_LIGHT", "emergency_exit_light_emissive (1)", "emergency_exit_light 1/Point light (1)", "DotAnimator", 0.0f,
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("BUS_LIGHT", "emergency_exit_light_emissive (2)", "emergency_exit_light 1/Point light", "DotAnimator", 0.0f,
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 0.228f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("BUS_LIGHT", "emergency_exit_light_emissive (2)", "emergency_exit_light 1/Point light (1)", "DotAnimator", 0.0f,
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.163f, 1.307f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "GREEN", "GreenFog", "DotAnimator", 0.0f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (1)", "", "DotAnimator", 1.7f,
                    new[] { -0.481f, -3.23f, 3.099f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { -0.481f, -3.23f, 3.099f }, new[] { -90.0f, 90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (1)", "", "DotAnimator", 1.7f,
                    new[] { 4.483f, -3.23f, 3.099f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { 4.483f, -3.23f, 3.099f }, new[] { -90.0f, 90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (1)", "", "DotAnimator", 1.7f,
                    new[] { 9.446f, -3.23f, 3.099f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { 9.446f, -3.23f, 3.099f }, new[] { -90.0f, 90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (2)", "", "DotAnimator", 1.7f,
                    new[] { -0.481f, -3.23f, 5.938f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { -0.481f, -3.23f, 5.938f }, new[] { -90.0f, -90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (2)", "", "DotAnimator", 1.7f,
                    new[] { 4.483f, -3.23f, 5.938f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { 4.483f, -3.23f, 5.938f }, new[] { -90.0f, -90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (2)", "", "DotAnimator", 1.7f,
                    new[] { 9.446f, -3.23f, 5.938f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { 9.446f, -3.23f, 5.938f }, new[] { -90.0f, -90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (3)", "", "DotAnimator", 1.7f,
                    new[] { -5.089f, -3.23f, 3.099f }, new[] { -90.0f, 179.0f, 0.0f },
                    new[] { -5.089f, -3.23f, 3.099f }, new[] { -90.0f, 90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (3)", "", "DotAnimator", 1.7f,
                    new[] { -0.125f, -3.23f, 3.099f }, new[] { -90.0f, 179.0f, 0.0f },
                    new[] { -0.125f, -3.23f, 3.099f }, new[] { -90.0f, 90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (3)", "", "DotAnimator", 1.7f,
                    new[] { 4.838f, -3.23f, 3.099f }, new[] { -90.0f, 179.0f, 0.0f },
                    new[] { 4.838f, -3.23f, 3.099f }, new[] { -90.0f, 90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (3)", "", "DotAnimator", 1.7f,
                    new[] { 9.802f, -3.23f, 3.099f }, new[] { -90.0f, 179.0f, 0.0f },
                    new[] { 9.802f, -3.23f, 3.099f }, new[] { -90.0f, 90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (4)", "", "DotAnimator", 1.7f,
                    new[] { -5.089f, -3.23f, 5.938f }, new[] { -90.0f, -179.0f, 0.0f },
                    new[] { -5.089f, -3.23f, 5.938f }, new[] { -90.0f, -90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (4)", "", "DotAnimator", 1.7f,
                    new[] { -0.125f, -3.23f, 5.938f }, new[] { -90.0f, -179.0f, 0.0f },
                    new[] { -0.125f, -3.23f, 5.938f }, new[] { -90.0f, -90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (4)", "", "DotAnimator", 1.7f,
                    new[] { 4.838f, -3.23f, 5.938f }, new[] { -90.0f, -179.0f, 0.0f },
                    new[] { 4.838f, -3.23f, 5.938f }, new[] { -90.0f, -90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (4)", "", "DotAnimator", 1.7f,
                    new[] { 9.802f, -3.23f, 5.938f }, new[] { -90.0f, -179.0f, 0.0f },
                    new[] { 9.802f, -3.23f, 5.938f }, new[] { -90.0f, -90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (5)", "", "DotAnimator", 1.7f,
                    new[] { 19.37f, -3.23f, 3.099f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { 19.37f, -3.23f, 3.099f }, new[] { -90.0f, 90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "Passport_control_01_Door (6)", "", "DotAnimator", 1.7f,
                    new[] { 19.37f, -3.23f, 5.938f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { 19.37f, -3.23f, 5.938f }, new[] { -90.0f, -90.0f, 0.0f },
                    "dotanimator", "inOutQuint", null, null),
                new ArenaDoorPose("PASSPORT_CONTROL_DOORS", "RED", "RedFog", "DotAnimator", 0.0f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: true, OpenActive: false),
            },
            // Score monitors (2026-10-25, tools/maps/airpit.monitors.json, docs/progress/score-monitors.md): the 8 TV props of Arena_Airpit_DesignStuff.
            // The two team-box screens (9 north, 11 south) are inactive in the scene data and stay dark, so 6 screens (2 timers, 2 scores,
            // 2 alive counts) get a face.
            ScoreMonitors: new[]
            {
                new ArenaScoreMonitor("Arena_Airpit_DesignStuff", "TV/Arena_Home_theater", new[] { -33.444f, 7.4179f, -6.44f }, 2, true),
                new ArenaScoreMonitor("Arena_Airpit_DesignStuff", "TV/Arena_Home_theater (1)", new[] { -43.9198f, 8.9279f, 2.24f }, 0, true),
                new ArenaScoreMonitor("Arena_Airpit_DesignStuff", "TV/Arena_Home_theater (2)", new[] { -34.5398f, 7.4179f, 14.7902f }, 1, true),
                new ArenaScoreMonitor("Arena_Airpit_DesignStuff", "TV/Arena_Home_theater (3)", new[] { 9.3982f, 7.4179f, 5.345f }, 2, true),
                new ArenaScoreMonitor("Arena_Airpit_DesignStuff", "TV/Arena_Home_theater (4)", new[] { 19.9602f, 8.9279f, -3.34f }, 0, true),
                new ArenaScoreMonitor("Arena_Airpit_DesignStuff", "TV/Arena_Home_theater (5)", new[] { 10.3432f, 7.4179f, -16.3198f }, 1, true),
                new ArenaScoreMonitor("Arena_Airpit_DesignStuff", "TV/Arena_Home_theater (9)", new[] { -31.6808f, 3.9988f, 77.6882f }, 1, false),
                new ArenaScoreMonitor("Arena_Airpit_DesignStuff", "TV/Arena_Home_theater (11)", new[] { -12.6215f, 1.6693f, -68.3997f }, 1, false),
            },
            // Emission cap (2026-11-30; EmissionCapRepairs, mirrors tools/maps/airpit.json emission_cap; no floor). The user chose 2.6 by eye
            // on 2026-11-30 after seeing three Chinese lamps in the Asian shop blow out (Airpit_emissive_02, 3.62); the sentence names the shop, not the
            // other materials. At 2.6 exactly four materials are above the cap on this map (the package's own census, test_iceberg_emission_cap):
            // Airpit_emissive_02 3.62, Airport_Lamp_emissive_neon 3.28, lamp2_on 2.97 and stones_pack_rebake_D 2.74 (a burning barrel);
            // shopping_mall_lamp_lum_ceiling_emissive (2.589) and every lower lamp stay as they were. Until then the default was 0 (off): it moves
            // through EmissionDefaultsModel revision 2 (a saved 0 moves once, any other saved value stays).
            EmissionCap: 2.6f);

        // Source scene selection: tools/extract/plans/airpit2.json. Identity is permanent.
        public static readonly ArenaMapDescriptor AirPit2 = new(
            Key: "arena_airpit2",
            IdField: "191e2e3e2e4add9f785844cb",
            PresetBundleKey: "maps/arena_airpit2_preset.bundle",
            PresetAssetName: "arena_airpit2.scenespreset.asset",
            ScenesBundleKey: "arena_airpit2/arena_airpit2_scenes.bundle",
            NavMeshBundleKey: "arena_airpit2/arena_airpit2_navmesh.bundle",
            ScriptsSceneName: "Arena_AirPit2_Scripts",
            AllSceneNames: new[] { "Arena_AirPit2_Scripts", "Arena_AirPit_2.0", "Arena_AirPit_2.0_Light", "Arena_AirPit_2.0_DesignStuff", "Arena_AirPit_2.0_CheckPoint_DesignStuff" },
            InfiltrationName: "ArenaAirPit2",
            LocaleName: "Arena: Air Pit 2.0 (spike)",
            LocaleDescription: "Internal test build — CheckPoint geometry/collision/NavMesh port.",
            IconX: 295,
            IconY: 830,
            DbBaseJsonPath: "arena_airpit2/base.json");

        // Source scene selection: tools/extract/plans/autoservice.json. Identity is permanent.
        public static readonly ArenaMapDescriptor AutoService = new(
            Key: "arena_autoservice",
            HasAreaLights: true, // exported area lights (tools/extract/extract_arealights.py); see NativeAreaLights
            IdField: "e6aa4591d3e1a59835d625b3",
            PresetBundleKey: "maps/arena_autoservice_preset.bundle",
            PresetAssetName: "arena_autoservice.scenespreset.asset",
            ScenesBundleKey: "arena_autoservice/arena_autoservice_scenes.bundle",
            NavMeshBundleKey: "arena_autoservice/arena_autoservice_navmesh.bundle",
            ScriptsSceneName: "Arena_AutoService_Scripts",
            AllSceneNames: new[] { "Arena_AutoService_Scripts", "Arena_AutoService", "Arena_AutoService_DesignStuff", "Arena_AutoService_TeamFight_DesignStuff", "Arena_AutoService_Light" },
            InfiltrationName: "ArenaAutoService",
            LocaleName: "Arena: Chop Shop",
            LocaleDescription: "The Chop Shop from EFT Arena: a garage hall and a walled street yard turned into a death-fighting arena, with a long team pocket at each end and a yard between them. Vans, cars, containers and shelving make the cover; the tribune edges above the hall bound the play space.",
            IconX: 743,
            IconY: 428,
            DbBaseJsonPath: "arena_autoservice/base.json",
            // Bake inputs (PLAN-AUTOSERVICE item 8, docs/progress/autoservice-release.md, 2026-11-11; tools/tests/test_autoservice_bake_inputs.py
            // pins the numbers). The four gates of Arena_AutoService_TeamFight_DesignStuff's DOORS are unit-level barriers, the paths the rows of
            // tools/maps/autoservice.doors.json name: the big metal gate and the Equator roller of the east pocket, the two techlight rollers of the
            // west pocket. The posed leaves are dropped by the bake; the roller frames (two posts and a header each) and the big gate's header rail
            // stay standing and leave every doorway open. All four are start gates: a mode plugin's hold keeps them closed; nothing stays closed
            // after the release (HeldGates empty). Mirrors tools/maps/autoservice.json opened_barriers/start_gates.
            OpenedBarriers: new[] { "DOORS/big_gate_metal", "DOORS/equator_roller_shutters_01", "DOORS/roller_shutters_techlight_01", "DOORS/roller_shutters_techlight_01 (1)" },
            StartGates: new[] { "DOORS/big_gate_metal", "DOORS/equator_roller_shutters_01", "DOORS/roller_shutters_techlight_01", "DOORS/roller_shutters_techlight_01 (1)" },
            // The 372 layer-29 cubes of Arena_AutoService_LevelBorder span x -413.15..-332.55, z 465.67..512.99 (the box adds 1.5 to 2.0 m); Arena's
            // mesh lies inside them (x -412.4..-333.7, z 466.6..511.9, y -3.82..-0.43). y -5..2: 1.2 m below Arena's lowest floor, and Arena's highest
            // floor -0.43 plus the 1.7 m agent is 1.27; the ground component of the model is the same for every ceiling from 1.5 to 14, so the ceiling
            // only decides how many unreachable islands (tribune decks, roofs, cube tops) the bake carries. Arena's own mask 9/11/13/18/30 plus 29
            // for the kept cubes (layers 0, 8, 12 and 22 stay out); the second Arena island (z 521.3..527.7) lies outside the box on purpose.
            BakeBounds: new[] { -415.0f, -331.0f, -5.0f, 2.0f, 464.0f, 515.0f },
            NavMeshBakeLayers: new[] { 9, 11, 13, 18, 29, 30 },
            KeepLevelBorders: true,
            // Puddle footsteps: the rain-driven "puddle" decal (42 puddle2 quads, the material id of Equator, Air Pit, Bowl and Iceberg; Concrete is
            // 74 percent of the samples under them, Soil 0.9, so no extra surface). The wet mold decal atlas (aa54d9752ed43430) sits on four inactive
            // Heating_register renderers and is not listed. Mirrors tools/maps/autoservice.json puddle_water_material_names.
            PuddleWaterMaterialNames: new[] { "0877f2335044042e" },
            // Distant sun shadows (docs/progress/lighting-followup.md, 2026-11-12; mirrors tools/maps/autoservice.json distant_shadow_caster_paths).
            // The hall building's two active ShadowsOnly hulls (the 58 x 48 m hall is wider than the 55 m cascade sphere) have no LODGroup parent,
            // so EFT's DistantShadow never draws them and the sun lights the far walls through the roof. The OUTDOOR hull is a one-sided outward
            // shell (roof 2,784 m2 facing up), the INDOOR hull faces inward (ceiling faces down); both keep Arena's material (DistantShadowTwoSided
            // stays false: the distant map then draws what the cascades draw). The pocket buildings, the office and the shop are registered by their
            // own LODGroups and are not listed.
            DistantShadowCasterPaths: new[]
            {
                "SBG_Arena_AutoService/SOO_LOD0/Autoservice_Main_Building/Arena_AutoService_OUTDOOR/AutoService_Building_OUTDOOR_SHADOW_LOD0",
                "SBG_Arena_AutoService/SOO_LOD0/Autoservice_Main_Building/Arena_AutoService_INDOOR/AutoService_Building_INDOOR_SHADOW_LOD0"
            },
            // Native advancing server time (user, 2026-11-08): no Directional light exists in the imported scenes, the WeatherRig supplies it.
            UsesServerTime: true,
            // PLAN-AUTOSERVICE item 6/12 (docs/progress/autoservice-release.md, 2026-11-11). Exits mirror tools/maps/autoservice.exits.json
            // (AutoServiceMapTests); Arena authors no extraction on this map. 2026-11-12 (rule R3, host-checked on GPU-2 2026-11-12, docs/progress/spawn-rows-and-pocket-exits.md): one exit per team
            // pocket, the box (4 x 3 x 4 m) INSIDE its pocket's spawn-bound footprint so that the green signal flare marks the team's start area
            // in ArenaMode's team modes (extraction is off there). East: just inside the big gate; West: the south end of the roofed warehouse.
            // Every Player row keeps 2.5 m to the box edge. Consequences (R4): in a plain raid a player spawns a few steps from an 8 s exit; with
            // the developer gate hold a held team can reach its own exit. The names are locale keys and stay although the boxes no longer stand at
            // a gate. Until 2026-11-12 the boxes stood in the yard outside the pockets, (-349.0, 488.5) and (-393.0, 501.0).
            Exits: new[]
            {
                new ArenaExitDescriptor("Chop Shop East Gate", -340.5f, -3.6f, 485.0f),
                new ArenaExitDescriptor("Chop Shop West Gate", -406.5f, -3.7f, 478.5f),
            },
            // Shader stand-ins (PLAN-AUTOSERVICE item 11/12; mirrors tools/maps/autoservice.json shader_fallback_names). All 28 shader names of the
            // package exist in EFT 0.16.9.5; these four live only in scene shared assets (fog sheet sharedassets13, the two cloth shaders
            // sharedassets5, SMap Baked sharedassets216). Fog sheet and cloth resolve in process on AirPit by host evidence (the stand-ins stay the
            // safety net); the Baked reflective shader is inferred NOT loaded on a ported raid (Reserve_Base_Scripts and MenuUIScene do not list
            // sharedassets216), which would leave Factory_Building_04_Outdoor_LODLAST magenta. Switch: MaterialFixes/AutoServiceShaderStandins.
            ShaderFallbackNames: new[]
            {
                "Custom/Billboard_FogSheet_Simple",
                "Cloth/ClothShader",
                "Cloth/ClothShader_backface",
                "p0/Reflective/Bumped Specular SMap Baked",
            },
            // Arena animates the four gates of Arena_AutoService_TeamFight_DesignStuff's DOORS with Mecanim clips (one gate leaf, three roller
            // shutters of six nodes each) and the four gate lamps LIGHT_1..4 with DotAnimators (switch rows). Decoded by
            // tools/extract/extract_door_poses.py (Arena 0.6.2.0.48473). The equator shutter keeps the scene pose as the closed pose of its
            // collider nodes. Mirrors tools/maps/autoservice.doors.json (DoorPoseSidecarTests).
            DoorPoses: new[]
            {
                new ArenaDoorPose("DOORS/big_gate_metal", "gate", "", "1_big_gate_metal_animation", 8.0f,
                    new[] { 0.0f, 3.08f, 2.96f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -2.7f, 2.96f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/equator_roller_shutters_01", "roller_shutters_01_BALLISTIC_metalthin", "", "1_equator_roller_shutters_01_animation", 4.5f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 3.008f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/equator_roller_shutters_01", "roller_shutters_01_COLLIDER", "", "1_equator_roller_shutters_01_animation", 4.5f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 3.008f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/equator_roller_shutters_01", "roller_shutters_01_LOD0", "", "1_equator_roller_shutters_01_animation", 4.5f,
                    new[] { 0.0f, 0.0f, 0.981f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 3.008f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/equator_roller_shutters_01", "roller_shutters_01_LOD1", "", "1_equator_roller_shutters_01_animation", 4.5f,
                    new[] { 0.0f, 0.0f, 0.981f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 3.008f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/equator_roller_shutters_01", "roller_shutters_01_LOD2", "", "1_equator_roller_shutters_01_animation", 4.5f,
                    new[] { 0.0f, 0.0f, 0.981f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 3.008f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/equator_roller_shutters_01", "roller_shutters_01_SHADOW_LOD0", "", "1_equator_roller_shutters_01_animation", 4.5f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 3.008f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01", "roller_shutters_techlight_01_BALLISTIC_metalthin", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01", "roller_shutters_techlight_01_COLLIDER", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01", "roller_shutters_techlight_01_LOD0", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01", "roller_shutters_techlight_01_LOD1", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01", "roller_shutters_techlight_01_LOD2", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01", "roller_shutters_techlight_01_SHADOW_LOD0", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01 (1)", "roller_shutters_techlight_01_BALLISTIC_metalthin", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01 (1)", "roller_shutters_techlight_01_COLLIDER", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01 (1)", "roller_shutters_techlight_01_LOD0", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01 (1)", "roller_shutters_techlight_01_LOD1", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01 (1)", "roller_shutters_techlight_01_LOD2", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS/roller_shutters_techlight_01 (1)", "roller_shutters_techlight_01_SHADOW_LOD0", "", "2_roller_shutters_techlight_01_animation", 6.733f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.713f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS", "LIGHT_1", "GREEN", "DotAnimator", 0.0f,
                    new[] { -121.665f, -3.604f, 9.888f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -121.665f, -3.604f, 9.888f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("DOORS", "LIGHT_2", "RED", "DotAnimator", 0.0f,
                    new[] { -76.377f, -2.733f, -82.713f }, new[] { 0.0f, -96.507f, 0.0f },
                    new[] { -76.377f, -2.733f, -82.713f }, new[] { 0.0f, -96.507f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: true, OpenActive: false),
                new ArenaDoorPose("DOORS", "LIGHT_3", "GREEN", "DotAnimator", 0.0f,
                    new[] { -120.861f, -3.78f, 10.3f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -120.861f, -3.78f, 10.3f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: false, OpenActive: true),
                new ArenaDoorPose("DOORS", "LIGHT_4", "RED", "DotAnimator", 0.0f,
                    new[] { -76.376f, -2.708f, -82.719f }, new[] { 0.0f, -96.507f, 0.0f },
                    new[] { -76.376f, -2.708f, -82.719f }, new[] { 0.0f, -96.507f, 0.0f },
                    "dotanimator", "linear", null, null, ClosedActive: true, OpenActive: false),
            },
            // Score monitors (tools/maps/autoservice.monitors.json, docs/progress/score-monitors.md): four TV props of Arena_AutoService_DesignStuff,
            // all active: two timer faces (type word 0) and two alive faces (word 2).
            ScoreMonitors: new[]
            {
                new ArenaScoreMonitor("Arena_AutoService_DesignStuff", "TV (1)/Arena_Home_theater (1)", new[] { -381.4771f, 4.8499f, 468.8919f }, 2, true),
                new ArenaScoreMonitor("Arena_AutoService_DesignStuff", "TV (1)/Arena_Home_theater (2)", new[] { -400.9498f, 8.1449f, 489.424f }, 0, true),
                new ArenaScoreMonitor("Arena_AutoService_DesignStuff", "TV (1)/Arena_Home_theater (3)", new[] { -345.8202f, 8.1699f, 489.18f }, 0, true),
                new ArenaScoreMonitor("Arena_AutoService_DesignStuff", "TV (1)/Arena_Home_theater (5)", new[] { -367.771f, 4.7428f, 509.5993f }, 2, true),
            });

        // Source scene selection: tools/extract/plans/bowl.json. Identity is permanent.
        public static readonly ArenaMapDescriptor Bowl = new(
            Key: "arena_bowl",
            HasAreaLights: true, // exported area lights (tools/extract/extract_arealights.py); see NativeAreaLights
            IdField: "3151df68a9deac47a2f83afe",
            PresetBundleKey: "maps/arena_bowl_preset.bundle",
            PresetAssetName: "arena_bowl.scenespreset.asset",
            ScenesBundleKey: "arena_bowl/arena_bowl_scenes.bundle",
            NavMeshBundleKey: "arena_bowl/arena_bowl_navmesh.bundle",
            ScriptsSceneName: "Arena_Bowl_Scripts",
            AllSceneNames: new[] { "Arena_Bowl_Scripts", "Arena_Bowl", "Arena_Bowl_Building", "Arena_Bowl_Grass", "Arena_Bowl_Light", "Arena_Bowl_DesignStuff", "Arena_Bowl_TeamFight", "Arena_Bowl_TeamFight_DesignStuff" },
            // Arena's grass of this map (the placement file and the shared art, packed into bundles/arena_bowl_grass.bundle); mirrors tools/maps/<stem>.json has_native_grass.
            HasNativeGrass: true,
            InfiltrationName: "ArenaBowl",
            LocaleName: "Arena: Bowl",
            LocaleDescription: "The Bowl from EFT Arena: the sunken field of an old sports arena with its stands, converted for death-fighting. Containers, barricades and a grounded Mi-26 fill the field between two gated team pockets at the east and west ends; the layer-29 border cubes of Arena bound the play space.",
            IconX: 919,
            IconY: 679,
            DbBaseJsonPath: "arena_bowl/base.json",
            // PLAN-BOWL item 5/7 (docs/progress/bowl-release.md, 2026-10-18). Exits mirror tools/maps/bowl.exits.json
            // (BowlMapTests). 2026-11-12 (rule R3, docs/progress/bowl-release.md): one exit per team pocket, the box INSIDE its pocket so that the
            // green signal flare marks the team's spawn area in ArenaMode's team modes; host-checked on GPU-2 2026-11-12 (docs/progress/spawn-rows-and-pocket-exits.md). Before: one gate beyond each pocket.
            Exits: new[]
            {
                new ArenaExitDescriptor("Bowl BTR Gate", 49.3f, 0.1f, -11.1f),
                new ArenaExitDescriptor("Bowl Army Gate", -57.4f, 0.2f, -60.8f),
            },
            // The two GateEntity roots of Arena_Bowl_TeamFight_DesignStuff (both at the origin): DOORS_SPAWN_A holds
            // Bowl_Gates_Respawn_01 (gate + rail) and BTR_82_closed, DOORS_SPAWN_B holds Gates_Army_01 (gate + two Telfer
            // posts) and the ambulance group. No part name contains "frame", so all four direct children switch off at
            // raid start (each pocket has two independent exits, so all four must open together). Both roots are start
            // gates: a mode plugin's hold keeps every part closed. Mirrors tools/maps/bowl.json opened_barriers/start_gates.
            OpenedBarriers: new[] { "DOORS_SPAWN_A", "DOORS_SPAWN_B" },
            StartGates: new[] { "DOORS_SPAWN_A", "DOORS_SPAWN_B" },
            // Bake inputs (item 7 analysis, 2026-10-18): Arena's NavMesh spans x -63.8..59.6, y 0.04..9.25, z -79.5..8.8;
            // the box adds about 2 m, y max 10 keeps the two guard-tower tops. Layers = Arena's own NavMeshSurface mask
            // (9, 11, 18, 30) plus 29 because the kept border cubes are baked as walls (KeepLevelBorders). The one bake
            // exclusion is the 165 x 144 m under-floor slab 'Arena_Bowl_LevelBorders/Cube' (y -1..0), which would
            // otherwise become a walkable plane at floor level; it stays active at runtime as a catch floor.
            BakeBounds: new[] { -66.0f, 62.0f, -2.0f, 10.0f, -82.0f, 11.0f },
            NavMeshBakeLayers: new[] { 9, 11, 18, 29, 30 },
            NavMeshBakeExclusions: new[] { "Arena_Bowl_LevelBorders/Cube" },
            // The one shader of Bowl's 23 that EFT 0.16.9.5 does not ship (Tarp_Tunnel, 12 renderers); the client's
            // ShaderStandinPolicy owns the substitute row (PLAN-BOWL item 10).
            ShaderFallbackNames: new[] { "p0/Reflective/Bumped Specular_TwoSided" },
            // Puddle footsteps (2026-10-25): the rain-driven "puddle" decal (USERAIN, 13 active quads in Arena_Bowl). The field is one
            // Bowl_floor_BALLISTIC_soil collider, so Soil is an eligible ground for the puddle sound (the Concrete/Asphalt rule
            // alone would leave every Bowl puddle silent); metal and plastic containers on top keep their own sound. EFT's
            // BaseBallistic.Associate gives Rubber, Fabric and GenericSoft no ground sound of their own (the serialized default,
            // normally Concrete), so a rubber mat inside a decal's mask may sound as puddle too. Mirrors tools/maps/bowl.json
            // puddle_water_material_names / puddle_extra_surfaces.
            PuddleWaterMaterialNames: new[] { "0877f2335044042e" },
            PuddleExtraSurfaces: new[] { "Soil" },
            // Bay5/AirPit-style native server time: no Directional light exists in the imported scenes (Bowl's sun and
            // sky sit in the excluded Scripts scene), the WeatherRig supplies both.
            UsesServerTime: true,
            // docs/PLAN-BOWL.md decision: the 354 layer-29 LevelBorder cubes are the stadium's only play-area bound;
            // they stay active at raid start and the bake treats them as walls (mirrors keep_level_borders).
            KeepLevelBorders: true,
            // Arena animates the four gate parts of the two team pockets (level48's Animators: BTR_82_closed and
            // Bowl_Gates_Respawn_01 at DOORS_SPAWN_A, Gates_Army_01 and the ambulance group at DOORS_SPAWN_B); these are the
            // closed pose in the scene and the END pose of each node the open clip moves, decoded by
            // tools/extract/extract_door_poses.py (Arena 0.6.1.0.48206). Mirrors tools/maps/bowl.doors.json (BowlMapTests).
            DoorPoses: new[]
            {
                new ArenaDoorPose("DOORS_SPAWN_A", "BTR_82_closed", "", "BTR_82_Respawn_Animation", 7.683f,
                    new[] { 51.182f, -0.035f, -21.498f }, new[] { -90.0f, 0.0f, 83.511f },
                    new[] { 45.61f, -0.04f, -22.14f }, new[] { -90.3f, 266.474f, -182.962f }),
                new ArenaDoorPose("DOORS_SPAWN_A", "BTR_82_closed", "BTR_82_wheel_L_01", "BTR_82_Respawn_Animation", 7.683f,
                    new[] { 1.334f, 2.25f, 0.629f }, new[] { 0.0f, 3.0f, 0.0f },
                    new[] { 1.334f, 2.25f, 0.629f }, new[] { -553.313f, 3.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_A", "BTR_82_closed", "BTR_82_wheel_L_02", "BTR_82_Respawn_Animation", 7.683f,
                    new[] { 1.307f, 0.7f, 0.63f }, new[] { 0.0f, 3.0f, 0.0f },
                    new[] { 1.307f, 0.7f, 0.63f }, new[] { -553.313f, 3.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_A", "BTR_82_closed", "BTR_82_wheel_L_03", "BTR_82_Respawn_Animation", 7.683f,
                    new[] { 1.334f, -1.224f, 0.629f }, new[] { 0.0f, 3.0f, 0.0f },
                    new[] { 1.334f, -1.224f, 0.659f }, new[] { -553.313f, 3.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_A", "BTR_82_closed", "BTR_82_wheel_L_04", "BTR_82_Respawn_Animation", 7.683f,
                    new[] { 1.307f, -2.737f, 0.63f }, new[] { 0.0f, 3.0f, 0.0f },
                    new[] { 1.307f, -2.737f, 0.633f }, new[] { -553.313f, 3.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_A", "BTR_82_closed", "BTR_82_wheel_R_01", "BTR_82_Respawn_Animation", 7.683f,
                    new[] { -1.342f, 2.25f, 0.629f }, new[] { 0.0f, -3.0f, 0.0f },
                    new[] { -1.342f, 2.25f, 0.629f }, new[] { -542.205f, -3.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_A", "BTR_82_closed", "BTR_82_wheel_R_02", "BTR_82_Respawn_Animation", 7.683f,
                    new[] { -1.342f, 0.7f, 0.629f }, new[] { 0.0f, -3.0f, 0.0f },
                    new[] { -1.342f, 0.7f, 0.629f }, new[] { -537.425f, -3.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_A", "BTR_82_closed", "BTR_82_wheel_R_03", "BTR_82_Respawn_Animation", 7.683f,
                    new[] { -1.342f, -1.224f, 0.629f }, new[] { 0.0f, -3.0f, 0.0f },
                    new[] { -1.342f, -1.224f, 0.636f }, new[] { -540.698f, -3.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_A", "BTR_82_closed", "BTR_82_wheel_R_04", "BTR_82_Respawn_Animation", 7.683f,
                    new[] { -1.342f, -2.737f, 0.629f }, new[] { 0.0f, -3.0f, 0.0f },
                    new[] { -1.342f, -2.737f, 0.651f }, new[] { -551.416f, -3.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_A", "Bowl_Gates_Respawn_01", "Bowl_Gates_Respawn_01_Gate", "Bowl_Gates_Respawn_01_Animation", 13.5f,
                    new[] { -0.179f, 1.99f, 0.119f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -0.179f, -1.833f, 0.119f }, new[] { -0.089f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_B", "Bowl_Respawn_Ambulance_Animated Group", "Bowl_Respawn_Ambulance_Animated", "Opened", 8.3f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { 4.773f, 0.0f, 0.0f }, new[] { -90.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_B", "Bowl_Respawn_Ambulance_Animated Group", "Bowl_Respawn_Ambulance_Animated/Bowl_Respawn_Ambulance_Body/Bowl_Respawn_Ambulance_Body_HOOD", "Opened", 8.3f,
                    new[] { -2.034f, 0.022f, 1.306f }, new[] { -0.364f, -3.069f, -6.75f },
                    new[] { -2.034f, 0.022f, 1.306f }, new[] { -0.584f, -4.935f, -6.734f }),
                new ArenaDoorPose("DOORS_SPAWN_B", "Bowl_Respawn_Ambulance_Animated Group", "Bowl_Respawn_Ambulance_Animated/Bowl_Respawn_Ambulance_Body/Bowl_Respawn_Ambulance_Body_tros_02", "Opened", 8.3f,
                    new[] { 6.276f, 0.006f, 0.556f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.724f, 0.006f, 2.199f }, new[] { 0.0f, 0.0f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_B", "Bowl_Respawn_Ambulance_Animated Group", "Bowl_Respawn_Ambulance_Animated/Bowl_Respawn_Ambulance_Wheel_L", "Opened", 8.3f,
                    new[] { -1.71f, 0.826f, 0.331f }, new[] { 0.0f, 0.029f, 0.0f },
                    new[] { -1.71f, 0.826f, 0.331f }, new[] { 0.0f, 406.884f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_B", "Bowl_Respawn_Ambulance_Animated Group", "Bowl_Respawn_Ambulance_Animated/Bowl_Respawn_Ambulance_Wheel_L_Back", "Opened", 8.3f,
                    new[] { 1.2f, 0.814f, 0.331f }, new[] { 0.0f, 0.029f, 180.0f },
                    new[] { 1.2f, 0.814f, 0.331f }, new[] { 0.0f, 406.884f, 180.0f }),
                new ArenaDoorPose("DOORS_SPAWN_B", "Bowl_Respawn_Ambulance_Animated Group", "Bowl_Respawn_Ambulance_Animated/Bowl_Respawn_Ambulance_Wheel_R", "Opened", 8.3f,
                    new[] { -1.71f, -0.804f, 0.331f }, new[] { 0.0f, 0.032f, 0.0f },
                    new[] { -1.71f, -0.804f, 0.331f }, new[] { 0.0f, 406.884f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_B", "Bowl_Respawn_Ambulance_Animated Group", "Bowl_Respawn_Ambulance_Animated/Bowl_Respawn_Ambulance_Wheel_R_Back", "Opened", 8.3f,
                    new[] { 1.2f, -0.824f, 0.331f }, new[] { -0.015f, 0.032f, 0.0f },
                    new[] { 1.2f, -0.824f, 0.331f }, new[] { 0.0f, 406.884f, 0.0f }),
                new ArenaDoorPose("DOORS_SPAWN_B", "Gates_Army_01", "Gates_Army/Gates_Army_door_01", "Gates_Army_02_Animation", 10.0f,
                    new[] { 1.95f, -0.001f, 1.1f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 1.95f, -0.001f, 1.1f }, new[] { 0.0f, 0.0f, 142.922f }),
                new ArenaDoorPose("DOORS_SPAWN_B", "Gates_Army_01", "Gates_Army/Gates_Army_door_02", "Gates_Army_02_Animation", 10.0f,
                    new[] { -1.95f, -0.001f, 1.1f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -1.95f, -0.001f, 1.1f }, new[] { 0.0f, 0.0f, -161.335f }),
            },
            // Score monitors (2026-10-25, tools/maps/bowl.monitors.json, docs/progress/score-monitors.md): 16 TV props. The 10 of
            // Arena_Bowl_DesignStuff's base set are inactive (the TeamFight set stands at the same spots) and stay dark; the 6 of
            // Arena_Bowl_TeamFight_DesignStuff (2 timers, 2 scores, 2 alive counts, 20.5 x 12.4 m on the stadium walls) get a face.
            ScoreMonitors: new[]
            {
                new ArenaScoreMonitor("Arena_Bowl_DesignStuff", "TV/Arena_Home_theater", new[] { -83.8338f, 32.7618f, 25.2892f }, 1, false),
                new ArenaScoreMonitor("Arena_Bowl_DesignStuff", "TV/Arena_Home_theater (1)", new[] { -84.5238f, 32.2618f, -95.3208f }, 0, false),
                new ArenaScoreMonitor("Arena_Bowl_DesignStuff", "TV/Arena_Home_theater (2)", new[] { 82.2962f, 32.3518f, -95.9808f }, 2, false),
                new ArenaScoreMonitor("Arena_Bowl_DesignStuff", "TV/Arena_Home_theater (3)", new[] { 85.1534f, 31.1138f, 26.6207f }, 0, false),
                new ArenaScoreMonitor("Arena_Bowl_DesignStuff", "TV/Arena_Home_theater (4)", new[] { 90.1961f, 32.504f, -34.7598f }, 1, false),
                new ArenaScoreMonitor("Arena_Bowl_DesignStuff", "TV/Arena_Home_theater (5)", new[] { -92.943f, 32.3369f, -35.3581f }, 2, false),
                new ArenaScoreMonitor("Arena_Bowl_DesignStuff", "TV/Arena_Home_theater (6)", new[] { 41.7962f, 1.6688f, -12.1358f }, 1, false),
                new ArenaScoreMonitor("Arena_Bowl_DesignStuff", "TV/Arena_Home_theater (7)", new[] { -45.3298f, 1.6868f, -58.7758f }, 1, false),
                new ArenaScoreMonitor("Arena_Bowl_DesignStuff", "TV/Arena_Home_theater (8)", new[] { 43.8112f, 1.6688f, -14.2218f }, 10, false),
                new ArenaScoreMonitor("Arena_Bowl_DesignStuff", "TV/Arena_Home_theater (9)", new[] { -43.5238f, 1.6868f, -61.0628f }, 10, false),
                new ArenaScoreMonitor("Arena_Bowl_TeamFight_DesignStuff", "TV_Wires_TeamFight/Arena_Home_theater ALIVE", new[] { -84.37f, 32.2618f, -95.17f }, 2, true),
                new ArenaScoreMonitor("Arena_Bowl_TeamFight_DesignStuff", "TV_Wires_TeamFight/Arena_Home_theater ALIVE", new[] { 84.9772f, 31.1138f, 26.4015f }, 2, true),
                new ArenaScoreMonitor("Arena_Bowl_TeamFight_DesignStuff", "TV_Wires_TeamFight/Arena_Home_theater SCORE", new[] { -83.8338f, 32.7618f, 25.2892f }, 1, true),
                new ArenaScoreMonitor("Arena_Bowl_TeamFight_DesignStuff", "TV_Wires_TeamFight/Arena_Home_theater SCORE", new[] { 82.2962f, 32.3518f, -95.9808f }, 1, true),
                new ArenaScoreMonitor("Arena_Bowl_TeamFight_DesignStuff", "TV_Wires_TeamFight/Arena_Home_theater TIMER", new[] { -92.6392f, 32.2636f, -35.3672f }, 0, true),
                new ArenaScoreMonitor("Arena_Bowl_TeamFight_DesignStuff", "TV_Wires_TeamFight/Arena_Home_theater TIMER", new[] { 89.8399f, 32.4507f, -34.7589f }, 0, true),
            });

        // Source scene selection: tools/extract/plans/prison.json. Identity is permanent.
        public static readonly ArenaMapDescriptor Prison = new(
            Key: "arena_prison",
            IdField: "1da5bcb15506b795f1e8bd82",
            PresetBundleKey: "maps/arena_prison_preset.bundle",
            PresetAssetName: "arena_prison.scenespreset.asset",
            ScenesBundleKey: "arena_prison/arena_prison_scenes.bundle",
            NavMeshBundleKey: "arena_prison/arena_prison_navmesh.bundle",
            ScriptsSceneName: "Arena_Prison_Scripts",
            AllSceneNames: new[] { "Arena_Prison_Scripts", "Arena_Prison", "Arena_Prison_Grass", "Arena_Prison_DesignStuff", "Arena_Prison_TeamFight", "Arena_Prison_Light", "Arena_Prison_TeamFight_DesignStuff" },
            // Arena's sea of this map (the water package of tools/extract/extract_water.py, staged as water/arena_prison/) and its grass (the placement file and the shared art, packed into
            // bundles/arena_prison_grass.bundle); mirror tools/maps/prison.json has_native_water / has_native_grass.
            HasNativeWater: true,
            HasNativeGrass: true,
            InfiltrationName: "ArenaPrison",
            LocaleName: "Arena: Fort",
            LocaleDescription: "Fort from EFT Arena: a brick sea fortress on a rocky shore, turned into a death-fighting arena. A walled courtyard with casemates, vaulted passages and a high rampart walk lies between two small sealed team pockets, each behind a rising portcullis, one in a tower at the south end and one at the north end.",
            IconX: 234,
            IconY: 731,
            DbBaseJsonPath: "arena_prison/base.json",
            // Release 1.0.0 Phase B part 2 (PLAN-PRISON items 8 to 11, 2026-11-28): the sidecars are tools/maps/prison.json, prison.exits.json, prison.doors.json, prison.monitors.json
            // and prison.borders.json, mirrored number for number (PrisonMapTests, validate_map_descriptors.py). The player-facing name "Fort" is the lead's default (Arena's own name
            // for the place), not the user's word. Prison joined ArenaMapRegistry.All with the lock-step promotion of release 1.0.0 (umbrella S3, 2026-11-28): registered, bundles and key still to come (the first staging).
            // Bake inputs (docs/progress/prison-release.md, tools/tests/test_prison_bake_inputs.py pins the numbers). Both gates are unit-level barriers of
            // Arena_Prison_TeamFight_DesignStuff's DOORS (the rows of tools/maps/prison.doors.json): the north portcullis rises 2.402 m, the south tower gate 1.900 m (1.88 to 1.94 m
            // of clearance over the floor against the 1.7 m agent: a host walk is the check). Both are start gates; nothing stays closed after the release (HeldGates empty).
            OpenedBarriers: new[] { "DOORS/SPAWN_GATE_DEF", "DOORS/Tower_spawn_gate" },
            StartGates: new[] { "DOORS/SPAWN_GATE_DEF", "DOORS/Tower_spawn_gate" },
            // x and z are the start box of the plan; y -3..12: the main floor spans -1.85..8.45 on the region model, the sea plane lies at -3.5, and a larger y max only adds
            // roof islands and sea-bed slopes nobody can reach. Layers: Arena's own mask 9/11/13/18/30 plus 29 for the 176 kept TeamFight border cubes; no layer 0
            // (the only live layer-0 solids near the play space are the two SPAWN_BOUND boxes, dropped by name, and sea rocks 2.7 to 6 m under the floor).
            BakeBounds: new[] { -75.0f, 45.0f, -3.0f, 12.0f, -113.0f, 10.0f },
            NavMeshBakeLayers: new[] { 9, 11, 13, 18, 29, 30 },
            // The 176 cubes of the TeamFight design scene bound the map and stay scene objects (otherwise MapBorderRepairs disables them at raid start); the nine cubes of Arena's
            // Scripts scene are raised as invisible walls from LevelBorderBoxes below.
            KeepLevelBorders: true,
            // Puddle footsteps: the rain-driven puddle decal material of the other maps (0877f2335044042e; 18 of its 32 renderers lie over a Soil collider, so Soil counts as
            // eligible ground as on Bowl). Mirrors tools/maps/prison.json puddle_water_material_names / puddle_extra_surfaces.
            PuddleWaterMaterialNames: new[] { "0877f2335044042e" },
            PuddleExtraSurfaces: new[] { "Soil" },
            // Native advancing server time (decision of release 1.0.0): no Directional light exists in the imported scenes, the WeatherRig supplies it.
            UsesServerTime: true,
            // PLAN-PRISON item 8: one exit per team pocket (rule R3), mirrors tools/maps/prison.exits.json (file order: north, south). The names say "Fort" after the map's player-facing name.
            Exits: new[]
            {
                new ArenaExitDescriptor("Fort North Gate", 1.45f, 4.17f, 1.15f),
                new ArenaExitDescriptor("Fort South Gate", -12.5f, -0.42f, -99.95f),
            },
            // Arena moves both gates with DotAnimators (a straight rise, linear): the north portcullis 2.402 m in 2.1 s, the south tower gate 1.900 m in 2.0 s. Decoded by
            // tools/extract/extract_door_poses.py (Arena 0.6.2.0.48473). Mirrors tools/maps/prison.doors.json (DoorPoseSidecarTests).
            DoorPoses: new[]
            {
                new ArenaDoorPose("DOORS/SPAWN_GATE_DEF", "", "", "DotAnimator", 2.1f,
                    new[] { -50.152f, -3.692f, -123.746f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { -50.152f, -1.29f, -123.746f }, new[] { -90.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("DOORS/Tower_spawn_gate", "", "", "DotAnimator", 2.0f,
                    new[] { -58.074f, -8.3f, -211.782f }, new[] { -90.0f, -8.72f, 0.0f },
                    new[] { -58.074f, -6.4f, -211.782f }, new[] { -90.0f, -8.72f, 0.0f },
                    "dotanimator", "linear", null, null),
            },
            // Score monitors (PLAN-PRISON item 9, tools/maps/prison.monitors.json, docs/progress/score-monitors.md): the 12 TV props of Arena_Prison_TeamFight_DesignStuff, all
            // active in the scene: six timers and six alive boards, no score board.
            ScoreMonitors: new[]
            {
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater ALIVE (1)", new[] { -31.767f, 7.0939f, -42.172f }, 2, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater ALIVE (2)", new[] { -47.0447f, 4.886f, -52.707f }, 2, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater ALIVE (4)", new[] { 16.2993f, 6.4169f, -26.0697f }, 2, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater ALIVE (5)", new[] { -1.6129f, 5.8845f, -54.7403f }, 2, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater ALIVE (7)", new[] { 25.634f, 5.9539f, -42.491f }, 2, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater ALIVE (10)", new[] { -34.6887f, 3.2923f, -51.3567f }, 2, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater TIMER (3)", new[] { 14.39f, 6.4169f, -24.956f }, 0, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater TIMER (4)", new[] { 0.2672f, 5.8845f, -55.8182f }, 0, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater TIMER (6)", new[] { -49.47f, 4.8939f, -52.98f }, 0, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater TIMER (7)", new[] { -32.16f, 7.1339f, -38.52f }, 0, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater TIMER (9)", new[] { 24.199f, 5.9519f, -44.95f }, 0, true),
                new ArenaScoreMonitor("Arena_Prison_TeamFight_DesignStuff", "TV/Arena_Home_theater TIMER (11)", new[] { -30.6815f, 4.1435f, -58.7226f }, 0, true),
            },
            // Oriented invisible walls (LevelBorderBoxRepairs; release 1.0.0 Phase A, 2026-11-28): Arena's nine layer-29 cubes of the excluded Scripts scene (Arena_Prison_Scripts), from
            // tools/maps/prison.borders.json via `python tools/extract/extract_level_borders.py --from-sidecar tools/maps/prison.borders.json --csharp`. Mirrored row for row
            // (validate_map_descriptors.py). LevelBorderBoxRepairs raises them since the promotion (umbrella S3, 2026-11-28); the 176 cubes of the TeamFight design scene stay scene objects (keep_level_borders).
            LevelBorderBoxes: new[]
            {
                new ArenaBorderBox(130.93f, -4.23f, 5.69f, 147.8992f, 1.0f, 130.1796f, 0.0f, 0.0f, 0.0f, 1.0f),
                new ArenaBorderBox(7.344f, 9.1882f, -50.173f, 0.0757f, 2.3233f, 1.5842f, -0.015809f, 0.258335f, -0.058999f, 0.964122f),
                new ArenaBorderBox(9.527f, 9.1882f, -46.393f, 0.0757f, 2.3233f, 1.5842f, -0.015809f, 0.258335f, -0.058999f, 0.964122f),
                new ArenaBorderBox(-52.0623f, 3.357f, -65.1879f, 6.5651f, 3.6424f, 1.02f, 0.0f, -0.062562f, 0.0f, 0.998041f),
                new ArenaBorderBox(-51.6334f, 3.357f, -75.7312f, 8.3462f, 3.6424f, 1.02f, 0.0f, -0.062562f, 0.0f, 0.998041f),
                new ArenaBorderBox(-65.733f, 4.6452f, -44.286f, 1.0f, 1.2673f, 0.2683f, 0.0f, 0.18513f, 0.0f, 0.982714f),
                new ArenaBorderBox(-7.8036f, 9.556f, -24.5095f, 1.3759f, 3.4364f, 1.0448f, 0.0f, 0.081223f, 0.0f, 0.996696f),
                new ArenaBorderBox(-5.6349f, 9.556f, -25.4072f, 3.9472f, 3.4364f, 0.6071f, 0.0f, 0.292127f, 0.0f, 0.95638f),
                new ArenaBorderBox(-18.0508f, 9.556f, -28.8639f, 21.4656f, 3.4364f, 0.6071f, 0.0f, -0.225201f, 0.0f, 0.974312f),
            });

        // Source scene selection: tools/extract/plans/railwaystation.json. Identity is permanent.
        public static readonly ArenaMapDescriptor RailwayStation = new(
            Key: "arena_railwaystation",
            HasAreaLights: true, // exported area lights (tools/extract/extract_arealights.py); see NativeAreaLights
            IdField: "94a181a24efce46d1e7eb359",
            PresetBundleKey: "maps/arena_railwaystation_preset.bundle",
            PresetAssetName: "arena_railwaystation.scenespreset.asset",
            ScenesBundleKey: "arena_railwaystation/arena_railwaystation_scenes.bundle",
            NavMeshBundleKey: "arena_railwaystation/arena_railwaystation_navmesh.bundle",
            ScriptsSceneName: "Arena_RailwayStation_Scripts",
            AllSceneNames: new[] { "Arena_RailwayStation_Scripts", "Arena_Train", "Arena_Train_DesignStuff", "Arena_Train_Grass", "Arena_Train_TeamFight", "Arena_Train_TeamFight_DesignStuff", "Arena_Train_Light_TeamFight" },
            // Arena's grass of this map (the placement file and the shared art, packed into bundles/arena_railwaystation_grass.bundle); mirrors tools/maps/railwaystation.json has_native_grass.
            HasNativeGrass: true,
            InfiltrationName: "ArenaRailwayStation",
            LocaleName: "Arena: Skybridge",
            LocaleDescription: "Skybridge from EFT Arena: a sunken railway station with a polished concourse, escalators, glass skylights and two platforms with parked red and blue trains, turned into a death-fighting arena. A team pocket closed by a pair of sliding gates lies at each end, with the open station between them.",
            IconX: 867,
            IconY: 300, // displayed 101 units south of the measured 401 (it would sit on Chop Shop's label ink; markers.json "display"; a model number, not host-measured)
            DbBaseJsonPath: "arena_railwaystation/base.json",
            // Release 1.0.0 Phase B part 2 (PLAN-RAILWAYSTATION items 7 to 11, 2026-11-28): the sidecars are tools/maps/railwaystation.json, railwaystation.exits.json, railwaystation.doors.json
            // and railwaystation.monitors.json, mirrored number for number (RailwayStationMapTests, validate_map_descriptors.py). The player-facing name "Skybridge" is the lead's default
            // (Arena's own name for the place), not the user's word. Railway Station joined ArenaMapRegistry.All with the lock-step promotion of release 1.0.0 (umbrella S3, 2026-11-28; registered, bundles and key still to come;
            // it has no native water). Its 140 border cubes are scene objects (keep_level_borders), so there is no LevelBorderBoxes literal.
            // Bake inputs (docs/progress/railwaystation-release.md, tools/tests/test_railwaystation_bake_inputs.py pins the numbers): the four sliding gates of
            // Arena_Train_TeamFight_DesignStuff's DOORS are unit-level barriers (two leaves each; the rows of tools/maps/railwaystation.doors.json). All four are start gates; nothing
            // stays closed after the release (HeldGates empty). Clear lane between the standing pier faces 2.17 to 2.32 m (what the bake sees); with the leaves open a player has 2.115 m at gates (1) and (2) and 1.986 m at (3) and (4) (leaf positions from the package; a host walk is the check).
            OpenedBarriers: new[] { "DOORS/Sliding_Doors (1)", "DOORS/Sliding_Doors (2)", "DOORS/Sliding_Doors (3)", "DOORS/Sliding_Doors (4)" },
            StartGates: new[] { "DOORS/Sliding_Doors (1)", "DOORS/Sliding_Doors (2)", "DOORS/Sliding_Doors (3)", "DOORS/Sliding_Doors (4)" },
            // x -70..86 and z -38..38 enclose Arena's own surface volume (main component x -66.6..81.3, z -35.5..33.9); y -3..9: the highest standing point is 7.15.
            // Layers: Arena's own mask 9/11/13/18/30 plus 29 for the 140 kept TeamFight border cubes; no layer 0 (its only two colliders are the SPAWN_BOUND boxes, dropped by name).
            BakeBounds: new[] { -70.0f, 86.0f, -3.0f, 9.0f, -38.0f, 38.0f },
            NavMeshBakeLayers: new[] { 9, 11, 13, 18, 29, 30 },
            // The 140 cubes of the TeamFight design scene bound the map and stay scene objects (otherwise MapBorderRepairs disables them at raid start).
            KeepLevelBorders: true,
            // Puddle footsteps: the rain-driven puddle decal material of this map (70f045bb011600e7). Mirrors tools/maps/railwaystation.json puddle_water_material_names.
            PuddleWaterMaterialNames: new[] { "70f045bb011600e7" },
            // Distant sun shadows (PLAN-RAILWAYSTATION item 11 offline half; docs/progress/railwaystation-release.md; mirrors tools/maps/railwaystation.json distant_shadow_caster_paths):
            // ten one-sided SHADOW_LOD0 hulls and the ticket hall stencil that no LODGroup references, chosen with tools/validate/distant_shadow_census.py (census model, NOT host-run).
            DistantShadowCasterPaths: new[]
            {
                "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Passenger_Platform_Roof/Passenger_Platform_Roof_SHADOW_LOD0",
                "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Background/Railway_building_background/Railway_building_background_SHADOW_LOD0",
                "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Train_walls_background/Train_walls_background_SHADOW_LOD0",
                "STENCILS/Ticket_Hall_Stencil",
                "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Train_second_floor_background_left/Train_second_floor_background_left_SHADOW_LOD0",
                "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Underground/Railway_Station_Waiting_Louge_Coridor_02/Railway_Station_Waiting_Louge_Coridor_02_SHADOW_LOD0",
                "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Enterance/Train_mainzone_right_background/SkyBridge_Office_Right_Background_SHADOW_LOD0",
                "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Passenger_Platform_Roof_Big_Window_01 (3)/Passenger_Platform_Roof_Big_Window_01_SHADOW_LOD0",
                "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Passenger_Platform_Roof_Big_Window_01 (1)/Passenger_Platform_Roof_Big_Window_01_SHADOW_LOD0",
                "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Passenger_Platform_Roof_Big_Window_01 (2)/Passenger_Platform_Roof_Big_Window_01_SHADOW_LOD0"
            },
            // Shader stand-ins (mirrors tools/maps/railwaystation.json shader_fallback_names, this order). The three rows feed the allowed-name lists; the switch
            // MaterialFixes/RailwayStationShaderStandins (the seventh FallbacksActive argument) governs whether they are applied.
            ShaderFallbackNames: new[] { "Cloth/ClothShader", "Cloth/ClothShader_backface", "p0/Reflective/Bumped Specular SMap Baked" },
            // Native advancing server time (decision of release 1.0.0): the WeatherRig supplies the sun.
            UsesServerTime: true,
            // PLAN-RAILWAYSTATION item 7: one exit per team pocket (rule R3), mirrors tools/maps/railwaystation.exits.json (file order: west, east).
            Exits: new[]
            {
                new ArenaExitDescriptor("Skybridge West Gate", -57.0f, 0.55f, -2.5f),
                new ArenaExitDescriptor("Skybridge East Gate", 78.5f, -0.53f, -10.5f),
            },
            // The four sliding gates: two leaves each, a straight slide of 0.993 m in 2.0 s (linear, DotAnimator). Decoded by tools/extract/extract_door_poses.py
            // (Arena 0.6.2.0.48473). Mirrors tools/maps/railwaystation.doors.json (DoorPoseSidecarTests).
            DoorPoses: new[]
            {
                new ArenaDoorPose("DOORS/Sliding_Doors (1)", "Sliding_Door_05_Left", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.993f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("DOORS/Sliding_Doors (1)", "Sliding_Door_05_Right", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.993f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("DOORS/Sliding_Doors (2)", "Sliding_Door_05_Left", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.993f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("DOORS/Sliding_Doors (2)", "Sliding_Door_05_Right", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.993f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("DOORS/Sliding_Doors (3)", "Sliding_Door_05_Left", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.993f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("DOORS/Sliding_Doors (3)", "Sliding_Door_05_Right", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.993f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("DOORS/Sliding_Doors (4)", "Sliding_Door_05_Left", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, -0.993f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("DOORS/Sliding_Doors (4)", "Sliding_Door_05_Right", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.0f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.993f, 0.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, null),
            },
            // Score monitors (PLAN-RAILWAYSTATION item 9, tools/maps/railwaystation.monitors.json, docs/progress/score-monitors.md): the 15 TV props of Arena_Train_TeamFight_DesignStuff,
            // all active in the scene: seven alive boards, one score board, seven timers.
            ScoreMonitors: new[]
            {
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (3)", new[] { 3.5862f, 11.52f, -8.5193f }, 1, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (5)", new[] { 14.8482f, 9.2493f, 6.2307f }, 0, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (6)", new[] { 8.6662f, 11.52f, -8.5193f }, 0, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (7)", new[] { 13.7062f, 11.52f, -8.5193f }, 2, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (8)", new[] { 26.7322f, 8.4343f, 4.5472f }, 2, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (11)", new[] { -11.0128f, 5.1691f, 6.8092f }, 0, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (12)", new[] { 46.9092f, 5.2311f, 6.8142f }, 2, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (13)", new[] { -7.6758f, 5.2923f, 20.0022f }, 0, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (14)", new[] { 15.1382f, 5.2873f, 19.9992f }, 2, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (15)", new[] { 16.3392f, 5.2873f, 19.9992f }, 2, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (16)", new[] { 51.1242f, 5.5247f, 19.8647f }, 0, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (21)", new[] { 57.9362f, 11.2829f, 28.6852f }, 0, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (22)", new[] { 32.8662f, 9.6626f, -5.2198f }, 2, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (24)", new[] { -14.3338f, 9.6627f, 2.1282f }, 2, true),
                new ArenaScoreMonitor("Arena_Train_TeamFight_DesignStuff", "TV/Arena_Home_theater (25)", new[] { -14.3338f, 9.6596f, -5.2208f }, 0, true),
            });

        // Source scene selection: tools/extract/plans/yard.json. Identity is permanent.
        // PLAN-YARD item 10 part 2 (2026-11-21): the sidecars are tools/maps/yard.json, yard.exits.json, yard.doors.json, yard.monitors.json and yard.borders.json,
        // mirrored number for number (YardMapTests, validate_map_descriptors.py). Yard joined ArenaMapRegistry.All with PLAN-YARD item 15 (2026-11-21): registered, bundles and key still to come (items 16 and 17).
        public static readonly ArenaMapDescriptor Yard = new(
            Key: "arena_yard",
            HasAreaLights: true, // exported area lights (tools/extract/extract_arealights.py); see NativeAreaLights
            IdField: "187d5cbc21744c97e8348e76",
            PresetBundleKey: "maps/arena_yard_preset.bundle",
            PresetAssetName: "arena_yard.scenespreset.asset",
            ScenesBundleKey: "arena_yard/arena_yard_scenes.bundle",
            NavMeshBundleKey: "arena_yard/arena_yard_navmesh.bundle",
            ScriptsSceneName: "Arena_Yard_Scripts",
            AllSceneNames: new[] { "Arena_Yard_Scripts", "Arena_Yard", "Arena_Yard_Grass", "Arena_Yard_DesignStuff", "Arena_Yard_TeamFight", "Arena_Yard_TeamFight_DesignStuff", "Arena_Yard_Light" },
            // Arena's grass of this map (the placement file and the shared art, packed into bundles/arena_yard_grass.bundle); mirrors tools/maps/<stem>.json has_native_grass.
            HasNativeGrass: true,
            InfiltrationName: "ArenaYard",
            LocaleName: "Arena: Block",
            LocaleDescription: "The Block from EFT Arena: the yard between the apartment houses of a city block, with a fortified playground tower, parked vans and wrecked cars, turned into a death-fighting arena. A small sealed team pocket sits at each end, one behind a swing gate and one behind a rising facade gondola, with the open yard between them.",
            IconX: 691,
            IconY: 857, // displayed 58 units north of the measured 799 (it covered THE LAB; markers.json "display"; host-checked on GPU-2 on 2026-11-21: toggle [807,102 218x32], the Lab free)
            DbBaseJsonPath: "arena_yard/base.json",
            // Bake inputs (PLAN-YARD item 10 part 1, docs/progress/yard-release.md, 2026-11-21; tools/tests/test_yard_bake_inputs.py pins the numbers). The two gates of
            // Arena_Yard_TeamFight_DesignStuff's DOORS are unit-level barriers, the paths the rows of tools/maps/yard.doors.json name: the swing gate of the north pocket
            // (two leaves; its two standing posts stay and leave a 4.15 m doorway) and the rising gondola of the south pocket (the plate's collider is dropped; the gap
            // between the jambs stays). Both are start gates: a mode plugin's hold keeps them closed, nothing stays closed after the release (HeldGates empty).
            // Mirrors tools/maps/yard.json opened_barriers/start_gates.
            OpenedBarriers: new[] { "DOORS/Metal_gate_1", "DOORS/Construction_Cradle_02" },
            StartGates: new[] { "DOORS/Metal_gate_1", "DOORS/Construction_Cradle_02" },
            // x -67..21 is Arena's own surface volume (x -66.4..20.8) rounded outward; z -1 drops the south band (the long wall of the Respawn building closes it, the
            // cradle gap is the only opening; 2,085 m2 of walled-off ring at z -1) and z 162 is Arena's volume end; y 4..14: the yard decks reach 10.65, Arena's highest
            // main-component surface 10.70, and nothing walkable above y 14 joins the yard. Arena's own mask 9/11/13/18/30 plus 29 for the 11 kept TeamFight cubes plus
            // layer 0 for the excavator beside the cradle gap (EFT's physics matrix has Player x Default colliding; the fall-back without it is 9/11/13/18/29/30).
            BakeBounds: new[] { -67.0f, 21.0f, 4.0f, 14.0f, -1.0f, 162.0f },
            NavMeshBakeLayers: new[] { 0, 9, 11, 13, 18, 29, 30 },
            // The 11 TeamFight_LevelBorders cubes and the 3 closing walls under the DOORS stay scene objects (otherwise MapBorderRepairs disables them at raid start);
            // the other 104 cubes of Arena's Scripts scene are raised as invisible LevelBorder-layer walls from LevelBorderBoxes below.
            KeepLevelBorders: true,
            // Puddle footsteps: the rain-driven puddle decal material of the other maps (0877f2335044042e). Mirrors tools/maps/yard.json puddle_water_material_names.
            PuddleWaterMaterialNames: new[] { "0877f2335044042e" },
            // Distant sun shadows (PLAN-YARD item 21, offline half; docs/progress/lighting-followup.md, 2026-11-21; mirrors tools/maps/yard.json distant_shadow_caster_paths).
            // Arena's visual meshes of the yard's buildings cast Off; the building shadows are ShadowsOnly SHADOW_LOD0 proxies that no LODGroup references, so EFT's
            // DistantShadow never draws them and every building shadow on the yard floor and the facades ends at the cascade distance. The 15 rows were chosen with
            // tools/validate/distant_shadow_census.py on the package yard-native-v2 (census model, measured on the package, NOT host-verified; the host A/B is pending):
            // the six building hulls (Benya house, Mansion 05, Panel Devastated, Respawn Outdoor, factory brick 03, Mansion 02) remove 88 percent of the sun leak that
            // lands in the play volume or on facades (the proposal's landing-filtered metric, 11 hours), the stencil boxes, three more hulls and the five garage and boiler hulls bring it to 98 percent (the tool's unfiltered residual is 1.5 percent of its baseline, mostly impostor hulls). Arena's one-sided
            // material is enough (closed outward shells, DistantShadowTwoSided stays false). Left out on purpose: the 307 x 278 m courtyard plane (it is coplanar with the
            // visual floor, within 1 mm over 95 percent of its area; 99.6 percent of its uncovered sun lands on nothing, and a coplanar occluder risks acne), the moving gondola parts (DistantShadow freezes a draw
            // transform at list build), the impostor and indoor hulls (duplicates of a listed hull), parts under a LODGroup (the client never nests) and every prop under 3 m.
            DistantShadowCasterPaths: new[]
            {
                "SBG_Arena_Yard/SOO_LOD0/Yard_Building_03/Benya_House_01_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Mansion_05/Mansion_05_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Primorskiy_43 (2) Group/Building_Panel_Devastated_01/Building_Panel_Devastated_01_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Respawn_Outdoor/Respawn_Outdoor_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Building_factory_brick_03/Building_factory_brick_03_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Mansion_02/Mansion_02_SHADOW_LOD0",
                "STENCILS/Yard_STENCIL",
                "SBG_Arena_Yard/SOO_LOD0/Building_factory_brick_02/Building_factory_brick_02_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Primorskiy_43 (2) Group/Garage_array_02_outdoor/Garage_array_02_outdoor_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Mansion_01/Mansion_01_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Mansion_04/Mansion_04_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Primorskiy_43 (2) Group/Garage_array_04_outdoor/Garage_array_04_outdoor_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Garage_array_03/Garage_array_03_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Garage_array_05/Garage_array_05_SHADOW_LOD0",
                "SBG_Arena_Yard/SOO_LOD0/Boiler_room_brick/Boiler_room_brick_SHADOW_LOD0"
            },
            // Native advancing server time (user, 2026-11-20): no Directional light exists in the imported scenes, the WeatherRig supplies it.
            UsesServerTime: true,
            // PLAN-YARD item 8 (docs/progress/yard-release.md): one exit per team pocket (rule R3), mirrors tools/maps/yard.exits.json. South: the raised platform of the
            // sealed room behind the rising gondola; North: the east end of the north pocket. The names say "Block" after the map's player-facing name.
            Exits: new[]
            {
                new ArenaExitDescriptor("Block South Gate", -20.75f, 7.48f, 11.25f),
                new ArenaExitDescriptor("Block North Gate", -3.25f, 6.15f, 150.5f),
            },
            // Shader stand-ins (PLAN-YARD item 13; mirrors tools/maps/yard.json shader_fallback_names, this order): the four of Chop Shop plus the two tree shaders that
            // exist in no EFT file (Nature/SpeedTree and the impostor crossfade; two trees, both inferred stand-ins). Switch: MaterialFixes/YardShaderStandins (bound at item 15).
            ShaderFallbackNames: new[]
            {
                "Custom/Billboard_FogSheet_Simple",
                "Cloth/ClothShader",
                "Cloth/ClothShader_backface",
                "p0/Reflective/Bumped Specular SMap Baked",
                "Nature/SpeedTree",
                "Impostors/Examples/StandardCrossfade",
            },
            // Arena animates the north gate's two leaves (a 90 degree turn about local z, 1.7 s linear) and the south pocket's gondola (a 2.446 m rise with DOTween's
            // OutBack, 8 s) with DotAnimators. Decoded by tools/extract/extract_door_poses.py (Arena 0.6.2.0.48473). Mirrors tools/maps/yard.doors.json (DoorPoseSidecarTests).
            DoorPoses: new[]
            {
                new ArenaDoorPose("DOORS/Construction_Cradle_02", "Construction_Cradle_02_A", "", "DotAnimator", 8.0f,
                    new[] { 0.0f, 0.0f, 0.15f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.0f, 2.596f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "outBack", null, null),
                new ArenaDoorPose("DOORS/Metal_gate_1", "gate_door_1", "", "DotAnimator", 1.7f,
                    new[] { 1.89f, 0.0f, 1.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 1.89f, 0.0f, 1.0f }, new[] { 0.0f, 0.0f, 90.0f },
                    "dotanimator", "linear", null, null),
                new ArenaDoorPose("DOORS/Metal_gate_1", "gate_door_2", "", "DotAnimator", 1.7f,
                    new[] { -1.89f, 0.0f, 1.0f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { -1.89f, 0.0f, 1.0f }, new[] { 0.0f, 0.0f, -90.0f },
                    "dotanimator", "linear", null, null),
            },
            // Score monitors (PLAN-YARD item 9, tools/maps/yard.monitors.json, docs/progress/score-monitors.md): the 8 TV props of Arena_Yard_TeamFight_DesignStuff, all
            // active in the scene: five timers and three alive boards, no score board.
            ScoreMonitors: new[]
            {
                new ArenaScoreMonitor("Arena_Yard_TeamFight_DesignStuff", "TV/Arena_Home_theater (3)", new[] { -1.3004f, 17.6102f, 72.5792f }, 0, true),
                new ArenaScoreMonitor("Arena_Yard_TeamFight_DesignStuff", "TV/Arena_Home_theater (5)", new[] { -1.3004f, 17.6102f, 81.3602f }, 2, true),
                new ArenaScoreMonitor("Arena_Yard_TeamFight_DesignStuff", "TV/Arena_Home_theater (6)", new[] { -37.525f, 12.4117f, 84.6822f }, 2, true),
                new ArenaScoreMonitor("Arena_Yard_TeamFight_DesignStuff", "TV/Arena_Home_theater (7)", new[] { -17.3668f, 13.3711f, 128.4082f }, 0, true),
                new ArenaScoreMonitor("Arena_Yard_TeamFight_DesignStuff", "TV/Arena_Home_theater (9)", new[] { -20.9698f, 17.3294f, 16.9741f }, 0, true),
                new ArenaScoreMonitor("Arena_Yard_TeamFight_DesignStuff", "TV/Arena_Home_theater (10)", new[] { -70.9319f, 15.5565f, 71.4692f }, 2, true),
                new ArenaScoreMonitor("Arena_Yard_TeamFight_DesignStuff", "TV/Arena_Home_theater (11)", new[] { -66.7743f, 15.5375f, 51.9587f }, 0, true),
                new ArenaScoreMonitor("Arena_Yard_TeamFight_DesignStuff", "TV/Arena_Home_theater (14)", new[] { -37.5247f, 12.4055f, 90.7957f }, 0, true),
            },
            // Oriented invisible walls (LevelBorderBoxRepairs, PLAN-YARD item 10 part 2): Arena's 104 layer-29 cubes of the excluded Scripts scene (Arena_Yard_LevelBorders), from
            // tools/maps/yard.borders.json via `python tools/extract/extract_level_borders.py --from-sidecar tools/maps/yard.borders.json --csharp`; they bound what a player can
            // climb or vault over fences and roofs (in the model of the decided bake they take 4.8 m2 of the yard at its edges and cut nothing off, so bots need no carver and the bake no source).
            LevelBorderBoxes: new[]
            {
                new ArenaBorderBox(-71.4257f, 18.0591f, 71.3217f, 0.1515f, 4.5352f, 32.9876f, 0.0f, 0.0f, 0.0f, 1.0f),
                new ArenaBorderBox(-71.3237f, 11.4014f, 71.5175f, 0.7253f, 4.5352f, 11.7769f, 0.0f, 0.0f, 0.0f, 1.0f),
                new ArenaBorderBox(-54.6077f, 12.9618f, 75.3964f, 0.583f, 3.4902f, 4.0315f, 0.0f, 0.0f, 0.025267f, 0.999681f),
                new ArenaBorderBox(-41.2237f, 9.3825f, 34.5474f, 0.303f, 6.524f, 10.2446f, 0.0f, 0.893436f, 0.0f, 0.449191f),
                new ArenaBorderBox(-20.8981f, 10.9793f, 5.7391f, 2.1279f, 3.4295f, 6.1405f, 0.0f, 0.70822f, 0.0f, 0.705992f),
                new ArenaBorderBox(-11.8722f, 8.7377f, 0.8758f, 2.1279f, 3.9843f, 11.2272f, 0.0f, 0.70822f, 0.0f, 0.705992f),
                new ArenaBorderBox(6.9743f, 8.4893f, 66.1654f, 3.571f, 4.651f, 1.0f, 0.0f, 0.670814f, 0.0f, 0.741626f),
                new ArenaBorderBox(7.2662f, 8.4893f, 63.3188f, 2.1796f, 4.651f, 1.0f, 0.0f, 0.67531f, 0.0f, 0.737534f),
                new ArenaBorderBox(7.7796f, 8.4893f, 60.5451f, 3.5657f, 4.651f, 1.0f, 0.0f, 0.630371f, 0.0f, 0.776294f),
                new ArenaBorderBox(9.1475f, 8.4893f, 55.7338f, 6.5072f, 4.651f, 1.0f, 0.0f, 0.58498f, 0.0f, 0.811047f),
                new ArenaBorderBox(9.0603f, 8.4893f, 42.6514f, 2.8646f, 4.651f, 1.0f, 0.0f, 0.88157f, 0.0f, 0.472053f),
                new ArenaBorderBox(7.7303f, 8.4893f, 40.7424f, 2.8646f, 4.651f, 1.0f, 0.0f, 0.900992f, 0.0f, 0.433837f),
                new ArenaBorderBox(6.2941f, 8.4893f, 38.6254f, 2.3805f, 4.651f, 1.0f, 0.0f, 0.857428f, 0.0f, 0.514603f),
                new ArenaBorderBox(-52.5273f, 9.8676f, 76.1312f, 3.2237f, 0.3372f, 0.2236f, 0.0f, 0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(7.4206f, 8.4893f, 87.872f, 3.5959f, 4.651f, 1.0f, 0.0f, 0.676993f, 0.0f, 0.735989f),
                new ArenaBorderBox(7.0093f, 8.4893f, 91.5153f, 3.7069f, 4.651f, 1.0f, 0.0f, 0.654174f, 0.0f, 0.756344f),
                new ArenaBorderBox(6.1207f, 8.4893f, 94.5715f, 2.4714f, 4.651f, 1.0f, 0.0f, 0.505819f, 0.0f, 0.862639f),
                new ArenaBorderBox(5.3293f, 8.4893f, 96.2714f, 1.3846f, 4.651f, 1.0f, 0.0f, 0.589766f, 0.0f, 0.807574f),
                new ArenaBorderBox(5.0009f, 8.4893f, 97.9842f, 2.6251f, 4.651f, 1.0f, 0.0f, 0.658466f, 0.0f, 0.752611f),
                new ArenaBorderBox(-32.9192f, 8.6315f, 102.9743f, 4.463f, 5.1678f, 0.2703f, 0.0f, 0.879563f, 0.0f, 0.475782f),
                new ArenaBorderBox(-35.9938f, 8.6315f, 100.6203f, 3.9342f, 5.1678f, 0.6893f, 0.0f, 0.986359f, 0.0f, 0.164607f),
                new ArenaBorderBox(-31.5067f, 8.6315f, 106.4124f, 1.7663f, 5.1678f, 0.6893f, 0.0f, -0.829609f, 0.0f, 0.558345f),
                new ArenaBorderBox(-31.5857f, 8.6315f, 105.2594f, 1.4262f, 5.1678f, 0.6893f, 0.0f, -0.497291f, 0.0f, 0.867584f),
                new ArenaBorderBox(-32.1598f, 8.6315f, 107.6229f, 2.1492f, 5.1678f, 0.6893f, 0.0f, 0.902299f, 0.0f, -0.431111f),
                new ArenaBorderBox(-54.7937f, 12.9743f, 77.7364f, 0.583f, 3.4902f, 0.8316f, 0.0f, -0.130526f, 0.0f, 0.991445f),
                new ArenaBorderBox(-33.8185f, 8.6315f, 108.4703f, 2.1791f, 5.1678f, 0.6893f, 0.0f, 0.996932f, 0.0f, -0.078277f),
                new ArenaBorderBox(-37.3531f, 8.6315f, 108.2942f, 5.0333f, 5.1678f, 0.6893f, 0.0f, 0.997598f, 0.0f, 0.069274f),
                new ArenaBorderBox(-40.2877f, 8.6315f, 107.7594f, 1.1951f, 5.1678f, 0.6893f, 0.0f, 0.980788f, 0.0f, 0.195075f),
                new ArenaBorderBox(-20.8137f, 11.4839f, 36.3436f, 6.3421f, 7.3493f, 6.3489f, 0.0f, 0.385408f, 0.0f, 0.922746f),
                new ArenaBorderBox(-16.6123f, 8.3928f, 5.679f, 0.5585f, 2.0681f, 2.0603f, 0.0f, 0.568524f, 0.0f, 0.822667f),
                new ArenaBorderBox(-13.8573f, 8.816f, 2.0847f, 0.6311f, 2.9146f, 2.4404f, 0.0f, -0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(-49.6457f, 11.5165f, 81.3857f, 0.7658f, 2.9146f, 2.4404f, 0.0f, -0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(-21.5181f, 6.5462f, 91.6905f, 0.1554f, 2.9184f, 1.015f, 0.0f, -0.000002f, 0.0f, 1.0f),
                new ArenaBorderBox(-21.2847f, 6.5462f, 90.8574f, 0.1554f, 2.9184f, 1.015f, 0.0f, -0.25882f, 0.0f, 0.965925f),
                new ArenaBorderBox(-64.4067f, 7.4155f, 95.9374f, 0.583f, 3.4902f, 4.4463f, 0.0f, 0.382683f, 0.0f, 0.92388f),
                new ArenaBorderBox(-42.9776f, 10.0053f, 115.5346f, 0.2859f, 8.6697f, 8.2124f, 0.0f, 0.450375f, 0.0f, 0.89284f),
                new ArenaBorderBox(-46.8667f, 10.0053f, 112.7964f, 0.2859f, 8.6697f, 1.3635f, 0.0f, 0.520814f, 0.0f, 0.85367f),
                new ArenaBorderBox(-37.5341f, 11.5725f, 117.3164f, 5.0503f, 5.3548f, 0.2634f, 0.0f, 0.0f, 0.0f, 1.0f),
                new ArenaBorderBox(-29.6064f, 11.8038f, 117.3164f, 10.8051f, 4.8921f, 0.2634f, 0.0f, 0.0f, 0.0f, 1.0f),
                new ArenaBorderBox(-24.3355f, 11.8038f, 119.3384f, 3.7891f, 4.8921f, 0.2634f, 0.0f, 0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(-19.2845f, 11.5737f, 121.3664f, 9.8393f, 5.3523f, 0.2634f, 0.0f, 1.0f, 0.0f, 0.0f),
                new ArenaBorderBox(-14.4967f, 11.5737f, 124.3854f, 5.7763f, 5.3523f, 0.2634f, 0.0f, 0.707107f, 0.0f, 0.707106f),
                new ArenaBorderBox(-20.7149f, 10.1545f, 119.7304f, 4.4868f, 8.129f, 0.2634f, 0.0f, 0.94516f, 0.0f, 0.326607f),
                new ArenaBorderBox(-19.0005f, 10.1545f, 121.1451f, 0.2642f, 8.129f, 0.2634f, 0.0f, -0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(-23.4851f, 10.1545f, 118.0064f, 2.2089f, 8.129f, 0.2634f, 0.0f, -0.165827f, 0.0f, 0.986155f),
                new ArenaBorderBox(-65.7206f, 6.6544f, 77.5739f, 1.6916f, 2.7729f, 2.4044f, 0.0f, 0.711309f, 0.0f, 0.70288f),
                new ArenaBorderBox(-38.7534f, 11.4365f, 103.9922f, 9.1707f, 5.4307f, 0.2634f, 0.0f, -0.845884f, 0.0f, 0.533368f),
                new ArenaBorderBox(-42.7407f, 11.5652f, 107.1094f, 4.7737f, 5.4355f, 0.5799f, 0.0f, -0.246674f, 0.0f, 0.969099f),
                new ArenaBorderBox(-36.9299f, 11.5463f, 96.8204f, 6.3287f, 5.3453f, 0.4438f, 0.0f, 0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(-36.9297f, 12.8705f, 87.6224f, 12.0763f, 2.6976f, 0.4438f, 0.0f, 0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(-39.7924f, 12.8705f, 81.8064f, 5.2818f, 2.6976f, 0.4438f, 0.0f, 0.0f, 0.0f, 1.0f),
                new ArenaBorderBox(-11.7952f, 13.2835f, 100.0994f, 6.1089f, 4.007f, 1.069f, 0.0f, 0.0f, 0.0f, 1.0f),
                new ArenaBorderBox(-14.5807f, 12.7675f, 105.3704f, 9.8372f, 4.9875f, 0.4438f, 0.0f, 0.707107f, 0.0f, 0.707106f),
                new ArenaBorderBox(-11.8197f, 13.2541f, 110.7064f, 6.1089f, 4.007f, 1.069f, 0.0f, 0.0f, 0.0f, 1.0f),
                new ArenaBorderBox(0.0513f, 7.7201f, 148.8306f, 4.6872f, 3.2466f, 0.4438f, 0.0f, 0.707107f, 0.0f, 0.707106f),
                new ArenaBorderBox(-52.5155f, 11.3775f, 89.0184f, 22.7032f, 3.4902f, 0.1627f, 0.0f, 0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(-52.5157f, 11.3775f, 59.4194f, 30.3042f, 3.4902f, 0.1627f, 0.0f, 0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(4.9723f, 9.9255f, 36.6694f, 2.4328f, 7.4719f, 0.4438f, 0.0f, 0.825485f, 0.0f, 0.564424f),
                new ArenaBorderBox(1.3794f, 9.9255f, 35.229f, 6.0436f, 7.4719f, 0.4438f, 0.0f, -0.025889f, 0.0f, 0.999665f),
                new ArenaBorderBox(-2.6218f, 9.9255f, 33.778f, 3.5388f, 7.4719f, 0.4438f, 0.0f, -0.427506f, 0.0f, 0.904013f),
                new ArenaBorderBox(-4.5447f, 9.9255f, 31.1576f, 3.0006f, 7.4719f, 0.4438f, 0.0f, -0.486051f, 0.0f, 0.87393f),
                new ArenaBorderBox(-5.6157f, 9.9255f, 29.0634f, 1.7324f, 7.4719f, 0.4438f, 0.0f, -0.498116f, 0.0f, 0.86711f),
                new ArenaBorderBox(-7.3927f, 9.9255f, 25.6607f, 5.9744f, 7.4719f, 0.4438f, 0.0f, -0.512459f, 0.0f, 0.858712f),
                new ArenaBorderBox(1.7253f, 9.9255f, 35.4764f, 5.3268f, 7.4719f, 0.4438f, 0.0f, -0.025889f, 0.0f, 0.999665f),
                new ArenaBorderBox(3.3825f, 10.2135f, 35.9664f, 0.1225f, 2.9193f, 0.4738f, 0.0f, -0.025889f, 0.0f, 0.999665f),
                new ArenaBorderBox(-52.5273f, 8.2665f, 76.8437f, 1.3683f, 3.4902f, 0.2236f, 0.0f, 0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(-15.0507f, 9.9255f, 19.5084f, 0.9186f, 7.4719f, 0.4438f, 0.0f, -0.525519f, 0.0f, 0.850782f),
                new ArenaBorderBox(-15.5079f, 9.9255f, 18.6578f, 1.4797f, 7.4719f, 0.4438f, 0.0f, -0.549385f, 0.0f, 0.835569f),
                new ArenaBorderBox(-16.4827f, 9.9255f, 17.0716f, 2.23f, 7.4719f, 0.4438f, 0.0f, -0.536784f, 0.0f, 0.84372f),
                new ArenaBorderBox(-27.0289f, 9.9255f, 17.618f, 1.5232f, 7.4719f, 0.4438f, 0.0f, 0.389468f, 0.0f, 0.92104f),
                new ArenaBorderBox(-26.3228f, 9.9255f, 16.6275f, 1.1624f, 7.4719f, 0.4438f, 0.0f, 0.57743f, 0.0f, 0.81644f),
                new ArenaBorderBox(-29.1493f, 9.9255f, 18.9582f, 3.6099f, 7.4719f, 0.4438f, 0.0f, 0.220669f, 0.0f, 0.975349f),
                new ArenaBorderBox(-32.4717f, 9.9255f, 20.4094f, 3.6099f, 7.4719f, 0.4438f, 0.0f, 0.200291f, 0.0f, 0.979737f),
                new ArenaBorderBox(-35.8657f, 9.9255f, 21.7544f, 3.6099f, 7.4719f, 0.4438f, 0.0f, 0.189249f, 0.0f, 0.981929f),
                new ArenaBorderBox(-38.8494f, 9.9255f, 23.2576f, 3.0414f, 7.4719f, 0.4438f, 0.0f, 0.258226f, 0.0f, 0.966084f),
                new ArenaBorderBox(-53.9503f, 12.9555f, 65.9394f, 14.8832f, 3.4902f, 2.1189f, 0.0f, 0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(-41.2877f, 9.9255f, 25.1024f, 3.1612f, 7.4719f, 0.4438f, 0.0f, 0.374859f, 0.0f, 0.927082f),
                new ArenaBorderBox(-44.9137f, 9.9255f, 28.7214f, 7.0836f, 7.4719f, 0.4438f, 0.0f, 0.390994f, 0.0f, 0.920393f),
                new ArenaBorderBox(-2.7447f, 9.7955f, 51.3564f, 5.0679f, 7.4719f, 2.627f, 0.0f, -0.004363f, 0.0f, 0.99999f),
                new ArenaBorderBox(-5.1014f, 9.7955f, 48.7726f, 0.159f, 7.4719f, 2.5955f, 0.0f, -0.026257f, 0.0f, 0.999655f),
                new ArenaBorderBox(-5.1857f, 9.7955f, 46.3294f, 0.1776f, 7.4719f, 2.4955f, 0.0f, 0.057644f, 0.0f, 0.998337f),
                new ArenaBorderBox(-3.9927f, 9.7955f, 45.1344f, 0.1776f, 7.4719f, 2.4955f, 0.0f, 0.705336f, 0.0f, 0.708873f),
                new ArenaBorderBox(-1.7331f, 9.7955f, 45.0576f, 0.1776f, 7.4719f, 2.0115f, 0.0f, 0.731773f, 0.0f, 0.681549f),
                new ArenaBorderBox(2.4095f, 9.7955f, 48.0801f, 0.1776f, 7.4719f, 8.2708f, 0.0f, 0.999496f, 0.0f, 0.031732f),
                new ArenaBorderBox(0.9693f, 9.7955f, 52.2954f, 0.1776f, 7.4719f, 2.4955f, 0.0f, -0.709204f, 0.0f, 0.705003f),
                new ArenaBorderBox(1.4964f, 9.7955f, 43.9261f, 0.1776f, 7.4719f, 2.2307f, 0.0f, 0.681051f, 0.0f, 0.732236f),
                new ArenaBorderBox(-53.9503f, 12.9555f, 81.7899f, 5.3931f, 3.4902f, 2.1189f, 0.0f, 0.707107f, 0.0f, 0.707107f),
                new ArenaBorderBox(-0.1687f, 9.7955f, 44.4384f, 0.1776f, 7.4719f, 1.683f, 0.0f, 0.920148f, 0.0f, 0.391572f),
                new ArenaBorderBox(-18.3967f, 12.4306f, 65.0534f, 2.4464f, 7.4719f, 7.8743f, 0.0f, 1.0f, 0.0f, 0.000872f),
                new ArenaBorderBox(-15.9502f, 12.4306f, 64.9664f, 2.4464f, 7.4719f, 7.6919f, 0.0f, 1.0f, 0.0f, 0.000872f),
                new ArenaBorderBox(-12.371f, 12.4306f, 64.8964f, 4.8058f, 7.4719f, 7.8354f, 0.0f, 1.0f, 0.0f, 0.000872f),
                new ArenaBorderBox(-15.0557f, 13.5453f, 75.5744f, 9.3894f, 7.4719f, 9.259f, 0.0f, 1.0f, 0.0f, 0.000872f),
                new ArenaBorderBox(-40.1267f, 13.1528f, 62.6084f, 4.6982f, 7.4719f, 6.2673f, 0.0f, 1.0f, 0.0f, 0.000872f),
                new ArenaBorderBox(-53.601f, 8.0425f, 80.9382f, 2.4126f, 1.0f, 6.9832f, 0.0f, 0.0f, 0.0f, 1.0f),
                new ArenaBorderBox(-53.9507f, 12.9715f, 78.9264f, 0.583f, 3.4902f, 2.1189f, -0.092296f, 0.701057f, -0.092296f, 0.701057f),
                new ArenaBorderBox(-41.4074f, 9.3825f, 43.0719f, 0.303f, 6.524f, 2.7792f, 0.0f, -0.50701f, 0.0f, 0.86194f),
                new ArenaBorderBox(-39.3227f, 9.3825f, 41.4254f, 0.303f, 6.524f, 2.6999f, 0.0f, -0.360832f, 0.0f, 0.932631f),
                new ArenaBorderBox(-37.5497f, 9.3825f, 39.3694f, 0.303f, 6.524f, 2.6999f, 0.0f, -0.314849f, 0.0f, 0.949142f),
                new ArenaBorderBox(-36.1517f, 9.3825f, 37.1054f, 0.303f, 6.524f, 2.6999f, 0.0f, -0.222282f, 0.0f, 0.974982f),
                new ArenaBorderBox(-35.5625f, 9.3825f, 34.4591f, 0.303f, 6.524f, 2.8924f, 0.0f, -0.006156f, 0.0f, 0.999981f),
                new ArenaBorderBox(-33.9774f, 9.3825f, 32.3752f, 0.303f, 6.524f, 3.2007f, 0.0f, -0.569233f, 0.0f, 0.822176f),
                new ArenaBorderBox(-32.8372f, 9.3825f, 31.0647f, 0.303f, 6.524f, 1.9194f, 0.0f, 0.178858f, 0.0f, 0.983875f),
                new ArenaBorderBox(-34.2819f, 9.3825f, 30.6693f, 0.303f, 6.524f, 2.2544f, 0.0f, 0.814844f, 0.0f, 0.57968f),
                new ArenaBorderBox(-35.8683f, 9.3825f, 31.134f, 0.303f, 6.524f, 2.7326f, 0.0f, 0.791368f, 0.0f, 0.61134f),
            });

        // Source scene selection: tools/extract/plans/iceberg.json. Identity is permanent.
        public static readonly ArenaMapDescriptor Iceberg = new(
            Key: "arena_iceberg",
            HasAreaLights: true, // exported area lights (tools/extract/extract_arealights.py); see NativeAreaLights
            IdField: "2e2d6dadf4ebb29e53a69aae",
            PresetBundleKey: "maps/arena_iceberg_preset.bundle",
            PresetAssetName: "arena_iceberg.scenespreset.asset",
            ScenesBundleKey: "arena_iceberg/arena_iceberg_scenes.bundle",
            NavMeshBundleKey: "arena_iceberg/arena_iceberg_navmesh.bundle",
            ScriptsSceneName: "Arena_Iceberg_Scripts",
            AllSceneNames: new[] { "Arena_Iceberg_Scripts", "Arena_Sanatorium", "Arena_Sanatorium_Grass", "Arena_Sanatorium_Light", "Arena_Sanatorium_DesignStuff", "Arena_Sanatorium_CheckPoint", "Arena_Sanatorium_CheckPoint_DesignStuff" },
            // Arena's grass of this map (the placement file and the shared art, packed into bundles/arena_iceberg_grass.bundle); mirrors tools/maps/<stem>.json has_native_grass.
            HasNativeGrass: true,
            InfiltrationName: "ArenaIceberg",
            LocaleName: "Arena: Iceberg",
            LocaleDescription: "The Iceberg resort hotel from EFT Arena: a multi-storey hotel with a rotunda on a rocky canyon, with its lobby, atrium, pool hall and cafe inside and a street area around it. The CheckPoint layout is used: two team pockets behind sliding gates at the east and west ends, and three capture points, A, B and C, between them.",
            // Displayed east of Arena's measured 110 (tools/maps/selection/markers.json "display"): ArenaMode's mode panel hid the marker.
            IconX: 215,
            IconY: 608,
            DbBaseJsonPath: "arena_iceberg/base.json",
            // PLAN-ICEBERG item 7/12 (docs/progress/iceberg-release.md, 2026-10-30; positions moved 2026-11-12). Exits mirror tools/maps/iceberg.exits.json (IcebergMapTests):
            // since 2026-11-12 (lead rule R3, user request) one exit per team pocket, the box INSIDE its pocket's spawn-bound footprint (East: the Bear pocket behind
            // GATES_A, upper west part of the ramp; West: the Usec pocket behind GATES_B), so that the green signal flare marks the team's spawn area in ArenaMode's team
            // modes. Every Player row keeps 2.5 m to the box edge. In a plain raid a player now spawns a few metres from an 8 s exit and a team held by the developer gate
            // hold can reach its exit. Host-checked on GPU-2 2026-11-12 (docs/progress/spawn-rows-and-pocket-exits.md). (2026-10-30: one gate outside each pocket, 72.0/-94.0 and -30.5/-85.0.)
            Exits: new[]
            {
                new ArenaExitDescriptor("Iceberg East Gate", 90.88f, 1.67f, -86.34f),
                new ArenaExitDescriptor("Iceberg West Gate", -38.79f, 3.2f, -85.6f),
            },
            // The five sliding respawn gates (two at x 82.4 for the Bear pocket, three at x -36.0 for the Usec pocket) and the rotating
            // Sanatorium_CheckPoint_Gate of Arena_Sanatorium_CheckPoint_DesignStuff's DOORS: one barrier per GATE, not per group, because
            // tools/maps/iceberg.doors.json (the DotAnimator rows) names the gates and a row matches a barrier by the exact string; the
            // sliding gates of a group share one name and are told apart by the rows' 'at'. The moved parts are the leaves
            // sanatorium_resp_gate_A and _B (and the motor gate's root); the rails (sanatorium_resp_gate_COLLIDER) and the top leaf _C stay
            // standing and cannot close the doorway (docs/progress/iceberg-release.md, integration section). Every gate is a start gate: a
            // mode plugin's hold keeps all of them closed; nothing stays closed after the release (HeldGates empty). Mirrors
            // tools/maps/iceberg.json opened_barriers/start_gates.
            OpenedBarriers: new[] { "DOORS/GATES_A/sanatorium_resp_gate", "DOORS/GATES_B/sanatorium_resp_gate", "DOORS/GATES_B/Sanatorium_CheckPoint_Gate" },
            StartGates: new[] { "DOORS/GATES_A/sanatorium_resp_gate", "DOORS/GATES_B/sanatorium_resp_gate", "DOORS/GATES_B/Sanatorium_CheckPoint_Gate" },
            // Bake inputs (item 9 analysis, 2026-10-30): the 365 layer-29 LevelBorder cubes span x -60.11..119.53, z -128.87..-34.86 and are the
            // play space's only bound; the box adds 1.4 to 2.1 m, y -3..8 keeps the solid KillTrigger (top y -6.14) out and cuts the cube-top
            // islands to about 85 m2. Layers = Arena's own NavMeshSurface mask (9, 11, 13, 18, 30) plus 29 for the kept cubes. No bake exclusion.
            BakeBounds: new[] { -62.0f, 121.0f, -3.0f, 8.0f, -131.0f, -33.0f },
            NavMeshBakeLayers: new[] { 9, 11, 13, 18, 29, 30 },
            // No shader fallback row (PLAN-ICEBERG decision 8): the cloth, rock and fog-sheet shaders resolve in process (AirPit/Bowl host
            // evidence); MK4/Rock Simple and Nature/SpeedTree8 are decided after the first host raid ([RebindShaders] lines).
            // Puddle footsteps: the rain-driven "puddle" decal (23 quads, the material id of Equator, Air Pit and Bowl) and the static
            // City_puddle_atlas_white (4 quads in the pool hall); "puddle fuel" (three puddle_oil renderers) is oil and stays out. The floor under
            // the wet quads is Concrete (58 percent of the samples), so the Concrete/Asphalt rule needs no extra surface. Mirrors
            // tools/maps/iceberg.json puddle_water_material_names.
            PuddleWaterMaterialNames: new[] { "0877f2335044042e", "34f527e8925ffebb" },
            // The cafe's three storey shells are active ShadowsOnly proxies under no LODGroup, so EFT's DistantShadow never draws them. The roof and
            // the facades are listed, but low morning sun through the east glazing (about 08:00-10:00) meets these slabs first; without them the
            // distant map lets it into the storey below (docs/progress/lighting-followup.md, 2026-11-12). Arena's one-sided material is enough:
            // the stopping faces are slab tops. The hallway and library shells lie under listed casters and are not listed. Mirrors
            // tools/maps/iceberg.json distant_shadow_caster_paths.
            DistantShadowCasterPaths: new[]
            {
                "SBG_Arena_Sanatorium_Main/SOO_LOD0/CAFE/Sanatorium_Cafe_second_floor/Sanatorium_Cafe_second_floor_SHADOW_LOD0",
                "SBG_Arena_Sanatorium_Main/SOO_LOD0/CAFE/Sanatorium_Cafe_ground_floor/Sanatorium_Cafe_ground_floor_SHADOW_LOD0",
                "SBG_Arena_Sanatorium_Main/OO/CAFE/PROPS/Sanatorium_Cafe_constructions/Sanatorium_Cafe_constructions_SHADOW_LOD0"
            },
            // Bay5/AirPit/Bowl-style native server time: no Directional light exists in the imported scenes (Iceberg's dusk sun, sky and fog sit
            // in the excluded Scripts scene), the WeatherRig supplies both.
            UsesServerTime: true,
            // Arena_Sanatorium's Sea/Plane (water/arena_iceberg, 2026-10-31; the same container settings as Bay5's harbor, the plane at y -18.9 below
            // the canyon). The two canyon Water_Plane_01 planes and the other SimpleWater4 surfaces keep their imported materials. Mirrors
            // tools/maps/iceberg.json has_native_water.
            HasNativeWater: true,
            // docs/PLAN-ICEBERG.md decision: the 365 layer-29 LevelBorder cubes stay active at raid start and the bake treats them as walls
            // (mirrors keep_level_borders). They are called "LevelBorder (N)", which MapBorderRepairs and BakeNavMesh no longer drop by name for
            // a map that keeps its borders.
            KeepLevelBorders: true,
            // Arena animates the six gates (11 DotAnimators of Arena_Sanatorium_CheckPoint_DesignStuff, level376): the closed pose in the scene
            // and the END pose of each node, decoded by tools/extract/extract_door_poses.py (Arena 0.6.1.0.48206), linear, 2.0 to 5.0 s.
            // Mirrors tools/maps/iceberg.doors.json (DoorPoseSidecarTests).
            DoorPoses: new[]
            {
                new ArenaDoorPose("DOORS/GATES_A/sanatorium_resp_gate", "sanatorium_resp_gate_A", "", "DotAnimator", 4.0f,
                    new[] { 0.0f, 0.063f, 0.82f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.063f, 3.568f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { 82.382f, 2.176f, -93.689f }),
                new ArenaDoorPose("DOORS/GATES_A/sanatorium_resp_gate", "sanatorium_resp_gate_B", "", "DotAnimator", 5.0f,
                    new[] { 0.0f, 0.001f, 2.192f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.001f, 3.568f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { 82.382f, 2.176f, -93.689f }),
                new ArenaDoorPose("DOORS/GATES_A/sanatorium_resp_gate", "sanatorium_resp_gate_A", "", "DotAnimator", 4.0f,
                    new[] { 0.0f, 0.063f, 0.82f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.063f, 3.568f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { 82.382f, 2.176f, -86.125f }),
                new ArenaDoorPose("DOORS/GATES_A/sanatorium_resp_gate", "sanatorium_resp_gate_B", "", "DotAnimator", 5.0f,
                    new[] { 0.0f, 0.001f, 2.192f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.001f, 3.568f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { 82.382f, 2.176f, -86.125f }),
                new ArenaDoorPose("DOORS/GATES_B/Sanatorium_CheckPoint_Gate", "", "", "DotAnimator", 3.0f,
                    new[] { -50.237f, 3.713f, 9.371f }, new[] { -90.0f, 0.0f, 0.0f },
                    new[] { -50.237f, 3.713f, 9.371f }, new[] { -214.082f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { -38.908f, 6.439f, -75.664f }),
                new ArenaDoorPose("DOORS/GATES_B/sanatorium_resp_gate", "sanatorium_resp_gate_A", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.063f, 0.82f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.063f, 3.568f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { -36.042f, 3.091f, -85.925f }),
                new ArenaDoorPose("DOORS/GATES_B/sanatorium_resp_gate", "sanatorium_resp_gate_B", "", "DotAnimator", 2.5f,
                    new[] { 0.0f, 0.001f, 2.192f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.001f, 3.568f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { -36.042f, 3.091f, -85.925f }),
                new ArenaDoorPose("DOORS/GATES_B/sanatorium_resp_gate", "sanatorium_resp_gate_A", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.063f, 0.82f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.063f, 3.568f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { -36.042f, 3.091f, -81.778f }),
                new ArenaDoorPose("DOORS/GATES_B/sanatorium_resp_gate", "sanatorium_resp_gate_B", "", "DotAnimator", 2.5f,
                    new[] { 0.0f, 0.001f, 2.192f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.001f, 3.568f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { -36.042f, 3.091f, -81.778f }),
                new ArenaDoorPose("DOORS/GATES_B/sanatorium_resp_gate", "sanatorium_resp_gate_A", "", "DotAnimator", 2.0f,
                    new[] { 0.0f, 0.063f, 0.82f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.063f, 3.568f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { -36.042f, 3.091f, -77.657f }),
                new ArenaDoorPose("DOORS/GATES_B/sanatorium_resp_gate", "sanatorium_resp_gate_B", "", "DotAnimator", 2.5f,
                    new[] { 0.0f, 0.001f, 2.192f }, new[] { 0.0f, 0.0f, 0.0f },
                    new[] { 0.0f, 0.001f, 3.568f }, new[] { 0.0f, 0.0f, 0.0f },
                    "dotanimator", "linear", null, new[] { -36.042f, 3.091f, -77.657f }),
            },
            // Score monitors (tools/maps/iceberg.monitors.json, docs/progress/score-monitors.md): six TV props of
            // Arena_Sanatorium_CheckPoint_DesignStuff, all active. The four with type word 0 get the timer face; the two with word 13 (a capture
            // point status board by inference) stay dark, like word 10.
            ScoreMonitors: new[]
            {
                new ArenaScoreMonitor("Arena_Sanatorium_CheckPoint_DesignStuff", "TV/Arena_Home_theater ALIVE (3)", new[] { 28.978f, 4.0021f, -59.0274f }, 0, true),
                new ArenaScoreMonitor("Arena_Sanatorium_CheckPoint_DesignStuff", "TV/Arena_Home_theater SCORE", new[] { 83.761f, 4.9639f, -91.495f }, 0, true),
                new ArenaScoreMonitor("Arena_Sanatorium_CheckPoint_DesignStuff", "TV/Arena_Home_theater SCORE (1)", new[] { -24.413f, 5.2786f, -70.23f }, 13, true),
                new ArenaScoreMonitor("Arena_Sanatorium_CheckPoint_DesignStuff", "TV/Arena_Home_theater SIDE", new[] { -24.426f, 5.2786f, -86.077f }, 0, true),
                new ArenaScoreMonitor("Arena_Sanatorium_CheckPoint_DesignStuff", "TV/Arena_Home_theater SIDE (1)", new[] { 83.74f, 4.9639f, -88.31f }, 0, true),
                new ArenaScoreMonitor("Arena_Sanatorium_CheckPoint_DesignStuff", "TV/Arena_Home_theater TIMER (1)", new[] { 28.9685f, 5.3388f, -59.0274f }, 13, true),
            },
            // Emission cap (EmissionCapRepairs, docs/progress/iceberg-release.md "Per-map emission cap"; mirrors tools/maps/iceberg.json emission_cap).
            // Iceberg authors six materials above the strongest one of the released maps (4.13, Bay5's '02 - Default'; the strongest p0 emissive there is
            // 3.93): the two lobby crystal lamps (Emission_Yellow, Standard _EmissionColor 67.8), Prison_Emission_red/passive/blue (p0 power 10 / 7.7 / 6.2),
            // Sanatorium_Emissive_Orange (the respawn-hall chandeliers and 157 floor spot lamps, 6.8) and Plafond_lamp_02_source_E_red (4.28). At the
            // normal bloom 2.10/0.35 the crystal lamps and the chandeliers blow out into discs. 4.0 is the level of the released maps' strongest
            // lamps (4.13 and 3.93, accepted under the same bloom) and still about twice the bloom threshold, so a capped lamp reads as lit; the
            // value is tuned live on the host with the developer key. The user set 4.8 by eye on their own PC on 2026-11-07 (the 4.0 above was the
            // agent's start value of 2026-10-31); no measurement stands behind the 4.8, and at 4.8 Plafond_lamp_02_source_E_red (4.28) is no longer capped.
            // The user moved it again to 4.6 on 2026-11-07 evening (same class of materials: the five above, Plafond stays uncapped); 0.5.0 shipped 4.8.
            EmissionCap: 4.6f,
            // Emission floor (2026-11-01; mirrors tools/maps/iceberg.json emission_floor): the other 31 lamps lie between 0.58 (Armstrong wall lamps)
            // and 2.92 (the searchlight), so under any one threshold some never glow while the capped ones do. Lifted onto 3.0 they sit in [3.0, 4.0]
            // with the capped ones. Tuned live on the host with the developer key (docs/progress/iceberg-release.md "Emission floor"). The user set
            // 1.9 by eye on their own PC on 2026-11-07 (the 3.0 was the agent's start value of 2026-11-01); it is a judgement, not a measurement, and
            // the lamps above 1.9 (the 2.0 to 2.9 ones) are no longer lifted.
            // The user moved it again to 1.8 on 2026-11-07 evening (no material changes class: the same 15 lamps are lifted); 0.5.0 shipped 1.9.
            EmissionFloor: 1.8f,
            // Local emission cap (2026-11-30; mirrors tools/maps/iceberg.json local_emission_caps; LocalEmissionCapRepairs): the two Chalet_chandelier_01
            // objects at the east spawn (Arena_Sanatorium, one shared hierarchy path, told apart by their world positions) carry
            // Sanatorium_Emissive_Orange in 8 renderer slots (LOD0..LOD3 of each). That material is level 6.79, capped to 4.6 by the map cap, and
            // 157 floor spot lamps share it, so the lower value is applied per renderer slot and never to the material. 2.6 is the LEAD's start
            // value from host pictures (GPU-2, 2026-11-30, chandelier at 9.8 m: at the map's 4.6 a blown-out blob that hides the chandelier's
            // shape, at 2.6 the candles read with a soft glow, at 1.8 no glow at all); the author has not seen it. The user's sentence of that day
            // names only the two chandeliers at the spawn and asks to dim exactly those.
            LocalEmissionCaps: new[]
            {
                new ArenaLocalEmissionCap("SpawnChandeliers", 2.6f, new[]
                {
                    new ArenaLocalEmissionObject("Arena_Sanatorium", "SBG_Arena_Sanatorium_Main/OO/RESPAWN_OUTDOOR/Chalet_chandelier_01", new[] { 84.68f, 7.52f, -93.70f }),
                    new ArenaLocalEmissionObject("Arena_Sanatorium", "SBG_Arena_Sanatorium_Main/OO/RESPAWN_OUTDOOR/Chalet_chandelier_01", new[] { 84.68f, 7.50f, -86.03f }),
                }),
            });

        // Source scene selection: tools/extract/plans/factory.json. Identity is permanent.
        public static readonly ArenaMapDescriptor Factory = new(
            Key: "arena_factory",
            IdField: "8c710054b674251da2e5bf02",
            PresetBundleKey: "maps/arena_factory_preset.bundle",
            PresetAssetName: "arena_factory.scenespreset.asset",
            ScenesBundleKey: "arena_factory/arena_factory_scenes.bundle",
            NavMeshBundleKey: "arena_factory/arena_factory_navmesh.bundle",
            ScriptsSceneName: "Arena_Factory_Scripts",
            AllSceneNames: new[] { "Arena_Factory_Scripts", "Arena_Factory", "Arena_Factory_Light", "Arena_Factory_DesignStuff", "Arena_Factory_SO_DesignStuff" },
            InfiltrationName: "ArenaFactory",
            LocaleName: "Arena: Factory (spike)",
            LocaleDescription: "Internal test build — ShootOutDuo geometry/collision/NavMesh port.",
            IconX: 488,
            IconY: 580,
            DbBaseJsonPath: "arena_factory/base.json");

        // Source scene selection: tools/extract/plans/custom.json. Identity is permanent.
        public static readonly ArenaMapDescriptor Custom = new(
            Key: "arena_custom",
            IdField: "8d293d9d2a8fd179128bea17",
            PresetBundleKey: "maps/arena_custom_preset.bundle",
            PresetAssetName: "arena_custom.scenespreset.asset",
            ScenesBundleKey: "arena_custom/arena_custom_scenes.bundle",
            NavMeshBundleKey: "arena_custom/arena_custom_navmesh.bundle",
            ScriptsSceneName: "Arena_Custom_Scripts",
            AllSceneNames: new[] { "Arena_Custom_Scripts", "Arena_Custom_LH", "Arena_Custom_LH_Light", "Arena_Custom_LH_Terrain", "Arena_NY_Custom_LH_DesignStuff", "Arena_NY_Custom_LastHero_DesignStuff" },
            InfiltrationName: "ArenaCustom",
            LocaleName: "Arena: Custom (spike)",
            LocaleDescription: "Internal test build — LastHero geometry/collision/NavMesh port.",
            IconX: 547,
            IconY: 402,
            DbBaseJsonPath: "arena_custom/base.json");

        // Source scene selection: tools/extract/plans/shoreline.json. Identity is permanent.
        public static readonly ArenaMapDescriptor Shoreline = new(
            Key: "arena_shoreline",
            IdField: "ac3fe0b02d506baeb62f6de4",
            PresetBundleKey: "maps/arena_shoreline_preset.bundle",
            PresetAssetName: "arena_shoreline.scenespreset.asset",
            ScenesBundleKey: "arena_shoreline/arena_shoreline_scenes.bundle",
            NavMeshBundleKey: "arena_shoreline/arena_shoreline_navmesh.bundle",
            ScriptsSceneName: "Arena_Shoreline_Scripts",
            AllSceneNames: new[] { "Arena_Shoreline_Scripts", "Arena_Shoreline_LH", "Arena_Shoreline_LH_Terrain", "Arena_Shoreline_LH_Light", "Arena_Shoreline_LH_DesignStuff", "Arena_NY_Shoreline_LastHero_DesignStuff" },
            InfiltrationName: "ArenaShoreline",
            LocaleName: "Arena: Shoreline (spike)",
            LocaleDescription: "Internal test build — LastHero geometry/collision/NavMesh port.",
            IconX: 219,
            IconY: 307,
            DbBaseJsonPath: "arena_shoreline/base.json");

        // Source scene selection: tools/extract/plans/woods.json. Identity is permanent.
        public static readonly ArenaMapDescriptor Woods = new(
            Key: "arena_woods",
            IdField: "88ca77b5e9af71bf064f8666",
            PresetBundleKey: "maps/arena_woods_preset.bundle",
            PresetAssetName: "arena_woods.scenespreset.asset",
            ScenesBundleKey: "arena_woods/arena_woods_scenes.bundle",
            NavMeshBundleKey: "arena_woods/arena_woods_navmesh.bundle",
            ScriptsSceneName: "Arena_Woods_Scripts",
            AllSceneNames: new[] { "Arena_Woods_Scripts", "Arena_Woods_LH", "Arena_Woods_LH_Terrain", "Arena_Woods_LH_Light", "Arena_NY_Woods_LH_DesignStuff", "Arena_NY_Woods_LastHero_DesignStuff" },
            InfiltrationName: "ArenaWoods",
            LocaleName: "Arena: Woods (spike)",
            LocaleDescription: "Internal test build — LastHero geometry/collision/NavMesh port.",
            IconX: 479,
            IconY: 690,
            DbBaseJsonPath: "arena_woods/base.json");

        /// <summary>Complete development catalog. Parked maps retain their stable identities and inputs.</summary>
        public static readonly IReadOnlyList<ArenaMapDescriptor> Catalog = new[] { Equator, Bay5, AirPit, AirPit2, AutoService, Bowl, Prison, RailwayStation, Yard, Iceberg, Factory, Custom, Shoreline, Woods };

        /// <summary>Playable and distributable maps. Runtime consumers must iterate this release subset.
        /// Equator, Bay5 and AirPit are the released ones (0.2.2); Bowl joined for 0.3.0 (PLAN-BOWL item 8, 2026-10-18) and shipped with it;
        /// Iceberg joined on feature/iceberg (PLAN-ICEBERG item 12, 2026-10-30) and is registered and staged, not yet released (its bundles
        /// wait for the first Unity build); AutoService joined on feature/autoservice (PLAN-AUTOSERVICE item 12, 2026-11-11) in the same state;
        /// Yard joined on feature/yard (PLAN-YARD item 15, 2026-11-21) and was released with 0.7.0; Prison and RailwayStation joined on feature/v1.0.0 (umbrella S3 of PLAN-1.0.0, 2026-11-28): registered without staged bundles and without a content key (the first staging).</summary>
        public static readonly IReadOnlyList<ArenaMapDescriptor> All = new[] { Equator, Bay5, AirPit, Bowl, Iceberg, AutoService, Yard, Prison, RailwayStation };
    }
}
