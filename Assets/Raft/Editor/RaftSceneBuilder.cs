using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

/// <summary>
/// Creates the render pipeline settings, materials and scene. Runs by itself the first time the
/// project is opened (when the scene does not exist yet) and offers to when the scene is from
/// before the newest part of the game was added; after that only from the Raft menu.
/// </summary>
[InitializeOnLoad]
static partial class RaftSceneBuilder
{
    const string ScenePath = "Assets/Scenes/Raft.unity";
    const string Art = "Assets/Raft/Art/";
    const string Shaders = "Assets/Raft/Shaders/";
    const string Materials = "Assets/Raft/Materials/";
    const string Settings = "Assets/Raft/Settings/";

    const string BoatModel = Art + "Boat/Boat.fbx";
    const string OarModel = Art + "Boat/Oar.fbx";
    const string MapModel = Art + "Map/Map.fbx";
    const string ChestModel = Art + "Chest/Chest.fbx";
    const string ChuteModel = Art + "Chute/ChutePiece.fbx";
    const string Newest = "Assets/Raft/Scripts/RaftSound.cs"; // a scene without it is out of date
    const string KeepSceneKey = "Raft.KeepSceneWithoutSound";

    // Top of the planks, measured from the waterline. Printed by Blender/build_raft.py.
    const float DeckHeight = 0.36f;

    static RaftSceneBuilder() => EditorApplication.update += BuildWhenReady;

    static void BuildWhenReady()
    {
        if (EditorApplication.isCompiling || EditorApplication.isUpdating ||
            EditorApplication.isPlayingOrWillChangePlaymode)
            return;
        EditorApplication.update -= BuildWhenReady;
        if (!File.Exists(ScenePath))
            Build();
        else if (!Application.isBatchMode && EditorUserSettings.GetConfigValue(KeepSceneKey) != "yes" &&
                 Array.IndexOf(AssetDatabase.GetDependencies(ScenePath), Newest) < 0)
            OfferUpdate();
    }

    static void OfferUpdate()
    {
        if (EditorUtility.DisplayDialog("Raft: new content",
                "Your scene was made before the raft, the island and the shaft had sound.\n\n" +
                "Rebuild it now? This replaces " + ScenePath + ", including any changes you made to it.",
                "Rebuild", "Keep my scene"))
            Build();
        else
            EditorUserSettings.SetConfigValue(KeepSceneKey, "yes");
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

        Material wood = CreateBakedMaterial("Raft", "Raft");
        Material wreck = CreateBakedMaterial("Boat", "Boat");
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
        Floater boat = CreateBoat(wreck, ocean);
        Transform raft = CreateRaft(wood, ocean, boat);
        CreateOars(wreck, raft, boat);
        Transform player = CreatePlayer(raft, ocean);
        var eyes = player.GetComponentInChildren<Camera>();
        var worlds = new GameObject("Worlds").AddComponent<Worlds>();
        Transform island = CreateIsland(ocean, raft, boat, worlds);
        CreateMap(boat, eyes, island);
        CreateField(worlds, ocean, sun, new[] { island.gameObject, raft.gameObject, boat.gameObject }, eyes,
            island.GetComponentInChildren<Chute>(true));
        CreateSounds(eyes, raft, boat);
        SetField(ocean, "sun", sun);
        SetField(ocean, "viewer", player);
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
        // Shadows only matter close to the player, so spend all the resolution there.
        pipeline.shadowDistance = 20f;
        // In the Watcher's field a flashlight and lamps are all the light there is.
        pipeline.maxAdditionalLightsCount = 8;
        SetField(pipeline, "m_AdditionalLightShadowsSupported", true);
        EditorUtility.SetDirty(pipeline);

        PlayerSettings.colorSpace = ColorSpace.Linear;
    }

    static void CreatePostProcessing()
    {
        VolumeProfile profile = CreateProfile("Raft_PostProcessing");
        var tonemapping = profile.Add<Tonemapping>();
        tonemapping.mode.Override(TonemappingMode.ACES);
        var bloom = profile.Add<Bloom>();
        bloom.threshold.Override(1.1f);
        bloom.intensity.Override(0.35f);
        bloom.scatter.Override(0.65f);
        SaveComponents(profile);

        var volume = new GameObject("Post Processing").AddComponent<Volume>();
        volume.isGlobal = true;
        volume.sharedProfile = profile;
    }

    static VolumeProfile CreateProfile(string name)
    {
        string path = Settings + name + ".asset";
        AssetDatabase.DeleteAsset(path);
        var profile = ScriptableObject.CreateInstance<VolumeProfile>();
        AssetDatabase.CreateAsset(profile, path);
        return profile;
    }

    static void SaveComponents(VolumeProfile profile)
    {
        foreach (VolumeComponent component in profile.components)
            AssetDatabase.AddObjectToAsset(component, profile);
    }

    static Material CreateBakedMaterial(string folder, string name)
    {
        string textures = $"{Art}{folder}/{name}_";
        Material material = CreateMaterial(name, Shader.Find("Universal Render Pipeline/Lit"));
        var mask = Load<Texture2D>(textures + "Mask.png");
        material.SetTexture("_BaseMap", Load<Texture2D>(textures + "Albedo.png"));
        material.SetTexture("_BumpMap", Load<Texture2D>(textures + "Normal.png"));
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
        // Haze over the island, in the colour the sky has at the horizon. (The sea and sky do their own.)
        RenderSettings.fog = true;
        RenderSettings.fogMode = FogMode.ExponentialSquared;
        RenderSettings.fogDensity = 0.0016f;
        RenderSettings.fogColor = new Color(0.62f, 0.80f, 0.93f).gamma;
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

    static Floater CreateBoat(Material wreck, OceanSurface ocean)
    {
        var boat = new GameObject("Derelict Boat");
        // Dead ahead, just far enough to start as a speck on the horizon.
        boat.transform.SetPositionAndRotation(new Vector3(-32f, 0f, 150f), Quaternion.Euler(0f, 25f, 0f));
        boat.AddComponent<Rigidbody>().isKinematic = true;
        var floater = boat.AddComponent<Floater>();
        SetField(floater, "ocean", ocean);
        SetField(floater, "halfSize", new Vector2(0.9f, 2.4f));
        SetField(floater, "heaviness", 0.3f);

        // Half flooded: down by the stern and leaning towards the side the raft arrives on.
        var hull = new GameObject("Hull").transform;
        hull.SetParent(boat.transform, false);
        hull.SetLocalPositionAndRotation(new Vector3(0f, -0.02f, 0f), Quaternion.Euler(-2.5f, 0f, -6f));
        PlaceModel(BoatModel, wreck, hull);
        PlaceShape(Art + "Boat/BoatCollider.fbx", hull);
        return floater;
    }

    static Transform CreateIsland(OceanSurface ocean, Transform raft, Floater boat, Worlds worlds)
    {
        // Straight out from the wreck's open side, clear of the mast and ropes, with the bay facing it.
        // That way is up on the map.
        Quaternion bearing = Quaternion.Euler(0f, 110f, 0f);
        var island = new GameObject("Island").transform;
        island.SetPositionAndRotation(boat.transform.position + bearing * Vector3.forward * 300f, bearing);

        Material ground = CreateBakedMaterial("Island", "Island");
        // Close-up grain, repeated every 2.5 m over the 216 x 176 m the main textures cover.
        ground.SetTexture("_DetailAlbedoMap", Load<Texture2D>(Art + "Island/Ground_Detail.png"));
        ground.SetTexture("_DetailNormalMap", Load<Texture2D>(Art + "Island/Ground_DetailNormal.png"));
        ground.SetTextureScale("_DetailAlbedoMap", new Vector2(216f / 2.5f, 176f / 2.5f));
        ground.EnableKeyword("_DETAIL_MULX2");
        Material plants = CreateBakedMaterial("Island", "IslandPlants");
        plants.SetFloat("_Cull", (float)CullMode.Off);      // leaves are seen from both sides

        GameObject terrain = PlaceModel(Art + "Island/Island.fbx", ground, island);
        PlaceModel(Art + "Island/IslandPlants.fbx", plants, island);
        PlaceShape(Art + "Island/IslandCollider.fbx", island);
        MeshFilter surface = terrain.GetComponentInChildren<MeshFilter>();
        var shore = surface.gameObject.AddComponent<MeshCollider>();
        shore.sharedMesh = surface.sharedMesh;
        CreateChest(island, ground, worlds);

        SetField(raft.GetComponent<RaftMotion>(), "shore", shore);
        SetField(ocean, "island", island);
        island.gameObject.SetActive(false);                 // until the map has been read
        return island;
    }

    static void CreateChest(Transform island, Material ground, Worlds worlds)
    {
        // Where the map has its cross: half sunk in the beach, facing the sea. Blender/build_chest.py
        // shapes the drifted sand to this exact spot and angle.
        var cross = new Vector3(10f, 0.69f, -36f);
        PlaceModel(Art + "Chest/ChestSand.fbx", ground, island).transform.localPosition = cross;

        Material wood = CreateBakedMaterial("Chest", "Chest");
        GameObject chest = PlaceModel(ChestModel, wood, island);
        chest.transform.SetLocalPositionAndRotation(cross + 0.13f * Vector3.down, Quaternion.Euler(-7f, 28f, 4f));
        // Taller than its sides, so that it stays too high to step into once it is open.
        AddBox(chest, new Vector3(0f, 0.25f, 0f), new Vector3(0.88f, 0.5f, 0.56f));
        AddReach(chest, new Vector3(0f, 0.32f, 0f), new Vector3(1f, 0.64f, 0.7f));

        GameObject lid = PlaceModel(Art + "Chest/ChestLid.fbx", wood, chest.transform);
        lid.transform.localPosition = new Vector3(0f, 0.36f, 0.28f);     // the hinge

        var treasure = chest.AddComponent<TreasureChest>();
        SetField(treasure, "lid", lid.transform);
        SetField(treasure, "lidShape", AddBox(lid, new Vector3(0f, 0.09f, -0.28f), new Vector3(0.88f, 0.18f, 0.5f)));
        SetField(treasure, "chute", CreateChute(island, chest.transform.localPosition, worlds));
    }

    static Chute CreateChute(Transform island, Vector3 spot, Worlds worlds)
    {
        Material stone = CreateMaterial("Chute", Load<Shader>(Shaders + "Chute.shader"));
        stone.SetTexture("_BaseMap", Load<Texture2D>(Art + "Chute/Chute_Albedo.png"));
        stone.SetTexture("_BumpMap", Load<Texture2D>(Art + "Chute/Chute_Normal.png"));
        stone.SetTexture("_MaskMap", Load<Texture2D>(Art + "Chute/Chute_Mask.png"));

        // Turned like the chest, but upright. The ground has a hole for it: Blender/island_shape.py.
        var shaft = new GameObject("Chute");
        shaft.transform.SetParent(island, false);
        shaft.transform.SetLocalPositionAndRotation(spot, Quaternion.Euler(0f, 28f, 0f));
        GameObject top = PlaceModel(Art + "Chute/ChuteTop.fbx", stone, shaft.transform);
        GameObject piece = PlaceModel(ChuteModel, stone, shaft.transform);
        GameObject end = GameObject.CreatePrimitive(PrimitiveType.Cube);
        end.name = "End";
        Object.DestroyImmediate(end.GetComponent<Collider>());
        end.GetComponent<MeshRenderer>().sharedMaterial = stone;
        end.transform.SetParent(shaft.transform, false);
        end.transform.localScale = new Vector3(1.6f, 0.02f, 1.6f);

        var chute = shaft.AddComponent<Chute>();
        SetField(chute, "piece", piece.transform);
        SetField(chute, "end", end.transform);
        SetField(chute, "top", top);
        SetField(chute, "worlds", worlds);
        shaft.SetActive(false);                             // until the chest is opened
        return chute;
    }

    static void CreateMap(Floater boat, Camera eyes, Transform island)
    {
        // On the stern bench, turned to be read by someone standing amidships.
        GameObject sheet = PlaceModel(MapModel, CreateBakedMaterial("Map", "Map"), boat.transform.Find("Hull"));
        sheet.name = "Map";
        sheet.transform.SetLocalPositionAndRotation(new Vector3(-0.25f, 0.297f, -1.86f), Quaternion.Euler(0f, 192f, 0f));
        AddReach(sheet, new Vector3(0f, 0.04f, 0f), new Vector3(0.44f, 0.12f, 0.32f));
        var map = sheet.AddComponent<TreasureMap>();
        SetField(map, "eyes", eyes);
        SetField(map, "island", island);
    }

    /// <summary>Adds a model that is only there to be bumped into.</summary>
    static void PlaceShape(string path, Transform parent)
    {
        foreach (MeshRenderer renderer in PlaceModel(path, null, parent).GetComponentsInChildren<MeshRenderer>())
        {
            renderer.enabled = false;
            renderer.gameObject.AddComponent<MeshCollider>().sharedMesh = renderer.GetComponent<MeshFilter>().sharedMesh;
        }
    }

    static void CreateOars(Material wreck, Transform raft, Floater boat)
    {
        // On the raft, hidden until they have been picked up.
        var onRaft = new GameObject("Oars");
        onRaft.transform.SetParent(raft, false);
        AddReach(onRaft, new Vector3(0f, 0.75f, 0f), new Vector3(2.4f, 0.8f, 0.9f));
        Transform left = PlaceModel(OarModel, wreck, onRaft.transform).transform;
        Transform right = PlaceModel(OarModel, wreck, onRaft.transform).transform;
        left.SetLocalPositionAndRotation(new Vector3(-2.06f, 0.44f, 0f), Quaternion.Euler(0f, 180f, 0f));
        right.localPosition = new Vector3(2.06f, 0.44f, 0f);
        var oars = onRaft.AddComponent<Oars>();
        SetField(oars, "raft", raft.GetComponent<RaftMotion>());
        SetField(oars, "leftOar", left);
        SetField(oars, "rightOar", right);
        onRaft.SetActive(false);

        // In the boat, lying across the benches on the side nearest the raft.
        var inBoat = new GameObject("Oars to take");
        inBoat.transform.SetParent(boat.transform.Find("Hull"), false);
        AddReach(inBoat, new Vector3(0.4f, 0.35f, -0.95f), new Vector3(0.6f, 0.4f, 3.3f));
        PlaceModel(OarModel, wreck, inBoat.transform).transform.SetLocalPositionAndRotation(
            new Vector3(0.33f, 0.325f, -1.0f), Quaternion.Euler(0f, -88f, 0f));
        PlaceModel(OarModel, wreck, inBoat.transform).transform.SetLocalPositionAndRotation(
            new Vector3(0.50f, 0.325f, -0.93f), Quaternion.Euler(0f, -93f, 0f));
        SetField(inBoat.AddComponent<OarPickup>(), "oars", oars);
    }

    static void AddReach(GameObject owner, Vector3 center, Vector3 size) =>
        AddBox(owner, center, size).isTrigger = true;

    static GameObject PlaceModel(string path, Material material, Transform parent)
    {
        var model = (GameObject)PrefabUtility.InstantiatePrefab(Load<GameObject>(path), parent);
        if (material != null)
            foreach (MeshRenderer renderer in model.GetComponentsInChildren<MeshRenderer>())
                renderer.sharedMaterial = material;
        return model;
    }

    static Transform CreateRaft(Material wood, OceanSurface ocean, Floater boat)
    {
        var raft = new GameObject("Raft");
        raft.AddComponent<Rigidbody>().isKinematic = true;
        SetField(raft.AddComponent<Floater>(), "ocean", ocean);
        SetField(raft.AddComponent<RaftMotion>(), "boat", boat);
        PlaceModel(Art + "Raft/Raft.fbx", wood, raft.transform);

        // Logs, deck, and the two lashed cross-beams.
        AddBox(raft, new Vector3(0f, 0.08f, 0f), new Vector3(3.95f, 0.47f, 5.6f));
        AddBox(raft, new Vector3(0f, DeckHeight - 0.1f, 0f), new Vector3(4.05f, 0.2f, 4.5f));
        AddBox(raft, new Vector3(0f, 0.37f, 2.47f), new Vector3(4.2f, 0.2f, 0.18f));
        AddBox(raft, new Vector3(0f, 0.37f, -2.47f), new Vector3(4.2f, 0.2f, 0.18f));
        return raft.transform;
    }

    static BoxCollider AddBox(GameObject owner, Vector3 center, Vector3 size)
    {
        var box = owner.AddComponent<BoxCollider>();
        box.center = center;
        box.size = size;
        return box;
    }

    static Transform CreatePlayer(Transform raft, OceanSurface ocean)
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
        SetField(controller, "view", view.transform);
        SetField(controller, "raft", raft);
        SetField(controller, "ocean", ocean);
        SetField(player.AddComponent<PlayerInteraction>(), "view", view.transform);
        return player.transform;
    }

    static void CreateSounds(Camera eyes, Transform raft, Floater boat)
    {
        var sound = new GameObject("Sounds").AddComponent<RaftSound>();      // brings its player with it
        SetField(sound.GetComponent<SoundPlayer>(), "clips", LoadSounds(Art + "Sounds"));
        SetField(sound, "ears", eyes.transform);
        SetField(sound, "raft", raft);
        SetField(sound, "boat", boat.transform);
    }

    // ---------------------------------------------------------------- helpers

    static T Load<T>(string path) where T : Object
    {
        var asset = AssetDatabase.LoadAssetAtPath<T>(path);
        if (asset != null) return asset;
        if (!File.Exists(path))
            throw new FileNotFoundException(
                $"{path} is missing. Copy the whole Assets/Raft folder in again, then choose Raft > Rebuild Scene.", path);

        // Unity may have read the file while it was still being copied in. Have it read again.
        AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceUpdate | ImportAssetOptions.ForceSynchronousImport);
        asset = AssetDatabase.LoadAssetAtPath<T>(path);
        if (asset == null)
            throw new InvalidDataException(
                $"Unity cannot load {path} as a {typeof(T).Name}. Copy it and its .meta file in again, then choose Raft > Rebuild Scene.");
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

    static void SetField(Object target, string field, object value)
    {
        var serialized = new SerializedObject(target);
        SerializedProperty property = serialized.FindProperty(field);
        if (value is Array list)
        {
            property.arraySize = list.Length;
            for (int i = 0; i < list.Length; i++) property.GetArrayElementAtIndex(i).boxedValue = list.GetValue(i);
        }
        else property.boxedValue = value;
        serialized.ApplyModifiedPropertiesWithoutUndo();
    }
}
