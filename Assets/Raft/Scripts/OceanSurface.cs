using System;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// The endless sea. Builds a disc of water that stays centred on the player and drives the
/// waves, both for the shaders and for anything that floats (see <see cref="Displacement"/>).
/// </summary>
[ExecuteAlways]
[DefaultExecutionOrder(-100)]
[RequireComponent(typeof(MeshFilter), typeof(MeshRenderer))]
public class OceanSurface : MonoBehaviour
{
    [Serializable]
    public struct Wave
    {
        [Tooltip("Compass direction the wave travels in, in degrees.")]
        public float heading;
        [Tooltip("Distance between crests, in metres.")]
        public float length;
        [Tooltip("Height of a crest above the calm water, in metres.")]
        public float amplitude;
    }

    const int WaveCount = 5;            // must match OCEAN_WAVE_COUNT in OceanCore.hlsl
    const int Segments = 256;
    const float InnerStep = 0.25f;
    const float Radius = 6000f;
    const float CalmWaves = 0.15f;      // must match OceanShelter in OceanCore.hlsl
    const double Gravity = 9.81;

    [Header("Waves")]
    [SerializeField] Wave[] waves =
    {
        new Wave { heading = 15f, length = 61f, amplitude = 0.52f },
        new Wave { heading = 52f, length = 33f, amplitude = 0.27f },
        new Wave { heading = -28f, length = 21f, amplitude = 0.14f },
        new Wave { heading = 88f, length = 13.7f, amplitude = 0.065f },
        new Wave { heading = -61f, length = 9.3f, amplitude = 0.032f },
    };
    [SerializeField, Range(0f, 2f)] float waveHeight = 1f;
    [Tooltip("Waves die down around this island. Leave empty for open sea everywhere.")]
    [SerializeField] Transform island;
    [Tooltip("Distance from the middle of the island: calm out to X, open sea from Y.")]
    [SerializeField] Vector2 shelter = new Vector2(80f, 190f);

    [Header("Sky")]
    [SerializeField] Light sun;
    [SerializeField, ColorUsage(false, true)] Color skyZenith = new Color(0.08f, 0.26f, 0.60f);
    [SerializeField, ColorUsage(false, true)] Color skyHorizon = new Color(0.62f, 0.80f, 0.93f);

    [Header("Follow")]
    [Tooltip("The water stays centred on this, so the edge can never be reached.")]
    [SerializeField] Transform viewer;

    public Color SkyZenith { get => skyZenith; set => skyZenith = value; }
    public Color SkyHorizon { get => skyHorizon; set => skyHorizon = value; }

    /// <summary>How bright the stars are. While there are any, the sun is drawn as the moon.</summary>
    public float Stars { get; set; }

    /// <summary>How bright the water's own colour is, compared to daytime.</summary>
    public float SeaLight { get; set; } = 1f;

    static readonly int WavesId = Shader.PropertyToID("_OceanWaves");
    static readonly int PhasesId = Shader.PropertyToID("_OceanPhases");
    static readonly int ShelterId = Shader.PropertyToID("_OceanShelter");
    static readonly int ZenithId = Shader.PropertyToID("_RaftSkyZenith");
    static readonly int HorizonId = Shader.PropertyToID("_RaftSkyHorizon");
    static readonly int SunDirectionId = Shader.PropertyToID("_RaftSunDirection");
    static readonly int SunColorId = Shader.PropertyToID("_RaftSunColor");
    static readonly int TimeId = Shader.PropertyToID("_RaftTime");
    static readonly int NightId = Shader.PropertyToID("_RaftNight");

    readonly Vector4[] shaderWaves = new Vector4[WaveCount];
    readonly Vector4[] shaderPhases = new Vector4[WaveCount];
    Vector4 shaderShelter;
    Mesh mesh;

    void OnEnable()
    {
        mesh = BuildDisc();
        GetComponent<MeshFilter>().sharedMesh = mesh;
        Refresh();
    }

    void OnDisable()
    {
        GetComponent<MeshFilter>().sharedMesh = null;
        if (Application.isPlaying) Destroy(mesh);
        else DestroyImmediate(mesh);
    }

    void Update() => Refresh();

    void LateUpdate()
    {
        if (viewer != null && Application.isPlaying)
            transform.position = new Vector3(viewer.position.x, 0f, viewer.position.z);
    }

    /// <summary>
    /// How far the water that rests at world position (x, z) is currently moved by the waves.
    /// Same maths as OceanDisplacement in OceanCore.hlsl.
    /// </summary>
    public Vector3 Displacement(float x, float z)
    {
        Vector3 offset = Vector3.zero;
        for (int i = 0; i < WaveCount; i++)
        {
            Vector4 w = shaderWaves[i];
            float theta = (w.x * x + w.y * z) * w.z - shaderPhases[i].x;
            float push = w.w * Mathf.Cos(theta);
            offset.x += w.x * push;
            offset.y += w.w * Mathf.Sin(theta);
            offset.z += w.y * push;
        }
        return offset * Shelter(x, z);
    }

    float Shelter(float x, float z)
    {
        float dx = x - shaderShelter.x, dz = z - shaderShelter.y;
        float beyond = Mathf.Sqrt(dx * dx + dz * dz) - shaderShelter.z;
        float t = Mathf.Clamp01(beyond / Mathf.Max(shaderShelter.w - shaderShelter.z, 1f));
        return Mathf.Lerp(CalmWaves, 1f, t * t * (3f - 2f * t));
    }

    /// <summary>Height of the water surface at a world position.</summary>
    public float Height(float x, float z)
    {
        // Waves also push water sideways, so search for the water that has ended up here.
        Vector3 offset = Displacement(x, z);
        for (int i = 0; i < 4; i++)
            offset = Displacement(x - offset.x, z - offset.z);
        return offset.y;
    }

    void Refresh()
    {
        UpdateWaves(Application.isPlaying ? Time.timeAsDouble : 0.0);
        shaderShelter = island != null
            ? new Vector4(island.position.x, island.position.z, shelter.x, shelter.y)
            : new Vector4(0f, 0f, -2f, -1f);    // open sea everywhere

        Shader.SetGlobalVectorArray(WavesId, shaderWaves);
        Shader.SetGlobalVectorArray(PhasesId, shaderPhases);
        Shader.SetGlobalVector(ShelterId, shaderShelter);
        Shader.SetGlobalVector(TimeId, new Vector4(Application.isPlaying ? Time.time : 0f, 0f, 0f, 0f));
        Shader.SetGlobalVector(ZenithId, skyZenith);
        Shader.SetGlobalVector(HorizonId, skyHorizon);
        Shader.SetGlobalVector(NightId, new Vector4(Stars, SeaLight, 0f, 0f));
        if (sun != null)
        {
            Shader.SetGlobalVector(SunDirectionId, -sun.transform.forward);
            Shader.SetGlobalVector(SunColorId, sun.color.linear * sun.intensity);
        }
    }

    void UpdateWaves(double time)
    {
        for (int i = 0; i < WaveCount; i++)
        {
            Wave wave = i < waves.Length ? waves[i] : default;
            float heading = wave.heading * Mathf.Deg2Rad;
            double k = 2.0 * Math.PI / Math.Max(wave.length, 1f);
            // Deep-water waves: long ones travel faster. Wrapped as a double so the sea
            // stays smooth however long the game has been running.
            double phase = Math.Sqrt(Gravity * k) * time % (2.0 * Math.PI);
            shaderWaves[i] = new Vector4(Mathf.Sin(heading), Mathf.Cos(heading), (float)k, wave.amplitude * waveHeight);
            shaderPhases[i] = new Vector4((float)phase, 0f, 0f, 0f);
        }
    }

    /// <summary>Rings of quads: evenly spaced near the middle, then growing towards the horizon.</summary>
    static Mesh BuildDisc()
    {
        var radii = new System.Collections.Generic.List<float>();
        float growth = 1f + 2f * Mathf.PI / Segments;
        for (float r = InnerStep; r < Radius; r = Mathf.Max(r + InnerStep, r * growth))
            radii.Add(r);
        radii.Add(Radius);

        var vertices = new Vector3[1 + radii.Count * Segments];
        for (int ring = 0; ring < radii.Count; ring++)
        {
            for (int s = 0; s < Segments; s++)
            {
                float angle = 2f * Mathf.PI * s / Segments;
                vertices[1 + ring * Segments + s] =
                    new Vector3(Mathf.Sin(angle) * radii[ring], 0f, Mathf.Cos(angle) * radii[ring]);
            }
        }

        var triangles = new int[Segments * 3 + (radii.Count - 1) * Segments * 6];
        int t = 0;
        for (int s = 0; s < Segments; s++)
        {
            int next = (s + 1) % Segments;
            triangles[t++] = 0;
            triangles[t++] = 1 + s;
            triangles[t++] = 1 + next;
            for (int ring = 0; ring < radii.Count - 1; ring++)
            {
                int a = 1 + ring * Segments + s, b = 1 + ring * Segments + next;
                int c = a + Segments, d = b + Segments;
                triangles[t++] = a; triangles[t++] = c; triangles[t++] = d;
                triangles[t++] = a; triangles[t++] = d; triangles[t++] = b;
            }
        }

        return new Mesh
        {
            name = "Ocean Disc",
            hideFlags = HideFlags.HideAndDontSave,
            indexFormat = IndexFormat.UInt32,
            vertices = vertices,
            triangles = triangles,
            bounds = new Bounds(Vector3.zero, new Vector3(Radius * 2f, 50f, Radius * 2f)),
        };
    }
}
