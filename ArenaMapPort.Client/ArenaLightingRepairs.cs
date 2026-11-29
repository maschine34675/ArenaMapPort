using System.Collections.Generic;
using System.Reflection;
using ArenaMapPort.Shared;
using BepInEx.Configuration;
using Comfort.Common;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace ArenaMapPort.Client
{
    /// <summary>
    /// fix-lighting-movement, item 2 — brightens the reported "extremely dark, silhouettes-only, even
    /// with a flashlight" raid. See docs/progress/fix-lighting-movement.md for the full root-cause
    /// chain against the investigator/verifier reports; short version:
    ///
    ///  - A real LevelSettings component DOES exist (AuthorScriptsScene.cs:74-86) and its
    ///    Awake()/OnPreCullCallback (decompiled LevelSettings.cs:166-171,240-263, re-read this pass)
    ///    DOES push RenderSettings.ambientMode=Flat / ambientLight=SkyColor(0.5,0.5,0.5) into the live
    ///    RenderSettings every camera pre-cull, all raid long — the "LevelSettings is simply absent"
    ///    premise some investigator reports started from (and the project context's own stale summary)
    ///    does not hold for the current source; two independent verifier passes both re-confirmed the
    ///    component's presence directly against AuthorScriptsScene.cs and the shipped bundle.
    ///  - RenderSettings.ambientIntensity has NO EFFECT while ambientMode==Flat (confirmed against
    ///    Unity's own scripting reference: "Unity scales the ambient light only when ambientMode is
    ///    Skybox... in the other ambient modes, Unity reads the ambient colors directly, so changing
    ///    this value has no effect") — so brightening LevelSettings.AmbientIntensity would silently do
    ///    nothing. This repair instead scales the actual color fields (SkyColor/EquatorColor/
    ///    GroundColor) that DO drive RenderSettings.ambientLight/ambientEquatorColor/ambientGroundColor
    ///    under Flat mode.
    ///  - A real Directional light ("FAKE_SUN" per lighting-data's UnityPy census) also exists, enabled,
    ///    intensity 1.7 — but with an unusually dim/desaturated authored color (~0.18,0.18,0.20, net
    ///    effective brightness ≈0.3 per channel).
    ///  - Whether Equator's dominant "p0/Reflective/Bumped Specular[SMap]" shader family (53.5% of
    ///    materials) actually SAMPLES the live ambient at all is unconfirmed either way (it is a
    ///    compiled shader, no source available; one verifier's bytecode string-scan found no
    ///    unity_SHAr/_EFT_Ambient reference in it, but flagged that scan itself as inconclusive) — so
    ///    this repair does not gamble everything on ambient alone. It brightens both plausible levers at
    ///    once (the flat ambient LevelSettings already drives, AND the real-time point/spot/directional
    ///    lights the shader is built to respond to via its own single-light `_LightColor0` term), each
    ///    independently tunable live, so a tester can isolate which one actually mattered without a
    ///    bundle rebuild.
    ///
    /// Every multiplier/blend defaults to a MODEST, SAFE uplift (never a blowout) rather than a pure
    /// no-op, per this task's brief ("brighten a black scene to a playable level without blowing out a
    /// correctly lit one") — and every one multiplies/blends from a captured ORIGINAL baseline (each
    /// LevelSettings color field's own authored value; each Light's own authored intensity/color), never
    /// from whatever the previous config change already produced, so repeated live edits via
    /// F12/ConfigurationManager never compound.
    ///
    /// Multimap generalization (docs/progress/multimap-generalize.md): every ConfigEntry set and every
    /// piece of per-raid captured state (LevelSettings baseline colors, per-Light baselines, fill-light
    /// GameObjects, the ambient-fallback-written flag) is now keyed per map instead of a single unkeyed
    /// instance. Equator keeps its exact pre-generalization config section name "Lighting (arena_equator)"
    /// and default values, so a user's already-tuned config values keep applying without a reset; Bay5
    /// gets its own section "Lighting (arena_bay5)" with the SAME defaults (no Bay5-specific tuning has
    /// been done yet — a playtest-based re-tune is future work, see docs/progress/multimap-generalize.md).
    /// Gated on <see cref="ArenaMapRaid.IsLoaded()"/> throughout — a complete no-op for every other map's
    /// raid. Every Light this touches is one actually authored in the CURRENT map's own owned scenes
    /// (found by walking each owned Scene's own root GameObjects, the same technique ShaderRebind.cs
    /// already uses for materials) — never the player's weapon flashlight/muzzle-flash lights or another
    /// bot's, which live under an entirely different (DontDestroyOnLoad/player) hierarchy.
    ///
    /// PLAN-TWO-MAPS light-culling item — <see cref="ApplyLights"/> writes <c>Light.intensity</c>
    /// directly, but on any Light that also carries a <c>CullingLightObject</c> sibling (Equator 472 /
    /// Bay5 186 of them, per the extractor's manifest counts) that write is only a one-frame illusion:
    /// <c>CullingLightObject.Awake</c> caches <c>float_1 = _useLightIntensityFromEditor ?
    /// _maxLightIntensity : _light.intensity</c> once (decompile CullingLightObject.cs), and from then on
    /// every call to <c>UpdateCullingObject</c> (its own distance/frustum fade update, driven off
    /// <see cref="CullingManager"/> — see the fallback EnvironmentRepairs.cs now creates) does
    /// <c>_light.intensity = float_1 * multiplier</c>, silently overwriting whatever this repair last set
    /// the moment the light's next fade update runs (immediately, if <c>CullingManager</c> is live and the
    /// light is visible/unfaded, since <c>multiplier</c> is then 1). <see cref="SyncCullingLightIntensity"/>
    /// keeps that cached <c>float_1</c> in lock-step with the exact same target value <see cref="ApplyLights"/>
    /// just wrote to <c>Light.intensity</c> — sun/global multipliers keep applying even once
    /// <c>CullingManager</c> starts pushing its own writes, and turning the master switch off restores
    /// <c>float_1</c> to the authored baseline too, via the same identity-multiplier codepath that already
    /// restores <c>Light.intensity</c> (<see cref="ApplyAll"/> passes multiplier 1 / blend 0 when
    /// <c>Enabled=false</c>, so no separate restore branch is needed). Known gap: a Light whose
    /// <c>CullingLightObject</c> has an enabled <c>LightFlicker</c> sibling (two on Equator) takes its
    /// intensity from <c>Flicker.ManualUpdate</c>'s own formula instead of <c>float_1</c>, so the
    /// multipliers do not reach those two lights. Reflection-only (private field,
    /// no public setter) — resolved once via <see cref="GetCullingLightFloat1Field"/> and logged-and-skipped
    /// if ever missing (BSG rename), same "log and skip a missing target" spirit as
    /// <see cref="HarmonyPatches.Verify"/>, so a missing field disables only this one sub-fix.
    /// </summary>
    internal static class ArenaLightingRepairs
    {
        // Shadowless directional fill pair (down + weaker up), parented to a GameObject in the current
        // map's Scripts scene so it unloads with the raid. Stand-in for EFT's missing deferred ambient
        // pass: the dominant p0/* shaders get their ambient from AmbientLight's "Custom Ambient" command
        // buffer (AmbientLight.cs:311, fed via SetSH by ToDController/TODSkySimple, ToDController.cs:265),
        // which does not exist in our scenes, so RenderSettings ambient alone never reaches them.
        const string FillLightName = "ArenaMapPort_FillLight";

        sealed class ConfigBundle
        {
            internal ConfigEntry<bool> Enabled;
            internal ConfigEntry<float> AmbientColorMultiplier;
            internal ConfigEntry<float> GlobalLightIntensityMultiplier;
            internal ConfigEntry<float> SunIntensityMultiplier;
            internal ConfigEntry<float> SunColorWhiteBlend;
            internal float SunIntensity => SunIntensityMultiplier != null ? EquatorProfiles.Value(SunIntensityMultiplier) : 1f;
            internal float SunWhiteBlend => SunColorWhiteBlend != null ? EquatorProfiles.Value(SunColorWhiteBlend) : 0f;
            internal ConfigEntry<float> FogDensity;
            internal ConfigEntry<float> FillLightIntensity;
            internal ConfigEntry<bool> SyncCullingLightIntensity;
            internal ConfigEntry<float> NightSunMultiplier;
        }

        struct LightBaseline
        {
            internal Light Light;
            internal float Intensity;
            internal Color Color;
            internal bool IsArtificialSun;
        }

        sealed class MapState
        {
            // --- LevelSettings baseline (captured once per raid, from the pristine authored values) ---
            internal bool LevelSettingsBaselineCaptured;
            internal Color BaseSkyColor;
            internal Color BaseEquatorColor;
            internal Color BaseGroundColor;

            // Set whenever ApplyAmbient() takes its defensive RenderSettings-direct fallback path — unlike
            // every other field this repair touches, RenderSettings is true global engine state, not
            // owned by any scene/component, so nothing naturally resets it when this map's scenes unload.
            // Tracked so OnSceneUnloaded knows whether it must restore RenderSettings.ambient* itself
            // before the next scene (which may or may not carry its own LevelSettings) runs.
            internal bool AmbientFallbackWritten;

            // --- Light baseline (captured once per raid, per Light actually found in this map's scenes) ---
            internal readonly List<LightBaseline> Lights = new List<LightBaseline>();

            internal Light FillDown;
            internal Light FillUp;
            internal float LastSunFactor = float.NaN;
        }

        static readonly Dictionary<string, ConfigBundle> _configs = new Dictionary<string, ConfigBundle>();
        static readonly Dictionary<string, MapState> _states = new Dictionary<string, MapState>();
        static bool _installed;

        internal static void Install()
        {
            if (_installed)
            {
                return;
            }
            _installed = true;

            foreach (var map in ArenaMapRegistry.All)
            {
                _configs[map.Key] = BindConfig(map);
                _states[map.Key] = new MapState();
            }

            SceneManager.sceneLoaded += OnSceneLoaded;
            SceneManager.sceneUnloaded += OnSceneUnloaded;
        }

        static ConfigBundle BindConfig(ArenaMapDescriptor map)
        {
            // Equator's section name is byte-identical to the pre-generalization literal
            // ("Lighting (arena_equator)", since map.Key == "arena_equator") — a user's already-tuned
            // config values keep applying without a config reset.
            string section = $"Lighting ({map.Key})";
            var cfg = new ConfigBundle();

            cfg.Enabled = Plugin.Instance.Settings.Bind(section, "Enabled", true,
                $"Enables authored light scaling, fallback ambient/fill and fog repair for {map.Key}. " +
                "Does not disable the weather rig, reflections, bloom, flares or other repairs in this section. Live.");

            cfg.AmbientColorMultiplier = Plugin.Instance.Settings.Bind(section, "AmbientColorMultiplier", 0.5f,
                new ConfigDescription(
                    "Multiplies LevelSettings' own authored ambient colors (Sky/Equator/Ground, each " +
                    "0.5 grey) before they reach RenderSettings. 1.0 = authored value (the dim flat grey " +
                    "fill from the 2026-09-14 dark playtest); 2.0 = full-bright white flat ambient. " +
                    "Fallback only: used when no donor weather rig is active. Live.",
                    new AcceptableValueRange<float>(0.2f, 6f)));

            cfg.GlobalLightIntensityMultiplier = Plugin.Instance.Settings.Bind(section, "GlobalLightIntensityMultiplier",
                MapLightingDefaults.LampMultiplier(map.Key),
                new ConfigDescription(
                    "Multiplies every non-directional (point/spot) Light's own authored intensity in this " +
                    "map's scenes. 1.0 = authored value." +
                    (MapLightingDefaults.MigratesLampDefault(map.Key) ? " Default 1.0 on this map (the author's value; Arena's area lights are built separately, see AreaLights)." : ""),
                    new AcceptableValueRange<float>(0.2f, 6f)));
            // before the change handlers below: the re-seed must not fire ReapplyIfLoaded into a half-built bundle
            MigrateLampDefault(map, section, cfg.GlobalLightIntensityMultiplier);

            // Only a map with an authored sun (descriptor SunPaths: Equator's FAKE_SUN) has a Directional light to
            // scale. Bay5 has none (the donor sun is controlled in LightingLab) and neither has AirPit (0
            // Directional lights in all five scenes), so neither binds these two keys; Bay5's old ones are listed
            // in RetiredConfiguration. Decided before the first AirPit bind so AirPit never saves them.
            if (MapLightingDefaults.BindsAuthoredSunKeys(map))
            {
                cfg.SunIntensityMultiplier = Plugin.Instance.Settings.Bind(section, "SunIntensityMultiplier", 0.2f,
                    new ConfigDescription(
                        "Multiplies the one Directional light's own authored intensity (Equator: \"FAKE_SUN\", " +
                        "1.7). 1.0 = authored value.",
                        new AcceptableValueRange<float>(0.2f, 8f)));

                cfg.SunColorWhiteBlend = Plugin.Instance.Settings.Bind(section, "SunColorWhiteBlend", 0.1f,
                    new ConfigDescription(
                        "Blends the Directional light's own dim/desaturated authored color toward white. " +
                        "0 = authored color unchanged, 1 = pure white.",
                        new AcceptableValueRange<float>(0f, 1f)));

                EquatorProfiles.Subscribe(cfg.SunIntensityMultiplier, (_, __) => ReapplyIfLoaded(map));
                EquatorProfiles.Subscribe(cfg.SunColorWhiteBlend, (_, __) => ReapplyIfLoaded(map));
            }

            cfg.FogDensity = Plugin.Instance.Settings.Bind(section, "FogDensity", 0f,
                new ConfigDescription(
                    "Density of a light grey distance fog (exponential squared). 0 = no fog. Around 0.01 is " +
                    "a light haze, 0.04 is roughly Arena's own authored fog.",
                    new AcceptableValueRange<float>(0f, 0.06f)));

            cfg.FillLightIntensity = Plugin.Instance.Settings.Bind(section, "FillLightIntensity", 0.2f,
                new ConfigDescription(
                    "Intensity of a shadowless directional fill light (from above, plus half as much from " +
                    "below) that stands in for EFT's missing ambient pass — the main lever if surfaces stay " +
                    "dark away from lamps. 0 = off. With a donor rig, requires KeepFillLight=true. Live.",
                    new AcceptableValueRange<float>(0f, 3f)));

            cfg.SyncCullingLightIntensity = Plugin.Instance.Settings.Bind(section, "SyncCullingLightIntensity", true,
                "Keeps CullingLightObject's own cached intensity field in step with the sun/global " +
                "multipliers above, on every Light that carries one. Without this, CullingLightObject's " +
                "own distance/frustum fade update (once CullingManager is running — see EnvironmentRepairs.cs' " +
                "fallback) overwrites Light.intensity back to the pre-repair authored value on its next " +
                "update. Independent of Enabled: stays on so the sync itself, not just the multipliers, " +
                "keeps applying live.");

            cfg.Enabled.SettingChanged += (_, __) => ReapplyIfLoaded(map);
            EquatorProfiles.Subscribe(cfg.FillLightIntensity, (_, __) => ReapplyIfLoaded(map));
            EquatorProfiles.Subscribe(cfg.AmbientColorMultiplier, (_, __) => ReapplyIfLoaded(map));
            EquatorProfiles.Subscribe(cfg.GlobalLightIntensityMultiplier, (_, __) => ReapplyIfLoaded(map));
            EquatorProfiles.Subscribe(cfg.FogDensity, (_, __) => ReapplyIfLoaded(map));
            cfg.SyncCullingLightIntensity.SettingChanged += (_, __) => ReapplyIfLoaded(map);
            if (map.SunPaths.Length > 0)
            {
                cfg.NightSunMultiplier = Plugin.Instance.Settings.Bind(section, "NightSunMultiplier", 0f,
                    new ConfigDescription("Remaining artificial sunlight at night: 0 = off, 0.1 = 10%, " +
                        "1 = original day/night-independent behavior. Follows the actual sky's sun visibility. " +
                        "Affects only the authored fake sun and its volume, not lamps or saved day multipliers. Applies live.",
                        new AcceptableValueRange<float>(0f, 1f)));
                EquatorProfiles.Subscribe(cfg.NightSunMultiplier, (_, __) => ReapplyIfLoaded(map));
            }

            return cfg;
        }

        // Once-only re-seed (LampDefaultsRevision, now 2, 2026-11-29): a saved value moves once, only when it equals the default of the file's SAVED revision
        // (Railway Station: revision 0 with 0.5, revision 1 with 1.5, both -> 1.0); any other value stays. LampDefaultsModel holds the table.
        // Same shape as EmissionCapRepairs.MigrateDefaults: bound through Settings, written through the entries (never an explicit save). Only maps with a migration bind the key.
        static void MigrateLampDefault(ArenaMapDescriptor map, string section, ConfigEntry<float> multiplier)
        {
            if (!MapLightingDefaults.MigratesLampDefault(map.Key))
            {
                return;
            }
            var revision = Plugin.Instance.Settings.Bind(section, "LampDefaultsRevision", 0,
                new ConfigDescription(
                    "Internal - once-only lamp default migration for this map (a saved GlobalLightIntensityMultiplier moves to the map's new default " +
                    "only when it equals the default of the revision it was saved under: 0.5 at revision 0, 1.5 at revision 1). Leave it alone.",
                    null, System.ComponentModel.BrowsableAttribute.No));
            if (revision.Value >= LampDefaultsModel.Revision)
            {
                return;
            }
            float before = multiplier.Value;
            bool moved = LampDefaultsModel.ValueMoves(revision.Value, before);
            if (moved)
            {
                multiplier.Value = MapLightingDefaults.LampMultiplier(map.Key);
            }
            revision.Value = LampDefaultsModel.Revision;
            Plugin.Log.LogDebug(moved
                ? $"[Lighting] {map.Key}: config re-seeded to lamp defaults revision {LampDefaultsModel.Revision} (GlobalLightIntensityMultiplier {before.ToString("0.0#", System.Globalization.CultureInfo.InvariantCulture)} -> {multiplier.Value.ToString("0.0#", System.Globalization.CultureInfo.InvariantCulture)})"
                : $"[Lighting] {map.Key}: lamp defaults revision {LampDefaultsModel.Revision} stamped (GlobalLightIntensityMultiplier {before.ToString("0.0#", System.Globalization.CultureInfo.InvariantCulture)} kept)");
        }

        static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            if (!ArenaMapRaid.IsOwnedScene(scene.name))
            {
                return;
            }

            // Scene is already registered with SceneManager by the time sceneLoaded fires (see
            // ArenaMapRaid's own doc comment), so CurrentMap resolves even on the Scripts scene's own
            // load event.
            var map = ArenaMapRaid.CurrentMap;
            if (map == null || !_states.TryGetValue(map.Key, out var state))
            {
                return;
            }

            CaptureLightsFromScene(scene, state, map);
            ApplyAll(map, logSummary: true);
        }

        static void OnSceneUnloaded(Scene scene)
        {
            // Stateless resolution (not ArenaMapRaid.CurrentMap) — see ArenaMapRaid's own doc comment
            // for why an unload handler must never depend on a shared mutable "current map" field.
            var map = ArenaMapRaid.MapForScriptsScene(scene.name);
            if (map == null || !_states.TryGetValue(map.Key, out var state))
            {
                return; // reset once per raid, on the raid's own Scripts-scene teardown
            }

            // RenderSettings.fog and (on the defensive fallback path only) RenderSettings.ambient* are
            // true global engine state, not scoped to any of our components — unlike LevelSettings'
            // own fields and each Light's intensity/color, nothing destroys them when this map's scenes
            // unload. In the common case the NEXT raid's own LevelSettings.Awake()/OnPostLoadingScene()
            // (decompile: LevelSettings.cs:166-171,173-185 -> ApplySettings() at :194-218) overwrites
            // these again before it matters — but a scene loaded between raids that carries no
            // LevelSettings of its own (e.g. a results/menu scene) would otherwise inherit whatever we
            // last wrote. Restore the authored no-op values explicitly so nothing outlives this raid.
            RenderSettings.fog = false; // AuthorScriptsScene.cs:83 authors LevelSettings.fog = false
            RenderSettings.fogDensity = 0f;
            RenderSettings.fogColor = new Color(0.5f, 0.5f, 0.5f, 1f); // Unity's default; fogMode stays valid
            if (state.AmbientFallbackWritten)
            {
                RenderSettings.ambientMode = AmbientMode.Flat;
                var authored = new Color(0.5f, 0.5f, 0.5f, 1f); // AuthorScriptsScene.cs:79-81
                RenderSettings.ambientLight = authored;
                RenderSettings.ambientSkyColor = authored;
                RenderSettings.ambientEquatorColor = authored;
                RenderSettings.ambientGroundColor = authored;
                state.AmbientFallbackWritten = false;
            }

            state.LevelSettingsBaselineCaptured = false;
            state.Lights.Clear(); // next raid gets fresh Light instances — old baselines would be stale/destroyed
            _lastCullingLightCount = 0;
            _lastEditorIntensityBaselines = 0;
            state.FillDown = null; // destroyed with the Scripts scene
            state.FillUp = null;
            state.LastSunFactor = float.NaN;
        }

        static void CaptureLightsFromScene(Scene scene, MapState state, ArenaMapDescriptor map)
        {
            foreach (var root in scene.GetRootGameObjects())
            {
                var lights = root.GetComponentsInChildren<Light>(true);
                for (int i = 0; i < lights.Length; i++)
                {
                    var light = lights[i];
                    // PLAN-TWO-MAPS item 7: Arena saves many Lights in their culled state (m_Intensity 0 —
                    // 60+ Equator 'BasePoint' lights) and CullingLightObject owns the real value
                    // (_useLightIntensityFromEditor ? _maxLightIntensity : Light.intensity, CullingLightObject.Awake).
                    // Capturing light.intensity there would bake 0 into the baseline, the multiplied target and
                    // the float_1 sync below, and keep those lights dark for the raid.
                    float authored = light.intensity;
                    var culling = light.GetComponent<CullingLightObject>();
                    if (culling != null) _lastCullingLightCount++;
                    if (culling != null && culling._useLightIntensityFromEditor)
                    {
                        authored = culling._maxLightIntensity;
                        _lastEditorIntensityBaselines++;
                    }
                    bool artificialSun = false;
                    if (scene.name == map.SunScene)
                    {
                        string path = light.name;
                        for (var parent = light.transform.parent; parent != null; parent = parent.parent)
                            path = parent.name + "/" + path;
                        artificialSun = System.Array.IndexOf(map.SunPaths, path) >= 0;
                    }
                    state.Lights.Add(new LightBaseline { Light = light, Intensity = authored,
                        Color = light.color, IsArtificialSun = artificialSun });
                }
            }
        }

        static void ReapplyIfLoaded(ArenaMapDescriptor map)
        {
            if (ArenaMapRaid.CurrentMap == map)
            {
                ApplyAll(map, logSummary: false);
            }
        }

        static void ApplyAll(ArenaMapDescriptor map, bool logSummary)
        {
            if (ArenaMapRaid.CurrentMap != map)
            {
                return;
            }
            var cfg = _configs[map.Key];
            var state = _states[map.Key];

            // Enabled=false applies neutral values instead of returning, so switching it off live
            // restores the authored look rather than freezing the last tuned state.
            bool on = cfg.Enabled.Value;
            bool levelSettingsFound = ApplyAmbient(state, on ? EquatorProfiles.Value(cfg.AmbientColorMultiplier) : 1f, on ? EquatorProfiles.Value(cfg.FogDensity) : 0f);
            int lightsApplied = ApplyLights(
                state,
                on ? EquatorProfiles.Value(cfg.GlobalLightIntensityMultiplier) : 1f,
                on ? cfg.SunIntensity : 1f,
                on ? cfg.SunWhiteBlend : 0f,
                cfg.SyncCullingLightIntensity.Value, SunFactor(cfg)); // independent of Enabled — see BindConfig's doc string
            state.LastSunFactor = float.NaN; // emit a diagnostic on the next sky update, including live setting changes
            // weather-rig-stage0: while a WeatherRig clone is active for this raid, its real
            // AmbientLight/_SHAr feeds ambient instead — this fill light becomes redundant (and can
            // visibly double up interior brightness), unless KeepFillLight explicitly asks to keep it.
            float fillLightIntensity = on ? EquatorProfiles.Value(cfg.FillLightIntensity) : 0f;
            if (on && WeatherRig.IsActiveForCurrentMap() && !WeatherRig.KeepFillLightForCurrentMap())
            {
                fillLightIntensity = 0f;
            }
            bool fillActive = ApplyFillLight(map, state, fillLightIntensity);

            if (logSummary)
            {
                Plugin.Log.LogDebug(
                    $"[Lighting] {map.Key} applied (Enabled={on}): LevelSettings-found={levelSettingsFound} " +
                    $"(ambientColorMultiplier={EquatorProfiles.Value(cfg.AmbientColorMultiplier):0.00}), {lightsApplied} light(s) " +
                    $"(globalMultiplier={EquatorProfiles.Value(cfg.GlobalLightIntensityMultiplier):0.00}, " +
                    $"sunMultiplier={cfg.SunIntensity:0.00}, sunWhiteBlend={cfg.SunWhiteBlend:0.00}), " +
                    $"fillLight={(fillActive ? EquatorProfiles.Value(cfg.FillLightIntensity).ToString("0.00") : "off")}, fogDensity={EquatorProfiles.Value(cfg.FogDensity):0.000}, " +
                    $"syncCullingLightIntensity={cfg.SyncCullingLightIntensity.Value} (cullingLights={_lastCullingLightCount}, " +
                    $"editorIntensityBaselines={_lastEditorIntensityBaselines})");
            }
        }

        // Returns whether the fill light is active. Created lazily inside the current map's Scripts scene.
        static bool ApplyFillLight(ArenaMapDescriptor map, MapState state, float intensity)
        {
            if (state.FillDown == null || state.FillUp == null)
            {
                if (intensity <= 0f)
                {
                    return false;
                }
                var scripts = SceneManager.GetSceneByName(map.ScriptsSceneName);
                if (!scripts.IsValid() || !scripts.isLoaded)
                {
                    return false;
                }
                var root = new GameObject(FillLightName);
                SceneManager.MoveGameObjectToScene(root, scripts);
                state.FillDown = CreateFillLight(root, "Down", Quaternion.Euler(90f, 0f, 0f));
                state.FillUp = CreateFillLight(root, "Up", Quaternion.Euler(-90f, 0f, 0f));
            }

            bool active = intensity > 0f;
            state.FillDown.enabled = active;
            state.FillUp.enabled = active;
            state.FillDown.intensity = intensity;
            state.FillUp.intensity = intensity * 0.5f;
            return active;
        }

        static Light CreateFillLight(GameObject root, string suffix, Quaternion rotation)
        {
            var go = new GameObject(FillLightName + "_" + suffix);
            go.transform.SetParent(root.transform, false);
            go.transform.rotation = rotation;
            var light = go.AddComponent<Light>();
            light.type = LightType.Directional;
            light.shadows = LightShadows.None;
            light.color = new Color(0.9f, 0.93f, 1f);
            return light;
        }

        // Returns true if a live LevelSettings singleton was found and tuned (the expected, confirmed
        // case — see class doc comment), false if it fell back to writing RenderSettings directly
        // (defensive only; should not happen given the component is authored and confirmed present).
        static bool ApplyAmbient(MapState state, float m, float fogDensity)
        {
            var levelSettings = Singleton<LevelSettings>.Instantiated ? Singleton<LevelSettings>.Instance : null;

            // weather-rig-stage0: TOD_Sky.UpdateFog (runs every LateUpdate once a rig is active) writes
            // ONLY RenderSettings.fogColor — never fogMode/fogDensity/the fog enabled flag (confirmed
            // directly from the decompiled switch body). Our own one-shot fogColor write would just be
            // silently overridden from the next frame onward, so skip writing it (and the LevelSettings
            // fogColor field, which only ever feeds ApplySettings()'s own one-shot push and is otherwise
            // inert once the rig owns the live value) while a rig is active — everything else here
            // (fogMode/fogDensity/the enabled flag, and every ambient color field) stays under this
            // repair's control regardless of rig state.
            bool ownFogColor = !WeatherRig.IsActiveForCurrentMap();

            // daytime-and-visuals F5 — confirmed double-ambient write: while a WeatherRig is active,
            // its own AmbientLight/_SHAr already feeds ambient every frame (ToDController.Update ->
            // AmbientLightScript.SetSH), and this repair's own SkyColor/EquatorColor/GroundColor push
            // below (which LevelSettings.OnPreCullCallback re-applies into RenderSettings.ambient* every
            // camera pre-cull) was landing UNGATED on top of it — live-confirmed as exactly 0.5x the
            // authored base ambient (ambientLight=(0.25,0.25,0.25) while this repair's own
            // AmbientColorMultiplier default is 0.5). ownFogColor (above) and the fill light
            // (ApplyFillLight/ApplyAll) already gate the same way; this closes the one remaining ungated
            // write.
            bool ownAmbientColor = !WeatherRig.IsActiveForCurrentMap();

            if (levelSettings != null)
            {
                // The authored LevelSettings leaves fogMode at default(FogMode) = 0 and fogColor black,
                // and ApplySettings copies both into RenderSettings (LevelSettings.cs:206-211). The FPS
                // camera's GlobalFog image effect ignores RenderSettings.fog and computes its fog factor
                // only for modes 1-3, so mode 0 yields factor 0: every non-sky pixel becomes fogColor
                // (black). Patch the LevelSettings fields too, since OnPostLoadingScene re-applies them.
                levelSettings.fogMode = FogMode.ExponentialSquared;
                levelSettings.fogDensity = fogDensity;
                if (ownFogColor)
                {
                    levelSettings.fogColor = FogColor;
                }
                levelSettings.fog = fogDensity > 0f;
                ApplyFog(fogDensity, ownFogColor);

                if (!state.LevelSettingsBaselineCaptured)
                {
                    state.BaseSkyColor = levelSettings.SkyColor;
                    state.BaseEquatorColor = levelSettings.EquatorColor;
                    state.BaseGroundColor = levelSettings.GroundColor;
                    state.LevelSettingsBaselineCaptured = true;
                }

                if (ownAmbientColor)
                {
                    levelSettings.SkyColor = ScaleColor(state.BaseSkyColor, m);
                    levelSettings.EquatorColor = ScaleColor(state.BaseEquatorColor, m);
                    levelSettings.GroundColor = ScaleColor(state.BaseGroundColor, m);
                }
                // LevelSettings.OnPreCullCallback (decompile, LevelSettings.cs:240-263) re-pushes these
                // exact fields into RenderSettings every camera pre-cull on its own — we only need to
                // update the fields it reads from. Fog is not re-pushed per frame, hence ApplyFog above.
                return true;
            }

            // Defensive fallback — belt-and-braces only, see class doc comment; keeps the raid from
            // being pitch black if LevelSettings is ever genuinely absent again (future scene change).
            state.AmbientFallbackWritten = true; // so OnSceneUnloaded knows to restore RenderSettings.ambient*
            RenderSettings.ambientMode = AmbientMode.Flat;
            var fallback = ScaleColor(new Color(0.5f, 0.5f, 0.5f, 1f), m);
            RenderSettings.ambientLight = fallback;
            RenderSettings.ambientSkyColor = fallback;
            RenderSettings.ambientEquatorColor = fallback;
            RenderSettings.ambientGroundColor = fallback;
            ApplyFog(fogDensity, ownFogColor);
            Plugin.Log.LogWarning("[Lighting] LevelSettings singleton not found at apply time — " +
                                   "wrote RenderSettings ambient directly as a fallback (should not happen; the " +
                                   "component is authored in AuthorScriptsScene.cs and was confirmed present in " +
                                   "the shipped bundle — see docs/progress/fix-lighting-movement.md).");
            return false;
        }

        // internal, not private: weather-rig-stage0's LightingDiagnosticProbe.ProbeWeatherRig reads this
        // side-by-side with TOD_Sky's own live fogColor to show which system last won the write.
        internal static readonly Color FogColor = new Color(0.62f, 0.66f, 0.70f, 1f);

        static void ApplyFog(float density, bool ownFogColor)
        {
            RenderSettings.fogMode = FogMode.ExponentialSquared;
            RenderSettings.fogDensity = density;
            if (ownFogColor)
            {
                RenderSettings.fogColor = FogColor;
            }
            RenderSettings.fog = density > 0f;
        }

        static int ApplyLights(MapState state, float globalMultiplier, float sunMultiplier, float sunWhiteBlend,
            bool syncCullingLightIntensity, float sunFactor)
        {
            var float1Field = syncCullingLightIntensity ? GetCullingLightFloat1Field() : null;

            int applied = 0;
            for (int i = 0; i < state.Lights.Count; i++)
            {
                var baseline = state.Lights[i];
                if (baseline.Light == null)
                {
                    continue; // destroyed/unloaded since capture
                }

                float target;
                if (baseline.Light.type == LightType.Directional)
                {
                    target = baseline.Intensity * sunMultiplier;
                    baseline.Light.color = Color.Lerp(baseline.Color, Color.white, sunWhiteBlend);
                }
                else
                {
                    target = baseline.Intensity * globalMultiplier;
                }
                if (baseline.IsArtificialSun)
                {
                    ApplyArtificialSun(baseline, target * sunFactor);
                    applied++;
                    continue;
                }
                baseline.Light.intensity = target;

                if (float1Field != null)
                {
                    // Only Lights that actually carry the sibling component are affected — most Arena
                    // lights on either map do (472/186 of them per the manifest), but not all.
                    var cullingLight = baseline.Light.GetComponent<CullingLightObject>();
                    if (cullingLight != null)
                    {
                        float1Field.SetValue(cullingLight, target);
                    }
                }

                applied++;
            }
            return applied;
        }

        static bool _syncSwitchedOnWarned;

        /// <summary>A node <see cref="SpawnGates"/> has just switched ON (an exit lamp's Point light, docs/progress/door-poses.md
        /// "Exit lamps"): the Light started inactive, so its <c>CullingLightObject.Awake</c> ran at that SetActive and re-cached
        /// <c>float_1 = _maxLightIntensity</c> (the authored 1.75), undoing the multiplier the scene-load pass wrote
        /// (<see cref="ApplyLights"/>), and the light would run at twice the brightness of the map's other lights. Writes the value
        /// <see cref="ApplyAll"/> writes (the same expression: the master switch off gives the identity multiplier, the
        /// culling sync only with <c>SyncCullingLightIntensity</c>) for the Lights below the node, directional and artificial-sun
        /// baselines excluded. Once per activation, never per frame; never throws into the caller (a drive coroutine).</summary>
        internal static void SyncSwitchedOn(Transform node)
        {
            try
            {
                var map = ArenaMapRaid.CurrentMap;
                if (node == null || map == null || !_states.TryGetValue(map.Key, out var state) || !_configs.TryGetValue(map.Key, out var cfg))
                {
                    return;
                }
                float multiplier = cfg.Enabled.Value ? EquatorProfiles.Value(cfg.GlobalLightIntensityMultiplier) : 1f;
                var float1Field = cfg.SyncCullingLightIntensity.Value ? GetCullingLightFloat1Field() : null;
                foreach (var light in node.GetComponentsInChildren<Light>(true))
                {
                    for (int i = 0; i < state.Lights.Count; i++)
                    {
                        var baseline = state.Lights[i];
                        if (baseline.Light != light)
                        {
                            continue;
                        }
                        if (baseline.IsArtificialSun || light.type == LightType.Directional)
                        {
                            break;
                        }
                        float target = baseline.Intensity * multiplier;
                        light.intensity = target;
                        var culling = float1Field != null ? light.GetComponent<CullingLightObject>() : null;
                        if (culling != null)
                        {
                            float1Field.SetValue(culling, target);
                        }
                        break;
                    }
                }
            }
            catch (System.Exception e)
            {
                if (_syncSwitchedOnWarned) return;
                _syncSwitchedOnWarned = true;
                Plugin.Log.LogWarning($"[Lighting] switched-on light not re-synced ({e.GetType().Name}: {e.Message}); an exit lamp may run brighter than the map's other lights");
            }
        }

        static float SunFactor(ConfigBundle cfg)
        {
            if (!cfg.Enabled.Value || cfg.NightSunMultiplier == null) return 1f;
            var sky = WeatherRig.IsActiveForCurrentMap() ? WeatherRig.ActiveRig?.Sky : null;
            float daylight = sky != null && sky.Initialized ? sky.SunVisibility :
                (TimeOfDayRepairs.ActiveFixedHour == 0 ? 0f : 1f);
            return Mathf.Lerp(EquatorProfiles.Value(cfg.NightSunMultiplier), 1f, daylight);
        }

        static float _nextSunUpdate;

        // Small, owned-light-only update; no repeated world searches or writes to ordinary lamps.
        // LateUpdate may observe the previous sky frame, which is harmless at this 0.5s cadence.
        internal static void UpdateArtificialSun()
        {
            if (Time.unscaledTime < _nextSunUpdate) return;
            _nextSunUpdate = Time.unscaledTime + 0.5f;
            var map = ArenaMapRaid.CurrentMap;
            if (map == null || map.SunPaths.Length == 0 || !_configs.TryGetValue(map.Key, out var cfg)) return;
            var state = _states[map.Key];
            float factor = SunFactor(cfg);
            if (Mathf.Abs(factor - state.LastSunFactor) < 0.001f) return;
            state.LastSunFactor = factor;
            foreach (var baseline in state.Lights)
            {
                if (!baseline.IsArtificialSun || baseline.Light == null) continue;
                float multiplier = !cfg.Enabled.Value ? 1f : baseline.Light.type == LightType.Directional
                    ? cfg.SunIntensity : EquatorProfiles.Value(cfg.GlobalLightIntensityMultiplier);
                float target = baseline.Intensity * multiplier * factor;
                ApplyArtificialSun(baseline, target);
                Plugin.Log.LogDebug($"[NightSun] {map.Key}/{baseline.Light.name}: " +
                    $"factor={factor:0.000} target={target:0.000} live={baseline.Light.intensity:0.000} " +
                    $"startHour={TimeOfDayRepairs.ActiveFixedHour}");
            }
        }

        static void ApplyArtificialSun(LightBaseline baseline, float target)
        {
            var light = baseline.Light;
            light.intensity = target;
            var culling = light.GetComponent<CullingLightObject>();
            var field = culling != null ? GetCullingLightFloat1Field() : null;
            if (field != null)
            {
                // Required even if general culling synchronization is disabled: otherwise the volume
                // returns to its old daylight value on the next culling update. Keep its native fade.
                field.SetValue(culling, target);
                if (CullingManager.Instance != null && culling.isActiveAndEnabled)
                    culling.UpdateCullingObject(culling.CalculateMultiplier(), culling.CalculateShadowMultiplier());
            }
            var volume = light.GetComponent<VolumetricLight>();
            if (volume != null && volume.isActiveAndEnabled) volume.CheckIntensity();
        }

        // Diagnostics for the summary line (PLAN-TWO-MAPS item 7): how many captured Lights carry a
        // CullingLightObject (472/186 with the v4 bundles, 0 with an older cached scenes bundle) and how many
        // baselines came from _maxLightIntensity instead of the saved Light.intensity.
        static int _lastCullingLightCount;
        static int _lastEditorIntensityBaselines;

        static FieldInfo _cullingLightFloat1Field;
        static bool _cullingLightFloat1FieldLookupDone;

        // CullingLightObject.float_1 (decompile CullingLightObject.cs) — private, no accessor. Cached
        // once; if the field is ever renamed/removed by a future game build this logs once and every
        // subsequent ApplyLights call simply skips the sync (same "log and skip a missing target" spirit
        // as HarmonyPatches.Verify — everything else in this repair keeps working).
        static FieldInfo GetCullingLightFloat1Field()
        {
            if (_cullingLightFloat1FieldLookupDone)
            {
                return _cullingLightFloat1Field;
            }
            _cullingLightFloat1FieldLookupDone = true;
            _cullingLightFloat1Field = typeof(CullingLightObject).GetField("float_1",
                BindingFlags.NonPublic | BindingFlags.Instance);
            if (_cullingLightFloat1Field == null)
            {
                Plugin.Log.LogWarning("[Lighting] CullingLightObject.float_1 field not found via " +
                                       "reflection (renamed/removed?) — SyncCullingLightIntensity will not run " +
                                       "this raid; every other lighting repair keeps applying.");
            }
            return _cullingLightFloat1Field;
        }

        static Color ScaleColor(Color c, float m)
        {
            return new Color(c.r * m, c.g * m, c.b * m, c.a);
        }
    }
}
