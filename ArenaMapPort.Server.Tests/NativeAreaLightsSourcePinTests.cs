#nullable disable
using System.Text.Json;
using System.Text.RegularExpressions;
using ArenaMapPort.Client;
using ArenaMapPort.Shared;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Source pins of the area-light repair (NativeAreaLights.cs, NativeAreaLightsModel.cs, docs/progress/native-arealights.md). The glue builds EFT's AreaLight objects and cannot run here, so the rules it
/// must keep are read from the text: the build order of the proven probe recipe, the teardown order (the own meshes last), a frame loop with no search, log, allocation, try or lambda, follow rows bound
/// through the shared rule, Debug-level logging, no reference to the culling classes of EFT, no subscription to Camera.onPreCull, no touch of the Arena check, the keys and the one Install line.
/// The descriptor set (the seven maps, the sidecar flag) is pinned below.
/// </summary>
public sealed class NativeAreaLightsSourcePinTests
{
    static string ClientDir()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            string path = Path.Combine(dir.FullName, "ArenaMapPort.Client");
            if (File.Exists(Path.Combine(path, "Plugin.cs"))) return path;
        }
        throw new DirectoryNotFoundException("ArenaMapPort.Client");
    }

    static string Source(string file) => File.ReadAllText(Path.Combine(ClientDir(), file)).Replace("\r\n", "\n");

    /// <summary>The source without comments; string literals are kept (some pins read key names).</summary>
    static string Code(string source)
    {
        string noBlock = Regex.Replace(source, @"/\*.*?\*/", string.Empty, RegexOptions.Singleline);
        return Regex.Replace(noBlock, @"(?<![:""])//[^\n]*", string.Empty);
    }

    /// <summary>The source without comments and without the content of string literals.</summary>
    static string BareCode(string source) => Regex.Replace(Code(source), "\"(\\\\.|[^\"\\\\])*\"", "\"\"");

    /// <summary>The text of one member: from its signature through the matching closing brace.</summary>
    static string Method(string source, string signature)
    {
        int start = source.IndexOf(signature, StringComparison.Ordinal);
        Assert.True(start >= 0, signature);
        int open = source.IndexOf('{', start);
        Assert.True(open > 0, signature);
        int depth = 0;
        for (int i = open; i < source.Length; i++)
        {
            if (source[i] == '{') depth++;
            else if (source[i] == '}' && --depth == 0) return source.Substring(start, i + 1 - start);
        }
        throw new InvalidOperationException("unbalanced braces after " + signature);
    }

    static int At(string text, string needle, int from = 0)
    {
        int i = text.IndexOf(needle, from, StringComparison.Ordinal);
        Assert.True(i >= 0, "missing: " + needle);
        return i;
    }

    static void InOrder(string text, params string[] needles)
    {
        int at = -1;
        foreach (string needle in needles)
        {
            int i = text.IndexOf(needle, at + 1, StringComparison.Ordinal);
            Assert.True(i > at, "missing or out of order: " + needle);
            at = i;
        }
    }

    // ---- the model ----

    [Fact]
    public void TheModelIsLinkedIntoTheTestsAndIsUnityFree()
    {
        string csproj = File.ReadAllText(Path.Combine(ClientDir(), "..", "ArenaMapPort.Server.Tests", "ArenaMapPort.Server.Tests.csproj"));
        Assert.Contains("..\\ArenaMapPort.Client\\NativeAreaLightsModel.cs", csproj);
        string code = BareCode(Source("NativeAreaLightsModel.cs"));
        foreach (string banned in new[] { "UnityEngine", "BepInEx", "Plugin.", "Debug.Log", "Shader.", "Time.", "DateTime", "Random", "Stopwatch", "Singleton", "AreaLight(", "AreaLightManager" })
            Assert.DoesNotContain(banned, code);
        Assert.DoesNotMatch(@"\bAreaLight\b", code);
    }

    // ---- what is never touched ----

    [Fact]
    public void NoReferenceToEftsCullingClassesNoOwnPreCullSubscriptionNoArenaCheckAndNoProbe()
    {
        string probe = "AreaLight" + "Probe";
        foreach (string file in new[] { "NativeAreaLights.cs", "NativeAreaLightsModel.cs" })
        {
            string code = Code(Source(file));
            foreach (string banned in new[] { "CullingAdvancedLightObject", "CullingManager", "onPreCull", "ArenaInstallation", "BundleKeyResolver", probe, "LogInfo", "LogError", "LogFatal" })
                Assert.DoesNotContain(banned, code);
        }
        Assert.False(File.Exists(Path.Combine(ClientDir(), probe + ".cs")));
        Assert.False(File.Exists(Path.Combine(ClientDir(), probe + "Rows.cs")));
    }

    [Fact]
    public void TheOnlySceneWideSearchIsTheOneShaderLookupOfTheWaitingPhase()
    {
        string code = BareCode(Source("NativeAreaLights.cs"));
        Assert.DoesNotMatch(@"FindObjectsOfType\b|FindObjectOfType|FindObjectsByType|GameObject\.Find|FindWithTag|GetComponentsInChildren|GetComponentInChildren|Camera\.main", code);
        Assert.Single(Regex.Matches(code, @"FindObjectsOfTypeAll"));
        Assert.Contains("FindObjectsOfTypeAll", Method(code, "Shader ResolveShader()"));
        Assert.Contains("_shaderScanned", Method(code, "Shader ResolveShader()"));
        // ResolveShader is called from the deep inputs only, which the tick reads while nothing is built
        Assert.Contains("ResolveShader()", Method(code, "void ReadDeepInputs(Camera cam)"));
        Assert.Contains("_state.NeedsDeepInputs", Method(code, "void Tick()"));
    }

    // ---- the frame path ----

    [Theory]
    [InlineData("void ApplyFade(float cx, float cy, float cz, float scale, bool fade)")]
    [InlineData("void UpdateFollow()")]
    public void TheFrameLoopsSearchLogAllocateAndCatchNothing(string signature)
    {
        string body = BareCode(Method(Source("NativeAreaLights.cs"), signature));
        foreach (string banned in new[] { "Find", "GetComponent", "Log", "new ", "try", "catch", "Linq", "Select(", "Where(", "ToList", "ToArray", "foreach", "string", "$\"", "Reflection", "GetField", "GetValue",
                     "Invoke", "Camera.main", "Resources.", "ToString", "=>", "Physics.", "GameObject(", "Instantiate", "Destroy", "Shader.", "Dictionary", "List<" })
            Assert.DoesNotContain(banned, body);
    }

    [Fact]
    public void TheFadeLoopUsesTheModelsFormulaAndWritesTheIntensityOnlyWhenItChanged()
    {
        string body = Method(Source("NativeAreaLights.cs"), "void ApplyFade(float cx, float cy, float cz, float scale, bool fade)");
        Assert.Contains("NativeAreaLightsModel.FadeMultiplier(", body);
        Assert.Contains("NativeAreaLightsModel.Settle(", body);
        Assert.Contains("NativeAreaLightsModel.Intensity(", body);
        Assert.Contains("if (value != _applied[i])", body);
        Assert.Single(Regex.Matches(body, @"\.m_Intensity ="));
        Assert.True(At(body, "if (value != _applied[i])") < At(body, ".m_Intensity ="));
    }

    [Fact]
    public void TheFrameWorkLogsOnlyOnAChangeAndOnlyAtDebug()
    {
        string body = Method(Source("NativeAreaLights.cs"), "void FrameWork(Camera cam, string key)");
        Assert.Equal(2, Regex.Matches(body, @"Plugin\.Log\.").Count);
        Assert.DoesNotContain("LogWarning", body);
        Assert.Matches(@"if \(scale != _scale\)\s*\{\s*Plugin\.Log\.LogDebug", body);
        Assert.Matches(@"if \(fade != _fade\)\s*\{\s*Plugin\.Log\.LogDebug", body);
        InOrder(body, "ApplyFade(", "UpdateFollow();");
    }

    [Fact]
    public void TheTickGuardsEverythingAndFailsIntoTheLatchWithoutThrowing()
    {
        string source = Source("NativeAreaLights.cs");
        string late = Method(source, "void LateUpdate()");
        Assert.Matches(@"if \(_mapOfRaid == null\) return;\s*try \{ Tick\(\); \}\s*catch \(Exception ex\) \{ Fail\(ex\); \}", late);
        string fail = Method(source, "void Fail(Exception ex)");
        InOrder(fail, "Teardown(AreaLightsRelease.Failure)", "_state.Fail();", "LogWarning(");
        Assert.Contains("catch (Exception inner)", fail);
        string tick = Method(source, "void Tick()");
        Assert.Contains("IsGameStopping()", tick);
        Assert.Contains("_state.Tick(in _in)", tick);
        Assert.Contains("if (_state.IsBuilt) FrameWork(cam, key);", tick);
    }

    // ---- the build ----

    [Fact]
    public void TheBuildFollowsTheProbesRecipe()
    {
        string body = Method(Source("NativeAreaLights.cs"), "int BuildLights(AreaLightPlan plan, Shader shader, Camera cam)");
        // keywords captured before anything exists; the root is moved into the map's Scripts scene; per row: inactive object, parent, pose, then the three components in order, every field, activation last, then Init()
        InOrder(body, "Shader.IsKeywordEnabled(Keywords[i])", "new GameObject(RootName)", "SceneManager.MoveGameObjectToScene(_root, scene)", "go.SetActive(false);",
            "go.transform.SetParent(_root.transform, false);", "go.transform.position =", "go.transform.rotation =", "AddComponent<MeshFilter>()", "AddComponent<MeshRenderer>()",
            "ShadowCastingMode.Off", "receiveShadows = false", "AddComponent<AreaLight>()", "light.m_Quad = quad;", "light.m_Cube = cube;", "light.m_ProxyShader = shader;",
            "light.m_Intensity = initial;", "go.SetActive(true);", "light.Init()");
        foreach (string field in new[] { "m_Color", "size", "length", "depth", "m_ClipBoxSize", "m_Angle", "m_Hardness", "m_SpecularScale", "m_Specular", "m_Ambient", "m_Negative" })
            Assert.Matches(@"light\." + field + @" = ", body);
        Assert.Contains("light.m_RenderSource = false;", body);
        Assert.Contains("light.m_Spot = false;", body);
        Assert.Contains("light.m_Shadows = false;", body);
        // the initial intensity is the faded value for the camera's position (no first-frame flash), settled by the same hysteresis
        InOrder(body, "NativeAreaLightsModel.FadeMultiplier(", "NativeAreaLightsModel.Settle(", "light.m_Intensity = initial;");
        // a row that fails is counted and left out, never fatal for the others
        Assert.Contains("failed++;", body);
        Assert.Contains("RowFailuresWarning", body);
        // the builtin meshes first, own meshes only as the fallback
        InOrder(body, "GetBuiltinResource<Mesh>(\"Cube.fbx\")", "GetBuiltinResource<Mesh>(\"Quad.fbx\")", "MakeCube()", "MakeQuad()");
        // the private dictionary the teardown snapshots must resolve or the build refuses
        Assert.Contains("\"m_Cameras\"", body);
        Assert.Contains("MissingFieldException", body);
    }

    [Fact]
    public void ARowWithAScaledParentIsBuiltUnderAnOwnedHolderAndEveryOtherRowWithout()
    {
        string source = Source("NativeAreaLights.cs");
        string body = Code(Method(source, "int BuildLights(AreaLightPlan plan, Shader shader, Camera cam)"));
        // the holder branch is taken only on the model's rule; the holder is a child of the root with the row's world pose and the row's lossy scale in x, y, z order
        Assert.Matches(@"if \(row\.NeedsHolder\)\s*\{\s*holder = new GameObject\(HolderPrefix \+ key \+ "" "" \+ row\.Id\);", body);
        Assert.Contains("holder.transform.SetParent(_root.transform, false);", body);
        Assert.Contains("holder.transform.position = new Vector3(row.PositionX, row.PositionY, row.PositionZ);", body);
        Assert.Contains("holder.transform.rotation = new Quaternion(row.RotationX, row.RotationY, row.RotationZ, row.RotationW);", body);
        Assert.Contains("holder.transform.localScale = new Vector3(row.ScaleX, row.ScaleY, row.ScaleZ);", body);
        // the light hangs under the holder at local identity, and the holder has the scale before the light is parented
        Assert.Contains("go.transform.SetParent(holder.transform, false);", body);
        Assert.Contains("go.transform.localPosition = Vector3.zero;", body);
        Assert.Contains("go.transform.localRotation = Quaternion.identity;", body);
        InOrder(body, "holder.transform.SetParent(_root.transform, false);", "holder.transform.position =", "holder.transform.rotation =", "holder.transform.localScale =",
            "go.transform.SetParent(holder.transform, false);", "go.transform.localPosition = Vector3.zero;", "go.transform.localRotation = Quaternion.identity;", "else", "go.transform.SetParent(_root.transform, false);");
        // the light itself is never scaled (AreaLight.Init resets its own scale anyway) and only the holder carries a scale
        Assert.DoesNotContain("go.transform.localScale", body);
        Assert.Single(Regex.Matches(body, @"localScale ="));
        // the holder has a name of its own prefix, is not the sweep's buffer prefix, and a failed row destroys it with the light
        Assert.Contains("const string HolderPrefix = \"ArenaMapPort AreaLightHolder \";", source);
        Assert.False("ArenaMapPort AreaLightHolder ".StartsWith("ArenaMapPort AreaLight ", StringComparison.Ordinal));
        Assert.Matches(@"if \(go != null\) Object\.Destroy\(go\);\s*if \(holder != null\) Object\.Destroy\(holder\);", body);
        // the holder branch builds no component of its own: the light's three components and every field are written once, after both branches
        Assert.Single(Regex.Matches(body, @"AddComponent<AreaLight>\(\)"));
        Assert.Single(Regex.Matches(body, @"AddComponent<MeshFilter>\(\)"));
        // teardown: the holders are children of the root and die with it; nothing reads a light's parent
        string teardown = Method(source, "void Teardown(AreaLightsRelease reason)");
        Assert.Contains("Object.Destroy(_root)", teardown);
        Assert.DoesNotContain(".parent", BareCode(source));
        Assert.DoesNotContain("HolderPrefix", Method(source, "static int Sweep(List<Camera> cameras)"));
        // the per-frame arrays keep the row's world position
        Assert.Contains("px[n] = row.PositionX; py[n] = row.PositionY; pz[n] = row.PositionZ;", body);
    }

    [Fact]
    public void TheBuiltLineCarriesTheScaledCountAfterBigBoxesAndTheGlueGivesItThePlan()
    {
        string model = Code(Source("NativeAreaLightsModel.cs"));
        Assert.Contains("\" bigBoxes=\" + Int(plan.BigBoxes) + \" scaled=\" + Int(plan.Scaled) + \" meshes=\"", model);
        Assert.Contains("if (r.NeedsHolder) plan.Scaled++;", model);
        Assert.Matches(@"BuiltLine\(key, plan, built,", Source("NativeAreaLights.cs"));
    }

    [Fact]
    public void TheBuildChecksItsPrerequisitesAndRefusesWithOneWarningNeverAnError()
    {
        string source = Source("NativeAreaLights.cs");
        string build = Method(source, "void Build(Camera cam)");
        InOrder(build, "arealights", "FileCode(null)", "TryParse(", "MakePlan(", "no-lights", "\"no-system\"", "\"no-manager\"", "\"shader-missing\"", "BuildLights(", "BuildSucceeded()", "BuiltLine(");
        Assert.Contains("catch (Exception ex)", build);
        Assert.Contains("Teardown(AreaLightsRelease.Failure)", build);
        Assert.Contains("\"build-exception:", build);
        string notBuilt = Method(source, "void NotBuilt(string code)");
        InOrder(notBuilt, "LogWarning(NativeAreaLightsModel.NotBuiltWarning(", "_state.BuildFailed();");
        Assert.DoesNotContain("LogError", Code(source));
        Assert.DoesNotContain("LogInfo", Code(source));
        // the built line is Debug, the file is read from the plugin's own folder like the flare packages
        Assert.Matches(@"LogDebug\(NativeAreaLightsModel\.BuiltLine\(", build);
        Assert.Contains("typeof(NativeAreaLights).Assembly.Location", build);
    }

    [Fact]
    public void TheBuildCopiesEveryFieldFromItsOwnRowFieldAndTheFadeCallsKeepTheirArgumentOrder()
    {
        string source = Source("NativeAreaLights.cs");
        string body = Code(Method(source, "int BuildLights(AreaLightPlan plan, Shader shader, Camera cam)"));
        string[] exact =
        {
            @"go\.transform\.position = new Vector3\(row\.PositionX, row\.PositionY, row\.PositionZ\);",
            @"go\.transform\.rotation = new Quaternion\(row\.RotationX, row\.RotationY, row\.RotationZ, row\.RotationW\);",
            @"light\.m_Color = new Color\(row\.ColorR, row\.ColorG, row\.ColorB, 1f\);",
            @"light\.size = row\.Size;", @"light\.length = row\.Length;", @"light\.depth = row\.Depth;",
            @"light\.m_ClipBoxSize = new Vector3\(row\.ClipX, row\.ClipY, row\.ClipZ\);",
            @"light\.m_Angle = row\.Angle;", @"light\.m_Hardness = row\.Hardness;", @"light\.m_SpecularScale = row\.SpecularScale;",
            @"light\.m_Specular = row\.Specular;", @"light\.m_Ambient = row\.Ambient;", @"light\.m_Negative = row\.Negative;",
            @"fsq = row\.FadeStart \* row\.FadeStart;", @"feq = row\.FadeEnd \* row\.FadeEnd;", @"cq = row\.FadeCull \* row\.FadeCull;",
            @"float dx = row\.PositionX - camPosition\.x, dy = row\.PositionY - camPosition\.y, dz = row\.PositionZ - camPosition\.z;",
            @"NativeAreaLightsModel\.FadeMultiplier\(dx \* dx \+ dy \* dy \+ dz \* dz, fsq, feq, cq\);",
            @"px\[n\] = row\.PositionX; py\[n\] = row\.PositionY; pz\[n\] = row\.PositionZ;",
            @"rowI\[n\] = row\.Intensity; fs2\[n\] = fsq; fe2\[n\] = feq; cull2\[n\] = cq;",
            @"hasFade\[n\] = row\.HasFade; off\[n\] = lightOff; applied\[n\] = initial;",
        };
        foreach (string pattern in exact) Assert.Matches(pattern, body);
        // the unit-scale path is the statement sequence of before the holder existed: parent, world position, world rotation, in that order inside the else branch
        Assert.Matches(@"else\s*\{\s*go\.transform\.SetParent\(_root\.transform, false\);\s*go\.transform\.position = new Vector3\(row\.PositionX, row\.PositionY, row\.PositionZ\);\s*go\.transform\.rotation = new Quaternion\(row\.RotationX, row\.RotationY, row\.RotationZ, row\.RotationW\);\s*\}", body);
        Assert.DoesNotContain("ColorA", body);
        // the lights array is published before the loop, so a throw after it still tears the built lights down
        Assert.True(At(body, "_lights = lights;") < At(body, "foreach (AreaLightRow row in plan.Built)"));

        string fade = Code(Method(source, "void ApplyFade(float cx, float cy, float cz, float scale, bool fade)"));
        Assert.Matches(@"float dx = _px\[i\] - cx, dy = _py\[i\] - cy, dz = _pz\[i\] - cz;", fade);
        Assert.Matches(@"NativeAreaLightsModel\.FadeMultiplier\(dx \* dx \+ dy \* dy \+ dz \* dz, _fs2\[i\], _fe2\[i\], _cull2\[i\]\);", fade);
        Assert.Matches(@"NativeAreaLightsModel\.Intensity\(_rowI\[i\], multiplier, scale\)", fade);
        Assert.Matches(@"_applied\[i\] = value;\s*light\.m_Intensity = value;", fade);

        string follow = Code(Method(source, "void UpdateFollow()"));
        InOrder(follow, "_followEnabled[f] = active;", "light.enabled = active;");
    }

    // ---- follow rows ----

    [Fact]
    public void FollowRowsAreBoundThroughTheSharedRuleAndFollowTheOriginalsActivity()
    {
        string source = Source("NativeAreaLights.cs");
        string bind = Method(source, "void BindFollowRows(AreaLightRow[] rows)");
        Assert.Contains("NativeMultiFlareSourceModel.Choose(", bind);
        Assert.Contains("FlareSourceOutcome.Bound", bind);
        Assert.Contains("if (!row.Follow) continue;", bind);               // non-follow rows are never resolved
        Assert.Contains("UnboundFollowWarning", bind);
        Assert.Contains("enabled = row.ActiveInHierarchy;", bind);          // unbound: Arena's static state
        string candidates = Method(source, "static Transform[] Candidates(string sceneName, string path, Dictionary<string, GameObject[]> rootCache)");
        Assert.Contains("child.name == parts[i]", candidates);              // every child of the name at every level, not the first
        Assert.DoesNotContain(".Find(", candidates);
        string follow = Method(source, "void UpdateFollow()");
        Assert.Contains("original.gameObject.activeInHierarchy", follow);
        Assert.Contains("light.enabled = active;", follow);
        Assert.Contains("if (active == _followEnabled[f]) continue;", follow);   // written only on a change
    }

    // ---- teardown ----

    [Fact]
    public void TheTeardownOrderIsSnapshotDisableReleaseDestroyMeshesLastKeywordsSweep()
    {
        string body = Method(Source("NativeAreaLights.cs"), "void Teardown(AreaLightsRelease reason)");
        InOrder(body, "Snapshot(buffers, cameras)", "_lights[i].enabled = false;", "buffer.Release();", "Object.Destroy(_lights[i].gameObject)", "Object.Destroy(_root)",
            "Object.Destroy(_ownCube)", "Object.Destroy(_ownQuad)", "Shader.EnableKeyword(Keywords[i])", "Sweep(cameras)", "_lights = new AreaLight[0];", "ReleasedLine(");
        // every resource in its own try block
        Assert.True(Regex.Matches(body, @"\btry\b").Count >= 9);
        Assert.Contains("if (!anything) return;", body);                   // idempotent
        Assert.Contains("Shader.DisableKeyword(Keywords[i])", body);
        // a cleanup that left something behind is a Warning, a clean one only the Debug line
        Assert.Matches(@"if \(leftovers > 0 \|\| failures > 0\) Plugin\.Log\.LogWarning\(NativeAreaLightsModel\.CleanupWarning", body);
    }

    [Fact]
    public void TheFiveKeywordsAreTheOnesTheAreaLightShaderUses()
    {
        string code = Code(Source("NativeAreaLights.cs"));
        Assert.Contains("{ \"NEGATIVE\", \"AMBIENT\", \"SPOTLIGHT\", \"SPECULAR\", \"OPTICCAMERA\" }", code);
    }

    [Fact]
    public void TheSweepLooksForTheOwnedPrefixOnTheGameOpticAndSnapshotCameras()
    {
        string body = Method(Source("NativeAreaLights.cs"), "static int Sweep(List<Camera> cameras)");
        Assert.Contains("CameraEvent.AfterImageEffectsOpaque", body);
        Assert.Contains("StartsWith(LightPrefix, StringComparison.Ordinal)", body);
        Assert.Contains("manager.Camera", body);
        Assert.Contains("OpticCameraManager", body);
        Assert.Contains("const string LightPrefix = \"ArenaMapPort AreaLight \";", Source("NativeAreaLights.cs"));
    }

    [Fact]
    public void TheRunnerDiesWithItsSceneAndAReplacedCameraNeedsNoRebuild()
    {
        string source = Source("NativeAreaLights.cs");
        Assert.Contains("void OnDestroy()", source);
        InOrder(Method(source, "void OnDestroy()"), "Teardown(AreaLightsRelease.Scene)", "_runner = null;");
        string changed = Method(source, "internal void CameraChanged()");
        Assert.Contains("GetComponent<AreaLightManager>()", changed);
        Assert.Contains("CameraChangedLine(", changed);
        Assert.DoesNotContain("BuildLights(", changed);
        Assert.DoesNotContain("Teardown(", changed);
        string hook = Method(Source("CameraRepairHooks.cs"), "static void AfterSetCamera(CameraManager __instance)");
        Assert.Single(Regex.Matches(hook, @"NativeAreaLights\.OnCameraChanged\(\);"));
        string outer = Method(source, "internal static void OnCameraChanged()");
        Assert.Contains("if (runner == null) return;", outer);
        Assert.Contains("catch (Exception e)", outer);
    }

    // ---- install, keys, nothing elsewhere ----

    [Fact]
    public void TheInstallLineStandsDirectlyAfterTheFlares_AndNothingElseInPluginNamesTheClass()
    {
        string plugin = Source("Plugin.cs");
        Assert.Matches(@"NativeMultiFlare\.Install\(\);\n\s*NativeAreaLights\.Install\(\);", plugin);
        Assert.Single(Regex.Matches(plugin, @"NativeAreaLights"));
    }

    [Fact]
    public void ThreeNonPublicKeysAreBoundPerFlaggedMapThroughSettingsWithTheDecidedDefaults()
    {
        string source = Source("NativeAreaLights.cs");
        string install = Method(source, "internal static void Install()");
        Assert.Equal(3, Regex.Matches(install, @"Plugin\.Instance\.Settings\.Bind\(").Count);
        Assert.DoesNotContain("Plugin.Instance.Config", Code(source));
        Assert.Contains("if (!map.HasAreaLights) continue;", install);
        Assert.Contains("\"Lighting (\" + map.Key + \")\"", install);
        Assert.Matches(@"Bind\(section, ""AreaLights"", true,", install);
        Assert.Matches(@"Bind\(section, ""AreaLightIntensity"", NativeAreaLightsModel\.ScaleDefault,", install);
        Assert.Matches(@"Bind\(section, ""AreaLightFade"", true,", install);
        Assert.Contains("new AcceptableValueRange<float>(NativeAreaLightsModel.ScaleMin, NativeAreaLightsModel.ScaleMax)", install);
        Assert.Equal(1f, NativeAreaLightsModel.ScaleDefault);
        Assert.Equal(0f, NativeAreaLightsModel.ScaleMin);
        Assert.Equal(4f, NativeAreaLightsModel.ScaleMax);
        // every read goes through EquatorProfiles.Value so Equator keeps its Day and Night copies, like the flare keys
        Assert.Contains("EquatorProfiles.Value(Enabled[", source);
        Assert.Contains("EquatorProfiles.Value(Intensity[", source);
        Assert.Contains("EquatorProfiles.Value(Fade[", source);
        // none of the three is a public key
        string visibility = Source("MapConfigVisibility.cs") + Source("CompactConfiguration.cs");
        foreach (string key in new[] { "AreaLights", "AreaLightIntensity", "AreaLightFade" })
            Assert.DoesNotContain("\"" + key + "\"", visibility);
    }

    [Fact]
    public void EquatorCarriesTheThreeKeysInItsDayAndNightProfiles()
    {
        string defaults = Source("EquatorProfileDefaults.cs");
        Assert.Contains("[\"Lighting (arena_equator)/AreaLights\"] = \"true\"", defaults);
        Assert.Contains("[\"Lighting (arena_equator)/AreaLightIntensity\"] = \"1\"", defaults);
        Assert.Contains("[\"Lighting (arena_equator)/AreaLightFade\"] = \"true\"", defaults);
        Assert.True(EquatorProfileDefaults.Appearance.ContainsKey("Lighting (arena_equator)/AreaLights"));
        Assert.True(EquatorProfileDefaults.Appearance.ContainsKey("Lighting (arena_equator)/AreaLightIntensity"));
        Assert.True(EquatorProfileDefaults.Appearance.ContainsKey("Lighting (arena_equator)/AreaLightFade"));
    }

    [Fact]
    public void ARunnerExistsOnlyForAFlaggedMapsScriptsScene()
    {
        string load = Method(Source("NativeAreaLights.cs"), "static void OnSceneLoaded(Scene scene, LoadSceneMode mode)");
        Assert.Contains("ArenaMapRaid.MapForScriptsScene(scene.name)", load);
        Assert.Contains("Enabled.ContainsKey(map.Key)", load);
        Assert.Single(Regex.Matches(load, @"new GameObject\("));
        string unload = Method(Source("NativeAreaLights.cs"), "static void OnSceneUnloaded(Scene scene)");
        Assert.Contains("if (_map == null) return;", unload);
        // the handlers never let an exception into the scene-loading callbacks
        Assert.Contains("catch (Exception e)", load);
        Assert.Contains("catch (Exception e)", unload);
    }

    [Fact]
    public void TheLightingTextsNoLongerSayThatRailwayStationsAreaLightsAreNotCarried()
    {
        string repairs = Source("ArenaLightingRepairs.cs");
        Assert.DoesNotContain("area lights are not carried over", repairs);
        string defaults = Source("MapLightingDefaults.cs");
        Assert.DoesNotContain("No area-light path exists", defaults);
        Assert.DoesNotContain("the port does not carry", defaults);
        Assert.Contains("1.0f : 0.5f", defaults);     // no default moved
    }

    // ---- the descriptor set ----

    static readonly string[] AreaLightMaps =
    {
        "arena_equator", "arena_airpit", "arena_bowl", "arena_iceberg", "arena_autoservice", "arena_yard", "arena_railwaystation",
    };

    static string RepoFile(string relative)
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            string path = Path.Combine(dir.FullName, relative);
            if (File.Exists(path)) return File.ReadAllText(path);
        }
        throw new FileNotFoundException(relative);
    }

    [Fact]
    public void ExactlyTheSevenMapsHaveAreaLights_AndTheFlagMirrorsTheSidecars()
    {
        foreach (var map in ArenaMapRegistry.Catalog)
        {
            using var sidecar = JsonDocument.Parse(RepoFile("tools/maps/" + map.Key["arena_".Length..] + ".json"));
            bool flag = sidecar.RootElement.TryGetProperty("has_area_lights", out var value) && value.GetBoolean();
            Assert.Equal(flag, map.HasAreaLights);
            Assert.Equal(AreaLightMaps.Contains(map.Key), map.HasAreaLights);
        }
        Assert.Equal(AreaLightMaps.OrderBy(k => k), ArenaMapRegistry.All.Where(m => m.HasAreaLights).Select(m => m.Key).OrderBy(k => k));
        Assert.False(ArenaMapRegistry.Bay5.HasAreaLights);
        Assert.False(ArenaMapRegistry.Prison.HasAreaLights);
        Assert.True(ArenaMapRegistry.RailwayStation.HasAreaLights);
        Assert.True(ArenaMapRegistry.Equator.HasAreaLights);
    }

    [Fact]
    public void EveryMapWithTheFlagIsInTheReleasedSet()
    {
        foreach (var map in ArenaMapRegistry.Catalog.Where(m => m.HasAreaLights))
            Assert.Contains(map, ArenaMapRegistry.All);
        Assert.Equal(7, ArenaMapRegistry.All.Count(m => m.HasAreaLights));
        Assert.Equal(9, ArenaMapRegistry.All.Count);
    }
}
