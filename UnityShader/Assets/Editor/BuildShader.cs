using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
public static class BuildShader
{
    public static void Build()
    {
        AssetDatabase.Refresh();
        // the game runs on Direct3D 12: compile the shader for it (and D3D11 as a fallback)
        PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.StandaloneWindows64, false);
        PlayerSettings.SetGraphicsAPIs(BuildTarget.StandaloneWindows64, new[] { UnityEngine.Rendering.GraphicsDeviceType.Direct3D12, UnityEngine.Rendering.GraphicsDeviceType.Direct3D11 });
        // a URP asset must be active, otherwise URP's build stripping removes every variant of the shader
        const string rp = "Assets/URP.asset";
        var urp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(rp);
        if (urp == null) { urp = UniversalRenderPipelineAsset.Create(); AssetDatabase.CreateAsset(urp, rp); AssetDatabase.SaveAssets(); }
        GraphicsSettings.defaultRenderPipeline = urp;
        for (int q = 0; q < QualitySettings.names.Length; q++) { QualitySettings.SetQualityLevel(q, false); QualitySettings.renderPipeline = urp; }
        var imp = AssetImporter.GetAtPath("Assets/Interior/InteriorWindow.shader"); imp.assetBundleName = "dss_interior";
        string outDir = "Bundles"; Directory.CreateDirectory(outDir);
        BuildPipeline.BuildAssetBundles(outDir, BuildAssetBundleOptions.ChunkBasedCompression, BuildTarget.StandaloneWindows64);
        Debug.Log("BUNDLE OK");
    }
}
