using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

/// <summary>
/// Puts the Watcher's field together: the models and layout that Blender/build_watcher.py made, with
/// their materials and lights. It stays switched off until <see cref="Worlds"/> brings the player there.
/// </summary>
static partial class RaftSceneBuilder
{
    const string FieldArt = Art + "Watcher/";
    const string FieldShaders = Shaders + "Watcher/";

    static readonly Color LampColor = new Color(1f, 0.62f, 0.30f), DoorColor = new Color(0.50f, 0.82f, 1f);

    static Dictionary<string, Mesh> meshes;
    static Dictionary<string, Material> fieldMaterials;

    static void CreateField(Worlds worlds, OceanSurface ocean, Light sun, GameObject[] island, Camera eyes, Chute chute)
    {
        meshes = LoadMeshes("Field", "Scours", "Sky", "Void");
        fieldMaterials = CreateFieldMaterials();
        var layout = Load<TextAsset>(FieldArt + "Field.json");
        var plan = JsonUtility.FromJson<WatcherLayout>(layout.text);

        Transform root = Group("Watcher's Field", null, Vector3.zero);
        root.gameObject.SetActive(false);
        var world = root.gameObject.AddComponent<WatcherWorld>();       // brings the others with it
        var view = root.GetComponent<WatcherView>();
        SetField(world, "layout", layout);
        SetField(world, "chute", chute);
        SetField(world, "eyes", eyes);
        SetField(world, "look", CreateLook(root));
        SetField(world, "skyBeyond", fieldMaterials["SkyBeyond"]);
        SetField(root.GetComponent<WatcherScreen>(), "effects", fieldMaterials["Screen"]);
        SetField(root.GetComponent<SoundPlayer>(), "clips", LoadSounds(FieldArt + "Sounds"));

        Transform field = Group("Field", root, Vector3.zero);
        SetField(view, "field", field.gameObject);
        var places = new Dictionary<string, Transform>();
        var tiles = new List<Transform>();
        for (int i = 0; i < 5; i++)
        {
            for (int j = 0; j < 5; j++)
            {
                Transform square = Group($"Ground {i}{j}", field, new Vector3(100f * (i - 2), 0f, 100f * (j - 2)));
                places[square.name] = square;
                tiles.Add(square);
            }
        }
        Transform hole = CreateHole(places["Ground 22"]);
        tiles.AddRange(CreateLamps(field, view, plan.lamps));
        tiles.Add(places["Door"] = CreateDoor(field, view));
        SetField(view, "tiles", tiles.ToArray());
        CreateScours(field, view);
        places["Sky"] = CreateFieldSky(field, view);
        CreateFlashlight(field, view);
        places["Void"] = CreateBeyond(root, view);

        foreach (WatcherLayout.Thing thing in plan.things)
        {
            Transform placed = Put(thing.model, thing.material, places[thing.parent], thing.place, thing.shadow).transform;
            placed.localRotation = thing.turn;
            placed.localScale = thing.scale * Vector3.one;
        }
        SetField(view, "chain", places["Sky"].Find("ColossusChain"));
        SetField(view, "eye", places["Sky"].Find("Eye"));
        var glyphs = new MeshRenderer[WatcherGame.LampCount];
        for (int i = 0; i < glyphs.Length; i++) glyphs[i] = places["Door"].Find("Glyph_" + i).GetComponent<MeshRenderer>();
        SetField(view, "glyphs", glyphs);

        SetField(worlds, "ocean", ocean);
        SetField(worlds, "sun", sun);
        SetField(worlds, "island", island);
        SetField(worlds, "field", world);
        SetField(worlds, "hole", hole);
        SetField(worlds, "sky", fieldMaterials["Sky"]);
    }

    // ---------------------------------------------------------------- what stands in it

    /// <summary>Returns where the shaft goes: under the hole, turned so that the player comes out facing the door.</summary>
    static Transform CreateHole(Transform square)
    {
        var spot = new Vector2(0f, -19f);
        Transform hole = Group("Hole", square, new Vector3(spot.x, WatcherField.Ground(spot), spot.y));
        Put("HoleRim", "Stone", hole, Vector3.zero);
        Put("HoleLadder", "Wood", hole, Vector3.zero);
        AddLight("Glow", hole, LightType.Point, Vector3.down, new Color(1f, 0.77f, 0.50f), 30f, 6f);
        Transform shaft = Group("Shaft", hole, new Vector3(0f, 0f, -0.22f));    // its middle is that far from its ladder's side
        shaft.localRotation = Quaternion.Euler(0f, 180f, 0f);
        return shaft;
    }

    static Transform[] CreateLamps(Transform field, WatcherView view, Vector2[] spots)
    {
        int count = spots.Length;
        var lamps = new Transform[count];
        var glass = new MeshRenderer[count];
        var halos = new MeshRenderer[count];
        var lights = new Light[count];
        for (int i = 0; i < count; i++)
        {
            lamps[i] = Group("Lamp " + i, field, new Vector3(spots[i].x, WatcherField.Ground(spots[i]), spots[i].y));
            Put("LampPost", "Iron", lamps[i], Vector3.zero, false);
            glass[i] = Put("LampGlass", "Glow", lamps[i], Vector3.zero, false);
            halos[i] = Put("Ball", "Halo", lamps[i], 3.85f * Vector3.up, false);
            lights[i] = AddLight("Light", lamps[i], LightType.Point, 3.8f * Vector3.up, LampColor, 0f, 55f);
            // Only the nearest one casts shadows, six ways. Medium leaves room for the flashlight's.
            SetField(lights[i].GetUniversalAdditionalLightData(), "m_AdditionalLightsShadowResolutionTier",
                UniversalAdditionalLightData.AdditionalLightsShadowResolutionTierMedium);
        }
        SetField(view, "lampGlass", glass);
        SetField(view, "lampHalos", halos);
        SetField(view, "lampLights", lights);
        return lamps;
    }

    static Transform CreateDoor(Transform field, WatcherView view)
    {
        Transform door = Group("Door", field, WatcherField.Ground(Vector2.zero) * Vector3.up);
        Put("DoorSlab", "Stone", door, Vector3.zero);
        SetField(view, "doorLeaf", PutDoor(door));
        SetField(view, "portal", Put("DoorPortal", "Portal", door, Vector3.zero, false).gameObject);
        MeshRenderer beam = Put("Beam", "Beam", door, 4.4f * Vector3.up, false);
        beam.transform.localScale = new Vector3(0.42f, 210f, 0.42f);
        SetField(view, "beam", beam);
        SetField(view, "doorLights", new[]
        {
            AddLight("Light", door, LightType.Point, new Vector3(0f, 2f, -2.2f), DoorColor, 0f, 25f),
            AddLight("Light behind", door, LightType.Point, new Vector3(0f, 2f, 2.2f), DoorColor, 0f, 25f),
        });
        return door;
    }

    /// <summary>The frame, and what turns in it.</summary>
    static Transform PutDoor(Transform door)
    {
        Put("DoorFrame", "Wood", door, Vector3.zero);
        Transform leaf = Group("Leaf", door, new Vector3(-0.69f, 0.13f, 0f));
        Put("DoorLeaf", "Wood", leaf, Vector3.zero);
        Put("DoorKnob", "Iron", leaf, Vector3.zero);
        return leaf;
    }

    static void CreateScours(Transform field, WatcherView view)
    {
        string[] poses = { "stand", "reach", "crouch", "lunge" };
        Transform group = Group("Scours", field, Vector3.zero);
        var scours = new MeshRenderer[WatcherGame.MostScours];
        for (int i = 0; i < scours.Length; i++)
        {
            scours[i] = Put("Scour_stand", "Scour", group, Vector3.zero);
            Put("ScourEyes_stand", "ScourEyes", scours[i].transform, Vector3.zero, false);
        }
        SetField(view, "scours", scours);
        SetField(view, "poses", Array.ConvertAll(poses, pose => meshes["Scour_" + pose]));
        SetField(view, "posesOfEyes", Array.ConvertAll(poses, pose => meshes["ScourEyes_" + pose]));
    }

    static Transform CreateFieldSky(Transform field, WatcherView view)
    {
        Transform sky = Group("Sky", field, Vector3.zero);
        Put("FarGround", "FarGround", sky, Vector3.zero, false);
        Vector2 way = WatcherGame.GiantStarts * WatcherGame.Towards(WatcherGame.GiantBearing);
        MeshRenderer giant = Put("Colossus", "Giant", sky, new Vector3(way.x, WatcherGame.GiantHangs, way.y), false);
        giant.transform.localRotation = Quaternion.Euler(0f, WatcherGame.GiantBearing * Mathf.Rad2Deg, 0f);
        SetField(view, "sky", sky);
        SetField(view, "giant", giant);
        SetField(view, "dust", Put("Ball", "Dust", sky, new Vector3(way.x, 0f, way.y), false));

        AddSun("Moon", field, new Color(0.62f, 0.74f, 1f), 0.11f, new Vector3(0.359f, -0.469f, -0.807f));
        return sky;
    }

    static void CreateFlashlight(Transform field, WatcherView view)
    {
        Transform hand = Group("Flashlight", field, Vector3.zero);
        var held = new Vector3(0.26f, -0.22f, 0f);
        Light beam = AddLight("Beam", hand, LightType.Spot, held, new Color(1f, 0.93f, 0.80f), 360f, 40f);
        beam.spotAngle = 44f;
        beam.innerSpotAngle = 28.5f;
        beam.shadows = LightShadows.Soft;
        Light spill = AddLight("Spill", hand, LightType.Spot, held, new Color(1f, 0.90f, 0.78f), 38f, 16f);
        spill.spotAngle = 96f;
        spill.innerSpotAngle = 45f;
        // Starts behind the player, so that it carries on into the distance without blinding them up close.
        Light far = AddLight("Far", hand, LightType.Spot, 6f * Vector3.back, new Color(1f, 0.93f, 0.82f), 6500f, 160f);
        far.spotAngle = 25f;
        far.innerSpotAngle = 15.5f;
        SetField(view, "flashlight", hand);
        SetField(view, "flashes", new[] { beam, spill, far });
    }

    static Transform CreateBeyond(Transform root, WatcherView view)
    {
        Transform beyond = Group("Beyond the Door", root, WatcherView.BeyondHeight * Vector3.up);
        PutDoor(Group("Door", beyond, new Vector3(0f, WatcherField.VoidGround(0f), -0.2f)));
        AddSun("Light", beyond, new Color(0.72f, 0.80f, 1f), 1.5f, new Vector3(0.441f, -0.653f, 0.616f)).shadows = LightShadows.Soft;
        AddLight("Gate Light", beyond, LightType.Point, new Vector3(0f, 8f, WatcherField.VoidGate + 9f), new Color(0.80f, 0.88f, 1f), 2600f, 120f);
        SetField(view, "beyond", beyond.gameObject);
        return beyond;
    }

    // ---------------------------------------------------------------- materials and looks

    static Dictionary<string, Material> CreateFieldMaterials()
    {
        var made = new Dictionary<string, Material>();

        Material New(string name, string shader)
        {
            Material material = CreateMaterial("Watcher " + name, Load<Shader>(FieldShaders + shader + ".shader"));
            return made[name] = material;
        }

        // Two colours, the noise that chooses between them (per metre, w = octaves), and how it roughens the surface.
        Material Surface(string name, Vector4 a, Vector4 b, Vector4 stretch, Vector4 choice, Vector4 bump, float roughness = 1f, float shine = 0f)
        {
            Material material = New(name, "Surface");
            material.SetVector("_ColorA", a);
            material.SetVector("_ColorB", b);
            material.SetVector("_Stretch", stretch);
            material.SetVector("_Choice", choice);
            material.SetVector("_Bump", bump);
            material.SetFloat("_Roughness", roughness);
            material.SetFloat("_Shine", shine);
            return material;
        }

        Material ground = Surface("Ground", new Vector4(0.030f, 0.027f, 0.023f), new Vector4(0.040f, 0.043f, 0.028f),
            Vector4.zero, new Vector4(0f, 1f), new Vector4(0.9f, 0.14f));
        ground.SetFloat("_Ground", 1f);
        ground.EnableKeyword("_GROUND");
        Surface("Stone", new Vector4(0.045f, 0.045f, 0.048f), new Vector4(0.15f, 0.15f, 0.15f),
            new Vector4(1.6f, 1.6f, 1.6f, 5f), new Vector4(0f, 1f, 0.65f), new Vector4(0.6f, 0.04f), 0.75f, 0.024f)
            .SetVector("_Grain", new Vector4(9f, 1f, 5f));
        Surface("Bark", new Vector4(0.014f, 0.012f, 0.011f), new Vector4(0.075f, 0.066f, 0.058f),
            new Vector4(14f, 2.2f, 14f, 4f), new Vector4(0f, 1f, 0.7f), new Vector4(0.9f, 0.05f));
        Surface("Grass", new Vector4(0.050f, 0.045f, 0.028f), new Vector4(0.105f, 0.092f, 0.062f),
            new Vector4(0.6f, 0.6f, 0.6f, 1f), new Vector4(0.2f, 0.8f, 0.5f), Vector4.zero)
            .SetFloat("_Cull", (float)CullMode.Off);
        Surface("Iron", new Vector4(0.0054f, 0.0054f, 0.0059f), new Vector4(0.034f, 0.016f, 0.008f),
            new Vector4(11f, 11f, 11f, 4f), new Vector4(0.45f, 0.70f, 0.7f), new Vector4(0.3f, 0.01f), 0.52f, 0.035f);
        Surface("Wood", new Vector4(0.022f, 0.012f, 0.008f), new Vector4(0.10f, 0.055f, 0.034f),
            new Vector4(22.4f, 1.44f, 22.4f, 5f), new Vector4(0f, 1f, 0.7f), new Vector4(0.6f, 0.015f), 0.6f, 0.028f);
        Surface("Ash", new Vector4(0.07f, 0.07f, 0.078f), new Vector4(0.27f, 0.27f, 0.285f),
            new Vector4(0.9f, 0.315f, 0.9f, 6f), new Vector4(0f, 1f, 0.68f), new Vector4(0.7f, 0.168f))
            .SetVector("_Grain", new Vector4(5f, 0.286f, 4f));
        var pit = new Vector4(0.012f, 0.012f, 0.014f);
        Surface("Pit", pit, pit, Vector4.zero, new Vector4(0f, 1f), Vector4.zero);

        New("Glow", "Glow");
        New("FarGround", "Glow").SetFloat("_Haze", 1f);
        New("Halo", "Halo");
        Material beam = New("Beam", "Halo");
        beam.SetFloat("_Beam", 1f);
        beam.EnableKeyword("_BEAM");
        foreach (string name in new[] { "Portal", "Scour", "ScourEyes", "SkyChain", "Giant", "Dust", "Eye", "Screen" }) New(name, name);
        New("Sky", "FieldSky");
        New("SkyBeyond", "VoidSky");
        return made;
    }

    /// <summary>As the field looked in Blender. <see cref="WatcherWorld"/> fades to it from the look of the island.</summary>
    static Volume CreateLook(Transform root)
    {
        VolumeProfile profile = CreateProfile("Watcher_PostProcessing");
        var tonemapping = profile.Add<Tonemapping>();
        tonemapping.mode.Override(TonemappingMode.AgX);
        tonemapping.agxContrast.Override(1.193f);
        profile.Add<ColorAdjustments>().postExposure.Override(1.1f);
        profile.Add<Bloom>().intensity.Override(0f);
        SaveComponents(profile);

        var volume = Group("Look", root, Vector3.zero).gameObject.AddComponent<Volume>();
        volume.isGlobal = true;
        volume.priority = 1f;           // over the one of the island
        volume.sharedProfile = profile;
        return volume;
    }

    // ---------------------------------------------------------------- helpers

    static Transform Group(string name, Transform parent, Vector3 place)
    {
        var group = new GameObject(name).transform;
        group.SetParent(parent, false);
        group.localPosition = place;
        return group;
    }

    static MeshRenderer Put(string model, string material, Transform parent, Vector3 place, bool shadow = true)
    {
        Transform thing = Group(model, parent, place);
        thing.gameObject.AddComponent<MeshFilter>().sharedMesh = meshes[model];
        var renderer = thing.gameObject.AddComponent<MeshRenderer>();
        renderer.sharedMaterial = fieldMaterials[material];
        renderer.shadowCastingMode = shadow ? ShadowCastingMode.On : ShadowCastingMode.Off;
        renderer.lightProbeUsage = LightProbeUsage.Off;
        renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
        return renderer;
    }

    /// <summary>A light with the strength it had in Blender. Colours are of light, not of paint.</summary>
    static Light AddLight(string name, Transform parent, LightType type, Vector3 place, Color color, float watts, float range)
    {
        var light = Group(name, parent, place).gameObject.AddComponent<Light>();
        light.type = type;
        light.color = color.gamma;
        light.intensity = watts * WatcherView.Watt;
        light.range = range;
        light.shadows = LightShadows.None;
        return light;
    }

    static Light AddSun(string name, Transform parent, Color color, float watts, Vector3 shines)
    {
        Light sun = AddLight(name, parent, LightType.Directional, Vector3.zero, color, 0f, 10f);
        sun.intensity = watts / Mathf.PI;
        sun.transform.rotation = Quaternion.LookRotation(shines);
        return sun;
    }

    static Dictionary<string, Mesh> LoadMeshes(params string[] files)
    {
        var found = new Dictionary<string, Mesh>();
        foreach (string file in files)
            foreach (MeshFilter model in Load<GameObject>(FieldArt + file + ".fbx").GetComponentsInChildren<MeshFilter>())
                found[model.name] = model.sharedMesh;
        return found;
    }

    static AudioClip[] LoadSounds(string folder)
    {
        string[] found = AssetDatabase.FindAssets("t:AudioClip", new[] { folder });
        return Array.ConvertAll(found, guid => AssetDatabase.LoadAssetAtPath<AudioClip>(AssetDatabase.GUIDToAssetPath(guid)));
    }
}
