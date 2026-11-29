#nullable disable
using System;
using System.Collections.Generic;
using System.Linq;
using ArenaMapPort.Shared;

namespace ArenaMapPort.Client
{
    /// <summary>How AirPit's 127 <c>Custom/Billboard_FogSheet_Simple</c> quads are treated.</summary>
    internal enum FogSheetMode
    {
        /// <summary>Rebind to an SPT unlit transparent shader and give it a generated soft texture.</summary>
        StandIn = 0,
        /// <summary>Disable the fog-sheet renderers at raid start.</summary>
        Hidden = 1,
    }

    /// <summary>
    /// Which Arena shader names that SPT does not ship may be replaced by an SPT shader, per map, and what the
    /// replacement needs besides the shader swap. Pure data and arithmetic (no Unity, EFT or BepInEx types), so
    /// the xunit project links this file and pins the gating; the Unity work lives in
    /// <see cref="ShaderStandins"/> and <see cref="ShaderRebind"/>.
    ///
    /// Background (docs/progress/shader-compat-and-inspector.md section 3, docs/progress/airpit-release.md item
    /// 11): every Arena material is imported onto a magenta stand-in shader named
    /// <c>Hidden/ArenaMapPort/&lt;original name&gt;</c> and rebound at raid start to the game's compiled shader
    /// of the original name. A name SPT does not ship stays magenta. The six-row fallback table below is the
    /// inferred, unverified substitute list from that audit. It used to apply to Bay5 only, behind the
    /// <c>MaterialFixes/EnableShaderFallbacks</c> switch (default off), because several names are also used on
    /// Equator, which was never evaluated with them.
    ///
    /// Per-map rules. WHICH names a map may substitute is per-map data: <c>ArenaMapDescriptor.ShaderFallbackNames</c>
    /// (mirrored by <c>shader_fallback_names</c> in tools/maps/&lt;key&gt;.json, pinned by the tests); this class
    /// owns the substitute rows, the switches and the extra AirPit handling:
    /// <list type="bullet">
    /// <item>Bay5: unchanged. All six rows, gated by the legacy switch, a plain shader swap and nothing else.</item>
    /// <item>AirPit: only the four names its materials use (fog sheet, both cloth shaders, the mountain rock
    /// shader), gated by its own switch that defaults to ON, plus <see cref="FixFor"/> (texture slots the
    /// substitute reads under other names, an alpha-cutoff override) and the generated fog texture. The backface
    /// cloth uses a double-sided substitute (<see cref="TwoSidedClothShader"/>), see below.</item>
    /// <item>Bowl: only its tarp tunnel shader (<see cref="TwoSidedReflectiveShader"/>), its own switch, a plain swap.</item>
    /// <item>AutoService (PLAN-AUTOSERVICE item 11/12, 2026-11-11): its four names (fog sheet, both cloth shaders, the Baked reflective
    /// shader), gated by its own switch (<c>AutoServiceShaderStandins</c>, default ON). It takes AirPit's extended handling for the cloth
    /// (<see cref="UsesExtendedStandins"/>: the normal-map slot and the zeroed <c>_Cutoff</c>, because the same Arena cloth shader and the
    /// same material family reach <c>p0/Cutout/Bumped Diffuse</c>, whose cutoff would otherwise discard the whole mesh) and AirPit's
    /// double-sided substitute for <c>ClothShader_backface</c> (<see cref="AutoServiceTargets"/>: the plain table row is Cull Back and a backface cloth
    /// would vanish from behind). The fog sheet gets the generated soft texture exactly as on AirPit (the capture is not map-gated). Its
    /// fourth name keeps the table row <c>p0/Reflective/Bumped Specular SMap</c>. Like AirPit's, the fog sheet and cloth are expected to
    /// resolve in process (the rows are the safety net); the Baked shader (sharedassets216) is inferred NOT loaded, so its row is the live one.</item>
    /// <item>Yard (PLAN-YARD item 13, 2026-11-20; promoted with item 15, 2026-11-21): the four names of
    /// AutoService (the same rows and the same extended cloth handling), plus the two names EFT 0.16.9.5 carries nowhere: the SpeedTree 7 leaf shader
    /// <c>Nature/SpeedTree</c> (2 renderers, the leaves of two trees in the yard: the two-sided cutout, the cutoff stays the material's 0.5) and the
    /// Amplify <c>Impostors/Examples/StandardCrossfade</c> trunk shader (2 renderers, plain <c>Diffuse</c>: no cutoff, no keyword, no alpha to misread).
    /// Both substitutes are inferred, not Arena's look; the switch <c>YardShaderStandins</c> (MaterialFixes, developer key) turns them off. The octahedron impostor shader
    /// (<c>sharedassets5</c>, loaded in process like the cloth) and <c>Custom/WireNetting</c> (EFT's shader bundle) need no row.</item>
    /// <item>Railway Station (release 1.0.0 PLAN-RAILWAYSTATION item 12, 2026-11-28; registered by the lock-step promotion, umbrella S3): three names, AutoService's list without the fog sheet (the station has none): <c>Cloth/ClothShader</c> (156 renderers, 150 of them inside the play box),
    /// <c>Cloth/ClothShader_backface</c> (25, all inside) and <c>p0/Reflective/Bumped Specular SMap Baked</c> (3 renderers, all outside the play box: background buildings).
    /// The same rows as AutoService (the cloth with the extended handling, the backface cloth two-sided, Baked to the plain SMap row), its own switch
    /// <c>RailwayStationShaderStandins</c> (a MaterialFixes developer key bound by the promotion, the seventh parameter of <see cref="FallbacksActive"/>). The 260 ANGRYMESH rocks inside the play box and
    /// the olive trees (<c>Nature/SpeedTree8</c>) have no row, as on Iceberg: EFT carries those shaders in scene shared assets that the raid loads in process, and
    /// <c>[RebindShaders]</c> on the first host raid decides. Prison needs no case: its three <c>Hidden/</c> names are in EFT's global shader bundle and its
    /// global game manager assets, and its four other not-in-bundle names are the set Iceberg resolves in process with no row.</item>
    /// <item>Every other map, Equator included: an empty list, no fallback table. A name not allowed keeps the
    /// stand-in and is logged as unresolved (Error).</item>
    /// </list>
    /// A map whose descriptor lists names but that has no switch wired in <see cref="FallbacksActive"/> is never
    /// active. Widening any of this to another map needs its own review (and a row in the tests).
    ///
    /// SPT shader names below were checked against the game's shaders bundle on 2026-10-12 (read-only census of
    /// <c>EscapeFromTarkov_Data/StreamingAssets/Windows/shaders</c>, 530 named shaders): all targets exist,
    /// the three Arena names do not. <c>Unlit/Transparent Colored</c> declares only <c>_MainTex</c> (default
    /// "black"), has no tint property and multiplies the texture by the vertex colour; the fog-sheet mesh has
    /// no vertex colours (Unity supplies white). <c>MK4/Rock</c> declares <c>_Aldebo</c>/<c>_Normalmap</c>/<c>_AO</c>.
    /// <c>p0/Cutout/Bumped Diffuse</c> reads <c>_MainTex</c>, <c>_BumpMap</c>, <c>_Color</c> and <c>_Cutoff</c> but
    /// is Cull Back in all three passes (FORWARDBASE, FORWARDADD, DEFERRED) and has no <c>_Cull</c> property, so a
    /// single-sided cloth would vanish from behind. <c>Legacy Shaders/Transparent/Cutout/Bumped Diffuse 2 side</c>
    /// has the same pass layout (LOD 300, queue AlphaTest, the same three passes), declares <c>_Color</c>,
    /// <c>_MainTex</c>, <c>_BumpMap</c>, <c>_Cutoff</c> and is Cull Off in all three, so AirPit's
    /// <c>ClothShader_backface</c> (22 renderers, e.g. the flag walls) uses it. It lacks EFT's <c>_Temperature</c>
    /// and stencil terms; whether Arena's backface variant means "double sided" is inferred from its name.
    /// </summary>
    internal static class ShaderStandinPolicy
    {
        internal const string FogSheetShader = "Custom/Billboard_FogSheet_Simple";
        internal const string ClothShader = "Cloth/ClothShader";
        internal const string ClothBackfaceShader = "Cloth/ClothShader_backface";
        internal const string RockShader = "ANGRYMESH/PBR Rocks/PBR BlendTopDetail (Legacy)";
        internal const string TwoSidedClothShader = "Legacy Shaders/Transparent/Cutout/Bumped Diffuse 2 side";
        // Bowl (PLAN-BOWL item 10): the one shader of its 23 that EFT 0.16.9.5 does not ship, Tarp_Tunnel's
        // two-sided reflective bumped specular (12 renderers). The tarp tunnel is seen from both sides, so the
        // substitute is the same Cull Off cutout the AirPit backface cloth uses; a stand-in, not Arena's look.
        internal const string TwoSidedReflectiveShader = "p0/Reflective/Bumped Specular_TwoSided";

        // Yard (PLAN-YARD item 13): the two names EFT 0.16.9.5 carries in no file (a UnityPy scan of all 1,120 data files and the global shader bundle,
        // work/tmp/yard-phase-b/item13/shscan_yard.json: no Shader object of either name).
        internal const string SpeedTreeShader = "Nature/SpeedTree";
        internal const string StandardCrossfadeShader = "Impostors/Examples/StandardCrossfade";
        internal const string DiffuseShader = "Diffuse";

        // First-run (code) defaults of the AirPit keys. AirPit never shipped with saved keys, so no migration.
        internal const bool AirPitStandinsDefault = true;
        internal const bool BowlStandinsDefault = true;   // first-run default of BowlShaderStandins (new key, no migration)
        internal const bool AutoServiceStandinsDefault = true;   // first-run default of AutoServiceShaderStandins (new key, no migration)
        internal const bool YardStandinsDefault = true;          // first-run default of YardShaderStandins (new key bound by item 15, no migration)
        internal const bool RailwayStationStandinsDefault = true;   // first-run default of RailwayStationShaderStandins (new key bound by the promotion, no migration)
        internal const FogSheetMode FogSheetModeDefault = FogSheetMode.StandIn;
        internal const float FogSheetOpacityDefault = 1f;
        internal const float FogSheetOpacityMin = 0f;
        internal const float FogSheetOpacityMax = 4f;

        // The table exactly as it shipped for Bay5 (shader-compat-and-inspector section 3). Pinned by the tests.
        // Nature/SpeedTree8 deliberately has no row: its SPT analog (Nature/SpeedTreeEFT) has a materially different
        // property set, and a plausible-looking wrong tree is worse than a magenta one.
        static readonly Dictionary<string, string> Table = new Dictionary<string, string>
        {
            ["Custom/WorldTriplanarFresnelPro"] = "p0/Reflective/Bumped Specular SMap",
            [RockShader] = "MK4/Rock",
            [ClothShader] = "p0/Cutout/Bumped Diffuse",
            [ClothBackfaceShader] = "p0/Cutout/Bumped Diffuse",
            [FogSheetShader] = "Unlit/Transparent Colored",
            ["p0/Reflective/Bumped Specular SMap Baked"] = "p0/Reflective/Bumped Specular SMap",
        };

        // AirPit rows that differ from the shipped (Bay5) table: the backface cloth must draw from both sides.
        static readonly Dictionary<string, string> AirPitTargets = new Dictionary<string, string>
        {
            [ClothBackfaceShader] = TwoSidedClothShader,
        };

        // Bowl's own row (its allow-list names only this shader, so the shipped table stays the six Bay5 rows).
        static readonly Dictionary<string, string> BowlTargets = new Dictionary<string, string>
        {
            [TwoSidedReflectiveShader] = TwoSidedClothShader,
        };

        // AutoService's own row (PLAN-AUTOSERVICE item 12): the backface cloth must draw from both sides, as on AirPit (the shipped table row,
        // p0/Cutout/Bumped Diffuse, is Cull Back in all three passes). Its other three names keep the shipped rows.
        static readonly Dictionary<string, string> AutoServiceTargets = new Dictionary<string, string>
        {
            [ClothBackfaceShader] = TwoSidedClothShader,
        };

        // Yard's own rows (PLAN-YARD item 13): the backface cloth draws from both sides (as on AirPit and AutoService); the SpeedTree 7 leaf cards are a
        // two-sided cutout (the material is _Mode 1 with _Cutoff 0.5, _Cull 0, _MainTex and _BumpMap, which the Legacy two-sided cutout reads by the same
        // names); the Amplify bark has no cutout or keyword need, so the plain Diffuse takes _MainTex and _Color. The other three names keep the shipped rows.
        static readonly Dictionary<string, string> YardTargets = new Dictionary<string, string>
        {
            [ClothBackfaceShader] = TwoSidedClothShader,
            [SpeedTreeShader] = TwoSidedClothShader,
            [StandardCrossfadeShader] = DiffuseShader,
        };

        // Railway Station's own row (PLAN-RAILWAYSTATION item 12): the backface cloth draws from both sides, as on AirPit, AutoService and Yard. Its other two names
        // (Cloth/ClothShader, p0/Reflective/Bumped Specular SMap Baked) keep the shipped rows.
        static readonly Dictionary<string, string> RailwayStationTargets = new Dictionary<string, string>
        {
            [ClothBackfaceShader] = TwoSidedClothShader,
        };

        internal static IReadOnlyDictionary<string, string> FallbackTable => Table;
        internal static IReadOnlyDictionary<string, string> YardFallbackTable => YardTargets;
        internal static IReadOnlyDictionary<string, string> RailwayStationFallbackTable => RailwayStationTargets;

        static bool IsBay5(string mapKey) => mapKey == ArenaMapRegistry.Bay5.Key;
        static bool IsAirPit(string mapKey) => mapKey == ArenaMapRegistry.AirPit.Key;
        static bool IsBowl(string mapKey) => mapKey == ArenaMapRegistry.Bowl.Key;
        static bool IsAutoService(string mapKey) => mapKey == ArenaMapRegistry.AutoService.Key;
        static bool IsYard(string mapKey) => mapKey == ArenaMapRegistry.Yard.Key;
        static bool IsRailwayStation(string mapKey) => mapKey == ArenaMapRegistry.RailwayStation.Key;
        static bool IsPrison(string mapKey) => mapKey == ArenaMapRegistry.Prison.Key;

        /// <summary>
        /// The Arena shader names this map may rebind to an SPT substitute: its descriptor's
        /// <c>ShaderFallbackNames</c>. An unknown, empty or null key (and every map without the list) allows none.
        /// </summary>
        internal static string[] AllowedNames(string mapKey)
        {
            if (!string.IsNullOrEmpty(mapKey))
            {
                foreach (var map in ArenaMapRegistry.Catalog)
                    if (map.Key == mapKey) return map.ShaderFallbackNames;
            }
            return new string[0];
        }

        /// <summary>True for the maps whose descriptor lists at least one name for the fallback table.</summary>
        internal static bool UsesFallbackTable(string mapKey) => AllowedNames(mapKey).Length > 0;

        /// <summary>
        /// Whether the table is switched on for this map's raid: Bay5 follows the legacy
        /// <c>EnableShaderFallbacks</c> value only, AirPit its own key only (<c>AirPitShaderStandins</c>), Bowl its
        /// own key only (<c>BowlShaderStandins</c>), AutoService its own key only (<c>AutoServiceShaderStandins</c>), Yard its own key only
        /// (<c>YardShaderStandins</c>, the sixth parameter, off unless a caller passes it), Railway Station its own key only
        /// (<c>RailwayStationShaderStandins</c>, the seventh parameter, off unless a caller passes it), every other map is never on.
        /// </summary>
        internal static bool FallbacksActive(string mapKey, bool bay5LegacySwitch, bool airPitSwitch, bool bowlSwitch, bool autoServiceSwitch = false, bool yardSwitch = false,
            bool railwayStationSwitch = false) =>
            IsBay5(mapKey) ? bay5LegacySwitch : IsAirPit(mapKey) ? airPitSwitch : IsBowl(mapKey) ? bowlSwitch :
            IsAutoService(mapKey) ? autoServiceSwitch : IsYard(mapKey) ? yardSwitch : IsRailwayStation(mapKey) && railwayStationSwitch;

        /// <summary>The SPT shader allowed to stand in for <paramref name="originalName"/> on this map, if any.</summary>
        internal static bool TryGetFallback(string mapKey, string originalName, out string fallbackName)
        {
            fallbackName = string.Empty;
            if (string.IsNullOrEmpty(originalName) || Array.IndexOf(AllowedNames(mapKey), originalName) < 0)
                return false;
            string target = null;
            bool found = (IsAirPit(mapKey) && AirPitTargets.TryGetValue(originalName, out target)) ||
                         (IsBowl(mapKey) && BowlTargets.TryGetValue(originalName, out target)) ||
                         (IsAutoService(mapKey) && AutoServiceTargets.TryGetValue(originalName, out target)) ||
                         (IsYard(mapKey) && YardTargets.TryGetValue(originalName, out target)) ||
                         (IsRailwayStation(mapKey) && RailwayStationTargets.TryGetValue(originalName, out target)) ||
                         Table.TryGetValue(originalName, out target);
            if (!found) return false;
            fallbackName = target;
            return true;
        }

        /// <summary>Texture and float handling beyond the shader swap is AirPit, AutoService, Yard and Railway Station only (the cloth fix); Bay5 and Bowl keep a plain swap.
        /// Yard's two extra names (SpeedTree leaves, Amplify bark) have no fix: <see cref="FixFor"/> returns <c>None</c> for them.</summary>
        internal static bool UsesExtendedStandins(string mapKey) => IsAirPit(mapKey) || IsAutoService(mapKey) || IsYard(mapKey) || IsRailwayStation(mapKey);

        /// <summary>The fog-sheet quads are disabled (rather than rebound) only on AirPit in Hidden mode.</summary>
        internal static bool HidesFogSheets(string mapKey, FogSheetMode mode) =>
            IsAirPit(mapKey) && mode == FogSheetMode.Hidden;

        /// <summary>
        /// A fog-sheet material is recognised by its shader name in both states: the imported stand-in
        /// (<paramref name="standinPrefix"/> + the Arena name, first pass of a fresh process) and the real
        /// <c>Custom/Billboard_FogSheet_Simple</c>. EFT 0.16.9.5 carries that shader itself (Customs' scene
        /// shared assets, loaded in-process by raid start, 2026-10-12 host finding), so after the first rebind of
        /// a process the cached bundle materials carry the real name and Hidden mode must still find them.
        /// </summary>
        internal static bool IsFogSheetShaderName(string shaderName, string standinPrefix) =>
            !string.IsNullOrEmpty(shaderName) &&
            (shaderName == FogSheetShader || shaderName == standinPrefix + FogSheetShader);

        /// <summary>Unity's Geometry queue: what the imported stand-in shader reports for a material whose source
        /// left <c>render_queue</c> at -1 (shader default), so the importer's sidecar records 2000 for it.</summary>
        internal const int GeometryQueue = 2000;

        /// <summary>
        /// The maps whose recorded Geometry queue is read as the stand-in's value (see <see cref="EffectiveRenderQueue"/>): Air Pit
        /// (user report 2026-10-12), Railway Station (its skylight glass read near-black and opaque on the first host look of
        /// 2026-11-29) and, for consistency, Prison (no glass defect was seen there: its moved materials are cutout ivy and wire,
        /// tree billboards, terrain LOD passes, dust, decals and two fog glass materials whose users are all inactive; host-run
        /// pending). Equator, Bay5, Bowl, Iceberg, Chop Shop and Block keep the recorded queue: their accepted look was made with it.
        /// </summary>
        internal static bool RestoresShaderDefaultQueue(string mapKey) =>
            IsAirPit(mapKey) || IsRailwayStation(mapKey) || IsPrison(mapKey);

        /// <summary>
        /// The render queue to apply after the real shader is back on the material. The importer records the queue
        /// the STAND-IN shader reported (2000 for every source material that used the shader default), and the
        /// rebind used to force that onto the real shader. For a transparent shader (queue 3000 by default) that
        /// put the glass into the opaque phase: AirPit's hall glass (`Airpit_glass_dirty_*` on
        /// <c>Global Fog/Transparent Reflective Specular</c>) rendered near-black and opaque (user report
        /// 2026-10-12), and Railway Station's platform skylights did the same on the first host look of 2026-11-29
        /// (pane material queue 2000 on a shader whose queue is 3000). Rule, <see cref="RestoresShaderDefaultQueue"/> maps only
        /// (Air Pit, Railway Station, Prison; the other six keep their accepted look): a recorded Geometry queue on
        /// a shader whose own default differs is the stand-in's value, not the author's, so the shader default
        /// (-1) is restored; an explicit queue (anything but 2000) is kept. The rule cannot tell an explicit source 2000 from
        /// a default: on the package materials of the three maps no material with an explicit 2000 sits on a shader whose
        /// default differs (census: docs/progress/prison-release.md and railwaystation-release.md, "Render-queue rule extended"). Host-run pending for
        /// Railway Station and Prison.
        /// </summary>
        internal static int EffectiveRenderQueue(string mapKey, int recordedQueue, int shaderDefaultQueue)
        {
            if (!RestoresShaderDefaultQueue(mapKey)) return recordedQueue;
            if (recordedQueue == GeometryQueue && shaderDefaultQueue != GeometryQueue) return -1;
            return recordedQueue;
        }

        /// <summary>One texture slot the substitute reads under another name than the Arena shader used.</summary>
        internal readonly struct TextureRemap
        {
            internal readonly string From;
            internal readonly string To;
            internal TextureRemap(string from, string to) { From = from; To = to; }
        }

        internal readonly struct FloatOverride
        {
            internal readonly string Name;
            internal readonly float Value;
            internal FloatOverride(string name, float value) { Name = name; Value = value; }
        }

        internal sealed class StandinFix
        {
            internal static readonly StandinFix None = new StandinFix(new TextureRemap[0], new FloatOverride[0]);
            internal readonly TextureRemap[] Textures;
            internal readonly FloatOverride[] Floats;
            internal StandinFix(TextureRemap[] textures, FloatOverride[] floats) { Textures = textures; Floats = floats; }
        }

        // Rock: the material holds a base albedo (alpha = smoothness) and a base normal under the ANGRYMESH names;
        // MK4/Rock samples them as _Aldebo and _Normalmap and shows a white rock if they stay empty. The material's
        // other texture slots are left alone on purpose: its "AO + noise mask" slot holds the detail albedo texture
        // (same texture id as the detail slot) and the top/detail blending of the two shaders is not comparable.
        static readonly StandinFix RockFix = new StandinFix(
            new[] { new TextureRemap("_BaseAlbedoASmoothness", "_Aldebo"), new TextureRemap("_BaseNormalMap", "_Normalmap") },
            new FloatOverride[0]);

        // Cloth: the normal map lives in _NormalMap1. The albedo alpha carries gloss, not coverage (measured on the
        // 0.6.0 package: tarp albedo alpha 0..232, mean 69/255; military tarp constant 31/255), and the material's
        // _Cutoff is 0.5..0.67 for the original shader's separate _CutoutMask. Through p0/Cutout/Bumped Diffuse that
        // cutoff would discard every texel and make the cloth invisible, so it is zeroed (opaque cloth).
        static readonly StandinFix ClothFix = new StandinFix(
            new[] { new TextureRemap("_NormalMap1", "_BumpMap") },
            new[] { new FloatOverride("_Cutoff", 0f) });

        /// <summary>The extra material work for a name that was rebound through the table (AirPit, AutoService and Yard; the allow-lists of AutoService
        /// and Yard hold no rock shader, so for them only the two cloth names have a fix).</summary>
        internal static StandinFix FixFor(string mapKey, string originalName)
        {
            if (!UsesExtendedStandins(mapKey)) return StandinFix.None;
            switch (originalName)
            {
                case RockShader: return RockFix;
                case ClothShader:
                case ClothBackfaceShader: return ClothFix;
                default: return StandinFix.None;
            }
        }

        // ---- fog-sheet texture ------------------------------------------------------------------------------

        internal const int FogTextureSize = 64;
        // The Arena sheets carry _Color.a ~0.95 and _OpacityIntensity 0.1; the original shader's exact alpha formula
        // is not known (noise, radial, angle and distance terms), so the peak is an inferred ~2x of the authored
        // product and the F12 opacity key scales it live.
        internal const float FogPeakGain = 2f;

        internal static float FogSheetPeakAlpha(float colorAlpha, float opacityIntensity, float userOpacity)
        {
            float v = colorAlpha * opacityIntensity * FogPeakGain * userOpacity;
            if (float.IsNaN(v) || v < 0f) return 0f;
            return v > 1f ? 1f : v;
        }

        /// <summary>Soft round falloff on [-1,1]^2: 1 at the centre, 0 with zero slope at the circle, 0 outside.</summary>
        internal static float FogFalloff(float nx, float ny)
        {
            float r2 = nx * nx + ny * ny;
            if (r2 >= 1f) return 0f;
            float k = 1f - r2;
            return k * k;
        }

        /// <summary>Straight-alpha RGBA32 pixels, row major, constant colour with the falloff in the alpha channel.</summary>
        internal static byte[] BuildFogSheetPixels(int size, float r, float g, float b, float peakAlpha)
        {
            var pixels = new byte[size * size * 4];
            byte cr = ToByte(r), cg = ToByte(g), cb = ToByte(b);
            for (int y = 0; y < size; y++)
            {
                float ny = (y + 0.5f) / size * 2f - 1f;
                for (int x = 0; x < size; x++)
                {
                    float nx = (x + 0.5f) / size * 2f - 1f;
                    int i = (y * size + x) * 4;
                    pixels[i] = cr;
                    pixels[i + 1] = cg;
                    pixels[i + 2] = cb;
                    pixels[i + 3] = ToByte(peakAlpha * FogFalloff(nx, ny));
                }
            }
            return pixels;
        }

        static byte ToByte(float v)
        {
            if (float.IsNaN(v) || v <= 0f) return 0;
            return v >= 1f ? (byte)255 : (byte)Math.Round(v * 255f);
        }

        // ---- unresolved names -------------------------------------------------------------------------------

        /// <summary>
        /// True only when the magenta result is the deliberate outcome of the developer A/B switch: one of AirPit's
        /// allowed names while <c>AirPitShaderStandins</c> is false. Those are reported as ONE Info line plus Debug
        /// detail. Every other unresolved name is a real degradation and keeps its Error line: Equator and Bay5
        /// (whose names stay magenta exactly as before this item), AirPit with the switch on (a substitute that
        /// could not be resolved), and any name outside a map's allow-list.
        /// </summary>
        internal static bool IsKnownGap(string mapKey, string originalName, bool airPitSwitchOn) =>
            IsAirPit(mapKey) && !airPitSwitchOn && !string.IsNullOrEmpty(originalName) &&
            Array.IndexOf(AllowedNames(mapKey), originalName) >= 0;

        /// <summary>The single Info line per raid (names sorted ordinally, no duplicates).</summary>
        internal static string FormatUnresolvedSummary(string mapKey, IEnumerable<string> names)
        {
            var list = names.Distinct().OrderBy(n => n, StringComparer.Ordinal).ToList();
            return $"{mapKey}: {list.Count} shader name(s) without an SPT shader keep the flat stand-in: {string.Join(", ", list)}";
        }
    }
}
