using System;
using System.Collections.Generic;
using ArenaMapPort.Shared;
using BepInEx.Configuration;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace ArenaMapPort.Client
{
    /// <summary>
    /// A local emission cap for listed objects: a few objects whose emissive material is shared with many other lamps get their own, lower emission level.
    ///
    /// What Arena / vanilla does: nothing per object. An emissive material is one shared asset, so every renderer that uses it glows alike; EFT drives a lamp's
    /// emission per renderer only through its own scripts (ControlledLampGroup and HotObject write per-slot MaterialPropertyBlocks).
    ///
    /// What the port lacks: Iceberg's two candle chandeliers at the east spawn (<c>Chalet_chandelier_01</c>, two objects at ONE hierarchy path) use
    /// Sanatorium_Emissive_Orange, which 157 floor spot lamps share. The map's EmissionCap (4.6) already writes that shared material in place, and on the host (GPU-2,
    /// 2026-11-30, the map-wide key moved live as a stand-in) 4.6 still blew the chandeliers out to a blob while 2.6 read as a candle chandelier with a soft glow. A lower
    /// value for those two objects alone cannot be a material write.
    ///
    /// What this does: <see cref="Install"/> binds one developer key per group of every map (<c>Lighting (&lt;key&gt;)/EmissionCap&lt;Name&gt;</c>, default the group's cap,
    /// 0 = the objects follow the map's cap, live). <see cref="Resolve"/> runs once per raid inside <see cref="EmissionCapRepairs"/>' delayed pass, after the ledger applied
    /// and while the specular clones are suspended (so the slots still hold the original shared materials): per row it collects EVERY object at the row's path in the
    /// named scene (every child of the name at every level, never <c>Transform.Find</c> alone), takes the one within 0.05 m of the row's position
    /// (<see cref="LocalEmissionCapModel.PickNode"/>), collects every renderer below that node (inactive LODs included) and keeps one target per emissive slot: the renderer,
    /// the slot index and the shared Material. <see cref="Apply"/> then reads each slot's CURRENT values (after the map's cap and floor), asks
    /// <see cref="LocalEmissionCapModel.Decide"/> and sets or clears a per-slot MaterialPropertyBlock (<c>renderer.SetPropertyBlock(block, slot)</c>) that carries the lower
    /// <c>_EmissionPower</c> or <c>_EmissionColor</c>. The shared material, the ledger and the 157 other lamps are never touched; the effective level is min(group cap, the map's level).
    /// A renderer that already has a property block before our first write belongs to somebody else: it is left alone, counted, and named in one Warning per group and raid.
    ///
    /// Design decisions (2026-11-30): (1) The value is computed from the shared Material reference captured at resolution, read at every Apply, not from the renderer's slot
    /// material: when ReflectiveSpecularRepairs resumes, the slot holds a renderer-local clone of that material (same slot index), and a per-slot property block overrides the
    /// property whatever material instance sits in the slot, so the block stays valid (that a sharedMaterials assignment of the same length keeps per-slot blocks is inferred,
    /// host check). (2) Apply runs AFTER the specular scope's Dispose (the clones are rebuilt first), after every pass, so each pass rewrites every block. (3) Release clears
    /// our blocks FIRST (before the ledger writes the originals back): the blocks sit on renderers, independent of the material values, and a failing ledger restore must not
    /// skip them. Nothing here runs per frame, searches a scene outside the one resolution, or throws out of a Unity callback; one failing target never skips the others.
    ///
    /// Host evidence: the LOOK of the chandeliers at 2.6 is the lead's stand-in picture of 2026-11-30 (map-wide key, not this path); the local cap path itself is not
    /// host-run yet, and nobody has seen the value 2.6 on the two chandeliers as a result of this repair (the author has not seen it). Record: docs/progress/iceberg-release.md.
    /// </summary>
    internal static class LocalEmissionCapRepairs
    {
        const string Tag = "[EmissionCap]";

        static readonly int EmissionColorId = Shader.PropertyToID(EmissionCapModel.EmissionColorProperty);
        static readonly int EmissionPowerId = Shader.PropertyToID(EmissionCapModel.EmissionPowerProperty);
        static readonly int EmissionVisibilityId = Shader.PropertyToID(EmissionCapModel.EmissionVisibilityProperty);
        static readonly int EmissiveColorId = Shader.PropertyToID(EmissionCapModel.EmissiveColorProperty);

        sealed class Target
        {
            internal Renderer Renderer;
            internal int Slot;
            internal Material Material;
            internal string ShaderName;
            internal EmissionFamily Family;
            internal int Group;
            internal bool Written;
        }

        sealed class GroupState
        {
            internal int ObjectsResolved;
            internal int Renderers;
            internal int ForeignRenderers;
        }

        static readonly Dictionary<string, ConfigEntry<float>[]> Keys = new Dictionary<string, ConfigEntry<float>[]>();
        static readonly List<Target> Targets = new List<Target>();
        static readonly MaterialPropertyBlock Block = new MaterialPropertyBlock();
        static readonly HashSet<string> Warned = new HashSet<string>();
        static GroupState[] _groups = new GroupState[0];
        static ArenaMapDescriptor _map;
        static bool _installed;

        internal static bool HasGroups(ArenaMapDescriptor map) => map != null && map.LocalEmissionCaps.Count > 0;

        internal static void Install()
        {
            if (_installed)
            {
                return;
            }
            _installed = true;

            foreach (var map in ArenaMapRegistry.All)
            {
                if (!HasGroups(map))
                {
                    continue;
                }
                var captured = map;
                var entries = new ConfigEntry<float>[map.LocalEmissionCaps.Count];
                for (int g = 0; g < entries.Length; g++)
                {
                    var group = map.LocalEmissionCaps[g];
                    if (!LocalEmissionCapModel.IsValidName(group.Name) || !LocalEmissionCapModel.IsValidCap(group.Cap))
                    {
                        Plugin.Log.LogWarning($"{Tag} map={map.Key} local cap group '{group.Name}' is not valid and is skipped");
                        continue;
                    }
                    var entry = Plugin.Instance.Settings.Bind($"Lighting ({map.Key})", LocalEmissionCapModel.KeyName(group.Name), group.Cap,
                        new ConfigDescription(
                            "Own emission ceiling for the " + group.Objects.Count + " object(s) of this map's local group '" + group.Name + "' (listed in the map descriptor; on " +
                            "Iceberg, SpawnChandeliers are the two candle chandeliers at the east spawn), in the units of EmissionCap; 0 = off, they follow the map's cap. " +
                            "Only lowers: the objects show the lower of this value and the map's level, and other lamps that share their material are never touched. " +
                            "Reacts at once.",
                            new AcceptableValueRange<float>(0f, LocalEmissionCapModel.MaxCap)));
                    entries[g] = entry;
                    entry.SettingChanged += (_, __) => OnGroupChanged(captured);
                }
                Keys[map.Key] = entries;
            }
        }

        static float CapOf(ArenaMapDescriptor map, int group)
        {
            if (Keys.TryGetValue(map.Key, out var entries) && group < entries.Length && entries[group] != null)
            {
                return entries[group].Value;
            }
            return 0f;
        }

        static void OnGroupChanged(ArenaMapDescriptor map)
        {
            try
            {
                if (!ArenaMapRaid.IsLoaded() || ArenaMapRaid.CurrentMap != map || _map != map)
                {
                    return;
                }
                Apply(map, "setting changed");
            }
            catch (Exception e)
            {
                Plugin.Log.LogError($"{Tag} map={map.Key} local cap change failed: {e.GetType().Name}: {e.Message}");
            }
        }

        /// <summary>
        /// From EmissionCapRepairs' pass inside the specular scope: finds the nodes and their emissive slots. Never throws. Writes nothing
        /// (<see cref="Apply"/> does). Returns true only when every row resolved and nothing threw: the caller latches "resolved" on that, otherwise the next pass
        /// retries (a pass can fire before the row's scene is loaded). A retry ignores the renderers of the earlier targets when it looks for foreign blocks, because
        /// those carry our own (cleared) per-slot block. The unresolved and foreign Warnings are logged once per raid and group, on the first pass that meets them: an
        /// unresolved Warning stays in the log even when a later pass resolves the row.
        /// </summary>
        internal static bool Resolve(ArenaMapDescriptor map)
        {
            try
            {
                bool complete = true;
                var ours = new HashSet<int>();
                foreach (var old in Targets)
                {
                    if (old.Renderer != null) ours.Add(old.Renderer.GetInstanceID());
                }
                ClearBlocks("resolve");
                Targets.Clear();
                _map = map;
                var groups = map.LocalEmissionCaps;
                _groups = new GroupState[groups.Count];
                var seen = new HashSet<long>();
                var materials = new List<Material>();
                var renderersOfGroup = new HashSet<int>();
                for (int g = 0; g < groups.Count; g++)
                {
                    _groups[g] = new GroupState();
                    string unresolved = null;
                    var foreignSeen = new HashSet<int>();
                    renderersOfGroup.Clear();
                    var group = groups[g];
                    for (int r = 0; r < group.Objects.Count; r++)
                    {
                        var row = group.Objects[r];
                        var candidates = FindAtPath(row.Scene, row.Path);
                        var positions = new List<float[]>(candidates.Count);
                        foreach (var node in candidates)
                        {
                            var p = node.position;
                            positions.Add(new[] { p.x, p.y, p.z });
                        }
                        var pick = LocalEmissionCapModel.PickNode(positions, row.At, out int index);
                        if (pick != LocalNodePick.Found)
                        {
                            complete = false;
                            var text = LocalEmissionCapModel.RowText(r, row.Scene, row.Path, row.At, LocalEmissionCapModel.Cause(pick, candidates.Count));
                            unresolved = unresolved == null ? text : unresolved + "; " + text;
                            continue;
                        }
                        _groups[g].ObjectsResolved++;
                        foreach (var renderer in candidates[index].GetComponentsInChildren<Renderer>(true))
                        {
                            if (renderer == null)
                            {
                                continue;
                            }
                            int id = renderer.GetInstanceID();
                            // a renderer with a block before our first write is somebody else's (EFT's MaterialEmission / ControlledLampGroup write blocks)
                            if (!ours.Contains(id) && renderer.HasPropertyBlock())
                            {
                                if (foreignSeen.Add(id)) _groups[g].ForeignRenderers++;
                                continue;
                            }
                            renderer.GetSharedMaterials(materials);
                            for (int slot = 0; slot < materials.Count; slot++)
                            {
                                var material = materials[slot];
                                if (material == null || !seen.Add(((long)id << 8) | (uint)slot))
                                {
                                    continue;
                                }
                                var shader = material.shader;
                                if (shader == null)
                                {
                                    continue;
                                }
                                var family = EmissionCapModel.Classify(shader.name, material.IsKeywordEnabled(EmissionCapModel.EmissionKeyword),
                                    material.HasProperty(EmissionColorId), material.HasProperty(EmissionPowerId));
                                if (family == EmissionFamily.None || !EmissionCapModel.Liftable(shader.name))
                                {
                                    continue;
                                }
                                Targets.Add(new Target { Renderer = renderer, Slot = slot, Material = material, ShaderName = shader.name, Family = family, Group = g });
                                renderersOfGroup.Add(id);
                            }
                        }
                    }
                    _groups[g].Renderers = renderersOfGroup.Count;
                    if (unresolved != null && Warned.Add("u:" + group.Name))
                    {
                        Plugin.Log.LogWarning(LocalEmissionCapModel.UnresolvedWarning(map.Key, group.Name, unresolved));
                    }
                    if (_groups[g].ForeignRenderers > 0 && Warned.Add("f:" + group.Name))
                    {
                        Plugin.Log.LogWarning(LocalEmissionCapModel.ForeignWarning(map.Key, group.Name, _groups[g].ForeignRenderers));
                    }
                }
                return complete;
            }
            catch (Exception e)
            {
                // drop the half-built state as well: Apply and OnGroupChanged then return at their guards until the next pass resolves again
                Targets.Clear();
                _groups = new GroupState[0];
                _map = null;
                Plugin.Log.LogError($"{Tag} map={map.Key} local cap resolution failed: {e.GetType().Name}: {e.Message}");
                return false;
            }
        }

        // Every object at the path in the named scene: the roots of that name, then at every level every child of the next name (names repeat in Arena scenes).
        static List<Transform> FindAtPath(string sceneName, string path)
        {
            var current = new List<Transform>();
            var segments = path.Split('/');
            for (int i = 0; i < SceneManager.sceneCount; i++)
            {
                var scene = SceneManager.GetSceneAt(i);
                if (!scene.isLoaded || scene.name != sceneName)
                {
                    continue;
                }
                foreach (var root in scene.GetRootGameObjects())
                {
                    if (root.name == segments[0]) current.Add(root.transform);
                }
            }
            for (int s = 1; s < segments.Length && current.Count > 0; s++)
            {
                var next = new List<Transform>();
                foreach (var parent in current)
                {
                    foreach (Transform child in parent)
                    {
                        if (child.name == segments[s]) next.Add(child);
                    }
                }
                current = next;
            }
            return current;
        }

        /// <summary>Re-derives every target's block from the material's current values and the group's key. Never throws; one failing target never skips the others.</summary>
        internal static void Apply(ArenaMapDescriptor map, string reason)
        {
            try
            {
                if (_map != map || _groups.Length == 0)
                {
                    return;
                }
                var lowered = new int[_groups.Length];
                var slots = new int[_groups.Length];
                var largest = new float[_groups.Length];
                int failed = 0;
                foreach (var target in Targets)
                {
                    slots[target.Group]++;
                    try
                    {
                        if (target.Renderer == null || target.Material == null)
                        {
                            continue;
                        }
                        float cap = CapOf(map, target.Group);
                        var material = target.Material;
                        EmissionValues current;
                        float visibility = 1f, peak = 1f;
                        if (target.Family == EmissionFamily.Color)
                        {
                            var color = material.GetColor(EmissionColorId);
                            current = new EmissionValues(color.r, color.g, color.b, color.a, 0f);
                        }
                        else
                        {
                            current = new EmissionValues(0f, 0f, 0f, 0f, material.GetFloat(EmissionPowerId));
                            if (material.HasProperty(EmissionVisibilityId)) visibility = material.GetFloat(EmissionVisibilityId);
                            if (material.HasProperty(EmissiveColorId))
                            {
                                var emissive = material.GetColor(EmissiveColorId);
                                peak = Math.Max(emissive.r, Math.Max(emissive.g, emissive.b));
                            }
                        }
                        var decision = LocalEmissionCapModel.Decide(target.ShaderName, target.Family, current, visibility, peak, cap);
                        if (decision.Lowered)
                        {
                            Block.Clear();
                            if (decision.Family == EmissionFamily.Color)
                            {
                                Block.SetColor(EmissionColorId, new Color(decision.Values.R, decision.Values.G, decision.Values.B, decision.Values.A));
                            }
                            else
                            {
                                Block.SetFloat(EmissionPowerId, decision.Values.Power);
                            }
                            target.Renderer.SetPropertyBlock(Block, target.Slot);
                            target.Written = true;
                            lowered[target.Group]++;
                            if (decision.Level > largest[target.Group]) largest[target.Group] = decision.Level;
                        }
                        else if (target.Written)
                        {
                            target.Renderer.SetPropertyBlock(null, target.Slot);
                            target.Written = false;
                        }
                    }
                    catch (Exception)
                    {
                        failed++;
                    }
                }
                for (int g = 0; g < _groups.Length; g++)
                {
                    var group = map.LocalEmissionCaps[g];
                    Plugin.Log.LogDebug(LocalEmissionCapModel.AppliedLine(map.Key, group.Name, CapOf(map, g), _groups[g].ObjectsResolved, group.Objects.Count,
                        _groups[g].Renderers, slots[g], lowered[g], largest[g], _groups[g].ForeignRenderers, reason));
                }
                if (failed > 0)
                {
                    Plugin.Log.LogWarning($"{Tag} map={map.Key} local caps: {failed} slot(s) could not be written ({reason})");
                }
            }
            catch (Exception e)
            {
                Plugin.Log.LogError($"{Tag} map={map.Key} local caps apply failed ({reason}): {e.GetType().Name}: {e.Message}");
            }
        }

        /// <summary>Clears only our blocks, on renderers that still exist; the targets stay. Never throws.</summary>
        internal static void ClearBlocks(string reason)
        {
            ClearBlocksCounted(out _, out _, out _);
        }

        static void ClearBlocksCounted(out int cleared, out int gone, out int failed)
        {
            cleared = gone = failed = 0;
            foreach (var target in Targets)
            {
                if (!target.Written)
                {
                    continue;
                }
                target.Written = false;
                try
                {
                    if (target.Renderer == null)
                    {
                        gone++;
                        continue;
                    }
                    target.Renderer.SetPropertyBlock(null, target.Slot);
                    cleared++;
                }
                catch (Exception)
                {
                    failed++;
                }
            }
        }

        /// <summary>Raid end or another map's raid: clears our blocks, drops every target. Never throws.</summary>
        internal static void Release(string reason)
        {
            try
            {
                var map = _map;
                bool had = Targets.Count > 0 || _groups.Length > 0;
                ClearBlocksCounted(out int cleared, out int gone, out int failed);
                Targets.Clear();
                Warned.Clear();
                _groups = new GroupState[0];
                _map = null;
                if (had && map != null)
                {
                    Plugin.Log.LogDebug(LocalEmissionCapModel.ReleasedLine(map.Key, cleared, gone, failed) + $" ({reason})");
                }
            }
            catch (Exception e)
            {
                Targets.Clear();
                Plugin.Log.LogError($"{Tag} local caps release failed ({reason}): {e.GetType().Name}: {e.Message}");
            }
        }
    }
}
