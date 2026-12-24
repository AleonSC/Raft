using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

/// <summary>
/// Creates the render pipeline settings, materials and scene. Runs by itself the first time the
/// project is opened (when the scene does not exist yet); after that only from the Raft menu.
/// </summary>
[InitializeOnLoad]
static class RaftSceneBuilder
{
    const string ScenePath = "Assets/Scenes/Raft.unity";
    const string Art = "Assets/Raft/Art/";
    const string Shaders = "Assets/Raft/Shaders/";
    const string Materials = "Assets/Raft/Materials/";
    const string Settings = "Assets/Raft/Settings/";

    // Top of the planks, measured from the waterline. Printed by Blender/build_raft.py.
    const float DeckHeight = 0.36f;

    static RaftSceneBuilder()
    {
        if (!File.Exists(ScenePath))
            EditorApplication.update += BuildWhenReady;
    }

    static void BuildWhenReady()
    {
        if (EditorApplication.isCompiling || EditorApplication.isUpdating ||
            EditorApplication.isPlayingOrWillChangePlaymode)
            return;
        EditorApplication.update -= BuildWhenReady;
        Build();
    }

    [MenuItem("Raft/Rebuild Scene")]
    static void Rebuild()
    {
        if (!File.Exists(ScenePath) ||
            EditorUtility.DisplayDialog("Rebuild Scene", $"This replaces {ScenePath}, including any changes you made to it.", "Rebuild", "Cancel"))
            Build();
    }

    /// <summary>Also callable from the command line with -executeMethod RaftSceneBuilder.Build.</summary>
    public static void Build()
    {
        foreach (string folder in new[] { "Assets/Scenes", Materials, Settings })
            Directory.CreateDirectory(folder);
        AssetDatabase.Refresh();

        ConfigurePipeline();

        Material wood = CreateRaftMaterial();
        var noise = Load<Texture2D>(Art + "Water/WaterNoise.png");
        Material water = CreateMaterial("Ocean", Load<Shader>(Shaders + "Ocean.shader"));
        water.SetTexture("_RippleMap", Load<Texture2D>(Art + "Water/WaterRipples.png"));
        water.SetTexture("_NoiseMap", noise);
        Material sky = CreateMaterial("Sky", Load<Shader>(Shaders + "Sky.shader"));
        sky.SetTexture("_NoiseMap", noise);

        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

        Light sun = CreateSun();
        SetUpEnvironment(sky, sun);
        OceanSurface ocean = CreateOcean(water);
        Transform raft = CreateRaft(wood, ocean);
        Transform player = CreatePlayer(raft);
        SetReference(ocean, "sun", sun);
        SetReference(ocean, "viewer", player);
        CreatePostProcessing();

        AssetDatabase.SaveAssets();
        EditorSceneManager.SaveScene(scene, ScenePath);
        EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
        Debug.Log($"Raft scene created at {ScenePath}. Press Play.");
    }

    // ---------------------------------------------------------------- rendering

    static void ConfigurePipeline()
    {
        var pipeline = GraphicsSettings.defaultRenderPipeline as UniversalRenderPipelineAsset;
        if (pipeline == null)
        {
            var renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
            renderer.postProcessData = AssetDatabase.LoadAssetAtPath<PostProcessData>(
                "Packages/com.unity.render-pipelines.universal/Runtime/Data/PostProcessData.asset");
            AssetDatabase.CreateAsset(renderer, Settings + "Raft_Renderer.asset");
            ResourceReloader.ReloadAllNullIn(renderer, UniversalRenderPipelineAsset.packagePath);

            pipeline = UniversalRenderPipelineAsset.Create(renderer);
            AssetDatabase.CreateAsset(pipeline, Settings + "Raft_URP.asset");
            GraphicsSettings.defaultRenderPipeline = pipeline;
        }

        // The water needs to see the raft behind it to look see-through.
        pipeline.supportsCameraDepthTexture = true;
        pipeline.supportsCameraOpaqueTexture = true;
        pipeline.supportsHDR = true;
        pipeline.msaaSampleCount = 4;
        // The raft is the only thing casting shadows, so spend all the resolution on it.
        pipeline.shadowDistance = 20f;
        EditorUtility.SetDirty(pipeline);

        PlayerSettings.colorSpace = ColorSpace.Linear;
    }

    static void CreatePostProcessing()
    {
        string path = Settings + "Raft_PostProcessing.asset";
        AssetDatabase.DeleteAsset(path);
        var profile = ScriptableObject.CreateInstance<VolumeProfile>();
        AssetDatabase.CreateAsset(profile, path);

        var tonemapping = profile.Add<Tonemapping>();
        tonemapping.mode.Override(TonemappingMode.ACES);
        var bloom = profile.Add<Bloom>();
        bloom.threshold.Override(1.1f);
        bloom.intensity.Override(0.35f);
        bloom.scatter.Override(0.65f);
        foreach (VolumeComponent component in profile.components)
            AssetDatabase.AddObjectToAsset(component, profile);

        var volume = new GameObject("Post Processing").AddComponent<Volume>();
        volume.isGlobal = true;
        volume.sharedProfile = profile;
    }

    static Material CreateRaftMaterial()
    {
        Material material = CreateMaterial("Raft", Shader.Find("Universal Render Pipeline/Lit"));
        var mask = Load<Texture2D>(Art + "Raft/Raft_Mask.png");
        material.SetTexture("_BaseMap", Load<Texture2D>(Art + "Raft/Raft_Albedo.png"));
        material.SetTexture("_BumpMap", Load<Texture2D>(Art + "Raft/Raft_Normal.png"));
        material.SetTexture("_MetallicGlossMap", mask);     // R = metallic, A = smoothness
        material.SetTexture("_OcclusionMap", mask);         // G = occlusion
        material.SetFloat("_Smoothness", 1f);
        material.SetFloat("_EnvironmentReflections", 0f);   // the sky is not baked into a probe
        material.EnableKeyword("_NORMALMAP");
        material.EnableKeyword("_METALLICSPECGLOSSMAP");
        material.EnableKeyword("_OCCLUSIONMAP");
        material.EnableKeyword("_ENVIRONMENTREFLECTIONS_OFF");
        return material;
    }

    // ---------------------------------------------------------------- scene

    static Light CreateSun()
    {
        var sun = new GameObject("Sun").AddComponent<Light>();
        sun.type = LightType.Directional;
        sun.color = new Color(1f, 0.93f, 0.82f);
        sun.intensity = 2f;
        sun.shadows = LightShadows.Soft;
        sun.transform.rotation = Quaternion.Euler(34f, 205f, 0f);
        return sun;
    }

    static void SetUpEnvironment(Material sky, Light sun)
    {
        RenderSettings.skybox = sky;
        RenderSettings.sun = sun;
        RenderSettings.fog = false;
        RenderSettings.ambientMode = AmbientMode.Trilight;
        RenderSettings.ambientSkyColor = new Color(0.68f, 0.80f, 0.94f);
        RenderSettings.ambientEquatorColor = new Color(0.66f, 0.73f, 0.78f);
        RenderSettings.ambientGroundColor = new Color(0.28f, 0.42f, 0.48f);
        RenderSettings.reflectionIntensity = 0f;
    }

    static OceanSurface CreateOcean(Material water)
    {
        var ocean = new GameObject("Ocean", typeof(MeshFilter), typeof(MeshRenderer));
        var renderer = ocean.GetComponent<MeshRenderer>();
        renderer.sharedMaterial = water;
        renderer.shadowCastingMode = ShadowCastingMode.Off;
        return ocean.AddComponent<OceanSurface>();
    }

    static Transform CreateRaft(Material wood, OceanSurface ocean)
    {
        var raft = new GameObject("Raft");
        SetReference(raft.AddComponent<RaftFloat>(), "ocean", ocean);
        raft.AddComponent<Rigidbody>().isKinematic = true;

        var model = (GameObject)PrefabUtility.InstantiatePrefab(Load<GameObject>(Art + "Raft/Raft.fbx"), raft.transform);
        foreach (MeshRenderer renderer in model.GetComponentsInChildren<MeshRenderer>())
            renderer.sharedMaterial = wood;

        // Logs, deck, and the two lashed cross-beams.
        AddBox(raft, new Vector3(0f, 0.08f, 0f), new Vector3(3.95f, 0.47f, 5.6f));
        AddBox(raft, new Vector3(0f, DeckHeight - 0.1f, 0f), new Vector3(4.05f, 0.2f, 4.5f));
        AddBox(raft, new Vector3(0f, 0.37f, 2.47f), new Vector3(4.2f, 0.2f, 0.18f));
        AddBox(raft, new Vector3(0f, 0.37f, -2.47f), new Vector3(4.2f, 0.2f, 0.18f));
        return raft.transform;
    }

    static void AddBox(GameObject owner, Vector3 center, Vector3 size)
    {
        var box = owner.AddComponent<BoxCollider>();
        box.center = center;
        box.size = size;
    }

    static Transform CreatePlayer(Transform raft)
    {
        var player = new GameObject("Player");
        player.transform.position = new Vector3(0f, DeckHeight + 0.03f, -1.2f);

        var body = player.AddComponent<CharacterController>();
        body.height = 1.8f;
        body.radius = 0.3f;
        body.center = new Vector3(0f, 0.9f, 0f);
        body.skinWidth = 0.03f;
        body.stepOffset = 0.3f;

        var view = new GameObject("Camera") { tag = "MainCamera" };
        view.transform.SetParent(player.transform, false);
        view.transform.localPosition = new Vector3(0f, 1.65f, 0f);
        var camera = view.AddComponent<Camera>();
        camera.fieldOfView = 65f;
        camera.nearClipPlane = 0.05f;
        camera.farClipPlane = 7000f;
        camera.GetUniversalAdditionalCameraData().renderPostProcessing = true;
        view.AddComponent<AudioListener>();

        var controller = player.AddComponent<FirstPersonController>();
        SetReference(controller, "view", view.transform);
        SetReference(controller, "raft", raft);
        return player.transform;
    }

    // ---------------------------------------------------------------- helpers

    static T Load<T>(string path) where T : Object
    {
        var asset = AssetDatabase.LoadAssetAtPath<T>(path);
        if (asset == null)
            throw new FileNotFoundException($"Could not load {typeof(T).Name}", path);
        return asset;
    }

    static Material CreateMaterial(string name, Shader shader)
    {
        string path = Materials + name + ".mat";
        var material = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (material == null)
        {
            material = new Material(shader);
            AssetDatabase.CreateAsset(material, path);
        }
        EditorUtility.SetDirty(material);
        return material;
    }

    static void SetReference(Object target, string field, Object value)
    {
        var serialized = new SerializedObject(target);
        serialized.FindProperty(field).objectReferenceValue = value;
        serialized.ApplyModifiedPropertiesWithoutUndo();
    }
}
