#nullable disable
using System;
using System.Collections.Generic;
using System.Globalization;
using Newtonsoft.Json.Linq;

namespace ArenaMapPort.Client
{
    /// <summary>One light of the staged arealights.json (schema 1), reduced to what the client reads. Unity-free: floats only.</summary>
    internal sealed class AreaLightRow
    {
        internal string Id, Scene, Path, Group;
        internal float PositionX, PositionY, PositionZ;
        /// <summary>The row's lossy scale (Arena's world scale of the owner at export). EFT draws a light with transform.localToWorldMatrix, so a scaled parent scales the whole light; see <see cref="NeedsHolder"/>.</summary>
        internal float ScaleX = 1f, ScaleY = 1f, ScaleZ = 1f;
        internal float RotationX, RotationY, RotationZ, RotationW;
        /// <summary>Arena's value of the owner's activeInHierarchy at export; a follow row that cannot be bound keeps this state.</summary>
        internal bool ActiveInHierarchy;
        /// <summary>The light is switched with its scene object (a switch-row node of the doors sidecar or a mode object): the client follows the original's activeInHierarchy.</summary>
        internal bool Follow;
        /// <summary>The EFFECTIVE intensity: the fade component's maximum when it has one and it is not negative, else the AreaLight's own value.</summary>
        internal float Intensity;
        internal float AreaIntensity;
        internal float Size, Length, Depth;
        internal float ClipX, ClipY, ClipZ;
        internal float Angle, Hardness, SpecularScale;
        internal float ColorR, ColorG, ColorB, ColorA;
        internal bool Ambient, Negative, Specular;
        /// <summary>Arena's value; the client forces it off and counts the rows where it was on.</summary>
        internal bool RenderSource;
        /// <summary>Raw undecoded word 34 of Arena's record: audit only, ignored (spot and shadows stay off).</summary>
        internal int Flag34;
        internal bool HasFade;
        internal float FadeStart, FadeEnd, FadeCull;

        /// <summary>A fade whose end does not lie beyond its start: in EFT's formula the multiplier is 0 at every distance. Kept in the file for audit, never built.</summary>
        internal bool IsDeadFade => HasFade && !(FadeEnd > FadeStart);

        /// <summary>
        /// The row needs a scaled holder object: any component of the lossy scale differs from 1 by more than <see cref="NativeAreaLightsModel.HolderScaleTolerance"/>.
        /// AreaLight.Init() resets only the light's OWN localScale, so the scale of a parent stays in the draw matrix (Arena: Air Pit's three lights under scaled lamp parents).
        /// </summary>
        internal bool NeedsHolder =>
            Math.Abs(ScaleX - 1f) > NativeAreaLightsModel.HolderScaleTolerance || Math.Abs(ScaleY - 1f) > NativeAreaLightsModel.HolderScaleTolerance
            || Math.Abs(ScaleZ - 1f) > NativeAreaLightsModel.HolderScaleTolerance;
    }

    /// <summary>The nine counters of the file's census object (the extractor writes them; the validator checks them against the rows).</summary>
    internal sealed class AreaLightCensus
    {
        internal int SourceAreaLights, SourceActive, PackageRows, FollowRows, Twins, MissingInPackage, DeadFadeRows, NoFadeRows, RenderSourceTrue;
    }

    internal sealed class AreaLightFile
    {
        internal string MapKey;
        internal AreaLightCensus Census;
        internal List<AreaLightRow> Rows;
    }

    /// <summary>What the client will build from a file: the rows without the dead-fade ones, and the counters of the Debug line.</summary>
    internal sealed class AreaLightPlan
    {
        internal readonly List<AreaLightRow> Built = new List<AreaLightRow>();
        internal int Rows, Dead, RenderSourceDropped, Follow, NoFade, BigBoxes, Scaled;
    }

    internal enum AreaLightsPhase { Idle, Waiting, Built, Failed }

    internal enum AreaLightsAction { None, Build, Release, GiveUp }

    internal enum AreaLightsRelease { None, GameStop, Scene, Key, Failure }

    /// <summary>What the state machine sees each tick. Plain values so it can be tested without Unity; the glue fills the deep inputs only while nothing is built.</summary>
    internal struct AreaLightsInputs
    {
        /// <summary>A flagged map's Scripts scene is loaded (the runner exists).</summary>
        internal bool InRaid;
        internal bool KeyOn;
        internal bool ScenesLoaded;
        internal bool CameraReady;
        internal bool ManagerReady;
        internal bool SystemReady;
        internal bool ShaderReady;
        internal bool GameStopping;
        /// <summary>Unscaled seconds (Time.realtimeSinceStartup).</summary>
        internal float Now;
    }

    /// <summary>
    /// The Unity-free rules of NativeAreaLights (docs/progress/native-arealights.md): parsing and validation of arealights.json with the same rules as
    /// tools/extract/extract_arealights.py validate_arealights, the build plan, Arena's distance fade, the hysteresis on the zero crossing, the readiness
    /// state machine, and the log texts. No Unity type in this file.
    /// </summary>
    internal static class NativeAreaLightsModel
    {
        internal const int SchemaVersion = 1;
        internal const int MaxRows = 256;
        internal const long MaxFileBytes = 512 * 1024;
        /// <summary>Seconds of unscaled time a missing prerequisite is waited for (counted from the moment the scenes and the camera are up) before one Warning and the latch.</summary>
        internal const float WaitSeconds = 60f;
        /// <summary>The scale key's range.</summary>
        internal const float ScaleMin = 0f, ScaleMax = 4f, ScaleDefault = 1f;
        /// <summary>Below this the light is off, and it stays off until the value rises above <see cref="OnAbove"/>: a transition through 0 creates or removes one command buffer per camera.</summary>
        internal const float OffBelow = 1e-3f, OnAbove = 2e-3f;
        /// <summary>A clip box with one axis at least this long (metres) is counted in the Debug line (Air Pit's 178 m boxes, Railway Station's 354 m strips).</summary>
        internal const float BigBoxMetres = 100f;
        /// <summary>A lossy-scale component that differs from 1 by more than this makes the row need a scaled holder.</summary>
        internal const float HolderScaleTolerance = 1e-3f;

        internal static readonly string[] RowFields =
        {
            "id", "scene", "path", "position", "rotation", "lossy_scale", "active_in_hierarchy", "follow", "intensity", "area_intensity",
            "size", "length", "depth", "clip", "angle", "hardness", "specular_scale", "color", "ambient", "negative", "specular",
            "render_source", "flag34", "fade", "group",
        };

        internal static readonly string[] CensusFields =
        {
            "source_area_lights", "source_active", "package_rows", "follow_rows", "twins", "missing_in_package", "dead_fade_rows", "no_fade_rows", "render_source_true",
        };

        // ---- parsing ----------------------------------------------------------------------------------------------------------------------------

        sealed class Refusal : Exception
        {
            internal Refusal(string code) : base(code) { }
        }

        /// <summary>
        /// Parses and validates the text of an arealights.json for <paramref name="mapKey"/>. True with the file, or false with a refusal code:
        /// <c>unreadable</c>, <c>schema</c>, <c>map-mismatch</c>, <c>census</c>, <c>scenes</c>, <c>empty</c>, <c>too-many-rows</c>, <c>duplicate-id</c>,
        /// <c>row:&lt;n&gt;:&lt;field&gt;</c> (n counts from 0; a row with <c>negative</c> true is refused as <c>row:&lt;n&gt;:negative</c>) and <c>census-mismatch</c>. Unknown extra fields are ignored; an unknown schema is refused.
        /// </summary>
        internal static bool TryParse(string text, string mapKey, out AreaLightFile file, out string refusal)
        {
            file = null;
            refusal = null;
            try
            {
                file = Parse(text, mapKey);
                return true;
            }
            catch (Refusal r)
            {
                refusal = r.Message;
                return false;
            }
            catch (Exception)
            {
                refusal = "unreadable";
                return false;
            }
        }

        static AreaLightFile Parse(string text, string mapKey)
        {
            if (string.IsNullOrEmpty(text)) throw new Refusal("unreadable");
            JObject root;
            try { root = JObject.Parse(text); }
            catch (Exception) { throw new Refusal("unreadable"); }

            JToken schema = root["schema_version"];
            if (!IsInteger(schema) || (long)schema != SchemaVersion) throw new Refusal("schema");
            JToken key = root["map_key"];
            if (key == null || key.Type != JTokenType.String || (string)key != mapKey || string.IsNullOrEmpty(mapKey)) throw new Refusal("map-mismatch");

            var census = new AreaLightCensus();
            JObject c = root["census"] as JObject;
            if (c == null) throw new Refusal("census");
            int[] counters = new int[CensusFields.Length];
            for (int i = 0; i < CensusFields.Length; i++)
            {
                JToken t = c[CensusFields[i]];
                if (!IsInteger(t)) throw new Refusal("census");
                long v = (long)t;
                if (v < int.MinValue || v > int.MaxValue) throw new Refusal("census");
                counters[i] = (int)v;
            }
            census.SourceAreaLights = counters[0]; census.SourceActive = counters[1]; census.PackageRows = counters[2]; census.FollowRows = counters[3];
            census.Twins = counters[4]; census.MissingInPackage = counters[5]; census.DeadFadeRows = counters[6]; census.NoFadeRows = counters[7]; census.RenderSourceTrue = counters[8];

            JArray scenes = root["scenes"] as JArray;
            if (scenes == null) throw new Refusal("scenes");
            foreach (JToken s in scenes) if (s == null || s.Type != JTokenType.String) throw new Refusal("scenes");

            JArray lights = root["lights"] as JArray;
            if (lights == null || lights.Count == 0) throw new Refusal("empty");
            if (lights.Count > MaxRows) throw new Refusal("too-many-rows");

            var ids = new HashSet<string>(StringComparer.Ordinal);
            foreach (JToken l in lights)
            {
                JObject o = l as JObject;
                JToken id = o == null ? null : o["id"];
                if (id == null || id.Type != JTokenType.String || !ids.Add((string)id)) throw new Refusal("duplicate-id");
            }

            var rows = new List<AreaLightRow>(lights.Count);
            for (int n = 0; n < lights.Count; n++) rows.Add(ParseRow((JObject)lights[n], n));

            int follow = 0, dead = 0, noFade = 0, renderSource = 0;
            foreach (AreaLightRow r in rows)
            {
                if (r.Follow) follow++;
                if (r.IsDeadFade) dead++;
                if (!r.HasFade) noFade++;
                if (r.RenderSource) renderSource++;
            }
            if (census.PackageRows != rows.Count || census.FollowRows != follow || census.DeadFadeRows != dead || census.NoFadeRows != noFade || census.RenderSourceTrue != renderSource)
                throw new Refusal("census-mismatch");
            return new AreaLightFile { MapKey = mapKey, Census = census, Rows = rows };
        }

        static AreaLightRow ParseRow(JObject o, int n)
        {
            string prefix = "row:" + n.ToString(CultureInfo.InvariantCulture) + ":";
            foreach (string field in RowFields)
                if (o[field] == null) throw new Refusal(prefix + field);

            var r = new AreaLightRow();
            r.Id = Text(o, "id", prefix);
            r.Scene = Text(o, "scene", prefix);
            r.Path = Text(o, "path", prefix);
            JToken group = o["group"];
            if (group.Type != JTokenType.String) throw new Refusal(prefix + "group");
            r.Group = (string)group;

            float[] position = Vector(o, "position", 3, prefix);
            float[] lossy = Vector(o, "lossy_scale", 3, prefix);
            float[] clip = Vector(o, "clip", 3, prefix);
            float[] rotation = Vector(o, "rotation", 4, prefix);
            float sum = rotation[0] * rotation[0] + rotation[1] * rotation[1] + rotation[2] * rotation[2] + rotation[3] * rotation[3];
            if (!(Math.Abs(sum - 1f) < 1e-3f)) throw new Refusal(prefix + "rotation");
            r.PositionX = position[0]; r.PositionY = position[1]; r.PositionZ = position[2];
            r.RotationX = rotation[0]; r.RotationY = rotation[1]; r.RotationZ = rotation[2]; r.RotationW = rotation[3];
            r.ClipX = clip[0]; r.ClipY = clip[1]; r.ClipZ = clip[2];
            r.ScaleX = lossy[0]; r.ScaleY = lossy[1]; r.ScaleZ = lossy[2];

            r.ActiveInHierarchy = Flag(o, "active_in_hierarchy", prefix);
            r.Follow = Flag(o, "follow", prefix);
            r.Ambient = Flag(o, "ambient", prefix);
            r.Negative = Flag(o, "negative", prefix);
            // Negative lights are never built by the port (the extractor drops them); a file that carries one is refused, the same rule as validate_arealights in the extractor.
            if (r.Negative) throw new Refusal(prefix + "negative");
            r.Specular = Flag(o, "specular", prefix);
            r.RenderSource = Flag(o, "render_source", prefix);

            r.Intensity = Number(o, "intensity", prefix);
            r.AreaIntensity = Number(o, "area_intensity", prefix);
            r.Size = Number(o, "size", prefix);
            r.Length = Number(o, "length", prefix);
            r.Depth = Number(o, "depth", prefix);
            r.Angle = Number(o, "angle", prefix);
            r.Hardness = Number(o, "hardness", prefix);
            r.SpecularScale = Number(o, "specular_scale", prefix);
            if (!(r.Intensity >= 0f && r.Intensity <= 100f)) throw new Refusal(prefix + "intensity");
            if (!(r.AreaIntensity >= 0f && r.AreaIntensity <= 100f)) throw new Refusal(prefix + "area_intensity");
            if (!(r.Size > 0f)) throw new Refusal(prefix + "size");
            if (!(r.Length > 0f)) throw new Refusal(prefix + "length");
            if (!(r.Depth >= 0f)) throw new Refusal(prefix + "depth");
            if (!(r.Angle >= 0f && r.Angle <= 179f)) throw new Refusal(prefix + "angle");
            if (!(r.Hardness >= 0f && r.Hardness < 1f)) throw new Refusal(prefix + "hardness");
            if (!(r.SpecularScale >= 0f && r.SpecularScale <= 8f)) throw new Refusal(prefix + "specular_scale");

            float[] color = Vector(o, "color", 4, prefix);
            for (int i = 0; i < 4; i++)
                if (!(color[i] >= 0f && color[i] <= 4f)) throw new Refusal(prefix + "color");
            r.ColorR = color[0]; r.ColorG = color[1]; r.ColorB = color[2]; r.ColorA = color[3];

            JToken flag34 = o["flag34"];
            if (!IsNumber(flag34)) throw new Refusal(prefix + "flag34");
            double f34 = (double)flag34;
            if (f34 != 0d && f34 != 1d) throw new Refusal(prefix + "flag34");
            r.Flag34 = (int)f34;

            JToken fade = o["fade"];
            if (fade.Type == JTokenType.Null)
            {
                r.HasFade = false;
            }
            else
            {
                JObject fo = fade as JObject;
                if (fo == null) throw new Refusal(prefix + "fade");
                float start = FadeNumber(fo, "start", prefix), end = FadeNumber(fo, "end", prefix), cull = FadeNumber(fo, "cull", prefix);
                if (Math.Abs(cull - end) > 1e-3f) throw new Refusal(prefix + "fade");
                r.HasFade = true;
                r.FadeStart = start; r.FadeEnd = end; r.FadeCull = cull;
            }
            return r;
        }

        static bool IsInteger(JToken t) => t != null && t.Type == JTokenType.Integer;

        static bool IsNumber(JToken t)
        {
            if (t == null || (t.Type != JTokenType.Integer && t.Type != JTokenType.Float)) return false;
            double d = (double)t;
            return !(double.IsNaN(d) || double.IsInfinity(d));
        }

        static string Text(JObject o, string field, string prefix)
        {
            JToken t = o[field];
            if (t.Type != JTokenType.String || string.IsNullOrEmpty((string)t)) throw new Refusal(prefix + field);
            return (string)t;
        }

        static bool Flag(JObject o, string field, string prefix)
        {
            JToken t = o[field];
            if (t.Type != JTokenType.Boolean) throw new Refusal(prefix + field);
            return (bool)t;
        }

        static float Number(JObject o, string field, string prefix)
        {
            JToken t = o[field];
            if (!IsNumber(t)) throw new Refusal(prefix + field);
            return (float)(double)t;
        }

        static float FadeNumber(JObject fade, string field, string prefix)
        {
            JToken t = fade[field];
            if (!IsNumber(t)) throw new Refusal(prefix + "fade");
            float v = (float)(double)t;
            if (!(v >= 0f)) throw new Refusal(prefix + "fade");
            return v;
        }

        static float[] Vector(JObject o, string field, int count, string prefix)
        {
            JArray a = o[field] as JArray;
            if (a == null || a.Count != count) throw new Refusal(prefix + field);
            var v = new float[count];
            for (int i = 0; i < count; i++)
            {
                if (!IsNumber(a[i])) throw new Refusal(prefix + field);
                v[i] = (float)(double)a[i];
            }
            return v;
        }

        // ---- plan -------------------------------------------------------------------------------------------------------------------------------

        /// <summary>Rows with a dead fade are excluded and counted; Arena's render-source rows are built with the source quad forced off and counted; follow, no-fade, big-box and scaled-holder rows are counted.</summary>
        internal static AreaLightPlan MakePlan(AreaLightFile file)
        {
            var plan = new AreaLightPlan();
            foreach (AreaLightRow r in file.Rows)
            {
                plan.Rows++;
                if (r.IsDeadFade) { plan.Dead++; continue; }
                plan.Built.Add(r);
                if (r.RenderSource) plan.RenderSourceDropped++;
                if (r.Follow) plan.Follow++;
                if (!r.HasFade) plan.NoFade++;
                if (r.ClipX >= BigBoxMetres || r.ClipY >= BigBoxMetres || r.ClipZ >= BigBoxMetres) plan.BigBoxes++;
                if (r.NeedsHolder) plan.Scaled++;
            }
            return plan;
        }

        // ---- fade -------------------------------------------------------------------------------------------------------------------------------

        /// <summary>
        /// CullingAdvancedLightObject.CalculateMultiplayer with the class default curve AnimationCurve.EaseInOut(0, 1, 1, 0): 0 beyond the cull distance (CullingManager's
        /// by-distance test is <c>!(d2 &gt; cull2)</c>), else <c>1 - (3t^2 - 2t^3)</c> with <c>t = clamp01((d2 - fs2) / (fe2 - fs2))</c>, all in squared distances.
        /// A NaN distance gives 0. A fade whose end does not lie beyond its start gives 0 in this model (the extractor counts such rows as dead and the client never builds them). For end == start EFT itself divides by zero
        /// (full intensity inside the start distance, 0 beyond it): the rule of 0 is kept, because no row has end == start.
        /// </summary>
        internal static float FadeMultiplier(float d2, float fs2, float fe2, float cull2)
        {
            if (!(d2 <= cull2)) return 0f;
            float length = fe2 - fs2;
            if (!(length > 0f)) return 0f;
            float t = (d2 - fs2) / length;
            if (t < 0f) t = 0f;
            else if (t > 1f) t = 1f;
            return 1f - (3f * t * t - 2f * t * t * t);
        }

        /// <summary>The zero-crossing hysteresis: below <see cref="OffBelow"/> the value is 0 and stays 0 until it rises above <see cref="OnAbove"/>.</summary>
        internal static float Settle(float value, ref bool off)
        {
            if (off)
            {
                if (value > OnAbove) { off = false; return value; }
                return 0f;
            }
            if (!(value >= OffBelow)) { off = true; return 0f; }
            return value;
        }

        /// <summary>The scale key's value, held to its range; a NaN falls back to the default.</summary>
        internal static float ClampScale(float value)
        {
            if (float.IsNaN(value)) return ScaleDefault;
            if (value < ScaleMin) return ScaleMin;
            if (value > ScaleMax) return ScaleMax;
            return value;
        }

        /// <summary>The intensity written to the light: the row's effective intensity, times the fade multiplier (1 without a fade or with the fade key off), times the scale.</summary>
        internal static float Intensity(float rowIntensity, float multiplier, float scale) => rowIntensity * multiplier * scale;

        // ---- state machine ----------------------------------------------------------------------------------------------------------------------

        /// <summary>
        /// Readiness and teardown of one map's lights, one decision per tick. Mirrors the grass repair's rules: the raid-over latch is read only with the scenes and the camera up (a stale
        /// game status while the next raid loads must not end it), a failure latches until the key is switched off, and nothing runs outside a flagged map's raid.
        /// </summary>
        internal sealed class State
        {
            float _waitStart = -1f;

            internal AreaLightsPhase Phase { get; private set; }
            /// <summary>True from the first game stop seen with the raid fully up until <see cref="NewRaid"/>: nothing is built any more.</summary>
            internal bool RaidOver { get; private set; }
            internal AreaLightsRelease ReleaseReason { get; private set; }
            /// <summary>What a <see cref="AreaLightsAction.GiveUp"/> was still waiting for: manager, system or shader.</summary>
            internal string Missing { get; private set; }
            internal bool IsBuilt => Phase == AreaLightsPhase.Built;

            /// <summary>The deep inputs (the camera's AreaLightManager, the light system, the shader) matter only while nothing is built and nothing is latched.</summary>
            internal bool NeedsDeepInputs => Phase != AreaLightsPhase.Built && Phase != AreaLightsPhase.Failed && !RaidOver;

            internal void NewRaid()
            {
                Phase = AreaLightsPhase.Idle;
                RaidOver = false;
                ReleaseReason = AreaLightsRelease.None;
                Missing = null;
                _waitStart = -1f;
            }

            internal AreaLightsAction Tick(in AreaLightsInputs i)
            {
                ReleaseReason = AreaLightsRelease.None;
                Missing = null;
                if (!i.InRaid) return Leave(AreaLightsRelease.Scene);
                if (!i.KeyOn)
                {
                    if (Phase == AreaLightsPhase.Failed) Phase = AreaLightsPhase.Idle; // key off/on retries
                    return Leave(AreaLightsRelease.Key);
                }
                switch (Phase)
                {
                    case AreaLightsPhase.Failed:
                        return AreaLightsAction.None;
                    case AreaLightsPhase.Built:
                        if (!i.ScenesLoaded) return Leave(AreaLightsRelease.Scene);
                        if (i.CameraReady && (i.GameStopping || RaidOver))
                        {
                            RaidOver = true;
                            return Leave(AreaLightsRelease.GameStop);
                        }
                        return AreaLightsAction.None;
                }
                // Idle or Waiting
                if (!i.ScenesLoaded || !i.CameraReady)
                {
                    Phase = AreaLightsPhase.Idle;
                    _waitStart = -1f;
                    return AreaLightsAction.None;
                }
                if (i.GameStopping || RaidOver)
                {
                    RaidOver = true;
                    Phase = AreaLightsPhase.Idle;
                    return AreaLightsAction.None;
                }
                string missing = !i.ManagerReady ? "manager" : !i.SystemReady ? "system" : !i.ShaderReady ? "shader" : null;
                if (missing == null) return AreaLightsAction.Build;
                if (_waitStart < 0f) _waitStart = i.Now;
                Phase = AreaLightsPhase.Waiting;
                if (i.Now - _waitStart >= WaitSeconds)
                {
                    Phase = AreaLightsPhase.Failed;
                    Missing = missing;
                    return AreaLightsAction.GiveUp;
                }
                return AreaLightsAction.None;
            }

            AreaLightsAction Leave(AreaLightsRelease reason)
            {
                if (Phase == AreaLightsPhase.Built)
                {
                    Phase = AreaLightsPhase.Idle;
                    ReleaseReason = reason;
                    _waitStart = -1f;
                    return AreaLightsAction.Release;
                }
                if (Phase == AreaLightsPhase.Waiting) Phase = AreaLightsPhase.Idle;
                _waitStart = -1f;
                return AreaLightsAction.None;
            }

            internal void BuildSucceeded() { Phase = AreaLightsPhase.Built; _waitStart = -1f; }

            /// <summary>A refused or failed build: no lights for this raid; the latch ends when the key is switched off or at the next raid.</summary>
            internal void BuildFailed() { Phase = AreaLightsPhase.Failed; _waitStart = -1f; }

            /// <summary>An exception in the tick: the caller releases what exists, then latches.</summary>
            internal void Fail() { Phase = AreaLightsPhase.Failed; _waitStart = -1f; }

            internal string Describe() => "phase=" + Phase + " raidOver=" + RaidOver + (Missing != null ? " missing=" + Missing : string.Empty);
        }

        // ---- texts ------------------------------------------------------------------------------------------------------------------------------

        internal const string Tag = "[AreaLights]";

        internal static string ReasonText(AreaLightsRelease reason)
        {
            switch (reason)
            {
                case AreaLightsRelease.GameStop: return "gameStop";
                case AreaLightsRelease.Scene: return "scene";
                case AreaLightsRelease.Key: return "key";
                case AreaLightsRelease.Failure: return "failure";
                default: return "none";
            }
        }

        static string Num(float v, string format) => v.ToString(format, CultureInfo.InvariantCulture);

        static string Int(int v) => v.ToString(CultureInfo.InvariantCulture);

        internal static string BuiltLine(string mapKey, AreaLightPlan plan, int built, bool ownMeshes, bool fade, float scale, long buildMs, string shaderVia)
        {
            return Tag + " " + mapKey + " built: rows=" + Int(plan.Rows) + " built=" + Int(built) + " follow=" + Int(plan.Follow) + " dead=" + Int(plan.Dead)
                + " renderSourceDropped=" + Int(plan.RenderSourceDropped) + " bigBoxes=" + Int(plan.BigBoxes) + " scaled=" + Int(plan.Scaled) + " meshes=" + (ownMeshes ? "own" : "builtin")
                + " fade=" + (fade ? "on" : "off") + " scale=" + Num(scale, "0.###") + " buildMs=" + buildMs.ToString(CultureInfo.InvariantCulture) + " shader=" + shaderVia;
        }

        internal static string ReleasedLine(string mapKey, AreaLightsRelease reason, int lights, int buffers, int leftovers, int cleanupFailures)
        {
            return Tag + " " + mapKey + " released: reason=" + ReasonText(reason) + " lights=" + Int(lights) + " buffers=" + Int(buffers)
                + " leftovers=" + Int(leftovers) + " cleanupFailures=" + Int(cleanupFailures) + " keywords=restored";
        }

        /// <summary>The file-side code of a refusal: a missing file is <c>file-missing</c>, any other refusal of the parser <c>file-invalid:&lt;code&gt;</c>.</summary>
        internal static string FileCode(string refusal) => refusal == null ? "file-missing" : "file-invalid:" + refusal;

        internal static string WaitTimeoutCode(string missing) => "wait-timeout:" + missing;

        /// <summary>The one Warning of a map that plays without area lights. Codes: file-missing, file-invalid:&lt;code&gt;, no-lights, no-system, no-manager, shader-missing, mesh-missing, build-exception:&lt;detail&gt;, wait-timeout:&lt;what&gt;.</summary>
        internal static string NotBuiltWarning(string mapKey, string code) => Tag + " " + mapKey + " not built: " + code + "; the map plays without area lights";

        internal static string RowFailuresWarning(string mapKey, int failed, int total, string first) =>
            Tag + " " + mapKey + ": " + Int(failed) + " of " + Int(total) + " lights could not be built and are left out (first: " + first + ")";

        internal static string UnboundFollowWarning(string mapKey, int unbound, int follow) =>
            Tag + " " + mapKey + ": " + Int(unbound) + " of " + Int(follow) + " lights that follow a switched lamp found no scene object at their position; they stay as Arena left them and do not follow the lamp";

        internal static string CleanupWarning(string mapKey, int leftovers, int failures) =>
            Tag + " " + mapKey + " cleanup: " + Int(leftovers) + " owned command buffer(s) were still attached after the release and were removed, " + Int(failures) + " step(s) failed";

        internal static string CameraChangedLine(string mapKey, bool manager, int swept) =>
            Tag + " " + mapKey + " camera changed: manager=" + (manager ? "yes" : "no") + " swept=" + Int(swept);

        internal static string ScaleLine(string mapKey, float from, float to) =>
            Tag + " " + mapKey + " intensity scale " + Num(from, "0.###") + " -> " + Num(to, "0.###");

        internal static string FadeLine(string mapKey, bool on) => Tag + " " + mapKey + " distance fade " + (on ? "on" : "off");

        internal static string FailureWarning(string mapKey, string type, string message) =>
            Tag + " " + mapKey + " stopped after an error, no area lights until the key is switched off and on: " + type + ": " + message;
    }
}
