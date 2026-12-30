using System.Collections.Generic;
using System.Globalization;
using System.IO;
using BepInEx;
using BepInEx.Configuration;
using UnityEngine;
using UnityEngine.Rendering;

namespace StreetDress
{
    // Dresses the shop street: cables, air conditioners, windows, balconies, props, light vapour.
    // Everything is static, grouped by material (one draw call each), textures compressed on load.
    [BepInPlugin("dss.streetdress", "StreetDress", "0.1.0")]
    public class Plugin : BaseUnityPlugin
    {
        ConfigEntry<bool> enabled, vapour;
        ConfigEntry<float> mist;
        ConfigEntry<bool> stars, windows;
        string dir;
        GameObject root;
        float nextCheck;
        readonly Dictionary<string, Mesh> meshes = new Dictionary<string, Mesh>();
        readonly Dictionary<string, Texture2D> textures = new Dictionary<string, Texture2D>();
        Texture2D softDot;
        static readonly CultureInfo C = CultureInfo.InvariantCulture;

        void Awake()
        {
            enabled = Config.Bind("General", "Street dressing", true, "Show the added street details (cables, air conditioners, windows, props).");
            vapour = Config.Bind("General", "Air conditioner vapour", true, "Light vapour coming out of some air conditioners.");
            mist = Config.Bind("General", "Night mist", 2.2f, new ConfigDescription("How much thicker the air gets at night (1 = like the game).", new AcceptableValueRange<float>(1f, 5f)));
            stars = Config.Bind("General", "Starry night sky", true, "Replace the night sky with a starry sky (Poly Haven, CC0).");
            windows = Config.Bind("General", "Better windows", true, "Redrawn painted windows on the street buildings.");
            dir = Path.Combine(Path.GetDirectoryName(Info.Location), "assets");
            enabled.SettingChanged += (s, e) => Rebuild();
            vapour.SettingChanged += (s, e) => Rebuild();
        }

        void Rebuild() { if (root) Destroy(root); root = null; nextCheck = 0; }

        void Update()
        {
            if (Time.unscaledTime < nextCheck) return;
            nextCheck = Time.unscaledTime + 2f;
            if (!enabled.Value || root) return;
            var anchor = GameObject.Find("world_street");
            if (!anchor) return;
            StartCoroutine(Build(anchor));
        }

        System.Collections.IEnumerator Build(GameObject anchor)
        {
            var t0 = Time.realtimeSinceStartup;
            Material template = null; int layer = anchor.layer;
            foreach (var r in FindObjectsByType<MeshRenderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                var m = r.sharedMaterial;
                if (m && m.shader && m.shader.name == "Universal Render Pipeline/Lit" && m.name.StartsWith("M_SB_Concrete")) { template = m; layer = r.gameObject.layer; break; }
            }
            if (!template) template = new Material(Shader.Find("Universal Render Pipeline/Lit"));
            root = new GameObject("StreetDress");
            int tris = 0, groups = 0, vaps = 0;
            foreach (var line in File.ReadAllLines(Path.Combine(dir, "dress.txt")))
            {
                var p = line.Split('|');
                if (p[0] == "mat")
                {
                    var mesh = LoadMesh(p[1]); if (mesh == null) continue;
                    var go = new GameObject(p[1]); go.transform.SetParent(root.transform, false); go.layer = layer;
                    go.AddComponent<MeshFilter>().sharedMesh = mesh;
                    var mr = go.AddComponent<MeshRenderer>();
                    mr.sharedMaterial = (p[1].StartsWith("win_atlas") ? InteriorMat(null, 0.04f, p[1].EndsWith("off")) : null) ?? MakeMaterial(template, p);
                    bool thin = p[1].StartsWith("cable") || p[1].StartsWith("cloth") || p[1].StartsWith("rail") || p[1].StartsWith("glass") || p[1].StartsWith("win_");
                    mr.shadowCastingMode = thin ? ShadowCastingMode.Off : ShadowCastingMode.On;
                    mr.receiveShadows = true; mr.lightProbeUsage = LightProbeUsage.BlendProbes;
                    tris += (int)(mesh.GetIndexCount(0) / 3); groups++;
                    yield return null;   // one group per frame: no hitch
                }
                else if (p[0] == "vap" && vapour.Value) { MakeVapour(V(p[1]), V(p[2]), layer); vaps++; }
            }
            MakeBackstop(layer, template);
            if (mist.Value > 0f) MakeMist(layer);
            if (stars.Value) MakeStars(layer);
            SwapWindows();
            Logger.LogInfo($"StreetDress: {groups} groups, {tris} triangles, {vaps} vapour, {(Time.realtimeSinceStartup - t0) * 1000f:F0} ms");
        }

        static Vector3 V(string s) { var a = s.Split(' '); return new Vector3(float.Parse(a[0], C), float.Parse(a[1], C), float.Parse(a[2], C)); }

        Material MakeMaterial(Material template, string[] p)
        {
            var m = new Material(template) { name = "SD_" + p[1] };
            foreach (var prop in new[] { "_BaseMap", "_MainTex", "_BumpMap", "_MetallicGlossMap", "_OcclusionMap", "_EmissionMap", "_DetailAlbedoMap", "_DetailNormalMap", "_ParallaxMap", "_SpecGlossMap" })
                if (m.HasProperty(prop)) m.SetTexture(prop, null);
            foreach (var k in new[] { "_METALLICSPECGLOSSMAP", "_OCCLUSIONMAP", "_DETAIL_MULX2", "_PARALLAXMAP", "_NORMALMAP", "_EMISSION" }) m.DisableKeyword(k);
            var c = V(p[2]); var col = new Color(c.x, c.y, c.z).gamma;
            m.SetColor("_BaseColor", col); if (m.HasProperty("_Color")) m.SetColor("_Color", col);
            m.SetFloat("_Smoothness", 1f - float.Parse(p[3], C)); m.SetFloat("_Metallic", float.Parse(p[4], C));
            if (m.HasProperty("_SmoothnessTextureChannel")) m.SetFloat("_SmoothnessTextureChannel", 0);
            var e = V(p[5]);
            if (e.sqrMagnitude > 0) { m.EnableKeyword("_EMISSION"); m.SetColor("_EmissionColor", new Color(e.x, e.y, e.z)); m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None; }
            var baseTex = Tex(p[6], false); if (baseTex) { m.SetTexture("_BaseMap", baseTex); if (m.HasProperty("_MainTex")) m.SetTexture("_MainTex", baseTex); }
            if (baseTex && e.sqrMagnitude > 0) m.SetTexture("_EmissionMap", baseTex);   // lit picture (windows)
            var nrm = Tex(p[7], true); if (nrm) { m.SetTexture("_BumpMap", nrm); m.SetFloat("_BumpScale", 1f); m.EnableKeyword("_NORMALMAP"); }
            return m;
        }

        Texture2D Tex(string file, bool linear)
        {
            if (string.IsNullOrEmpty(file)) return null;
            if (textures.TryGetValue(file, out var t)) return t;
            var path = Path.Combine(dir, "textures", file);
            if (!File.Exists(path)) { textures[file] = null; return null; }
            t = new Texture2D(2, 2, TextureFormat.RGBA32, true, linear) { name = file, wrapMode = TextureWrapMode.Repeat, anisoLevel = 4 };
            ImageConversion.LoadImage(t, File.ReadAllBytes(path), false);
            t.Compress(true); t.Apply(true, true);   // DXT, then drop the CPU copy
            textures[file] = t; return t;
        }

        Mesh LoadMesh(string name)
        {
            if (meshes.TryGetValue(name, out var cached)) return cached;
            var path = Path.Combine(dir, "meshes", name + ".bin");
            if (!File.Exists(path)) return null;
            var bytes = File.ReadAllBytes(path);
            int nv = System.BitConverter.ToInt32(bytes, 4), ni = System.BitConverter.ToInt32(bytes, 8), o = 12;
            var v = new Vector3[nv]; var n = new Vector3[nv]; var uv = new Vector2[nv]; var tri = new int[ni];
            var f = new float[nv * 8];
            System.Buffer.BlockCopy(bytes, o, f, 0, nv * 8 * 4); o += nv * 8 * 4;
            System.Buffer.BlockCopy(bytes, o, tri, 0, ni * 4);
            for (int i = 0; i < nv; i++)
            {
                v[i] = new Vector3(f[i * 3], f[i * 3 + 1], f[i * 3 + 2]);
                n[i] = new Vector3(f[nv * 3 + i * 3], f[nv * 3 + i * 3 + 1], f[nv * 3 + i * 3 + 2]);
                uv[i] = new Vector2(f[nv * 6 + i * 2], f[nv * 6 + i * 2 + 1]);
            }
            var mesh = new Mesh { name = name, indexFormat = nv > 65000 ? IndexFormat.UInt32 : IndexFormat.UInt16 };
            mesh.vertices = v; mesh.normals = n; mesh.uv = uv; mesh.triangles = tri;
            mesh.RecalculateTangents(); mesh.RecalculateBounds(); mesh.UploadMeshData(true);
            meshes[name] = mesh; return mesh;
        }

        void MakeVapour(Vector3 pos, Vector3 fwd, int layer)
        {
            var shader = Shader.Find("Universal Render Pipeline/Particles/Unlit");
            if (!shader) return;
            var go = new GameObject("vapour"); go.transform.SetParent(root.transform, false); go.layer = layer;
            go.transform.position = pos + fwd * 0.25f;
            go.transform.rotation = Quaternion.LookRotation((fwd + Vector3.up * 0.6f).normalized);
            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = ps.main;
            main.loop = true; main.playOnAwake = true; main.prewarm = true;
            main.startLifetime = new ParticleSystem.MinMaxCurve(2.2f, 3.2f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.18f, 0.32f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.25f, 0.4f);
            main.startRotation = new ParticleSystem.MinMaxCurve(0f, 6.28f);
            main.startColor = new Color(0.9f, 0.92f, 0.95f, 0.16f);
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.gravityModifier = -0.02f; main.maxParticles = 16;
            var em = ps.emission; em.rateOverTime = 4.5f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 12f; sh.radius = 0.15f;
            var col = ps.colorOverLifetime; col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                      new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.25f), new GradientAlphaKey(0f, 1f) });
            col.color = g;
            var sz = ps.sizeOverLifetime; sz.enabled = true; sz.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, 0.6f, 1f, 2.4f));
            var rend = go.GetComponent<ParticleSystemRenderer>();
            var mat = new Material(shader) { name = "SD_Vapour" };
            mat.SetFloat("_Surface", 1f); mat.SetOverrideTag("RenderType", "Transparent");
            mat.SetInt("_SrcBlend", 5); mat.SetInt("_DstBlend", 10); mat.SetInt("_ZWrite", 0);
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); mat.renderQueue = 3000;
            mat.SetTexture("_BaseMap", SoftDot());
            rend.sharedMaterial = mat; rend.shadowCastingMode = ShadowCastingMode.Off; rend.receiveShadows = false;
            ps.Play();
        }


        // Night mist: thickens the game's own fog at night (no extra geometry, no cost).
        float baseDensity = -1f, written = -1f;
        void LateUpdate()
        {
            if (!enabled.Value || mist.Value <= 0f || !root) return;
            if (!Mathf.Approximately(RenderSettings.fogDensity, written)) baseDensity = RenderSettings.fogDensity;
            if (baseDensity < 0f) return;
            float m = Hshop.HsTimeOfDay.Minute;
            float night = float.IsNaN(m) ? 0f : Mathf.Max(Mathf.InverseLerp(1080f, 1170f, m), 1f - Mathf.InverseLerp(300f, 390f, m));
            UpdateStars(night);
            foreach (var im in interiorMats) if (im) im.SetFloat("_Brightness", Mathf.Lerp(0.8f, 1.0f, night));
            written = baseDensity * (1f + (mist.Value - 1f) * 0.5f * night);
            RenderSettings.fogDensity = written;
            if (night > 0.01f) AnimateMist();
            for (int i = 0; i < mistMats.Count; i++)
            {
                var mm = mistMats[i]; if (!mm) continue;
                float a = (0.12f - i * 0.03f) * night * Mathf.Clamp01(mist.Value / 2.2f);
                mm.SetColor("_BaseColor", new Color(0.78f, 0.82f, 0.92f, a));
                mm.SetTextureOffset("_BaseMap", Vector2.zero);
            }
        }


        // Ground mist: three very low sheets with a drifting smoke texture, faded near the walls and at night only.
        readonly List<Material> mistMats = new List<Material>();
        void MakeMist(int layer)
        {
            var shader = Shader.Find("Universal Render Pipeline/Particles/Unlit");
            var tex = Tex("mist.png", false);
            if (!shader || !tex) return;
            float[] heights = { 0.13f, 0.33f, 0.6f };
            for (int i = 0; i < heights.Length; i++)
            {
                var go = new GameObject("mist" + i); go.transform.SetParent(root.transform, false); go.layer = layer;
                go.AddComponent<MeshFilter>().sharedMesh = MistSheet(heights[i]);
                var mr = go.AddComponent<MeshRenderer>();
                var m = new Material(shader) { name = "SD_Mist" + i };
                m.SetFloat("_Surface", 1f); m.SetOverrideTag("RenderType", "Transparent");
                m.SetInt("_SrcBlend", 5); m.SetInt("_DstBlend", 10); m.SetInt("_ZWrite", 0);
                m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.renderQueue = 3000 + i;
                m.SetTexture("_BaseMap", tex); m.SetTextureScale("_BaseMap", Vector2.one);
                mr.sharedMaterial = m; mr.shadowCastingMode = ShadowCastingMode.Off; mr.receiveShadows = false;
                mistMats.Add(m);
            }
        }

        // Ground mist motion, after how real radiation fog behaves:
        //  - it drifts slowly with the light night air (about 0.2 to 0.6 m/s, mostly along the street),
        //  - each layer moves at its own speed and heading (lower air is slower), which gives depth,
        //  - its shape keeps changing: the texture is warped by slow noise (curls, billows), never just scrolled,
        //  - its density breathes: patches thicken and thin over tens of seconds,
        //  - the top surface undulates gently instead of being a flat lid.
        class MistLayer { public Mesh mesh; public Vector3[] basePos; public Vector2[] baseUv; public float[] edge; public Vector3[] pos; public Vector2[] uv; public Color[] col; public float y, speed, heading, scale, seed; }
        readonly List<MistLayer> mistLayers = new List<MistLayer>();
        const int MNX = 72, MNZ = 9;

        Mesh MistSheet(float y)
        {
            var L = new MistLayer { y = y, seed = mistLayers.Count * 17.3f };
            L.speed = 0.08f + 0.08f * mistLayers.Count;               // m/s, faster higher up
            L.heading = (mistLayers.Count % 2 == 0 ? 1f : -1f) * (6f + 5f * mistLayers.Count) * Mathf.Deg2Rad;
            L.scale = 1f / (7f - mistLayers.Count);                    // texture tiles per metre
            int n = (MNX + 1) * (MNZ + 1);
            L.basePos = new Vector3[n]; L.baseUv = new Vector2[n]; L.edge = new float[n]; L.pos = new Vector3[n]; L.uv = new Vector2[n]; L.col = new Color[n];
            var tri = new List<int>();
            for (int j = 0; j <= MNZ; j++) for (int i = 0; i <= MNX; i++)
            {
                int k = j * (MNX + 1) + i; float u = i / (float)MNX, w = j / (float)MNZ;
                L.basePos[k] = new Vector3(-32f + 60f * u, y, 0.05f + 4.5f * w);
                float e = Mathf.Clamp01(Mathf.Min(w, 1f - w) * 3.5f) * Mathf.Clamp01(Mathf.Min(u, 1f - u) * 14f);
                L.edge[k] = e * e * (3f - 2f * e);
            }
            for (int j = 0; j < MNZ; j++) for (int i = 0; i < MNX; i++)
            {
                int a = j * (MNX + 1) + i, b = a + 1, d = a + MNX + 1, f = d + 1;
                tri.AddRange(new[] { a, d, b, b, d, f, a, b, d, b, f, d });
            }
            L.mesh = new Mesh { name = "mist" }; L.mesh.MarkDynamic();
            L.mesh.vertices = L.basePos; L.mesh.uv = new Vector2[n]; L.mesh.colors = new Color[n]; L.mesh.SetTriangles(tri, 0);
            L.mesh.bounds = new Bounds(new Vector3(-2f, y, 2.3f), new Vector3(62f, 2f, 6f));
            mistLayers.Add(L);
            return L.mesh;
        }

        float mistT;
        void AnimateMist()
        {
            mistT += Time.deltaTime;
            float t = mistT;
            foreach (var L in mistLayers)
            {
                // wind slowly veers and gusts
                float gust = 0.75f + 0.35f * Mathf.PerlinNoise(L.seed, t * 0.012f);
                float hd = L.heading + 0.25f * (Mathf.PerlinNoise(L.seed + 5f, t * 0.008f) - 0.5f);
                Vector2 drift = new Vector2(Mathf.Cos(hd), Mathf.Sin(hd)) * (L.speed * gust * t);
                for (int k = 0; k < L.basePos.Length; k++)
                {
                    var p = L.basePos[k];
                    // domain warp: two slow noise fields bend the sampling point, so the shapes curl and billow
                    float wx = Mathf.PerlinNoise(p.x * 0.09f + t * 0.014f + L.seed, p.z * 0.25f + t * 0.008f) - 0.5f;
                    float wz = Mathf.PerlinNoise(p.x * 0.09f - t * 0.012f + L.seed + 31f, p.z * 0.25f - t * 0.01f) - 0.5f;
                    float sx = p.x - drift.x + wx * 3.2f, sz = p.z - drift.y + wz * 1.6f;
                    L.uv[k] = new Vector2(sx * L.scale, sz * L.scale * 1.4f);
                    // breathing density: big slow patches
                    float breath = Mathf.PerlinNoise(sx * 0.05f + L.seed, sz * 0.15f + t * 0.006f);
                    float a = L.edge[k] * Mathf.Lerp(0.35f, 1.15f, breath);
                    L.col[k] = new Color(1f, 1f, 1f, Mathf.Clamp01(a));
                    // gentle undulation of the top surface
                    L.pos[k] = new Vector3(p.x, p.y + (L.y < 0.2f ? 0.05f : 0.12f) * (Mathf.PerlinNoise(sx * 0.12f, t * 0.02f + L.seed) - 0.5f), p.z);
                }
                L.mesh.vertices = L.pos; L.mesh.uv = L.uv; L.mesh.colors = L.col;
            }
        }


        // Starry night: the game's sky shader can show a sky picture (_MainTex, blended by _HdriAmount).
        Material lastSky; Texture skyTex; bool skyLogged;
        void UpdateSky(float night)
        {
            if (!stars.Value) return;
            var sky = RenderSettings.skybox;
            if (!sky || !sky.HasProperty("_MainTex") || !sky.HasProperty("_HdriAmount")) { if (!skyLogged) { skyLogged = true; Logger.LogInfo("StreetDress: sky has no picture slot (" + (sky ? sky.shader.name : "none") + ")"); } return; }
            if (sky != lastSky)
            {
                lastSky = sky;
                var cur = sky.GetTexture("_MainTex");
                if (skyTex == null) skyTex = (cur != null && cur.dimension == TextureDimension.Cube) ? SkyCube() : Tex("sky_night.png", false);
                if (!skyLogged) { skyLogged = true; Logger.LogInfo($"StreetDress: sky {sky.shader.name}, picture {(cur ? cur.dimension + " " + cur.width + "x" + cur.height + " " + cur.name : "none")}"); }
                originalSky = cur;
            }
            if (night > 0.01f) { if (sky.GetTexture("_MainTex") != skyTex) sky.SetTexture("_MainTex", skyTex); sky.SetFloat("_HdriAmount", night); }
            else if (originalSky != null && sky.GetTexture("_MainTex") == skyTex) sky.SetTexture("_MainTex", originalSky);
        }
        Texture originalSky;

        Cubemap SkyCube()
        {
            var path = Path.Combine(dir, "textures", "sky_night.png");
            var eq = new Texture2D(2, 2, TextureFormat.RGBA32, false); ImageConversion.LoadImage(eq, File.ReadAllBytes(path), false);
            int s = 512; var cube = new Cubemap(s, TextureFormat.RGBA32, true);
            var px = new Color[s * s];
            foreach (CubemapFace f in new[] { CubemapFace.PositiveX, CubemapFace.NegativeX, CubemapFace.PositiveY, CubemapFace.NegativeY, CubemapFace.PositiveZ, CubemapFace.NegativeZ })
            {
                for (int y = 0; y < s; y++) for (int x = 0; x < s; x++)
                {
                    float a = 2f * (x + 0.5f) / s - 1f, b = 2f * (y + 0.5f) / s - 1f; Vector3 d;
                    switch (f)
                    {
                        case CubemapFace.PositiveX: d = new Vector3(1, -b, -a); break;
                        case CubemapFace.NegativeX: d = new Vector3(-1, -b, a); break;
                        case CubemapFace.PositiveY: d = new Vector3(a, 1, b); break;
                        case CubemapFace.NegativeY: d = new Vector3(a, -1, -b); break;
                        case CubemapFace.PositiveZ: d = new Vector3(a, -b, 1); break;
                        default: d = new Vector3(-a, -b, -1); break;
                    }
                    d.Normalize();
                    float u = 0.5f + Mathf.Atan2(d.x, d.z) / (2f * Mathf.PI), v = 0.5f + Mathf.Asin(d.y) / Mathf.PI;
                    px[y * s + x] = eq.GetPixelBilinear(u, v);
                }
                cube.SetPixels(px, f);
            }
            cube.Apply(true, true); Destroy(eq); return cube;
        }


        // The game's painted windows (one 4x4 atlas on M_SB_Windows): swap in a redrawn atlas.

        // Interior mapping windows: shader from our AssetBundle, room atlas + curtain atlas as PNG.
        Shader interiorShader; bool interiorTried; Texture2D roomsTex, frontsTex;
        readonly List<Material> interiorMats = new List<Material>();
        Shader InteriorShader()
        {
            if (interiorTried) return interiorShader; interiorTried = true;
            var path = Path.Combine(dir, "dss_interior");
            if (!File.Exists(path)) { Logger.LogInfo("StreetDress: no interior shader bundle"); return null; }
            var ab = AssetBundle.LoadFromFile(path);
            if (ab) { interiorShader = ab.LoadAsset<Shader>("InteriorWindow"); if (!interiorShader) foreach (var s in ab.LoadAllAssets<Shader>()) interiorShader = s; }
            if (interiorShader && !interiorShader.isSupported) { Logger.LogWarning("StreetDress: interior shader not supported"); interiorShader = null; }
            roomsTex = Tex("interior_rooms.png", false); frontsTex = Tex("interior_fronts.png", false);
            if (roomsTex) { roomsTex.wrapMode = TextureWrapMode.Clamp; }
            if (frontsTex) { frontsTex.wrapMode = TextureWrapMode.Clamp; }
            Logger.LogInfo($"StreetDress: interior shader {(interiorShader ? "loaded" : "missing")}");
            return interiorShader;
        }
        Material InteriorMat(Texture orig, float margin, bool off)
        {
            var sh = InteriorShader(); if (!sh || !roomsTex) return null;
            var m = new Material(sh) { name = "SD_Interior" };
            m.SetTexture("_Rooms", roomsTex); m.SetFloat("_RoomCount", 8f);
            if (frontsTex) m.SetTexture("_Fronts", frontsTex);
            if (orig) m.SetTexture("_Orig", orig);
            m.SetFloat("_Margin", margin); m.SetFloat("_ForceOff", off ? 1f : 0f);
            interiorMats.Add(m); return m;
        }

        void SwapWindows()
        {
            if (!windows.Value) return;
            Texture2D tex = null; int n = 0, k = 0; Material im = null;
            foreach (var r in FindObjectsOfType<Renderer>())
            {
                var ms = r.sharedMaterials; bool changed = false;
                for (int i = 0; i < ms.Length; i++)
                {
                    var m = ms[i];
                    if (!m || !m.name.StartsWith("M_SB_Windows")) continue;
                    if (im == null) { var orig = m.HasProperty("_BaseMap") ? m.GetTexture("_BaseMap") : m.mainTexture; im = InteriorMat(orig, 0f, false); }
                    if (im != null) { ms[i] = im; changed = true; k++; continue; }
                    if (tex == null) tex = Tex("windows_new.png", false);
                    if (!tex) return;
                    foreach (var prop in new[] { "_BaseMap", "_MainTex", "_EmissionMap" })
                        if (m.HasProperty(prop) && m.GetTexture(prop) != null && m.GetTexture(prop) != tex) { m.SetTexture(prop, tex); n++; }
                }
                if (changed) r.sharedMaterials = ms;
            }
            if (k > 0) Logger.LogInfo($"StreetDress: interior windows on {k} game window slots");
            if (n > 0) Logger.LogInfo($"StreetDress: windows atlas replaced ({n} slots)");
        }


        // A dark floor just under the street level: fills the small gaps of the game's ground (no sky seen through them).
        void MakeBackstop(int layer, Material template)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Quad); Destroy(go.GetComponent<Collider>());
            go.name = "ground_backstop"; go.layer = layer; go.transform.SetParent(root.transform, false);
            go.transform.position = new Vector3(-2f, -0.03f, 2.3f); go.transform.rotation = Quaternion.Euler(90f, 0f, 0f); go.transform.localScale = new Vector3(70f, 14f, 1f);
            var m = new Material(template) { name = "SD_Backstop" };
            foreach (var prop in new[] { "_BaseMap", "_MainTex", "_BumpMap", "_EmissionMap" }) if (m.HasProperty(prop)) m.SetTexture(prop, null);
            m.DisableKeyword("_NORMALMAP"); m.DisableKeyword("_EMISSION");
            m.SetColor("_BaseColor", new Color(0.09f, 0.09f, 0.1f)); m.SetFloat("_Smoothness", 0.2f); m.SetFloat("_Metallic", 0f);
            var r = go.GetComponent<MeshRenderer>(); r.sharedMaterial = m; r.shadowCastingMode = ShadowCastingMode.Off;
        }


        // Starry night: a dome of real star points drawn around the camera (sharp at any angle, no stretched picture).
        GameObject dome; Material starMat; bool starLogged, skyDbg;
        void MakeStars(int layer)
        {
            var shader = Shader.Find("Universal Render Pipeline/Particles/Unlit"); if (!shader) return;
            var rnd = new System.Random(1234); float R = 1f;
            var v = new List<Vector3>(); var uv = new List<Vector2>(); var col = new List<Color>(); var tri = new List<int>();
            void Star(Vector3 d, float size, Color c)
            {
                d.Normalize(); var right = Vector3.Cross(d, Mathf.Abs(d.y) > 0.99f ? Vector3.right : Vector3.up).normalized; var up = Vector3.Cross(right, d);
                var p = d * R; float s = size * R; int b = v.Count;
                v.Add(p - right * s - up * s); v.Add(p + right * s - up * s); v.Add(p + right * s + up * s); v.Add(p - right * s + up * s);
                uv.Add(new Vector2(0, 0)); uv.Add(new Vector2(1, 0)); uv.Add(new Vector2(1, 1)); uv.Add(new Vector2(0, 1));
                for (int k = 0; k < 4; k++) col.Add(c);
                tri.AddRange(new[] { b, b + 2, b + 1, b, b + 3, b + 2 });
            }
            float F() => (float)rnd.NextDouble();
            Vector3 Up() { float y = Mathf.Lerp(0.08f, 1f, Mathf.Sqrt(F())); float a = F() * Mathf.PI * 2f, r = Mathf.Sqrt(1 - y * y); return new Vector3(Mathf.Cos(a) * r, y, Mathf.Sin(a) * r); }
            // stars: many faint, few bright; slight colour temperature spread
            for (int i = 0; i < 2600; i++)
            {
                float m = Mathf.Pow(F(), 3.2f);
                var tint = F() < 0.15f ? new Color(1f, 0.85f, 0.7f) : F() < 0.3f ? new Color(0.75f, 0.85f, 1f) : Color.white;
                Star(Up(), 0.0016f + 0.0042f * m, new Color(tint.r, tint.g, tint.b, 0.25f + 0.75f * m));
            }
            // milky way: a faint dusty band along a tilted great circle
            var axis = Quaternion.Euler(28f, 35f, 0f) * Vector3.up;
            var b1 = Vector3.Cross(axis, Vector3.forward).normalized; var b2 = Vector3.Cross(axis, b1);
            for (int i = 0; i < 1800; i++)
            {
                float a = F() * Mathf.PI * 2f; float off = (F() + F() + F() - 1.5f) * 0.16f;
                var d = (b1 * Mathf.Cos(a) + b2 * Mathf.Sin(a) + axis * off).normalized; if (d.y < 0.08f) continue;
                if (F() < 0.6f) Star(d, 0.018f + 0.03f * F(), new Color(0.75f, 0.78f, 0.95f, 0.035f));
                else Star(d, 0.0012f + 0.0018f * F(), new Color(1f, 1f, 1f, 0.5f));
            }
            var mesh = new Mesh { name = "stars", indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
            mesh.SetVertices(v); mesh.SetUVs(0, uv); mesh.SetColors(col); mesh.SetTriangles(tri, 0); mesh.bounds = new Bounds(Vector3.zero, Vector3.one * 2f);
            dome = new GameObject("star_dome"); dome.layer = layer; dome.transform.SetParent(root.transform, false);
            dome.AddComponent<MeshFilter>().sharedMesh = mesh;
            var mr = dome.AddComponent<MeshRenderer>(); mr.shadowCastingMode = ShadowCastingMode.Off; mr.receiveShadows = false;
            // Sprites/Default ignores fog, so the stars are not washed out by the night fog
            var ss = Shader.Find("Sprites/Default") ?? shader;
            starMat = new Material(ss) { name = "SD_Stars" }; starMat.renderQueue = 2990;
            starMat.SetTexture("_MainTex", SoftDot());
            if (starMat.HasProperty("_BaseMap")) starMat.SetTexture("_BaseMap", SoftDot()); mr.sharedMaterial = starMat;
        }

        void UpdateStars(float night)
        {
            if (!stars.Value || !dome) return;
            var cam = Camera.main;
            if (cam)
            {
                dome.transform.position = cam.transform.position;
                float r = Mathf.Clamp(cam.farClipPlane * 0.85f, 5f, 400f); dome.transform.localScale = Vector3.one * r;
                if (!starLogged) { starLogged = true; Logger.LogInfo($"StreetDress: stars at {r:0} m (camera far {cam.farClipPlane:0}, fog {RenderSettings.fogMode} {RenderSettings.fogDensity:0.0000})"); }
            }
            bool on = night > 0.01f; if (dome.activeSelf != on) dome.SetActive(on);
            // deep blue night sky with soft shading towards the horizon (the game's night sky is too light and pink)
            var sky = RenderSettings.skybox;
            if (sky && sky.HasProperty("_Zenith") && night > 0f)
            {
                void Mix(string prop, Color target) { if (sky.HasProperty(prop)) sky.SetColor(prop, Color.Lerp(sky.GetColor(prop), target, night)); }
                Mix("_Zenith", new Color(0.004f, 0.006f, 0.018f)); Mix("_Upper", new Color(0.007f, 0.011f, 0.032f));
                Mix("_Mid", new Color(0.012f, 0.018f, 0.048f)); Mix("_Low", new Color(0.026f, 0.03f, 0.065f));
                Mix("_Glow", new Color(0.045f, 0.035f, 0.06f)); Mix("_Ground", new Color(0.01f, 0.012f, 0.02f));
                if (sky.HasProperty("_HdriAmount")) sky.SetFloat("_HdriAmount", sky.GetFloat("_HdriAmount") * (1f - night));   // the game's cloudy sky photo lights it up
                if (sky.HasProperty("_GradeAmount")) sky.SetFloat("_GradeAmount", sky.GetFloat("_GradeAmount") * (1f - night));
                RenderSettings.fogColor = Color.Lerp(RenderSettings.fogColor, new Color(0.035f, 0.04f, 0.07f), night * 0.85f);
                if (!skyDbg) { skyDbg = true; Logger.LogInfo($"StreetDress: night sky {night:0.00} zenith {sky.GetColor("_Zenith")} exposure {(sky.HasProperty("_Exposure") ? sky.GetFloat("_Exposure") : -1f)}"); }
            }
            if (on) starMat.SetColor(starMat.HasProperty("_BaseColor") ? "_BaseColor" : "_Color", new Color(1f, 1f, 1f, night));
        }

        Texture2D SoftDot()
        {
            if (softDot) return softDot;
            softDot = new Texture2D(64, 64, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[64 * 64];
            for (int y = 0; y < 64; y++) for (int x = 0; x < 64; x++)
            {
                float dx = (x + 0.5f) / 32f - 1f, dy = (y + 0.5f) / 32f - 1f;
                float a = Mathf.Clamp01(1f - Mathf.Sqrt(dx * dx + dy * dy)); a = a * a * (3f - 2f * a);
                px[y * 64 + x] = new Color32(255, 255, 255, (byte)(a * 255f));
            }
            softDot.SetPixels32(px); softDot.Apply(false, true); return softDot;
        }
    }
}
