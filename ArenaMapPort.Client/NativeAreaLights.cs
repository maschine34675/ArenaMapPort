using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using ArenaMapPort.Shared;
using BepInEx.Configuration;
using Comfort.Common;
using EFT;
using EFT.CameraControl;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace ArenaMapPort.Client
{
    /// <summary>
    /// Arena's own area lights on every map that has some in its imported scenes (<see cref="ArenaMapDescriptor.HasAreaLights"/>: Equator, Air Pit, Bowl, Iceberg, Chop Shop, Block and Railway Station),
    /// ON by default (user, 2026-11-29: for all maps, the released ones included, intensity scale 1.0); the keys <c>Lighting (&lt;key&gt;)/AreaLights</c>, <c>AreaLightIntensity</c> and <c>AreaLightFade</c>
    /// are developer keys and no public option. Record: docs/progress/native-arealights.md.
    ///
    /// What vanilla and Arena do: Arena's scenes and EFT's own maps carry <c>AreaLight</c> components (EFT's own class, the same one: a soft box light drawn per camera from a command buffer at AfterImageEffectsOpaque
    /// by the shader Hidden/AreaLight) and, on most of them, a <c>CullingAdvancedLightObject</c> that fades the light's intensity out with the distance to the game camera. What the ported scene lacks: the importer
    /// carries the lamps (Unity lights, flares) but drops the AreaLight family, so a ported map has none of Arena's soft fill and wash light. What this does: for the staged
    /// <c>arealights/&lt;key&gt;/arealights.json</c> (tools/extract/extract_arealights.py: one row per active Arena light, world pose and every field) it builds one inactive GameObject per row under one unscaled
    /// root in the map's Scripts scene (MeshFilter, MeshRenderer, AreaLight, every field set, then activation, then <c>Init()</c>), once the scenes, the game camera with its AreaLightManager and EFT's light system
    /// exist, and fades each light's <c>m_Intensity</c> with the distance to the game camera by EFT's own formula (an owned per-frame loop: <c>CullingAdvancedLightObject</c> and <c>CullingManager</c> are never
    /// added or touched, so there is no first-frame flash and no dependence on the culling fallback). Rows whose Arena fade is dead (end not beyond start) are not built; the render source quad is forced off; spot
    /// and shadows stay off. The lossy scale: AreaLight.Init() forces only the light's OWN localScale to 1 and EFT draws the clip box and the frustum with transform.localToWorldMatrix, so a light under a scaled
    /// parent is scaled as a whole in Arena (Air Pit has three such rows: 0.773 and 1.4 twice); a row whose lossy scale differs from 1 by more than 1e-3 is therefore built under an owned holder object (a child of
    /// the root with the row's world pose and the row's lossy scale as its local scale) with the light as the holder's child at local identity, every other row without a holder. Lights that sit on a switched lamp (a switch-row node of the doors sidecar or a mode object) follow the original's
    /// <c>activeInHierarchy</c>. Teardown is at the game-stopping latch (or key off, scene unload, failure): snapshot every light's private <c>m_Cameras</c> buffers, disable the lights, release the buffers, destroy the objects,
    /// destroy own fallback meshes LAST (a destroyed mesh throws inside the global Camera.onPreCull delegate), restore the five global shader keywords, sweep the cameras for leftover owned buffers.
    /// This file never subscribes Camera.onPreCull itself (AreaLight does), never references CullingAdvancedLightObject or CullingManager, and never touches the Arena installation check.
    /// Negative lights are never built: the extractor drops every active, negative, non-follow row on every map by a pinned count (Equator 3, Bowl 1, Railway Station 2), and the parser refuses a file that carries
    /// one (<c>row:&lt;n&gt;:negative</c>; the field stays in schema 1 and is always false). On the
    /// host they made walkable places flat black boxes with a hard edge, the first-person weapon included, by day and at night (Equator's two WC rooms in round 1, Railway Station's waiting-hall strip in round 2);
    /// the probable cause is inferred, not checked against Arena: they subtract a light contribution that the port's lighting does not have. This rule is the lead's decision on host evidence.
    /// Bowl's one light goes by the same rule and was not looked at. Not modelled: EFT's optic rule in CullingAdvancedLightObject (with an optic enabled a fade multiplier of 0 becomes 1), so through a scope the lights
    /// beyond their fade distance stay off, as before the feature.
    /// Host evidence: the build recipe is the developer probe of 2026-11-29 on Railway Station (162 lights, 163 buffers at AfterImageEffectsOpaque, 0 warnings, the author looked at it). This shipped path ran on GPU-2 on
    /// 2026-11-29 (12:56 to 13:27) on all seven maps: built lines on every map, every release with leftovers=0 cleanupFailures=0 keywords=restored, 0 Warning or Error lines of the mod, the Chop Shop follow lights switching
    /// with the gate hold and release, Railway Station practically the same picture as the probe (mean luminance 1.5 to 3.9 percent lower, the probe built the dead-fade row at full intensity) and the frame cost about
    /// 0.1 to 0.13 ms (main hall 4.34 ms on against 4.21 ms off; Air Pit 5.15 against 5.04 ms). The holder path for scaled rows ran on GPU-2 in round 2 (2026-11-29, 14:04 to 14:13): Air Pit's built line reads scaled=3, the object inspector shows the three holder objects with scale 0.773 / 1.4 / 1.4 and the light as
    /// the one child, and the Chinese lamp's lit region is tighter than on the unscaled build (mean luminance plus 53 percent against off, the unscaled build plus 135 percent). Round 2 also ran Equator without its negative
    /// rows (built line rows=2 built=2 follow=2, the WC rooms as they are without area lights) and a scope view on Railway Station (M700, optic camera enabled): the lights were drawn through the optic camera's own command
    /// buffers (109 with the lights, 27 without) with no doubled or missing light and no artefact; 0 Warning or Error lines of the mod. Round 3 (14:46 to 14:57, the build without negative rows): Railway Station rows=160 built=159 dead=1 with the
    /// waiting-hall strip evenly lit by day and at night, Bowl rows=30 built=30, Chop Shop, Iceberg and Block as in round 1, vanilla Ground Zero and the hideout in the same process without any line or object of this file,
    /// 0 Warning or Error lines of the mod and no Unity Log entry that names it.
    /// </summary>
    internal static class NativeAreaLights
    {
        const string Tag = NativeAreaLightsModel.Tag;
        const string RunnerName = "ArenaMapPort AreaLights";
        const string RootName = "ArenaMapPort AreaLights Root";
        const string LightPrefix = "ArenaMapPort AreaLight ";
        const string HolderPrefix = "ArenaMapPort AreaLightHolder ";
        const string ShaderName = "Hidden/AreaLight";

        static readonly string[] Keywords = { "NEGATIVE", "AMBIENT", "SPOTLIGHT", "SPECULAR", "OPTICCAMERA" };

        static readonly Dictionary<string, ConfigEntry<bool>> Enabled = new Dictionary<string, ConfigEntry<bool>>();
        static readonly Dictionary<string, ConfigEntry<float>> Intensity = new Dictionary<string, ConfigEntry<float>>();
        static readonly Dictionary<string, ConfigEntry<bool>> Fade = new Dictionary<string, ConfigEntry<bool>>();
        static Runner _runner;
        static bool[] _loaded = new bool[0];
        static ArenaMapDescriptor _map;
        static FieldInfo _camerasField;

        internal static void Install()
        {
            foreach (var map in ArenaMapRegistry.All)
            {
                if (!map.HasAreaLights) continue;
                string section = "Lighting (" + map.Key + ")";
                Enabled[map.Key] = Plugin.Instance.Settings.Bind(section, "AreaLights", true,
                    "Arena's own area lights (the soft fill and wash light the importer does not carry over), built through EFT's AreaLight class. Live: off removes them, on builds them again.");
                Intensity[map.Key] = Plugin.Instance.Settings.Bind(section, "AreaLightIntensity", NativeAreaLightsModel.ScaleDefault,
                    new ConfigDescription("Multiplier on every area light's intensity (1 = Arena's value, 0 = none). Changes immediately.",
                        new AcceptableValueRange<float>(NativeAreaLightsModel.ScaleMin, NativeAreaLightsModel.ScaleMax)));
                Fade[map.Key] = Plugin.Instance.Settings.Bind(section, "AreaLightFade", true,
                    "Distance fade of each area light as Arena authored it (a light fades out between its start and end distance from the game camera). Off: every light at full intensity at any distance. Live.");
            }
            SceneManager.sceneLoaded += OnSceneLoaded;
            SceneManager.sceneUnloaded += OnSceneUnloaded;
        }

        static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            try
            {
                var map = ArenaMapRaid.MapForScriptsScene(scene.name);
                if (map != null && !Enabled.ContainsKey(map.Key)) _map = null; // another map's raid: nothing of this file runs
                if (map != null && Enabled.ContainsKey(map.Key))
                {
                    if (_runner != null) Object.DestroyImmediate(_runner.gameObject); // a runner of an earlier raid that never saw its unload
                    _map = map;
                    _loaded = new bool[map.AllSceneNames.Length];
                    for (int i = 0; i < _loaded.Length; i++) _loaded[i] = SceneManager.GetSceneByName(map.AllSceneNames[i]).isLoaded;
                    var go = new GameObject(RunnerName);
                    SceneManager.MoveGameObjectToScene(go, scene);
                    _runner = go.AddComponent<Runner>();
                    _runner.Begin(map);
                }
                if (_map != null)
                {
                    int at = Array.IndexOf(_map.AllSceneNames, scene.name);
                    if (at >= 0) _loaded[at] = true;
                }
            }
            catch (Exception e)
            {
                Plugin.Log.LogDebug($"{Tag} sceneLoaded handler: {e.GetType().Name}: {e.Message}");
            }
        }

        static void OnSceneUnloaded(Scene scene)
        {
            try
            {
                if (_map == null) return;
                int at = Array.IndexOf(_map.AllSceneNames, scene.name);
                if (at < 0) return;
                _loaded[at] = false;
                if (_runner != null) Object.DestroyImmediate(_runner.gameObject);
                if (scene.name == _map.ScriptsSceneName) _map = null;
            }
            catch (Exception e)
            {
                Plugin.Log.LogDebug($"{Tag} sceneUnloaded handler: {e.GetType().Name}: {e.Message}");
            }
        }

        /// <summary>Called by <see cref="CameraRepairHooks"/> after CameraManager.SetCamera on an owned map. A no-op without a runner (no flagged map, hideout, vanilla).</summary>
        internal static void OnCameraChanged()
        {
            Runner runner = _runner;
            if (runner == null) return;
            try { runner.CameraChanged(); }
            catch (Exception e) { Plugin.Log.LogDebug($"{Tag} camera change handling failed: {e.GetType().Name}: {e.Message}"); }
        }

        static bool AllScenesLoaded()
        {
            bool[] loaded = _loaded;
            if (loaded.Length == 0) return false;
            for (int i = 0; i < loaded.Length; i++)
            {
                if (!loaded[i]) return false;
            }
            return true;
        }

        // The grass repair's rule (NativeGrassRepairs.IsGameStopping), copied; this file has no dependency on grass internals.
        static bool IsGameStopping()
        {
            if (!Singleton<AbstractGame>.Instantiated) return false;
            GameStatus status = Singleton<AbstractGame>.Instance.Status;
            return status == GameStatus.Stopping || status == GameStatus.Stopped || status == GameStatus.SoftStopping;
        }

        sealed class Runner : MonoBehaviour
        {
            ArenaMapDescriptor _mapOfRaid;
            readonly NativeAreaLightsModel.State _state = new NativeAreaLightsModel.State();
            AreaLightsInputs _in;

            // Built lights (parallel arrays, no Transform call in the frame loop)
            AreaLight[] _lights = new AreaLight[0];
            float[] _px = new float[0], _py = new float[0], _pz = new float[0];
            float[] _rowI = new float[0], _fs2 = new float[0], _fe2 = new float[0], _cull2 = new float[0], _applied = new float[0];
            bool[] _hasFade = new bool[0], _off = new bool[0];
            // Follow rows: indices into the arrays above, the bound original (null = unbound) and the last enabled state written
            int[] _followIndex = new int[0];
            Transform[] _followOriginal = new Transform[0];
            bool[] _followEnabled = new bool[0];

            GameObject _root;
            Mesh _ownCube, _ownQuad;
            bool[] _savedKeywords;
            Shader _shader;
            string _shaderVia = "none";
            bool _shaderScanned;
            float _scale = NativeAreaLightsModel.ScaleDefault;
            bool _fade = true;

            internal void Begin(ArenaMapDescriptor map)
            {
                _mapOfRaid = map;
                _state.NewRaid();
                _shader = null;
                _shaderScanned = false;
            }

            string Key => _mapOfRaid.Key;

            void LateUpdate()
            {
                if (_mapOfRaid == null) return;
                try { Tick(); }
                catch (Exception ex) { Fail(ex); }
            }

            void OnDestroy()
            {
                try { Teardown(AreaLightsRelease.Scene); }
                catch (Exception ex) { Plugin.Log.LogDebug($"{Tag} teardown at destroy: {ex.GetType().Name}: {ex.Message}"); }
                if (_runner == this) _runner = null;
            }

            void Tick()
            {
                string key = _mapOfRaid.Key;
                bool keyOn = EquatorProfiles.Value(Enabled[key]);
                CameraManager manager = CameraManager.Exist ? CameraManager.Instance : null;
                Camera cam = manager != null ? manager.Camera : null;
                _in.InRaid = true;
                _in.KeyOn = keyOn;
                _in.ScenesLoaded = AllScenesLoaded();
                _in.CameraReady = cam != null;
                _in.GameStopping = IsGameStopping();
                _in.Now = Time.realtimeSinceStartup;
                _in.ManagerReady = true;
                _in.SystemReady = true;
                _in.ShaderReady = true;
                if (keyOn && _in.ScenesLoaded && _in.CameraReady && !_in.GameStopping && _state.NeedsDeepInputs) ReadDeepInputs(cam);

                switch (_state.Tick(in _in))
                {
                    case AreaLightsAction.Build:
                        Build(cam);
                        break;
                    case AreaLightsAction.Release:
                        Teardown(_state.ReleaseReason);
                        break;
                    case AreaLightsAction.GiveUp:
                        Plugin.Log.LogWarning(NativeAreaLightsModel.NotBuiltWarning(key, NativeAreaLightsModel.WaitTimeoutCode(_state.Missing)));
                        break;
                }
                if (_state.IsBuilt) FrameWork(cam, key);
            }

            /// <summary>The per-frame work of a built map: the live keys, the fade loop and the follow rows. Everything it calls is allocation-free.</summary>
            void FrameWork(Camera cam, string key)
            {
                float scale = NativeAreaLightsModel.ClampScale(EquatorProfiles.Value(Intensity[key]));
                bool fade = EquatorProfiles.Value(Fade[key]);
                if (scale != _scale)
                {
                    Plugin.Log.LogDebug(NativeAreaLightsModel.ScaleLine(key, _scale, scale));
                    _scale = scale;
                }
                if (fade != _fade)
                {
                    Plugin.Log.LogDebug(NativeAreaLightsModel.FadeLine(key, fade));
                    _fade = fade;
                }
                if (cam != null)
                {
                    Vector3 p = cam.transform.position;
                    ApplyFade(p.x, p.y, p.z, scale, fade);
                }
                UpdateFollow();
            }

            void ApplyFade(float cx, float cy, float cz, float scale, bool fade)
            {
                AreaLight[] lights = _lights;
                for (int i = 0; i < lights.Length; i++)
                {
                    AreaLight light = lights[i];
                    if (light == null) continue;
                    float multiplier = 1f;
                    if (fade && _hasFade[i])
                    {
                        float dx = _px[i] - cx, dy = _py[i] - cy, dz = _pz[i] - cz;
                        multiplier = NativeAreaLightsModel.FadeMultiplier(dx * dx + dy * dy + dz * dz, _fs2[i], _fe2[i], _cull2[i]);
                    }
                    float value = NativeAreaLightsModel.Settle(NativeAreaLightsModel.Intensity(_rowI[i], multiplier, scale), ref _off[i]);
                    if (value != _applied[i])
                    {
                        _applied[i] = value;
                        light.m_Intensity = value;
                    }
                }
            }

            void UpdateFollow()
            {
                for (int f = 0; f < _followIndex.Length; f++)
                {
                    Transform original = _followOriginal[f];
                    if (original == null) continue; // unbound (it keeps Arena's static state) or the original was destroyed (it keeps its last state)
                    bool active = original.gameObject.activeInHierarchy;
                    if (active == _followEnabled[f]) continue;
                    AreaLight light = _lights[_followIndex[f]];
                    if (light == null) continue;
                    _followEnabled[f] = active;
                    light.enabled = active;
                }
            }

            void ReadDeepInputs(Camera cam)
            {
                _in.ManagerReady = cam.GetComponent<AreaLightManager>() != null;
                _in.SystemReady = Singleton<IComponentSystem<BaseLight>>.Instantiated;
                _in.ShaderReady = ResolveShader() != null;
            }

            Shader ResolveShader()
            {
                if (_shader != null) return _shader;
                Shader found = Shader.Find(ShaderName);
                if (found != null)
                {
                    _shaderVia = "Find";
                    return _shader = found;
                }
                if (!_shaderScanned)
                {
                    _shaderScanned = true; // once per raid: the one scene-wide search of this file, never in the tick of a built map
                    foreach (Shader candidate in Resources.FindObjectsOfTypeAll<Shader>())
                    {
                        if (candidate != null && candidate.name == ShaderName)
                        {
                            _shaderVia = "scan";
                            return _shader = candidate;
                        }
                    }
                }
                return null;
            }

            void NotBuilt(string code)
            {
                Plugin.Log.LogWarning(NativeAreaLightsModel.NotBuiltWarning(Key, code));
                _state.BuildFailed();
            }

            void Fail(Exception ex)
            {
                string key = _mapOfRaid != null ? _mapOfRaid.Key : "?";
                try { Teardown(AreaLightsRelease.Failure); }
                catch (Exception inner) { Plugin.Log.LogDebug($"{Tag} teardown after failure: {inner.GetType().Name}: {inner.Message}"); }
                _state.Fail();
                Plugin.Log.LogWarning(NativeAreaLightsModel.FailureWarning(key, ex.GetType().Name, ex.Message));
            }

            // ---- build ---------------------------------------------------------------------------------------------------------------------

            void Build(Camera cam)
            {
                string key = Key;
                var timer = Stopwatch.StartNew();
                string path = Path.Combine(Path.GetDirectoryName(typeof(NativeAreaLights).Assembly.Location), "arealights", key, "arealights.json");
                var info = new FileInfo(path);
                if (!info.Exists)
                {
                    NotBuilt(NativeAreaLightsModel.FileCode(null));
                    return;
                }
                if (info.Length > NativeAreaLightsModel.MaxFileBytes)
                {
                    NotBuilt(NativeAreaLightsModel.FileCode("too-large"));
                    return;
                }
                AreaLightFile file;
                string refusal;
                if (!NativeAreaLightsModel.TryParse(File.ReadAllText(path), key, out file, out refusal))
                {
                    NotBuilt(NativeAreaLightsModel.FileCode(refusal));
                    return;
                }
                AreaLightPlan plan = NativeAreaLightsModel.MakePlan(file);
                if (plan.Built.Count == 0)
                {
                    NotBuilt("no-lights");
                    return;
                }
                if (!Singleton<IComponentSystem<BaseLight>>.Instantiated)
                {
                    NotBuilt("no-system");
                    return;
                }
                if (cam == null || cam.GetComponent<AreaLightManager>() == null)
                {
                    NotBuilt("no-manager");
                    return;
                }
                Shader shader = ResolveShader();
                if (shader == null)
                {
                    NotBuilt("shader-missing");
                    return;
                }
                try
                {
                    int built = BuildLights(plan, shader, cam);
                    if (built == 0)
                    {
                        Teardown(AreaLightsRelease.Failure);
                        NotBuilt("build-exception:no light could be built");
                        return;
                    }
                    timer.Stop();
                    _state.BuildSucceeded();
                    Plugin.Log.LogDebug(NativeAreaLightsModel.BuiltLine(key, plan, built, _ownCube != null || _ownQuad != null, _fade, _scale, timer.ElapsedMilliseconds, _shaderVia));
                }
                catch (Exception ex)
                {
                    try { Teardown(AreaLightsRelease.Failure); }
                    catch (Exception inner) { Plugin.Log.LogDebug($"{Tag} teardown after a failed build: {inner.GetType().Name}: {inner.Message}"); }
                    NotBuilt("build-exception:" + ex.GetType().Name + ": " + ex.Message);
                }
            }

            int BuildLights(AreaLightPlan plan, Shader shader, Camera cam)
            {
                string key = Key;
                if (_camerasField == null) _camerasField = typeof(AreaLight).GetField("m_Cameras", BindingFlags.Instance | BindingFlags.NonPublic);
                if (_camerasField == null) throw new MissingFieldException("AreaLight.m_Cameras");
                Scene scene = SceneManager.GetSceneByName(_mapOfRaid.ScriptsSceneName);
                if (!scene.IsValid() || !scene.isLoaded) throw new InvalidOperationException("the map's Scripts scene is not loaded");

                Mesh cube = Resources.GetBuiltinResource<Mesh>("Cube.fbx");
                Mesh quad = Resources.GetBuiltinResource<Mesh>("Quad.fbx");
                if (cube == null) cube = _ownCube = MakeCube();
                if (quad == null) quad = _ownQuad = MakeQuad();
                if (cube == null || quad == null) throw new InvalidOperationException("mesh-missing");

                _savedKeywords = new bool[Keywords.Length];
                for (int i = 0; i < Keywords.Length; i++) _savedKeywords[i] = Shader.IsKeywordEnabled(Keywords[i]);

                _scale = NativeAreaLightsModel.ClampScale(EquatorProfiles.Value(Intensity[key]));
                _fade = EquatorProfiles.Value(Fade[key]);
                Vector3 camPosition = cam.transform.position;

                _root = new GameObject(RootName);
                SceneManager.MoveGameObjectToScene(_root, scene);

                int count = plan.Built.Count;
                var lights = new AreaLight[count];
                _lights = lights; // assigned at once so a throw anywhere below still tears down the lights built so far (the tail stays null)
                var rowRefs = new AreaLightRow[count];
                var px = new float[count]; var py = new float[count]; var pz = new float[count];
                var rowI = new float[count]; var fs2 = new float[count]; var fe2 = new float[count]; var cull2 = new float[count]; var applied = new float[count];
                var hasFade = new bool[count]; var off = new bool[count];
                int n = 0, failed = 0;
                string firstFailure = null;
                foreach (AreaLightRow row in plan.Built)
                {
                    GameObject go = null;
                    GameObject holder = null;
                    try
                    {
                        go = new GameObject(LightPrefix + key + " " + row.Id);
                        go.SetActive(false);
                        if (row.NeedsHolder)
                        {
                            // Arena's light sits under a scaled parent and EFT draws with localToWorldMatrix (Init() resets only the light's own scale): the holder carries the row's world pose and lossy scale, the light stays at local identity
                            holder = new GameObject(HolderPrefix + key + " " + row.Id);
                            holder.transform.SetParent(_root.transform, false);
                            holder.transform.position = new Vector3(row.PositionX, row.PositionY, row.PositionZ);
                            holder.transform.rotation = new Quaternion(row.RotationX, row.RotationY, row.RotationZ, row.RotationW);
                            holder.transform.localScale = new Vector3(row.ScaleX, row.ScaleY, row.ScaleZ);
                            go.transform.SetParent(holder.transform, false);
                            go.transform.localPosition = Vector3.zero;
                            go.transform.localRotation = Quaternion.identity;
                        }
                        else
                        {
                            go.transform.SetParent(_root.transform, false);
                            go.transform.position = new Vector3(row.PositionX, row.PositionY, row.PositionZ);
                            go.transform.rotation = new Quaternion(row.RotationX, row.RotationY, row.RotationZ, row.RotationW);
                        }
                        go.AddComponent<MeshFilter>();
                        MeshRenderer renderer = go.AddComponent<MeshRenderer>();
                        renderer.shadowCastingMode = ShadowCastingMode.Off;
                        renderer.receiveShadows = false;
                        AreaLight light = go.AddComponent<AreaLight>();
                        light.m_Quad = quad;
                        light.m_Cube = cube;
                        light.m_ProxyShader = shader;
                        light.m_Color = new Color(row.ColorR, row.ColorG, row.ColorB, 1f); // alpha 1 like the proven probe: GetColor scales alpha by the intensity in the linear branch, and 8 Chop Shop rows carry 0.949
                        light.size = row.Size;
                        light.length = row.Length;
                        light.depth = row.Depth;
                        light.m_ClipBoxSize = new Vector3(row.ClipX, row.ClipY, row.ClipZ);
                        light.m_Angle = row.Angle;
                        light.m_Hardness = row.Hardness;
                        light.m_SpecularScale = row.SpecularScale;
                        light.m_Specular = row.Specular;
                        light.m_Ambient = row.Ambient;
                        light.m_Negative = row.Negative;
                        light.m_RenderSource = false;
                        light.m_Spot = false;
                        light.m_Shadows = false;

                        float multiplier = 1f;
                        float fsq = 0f, feq = 0f, cq = 0f;
                        if (row.HasFade)
                        {
                            fsq = row.FadeStart * row.FadeStart;
                            feq = row.FadeEnd * row.FadeEnd;
                            cq = row.FadeCull * row.FadeCull;
                            if (_fade)
                            {
                                float dx = row.PositionX - camPosition.x, dy = row.PositionY - camPosition.y, dz = row.PositionZ - camPosition.z;
                                multiplier = NativeAreaLightsModel.FadeMultiplier(dx * dx + dy * dy + dz * dz, fsq, feq, cq);
                            }
                        }
                        bool lightOff = false;
                        float initial = NativeAreaLightsModel.Settle(NativeAreaLightsModel.Intensity(row.Intensity, multiplier, _scale), ref lightOff);
                        light.m_Intensity = initial;
                        go.SetActive(true);
                        if (!light.Init()) throw new InvalidOperationException("AreaLight.Init() returned false after activation");

                        lights[n] = light;
                        rowRefs[n] = row;
                        px[n] = row.PositionX; py[n] = row.PositionY; pz[n] = row.PositionZ;
                        rowI[n] = row.Intensity; fs2[n] = fsq; fe2[n] = feq; cull2[n] = cq;
                        hasFade[n] = row.HasFade; off[n] = lightOff; applied[n] = initial;
                        n++;
                    }
                    catch (Exception ex)
                    {
                        failed++;
                        if (firstFailure == null) firstFailure = ex.GetType().Name + ": " + ex.Message;
                        if (go != null) Object.Destroy(go);
                        if (holder != null) Object.Destroy(holder);
                    }
                }
                if (failed > 0) Plugin.Log.LogWarning(NativeAreaLightsModel.RowFailuresWarning(key, failed, plan.Built.Count, firstFailure));

                Array.Resize(ref lights, n); Array.Resize(ref rowRefs, n);
                Array.Resize(ref px, n); Array.Resize(ref py, n); Array.Resize(ref pz, n);
                Array.Resize(ref rowI, n); Array.Resize(ref fs2, n); Array.Resize(ref fe2, n); Array.Resize(ref cull2, n); Array.Resize(ref applied, n);
                Array.Resize(ref hasFade, n); Array.Resize(ref off, n);
                _lights = lights; _px = px; _py = py; _pz = pz; _rowI = rowI; _fs2 = fs2; _fe2 = fe2; _cull2 = cull2; _applied = applied; _hasFade = hasFade; _off = off;
                if (n > 0) BindFollowRows(rowRefs);
                return n;
            }

            /// <summary>
            /// Follow rows (a light on a switched lamp): the original scene object is found by collecting every child of the path's names at every level and choosing with
            /// <see cref="NativeMultiFlareSourceModel.Choose"/> (nearest free candidate within 0.02 m of the row's position). Bound: the light follows the original's activeInHierarchy.
            /// Unbound: the light stays in Arena's state at export (one Warning per map). Non-follow rows are never resolved.
            /// </summary>
            void BindFollowRows(AreaLightRow[] rows)
            {
                int followCount = 0;
                for (int i = 0; i < rows.Length; i++) if (rows[i].Follow) followCount++;
                _followIndex = new int[followCount];
                _followOriginal = new Transform[followCount];
                _followEnabled = new bool[followCount];
                if (followCount == 0) return;
                var candidates = new Dictionary<string, Transform[]>();
                var points = new Dictionary<string, FlarePoint[]>();
                var taken = new Dictionary<string, HashSet<int>>();
                var roots = new Dictionary<string, GameObject[]>();
                int f = 0, unbound = 0;
                for (int i = 0; i < rows.Length; i++)
                {
                    AreaLightRow row = rows[i];
                    if (!row.Follow) continue;
                    _followIndex[f] = i;
                    string id = row.Scene + "|" + row.Path;
                    Transform[] objects;
                    if (!candidates.TryGetValue(id, out objects))
                    {
                        objects = Array.IndexOf(_mapOfRaid.AllSceneNames, row.Scene) >= 0 ? Candidates(row.Scene, row.Path, roots) : new Transform[0];
                        candidates[id] = objects;
                        var set = new FlarePoint[objects.Length];
                        for (int c = 0; c < objects.Length; c++) set[c] = new FlarePoint(objects[c].position.x, objects[c].position.y, objects[c].position.z);
                        points[id] = set;
                        taken[id] = new HashSet<int>();
                    }
                    FlareSourceChoice choice = NativeMultiFlareSourceModel.Choose(points[id], new FlarePoint(row.PositionX, row.PositionY, row.PositionZ), taken[id]);
                    bool enabled;
                    if (choice.Outcome == FlareSourceOutcome.Bound)
                    {
                        taken[id].Add(choice.Index);
                        _followOriginal[f] = objects[choice.Index];
                        enabled = objects[choice.Index].gameObject.activeInHierarchy;
                    }
                    else
                    {
                        unbound++;
                        enabled = row.ActiveInHierarchy;
                    }
                    _followEnabled[f] = enabled;
                    if (!enabled) _lights[i].enabled = false;
                    f++;
                }
                if (unbound > 0) Plugin.Log.LogWarning(NativeAreaLightsModel.UnboundFollowWarning(Key, unbound, followCount));
            }

            static Transform[] Candidates(string sceneName, string path, Dictionary<string, GameObject[]> rootCache)
            {
                string[] parts = path.Split('/');
                GameObject[] roots;
                if (!rootCache.TryGetValue(sceneName, out roots)) rootCache[sceneName] = roots = SceneManager.GetSceneByName(sceneName).GetRootGameObjects();
                var current = new List<Transform>();
                foreach (GameObject root in roots) if (root.name == parts[0]) current.Add(root.transform);
                for (int i = 1; i < parts.Length && current.Count > 0; i++)
                {
                    var next = new List<Transform>();
                    foreach (Transform parent in current)
                        for (int c = 0; c < parent.childCount; c++)
                        {
                            Transform child = parent.GetChild(c);
                            if (child.name == parts[i]) next.Add(child);
                        }
                    current = next;
                }
                return current.ToArray();
            }

            // ---- camera change -------------------------------------------------------------------------------------------------------------

            /// <summary>
            /// A replaced game camera needs no rebuild (each light creates its buffer per camera in its own PreCull). Re-checks the camera's AreaLightManager once and sweeps the lights'
            /// m_Cameras entries of destroyed cameras: their buffers are released and the keys removed.
            /// </summary>
            internal void CameraChanged()
            {
                if (_mapOfRaid == null || !_state.IsBuilt) return;
                CameraManager manager = CameraManager.Exist ? CameraManager.Instance : null;
                Camera cam = manager != null ? manager.Camera : null;
                bool hasManager = cam != null && cam.GetComponent<AreaLightManager>() != null;
                int swept = 0;
                if (_camerasField != null)
                {
                    var deadKeys = new List<Camera>();
                    for (int i = 0; i < _lights.Length; i++)
                    {
                        if (_lights[i] == null) continue;
                        var dict = _camerasField.GetValue(_lights[i]) as Dictionary<Camera, CommandBuffer>;
                        if (dict == null || dict.Count == 0) continue;
                        deadKeys.Clear();
                        foreach (var pair in dict) if (pair.Key == null) deadKeys.Add(pair.Key);
                        foreach (Camera dead in deadKeys)
                        {
                            CommandBuffer buffer;
                            if (dict.TryGetValue(dead, out buffer) && buffer != null) buffer.Release();
                            dict.Remove(dead);
                            swept++;
                        }
                    }
                }
                Plugin.Log.LogDebug(NativeAreaLightsModel.CameraChangedLine(Key, hasManager, swept));
            }

            // ---- teardown ------------------------------------------------------------------------------------------------------------------

            /// <summary>
            /// Idempotent; every resource releases in its own try block. Order: snapshot of every light's private m_Cameras buffers (a disabled light clears them) -> lights disabled -> buffers released ->
            /// objects and root destroyed -> own meshes destroyed LAST -> keywords restored -> cameras swept for owned buffers that are still attached.
            /// </summary>
            void Teardown(AreaLightsRelease reason)
            {
                bool anything = _lights.Length > 0 || _root != null || _ownCube != null || _ownQuad != null || _savedKeywords != null;
                if (!anything) return;
                string key = _mapOfRaid != null ? _mapOfRaid.Key : "?";
                int lightCount = _lights.Length, failures = 0, leftovers = 0;
                var buffers = new List<CommandBuffer>();
                var cameras = new List<Camera>();

                try { Snapshot(buffers, cameras); }
                catch (Exception) { failures++; }
                for (int i = 0; i < _lights.Length; i++)
                {
                    try { if (_lights[i] != null) _lights[i].enabled = false; }
                    catch (Exception) { failures++; }
                }
                foreach (CommandBuffer buffer in buffers)
                {
                    try { buffer.Release(); }
                    catch (Exception) { failures++; }
                }
                for (int i = 0; i < _lights.Length; i++)
                {
                    try { if (_lights[i] != null) Object.Destroy(_lights[i].gameObject); }
                    catch (Exception) { failures++; }
                }
                try { if (_root != null) Object.Destroy(_root); }
                catch (Exception) { failures++; }
                try { if (_ownCube != null) Object.Destroy(_ownCube); }
                catch (Exception) { failures++; }
                try { if (_ownQuad != null) Object.Destroy(_ownQuad); }
                catch (Exception) { failures++; }
                try
                {
                    if (_savedKeywords != null)
                    {
                        for (int i = 0; i < Keywords.Length; i++)
                        {
                            if (_savedKeywords[i]) Shader.EnableKeyword(Keywords[i]);
                            else Shader.DisableKeyword(Keywords[i]);
                        }
                    }
                }
                catch (Exception) { failures++; }
                try { leftovers = Sweep(cameras); }
                catch (Exception) { failures++; }

                _lights = new AreaLight[0];
                _px = new float[0]; _py = new float[0]; _pz = new float[0];
                _rowI = new float[0]; _fs2 = new float[0]; _fe2 = new float[0]; _cull2 = new float[0]; _applied = new float[0];
                _hasFade = new bool[0]; _off = new bool[0];
                _followIndex = new int[0]; _followOriginal = new Transform[0]; _followEnabled = new bool[0];
                _root = null;
                _ownCube = null;
                _ownQuad = null;
                _savedKeywords = null;

                Plugin.Log.LogDebug(NativeAreaLightsModel.ReleasedLine(key, reason, lightCount, buffers.Count, leftovers, failures));
                if (leftovers > 0 || failures > 0) Plugin.Log.LogWarning(NativeAreaLightsModel.CleanupWarning(key, leftovers, failures));
            }

            void Snapshot(List<CommandBuffer> buffers, List<Camera> cameras)
            {
                if (_camerasField == null) return;
                for (int i = 0; i < _lights.Length; i++)
                {
                    if (_lights[i] == null) continue;
                    var dict = _camerasField.GetValue(_lights[i]) as Dictionary<Camera, CommandBuffer>;
                    if (dict == null) continue;
                    foreach (var pair in dict)
                    {
                        if (pair.Value != null && !buffers.Contains(pair.Value)) buffers.Add(pair.Value);
                        if (pair.Key != null && !cameras.Contains(pair.Key)) cameras.Add(pair.Key);
                    }
                }
            }

            /// <summary>The check behind the release: every owned buffer is named like its light (AreaLight names the buffer after its GameObject), so any buffer with the prefix on the game, optic or snapshot cameras is a leftover.</summary>
            static int Sweep(List<Camera> cameras)
            {
                if (CameraManager.Exist)
                {
                    CameraManager manager = CameraManager.Instance;
                    if (manager.Camera != null && !cameras.Contains(manager.Camera)) cameras.Add(manager.Camera);
                    var optic = manager.OpticCameraManager;
                    if (optic != null && optic.Camera != null && !cameras.Contains(optic.Camera)) cameras.Add(optic.Camera);
                }
                int leftovers = 0;
                foreach (Camera camera in cameras)
                {
                    if (camera == null) continue;
                    foreach (CommandBuffer buffer in camera.GetCommandBuffers(CameraEvent.AfterImageEffectsOpaque))
                    {
                        if (buffer == null || buffer.name == null || !buffer.name.StartsWith(LightPrefix, StringComparison.Ordinal)) continue;
                        camera.RemoveCommandBuffer(CameraEvent.AfterImageEffectsOpaque, buffer);
                        buffer.Release();
                        leftovers++;
                    }
                }
                return leftovers;
            }

            // Fallbacks when the builtin resources do not resolve by name: a unit cube about the origin and a four-vertex quad (the probe's).
            static Mesh MakeCube()
            {
                var m = new Mesh { name = "ArenaMapPort AreaLight Cube" };
                m.vertices = new[]
                {
                    new Vector3(-.5f, -.5f, -.5f), new Vector3(.5f, -.5f, -.5f), new Vector3(.5f, .5f, -.5f), new Vector3(-.5f, .5f, -.5f),
                    new Vector3(-.5f, -.5f, .5f), new Vector3(.5f, -.5f, .5f), new Vector3(.5f, .5f, .5f), new Vector3(-.5f, .5f, .5f),
                };
                m.triangles = new[]
                {
                    0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 3, 7, 6, 3, 6, 2, 0, 4, 7, 0, 7, 3, 1, 2, 6, 1, 6, 5,
                };
                m.RecalculateBounds();
                return m;
            }

            static Mesh MakeQuad()
            {
                var m = new Mesh { name = "ArenaMapPort AreaLight Quad" };
                m.vertices = new[] { new Vector3(-.5f, -.5f, 0f), new Vector3(.5f, -.5f, 0f), new Vector3(-.5f, .5f, 0f), new Vector3(.5f, .5f, 0f) };
                m.triangles = new[] { 0, 2, 1, 2, 3, 1 };
                m.RecalculateBounds();
                return m;
            }
        }
    }
}
