using ArenaMapPort.Shared;

namespace ArenaMapPort.Client
{
    /// <summary>
    /// First-run (code) defaults of the per-map lighting sections, kept in one pure table so the values can
    /// be pinned by the offline unit tests. WeatherRig.BindConfig reads every map-dependent default of the
    /// rig-related <c>Lighting (&lt;key&gt;)</c> keys from <see cref="Rig"/>; ArenaLightingRepairs.BindConfig
    /// asks <see cref="BindsAuthoredSunKeys"/> whether the map has a sun to scale. Nothing here touches Unity,
    /// EFT or BepInEx, so the test project links this file as is.
    ///
    /// Vanilla EFT has no such table: its maps carry their own sky, sun and ambient. A ported Arena map has
    /// none of them (its materials are p0 deferred shaders that expect the ambient a donor weather rig
    /// feeds), so each released map selects the Reserve_Base_Scripts rig. What differs per map is only the
    /// geometry-relative tuning (ZeroLevel) and the values tuned on the host for that map.
    ///
    /// Persistence rule (AGENTS.md): BepInEx saves every bound value, so an existing key's default must
    /// never change silently. Equator and Bay5 therefore have pinned rows (WeatherRigDefaultsTests) and
    /// Equator's later changes live in the DefaultsRevision migrations of WeatherRig. A map that was never
    /// released with saved keys, like AirPit (grep of both test installs, 2026-10-12: no "arena_airpit"
    /// section), Bowl (PLAN-BOWL item 9, 2026-10-18: no "arena_bowl" section exists) and Iceberg (PLAN-ICEBERG item 12, 2026-10-30:
    /// none either) and Autoservice (PLAN-AUTOSERVICE item 12, 2026-11-11: none either) and Yard (PLAN-YARD item 13, 2026-11-20: a Catalog-only map until its promotion on 2026-11-21, so
    /// no section can exist), needs no migration for its first set of defaults.
    ///
    /// Host evidence: Equator (docs/progress/donor-settings-camera-weather.md section 20), Bay5 (sections
    /// 12-19), AirPit rows are first-guess values until the AirPit host raid (docs/progress/airpit-release.md,
    /// item 10); Bowl's are the same first guess until its first host raid (docs/PLAN-BOWL.md item 11), and so are Iceberg's (its
    /// ZeroLevel is a start value derived from the spawn floors, to be tuned on the first host raid).
    /// </summary>
    internal static class MapLightingDefaults
    {
        internal const string OffDonor = "Off";
        internal const string ReserveDonor = "Reserve_Base_Scripts";

        /// <summary>The map-dependent default values of one rig section.</summary>
        internal sealed class RigValues
        {
            internal string Donor = OffDonor;
            /// <summary>Geometry-relative: roughly 4.4 m below the walkable ground (Bay5's spawn hall floor is at y -3.8).</summary>
            internal float ZeroLevel;
            internal float HeightFalloff;
            /// <summary>true = TextureBudgetTier.ReserveTier, false = Stub.</summary>
            internal bool ReserveTextureBudget;
            internal bool UseDonorCameraPrefab;
            internal float ReflectionIntensity;
            internal float AmbientIntensity;
            internal float IndoorFloorSmoothness;
            internal int IndoorCoverPercent;
            internal float IndoorReflectionStrength;
            internal bool IndoorSurfaceRepair;
            internal float ReflectiveSpecularCap;
        }

        /// <summary>
        /// Defaults for <c>Lighting (&lt;mapKey&gt;)</c>. Rig-active maps (Equator, Bay5, AirPit, Bowl, Iceberg, AutoService, Yard, Prison and Railway Station) get the
        /// Reserve donor set; every other key gets Donor "Off" with neutral values, a complete no-op.
        /// The tuned values below the donor set are map-specific on purpose: Equator's were accepted on the
        /// host (ambient 0.5, reflection 0.85, indoor reflection 0.95, specular cap 0.3, cover 30 percent for
        /// its open atrium lattice), Bay5 alone enables the mixed-mesh indoor surface repair. AirPit, Bowl and Iceberg start
        /// from the neutral values and are tuned on their own host raids.
        /// </summary>
        internal static RigValues Rig(string mapKey)
        {
            bool bay5 = mapKey == ArenaMapRegistry.Bay5.Key;
            bool equator = mapKey == ArenaMapRegistry.Equator.Key;
            bool airPit = mapKey == ArenaMapRegistry.AirPit.Key;
            bool bowl = mapKey == ArenaMapRegistry.Bowl.Key; // PLAN-BOWL item 9, 2026-10-18
            bool iceberg = mapKey == ArenaMapRegistry.Iceberg.Key; // PLAN-ICEBERG item 12, 2026-10-30
            bool autoService = mapKey == ArenaMapRegistry.AutoService.Key; // PLAN-AUTOSERVICE item 12, 2026-11-11
            bool yard = mapKey == ArenaMapRegistry.Yard.Key; // PLAN-YARD item 13, 2026-11-20 (promoted with item 15, 2026-11-21)
            // Prison and Railway Station (release 1.0.0 Phase B, 2026-11-28): registered by the lock-step promotion of 2026-11-28 (umbrella S3), so these rows are live (WeatherRig.BindConfig, the only
            // caller, takes a map from the registry); an unlisted map would silently get Donor Off and ZeroLevel 0.
            bool prison = mapKey == ArenaMapRegistry.Prison.Key;
            bool railwayStation = mapKey == ArenaMapRegistry.RailwayStation.Key;
            bool rig = bay5 || equator || airPit || bowl || iceberg || autoService || yard || prison || railwayStation;
            return new RigValues
            {
                Donor = rig ? ReserveDonor : OffDonor,
                // Equator's spawn markers sit at y 0.03..0.12 -> -4.4; AirPit's 20 original spawn markers sit
                // at y 0.08..0.14 (docs/PLAN-AIRPIT.md item 6) so the same rule gives -4.4; Bowl's 20 spawn markers sit
                // at y 0.047 (docs/PLAN-BOWL.md, 2026-10-18), -4.4 again. Iceberg's 70 spawn markers stand at y 0.73..4.99 (modal
                // 3.2; the Bear pocket 0.73..1.89, the Usec pocket 3.25, Arena's walkable ground -1.8..6.15): the lowest marker floor 0.73
                // minus 4.4 gives -3.7 (PLAN-ICEBERG item 12; -6.2 from the lowest walkable ground, -1.2 from the modal floor are the
                // alternatives the first host raid can compare through ZeroLevelOverride). Autoservice's 20 spawn markers stand at y -3.84..-3.72
                // (modal -3.80, both pockets): the lowest marker floor minus 4.4 is -8.24, rounded -8.2, the same floor and value as Bay5's
                // (PLAN-AUTOSERVICE item 11/12, a start value for the first host raid). Yard stands HIGH, not low: Arena's TeamFight mesh floor is y 6.15 for
                // 92.5 percent of its cells (decks to 10.7) and its 20 spawn markers stand at y 6.18..7.50 (north pocket 6.18, south platform 6.9..7.5), so the
                // lowest floor 6.15 minus 4.4 gives 1.75, started at 1.7 (PLAN-YARD item 13; INFERRED from the same rule, not measured: the first host raid
                // compares ZeroLevelOverride values). Rig choice: the Reserve donor like every released map, because the imported Yard scenes carry no sun,
                // no skybox, no lightmaps, no light probes and no reflection probe (S3 survey; the one sun lives in the excluded summer Scripts scene) and its
                // materials are the same p0 deferred family that needs the donor ambient; the server clock drives the day, the 27 warm fake-GI fills stay as
                // authored. A rule of thumb, to be
                // measured on the host (the dome must sit well above the ground, see ZeroLevelOverride).
                // Prison (PLAN-PRISON item 13; INFERRED by the same rule, not measured): its 20 spawn markers stand at y -0.46 (south pocket, 10) and 4.11..4.18 (north
                // pocket, 10), Arena's walkable ground at y -1.71..8.41 (modal 2.07); the lowest marker floor -0.46 minus 4.4 gives -4.86, started at -4.9 (alternatives for
                // ZeroLevelOverride: -6.1 from the lowest main-component floor, -2.3 from the modal floor). Railway Station (PLAN-RAILWAYSTATION item 12; INFERRED likewise): its 20
                // markers stand at y -0.56 (10) and 0.53..0.54 (10), the lowest walkable ground at -0.6; -0.56 minus 4.4 gives -4.96, started at -5.0. Both take the Reserve
                // donor like every released map: their imported scenes carry no sun, no skybox, no lightmaps, no light probes and no reflection probe (the one sun lives in the
                // excluded Scripts scene), and the server clock drives the day. Prison has no fake-GI fill lights (611 small lamps), Railway Station three high warm ones.
                ZeroLevel = yard ? 1.7f : prison ? -4.9f : railwayStation ? -5.0f : bay5 || autoService ? -8.2f : iceberg ? -3.7f : (equator || airPit || bowl) ? -4.4f : 0f,
                HeightFalloff = rig ? 0.025f : 0.029f,
                ReserveTextureBudget = rig,
                UseDonorCameraPrefab = rig,
                ReflectionIntensity = equator ? 0.85f : 1f,
                AmbientIntensity = equator ? 0.5f : 1f,
                IndoorFloorSmoothness = rig ? 0.5f : 1f,
                IndoorCoverPercent = equator ? 30 : 50,
                IndoorReflectionStrength = equator ? 0.95f : 1f,
                IndoorSurfaceRepair = bay5,
                ReflectiveSpecularCap = equator ? 0.3f : 1f,
            };
        }

        /// <summary>
        /// SunIntensityMultiplier / SunColorWhiteBlend scale the map's own authored directional "sun" light
        /// (Equator's FAKE_SUN). A map without one (Bay5: the donor sun is controlled in LightingLab; AirPit, Bowl and Iceberg:
        /// no Directional light in any of their imported scenes) must not bind them, so no retired-key entry is needed
        /// later. The descriptor's SunPaths are the single source for "has an authored sun".
        /// </summary>
        internal static bool BindsAuthoredSunKeys(ArenaMapDescriptor map) => map.SunPaths.Length > 0;

        /// <summary>
        /// Default of <c>Lighting (&lt;key&gt;)/GlobalLightIntensityMultiplier</c> (point/spot lamps): 0.5 for every map, 1.0 for Railway Station.
        /// Railway Station: Arena lights its halls with lamps AND 162 active area lights (45 percent of the map's lights; work/tmp/v1-look/memo.md). At the time of the
        /// default below the port carried none of them, so at 0.5 the ticket hall, the upper level and the platform read near black at night; the area lights are built
        /// through EFT's AreaLight class since release 1.0.0 (<c>NativeAreaLights</c>, key AreaLights, on by default) and this default did not change with them. 1.5 was the lead's start value
        /// (2026-11-29, GPU-2 at 23:30 game time, build d451188; never released); the live A/B at the same three places was 1.0 dim but readable, 1.5 well lit,
        /// 2.0 bright like a lit station (the lead's observation). 1.0 is the author's value (user, 2026-11-29, after looking at the map at night):
        /// "Skybridge ist nachts etwas hell, habe den Wert auf 1,0 gesenkt und würde sagen der passt." The area lights are a separate path (NativeAreaLights) and this default stayed 1.0 with it (user, 2026-11-29: "Lampenwert 1,0 auf Skybridge kann bleiben").
        /// Existing developer configs hold 0.5 (revision 0) or 1.5 (revision 1): see <see cref="LampDefaultsModel"/>.
        /// </summary>
        internal static float LampMultiplier(string mapKey) => mapKey == ArenaMapRegistry.RailwayStation.Key ? 1.0f : 0.5f;

        /// <summary>true for the maps whose lamp default moved after an earlier default could have been saved (they carry the hidden <c>LampDefaultsRevision</c> key).</summary>
        internal static bool MigratesLampDefault(string mapKey) => mapKey == ArenaMapRegistry.RailwayStation.Key;
    }
}
