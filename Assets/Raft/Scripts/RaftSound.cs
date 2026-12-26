using UnityEngine;

/// <summary>
/// The sounds of the day, dull and not quite right: the sea, the crate and the boat, the island and
/// the shaft under the chest. (Blender/make_sounds.py makes them.) Keeps the sea going and the timbers working by itself; anything
/// else that happens asks for its sound here. In a scene from before there was sound, all of it stays silent.
/// </summary>
[RequireComponent(typeof(SoundPlayer))]
public class RaftSound : MonoBehaviour
{
    [SerializeField] Transform ears;
    [SerializeField] Transform crate;
    [SerializeField] Transform boat;

    [Header("How loud")]
    [SerializeField, Range(0f, 1f)] float sea = 0.38f;
    [Tooltip("The chord behind everything.")]
    [SerializeField, Range(0f, 1f)] float hum = 0.2f;
    [SerializeField, Range(0f, 1f)] float shaft = 0.6f;

    [Header("Things that are not there")]
    [Tooltip("Something far away sounds every so many seconds: at least X, at most Y.")]
    [SerializeField] Vector2 farEvery = new Vector2(35f, 80f);

    static readonly Vector2 CrateHalf = new Vector2(0.6f, 0.9f), BoatHalf = new Vector2(0.8f, 2.4f);

    /// <summary>Something wooden that the waves bend until it gives.</summary>
    struct Timber
    {
        public Vector3 up;
        public float untilCreak;    // how much more leaning to and fro it takes, in radians
    }

    static RaftSound here;

    SoundPlayer player;
    Timber crateTimber, boatTimber;
    float untilFar;
    bool hushed;
    bool shaftOpen, inShaft, beyond;
    Vector3 mouth;
    float depth;

    /// <summary>Near or far, it sounds the same. If there are several takes of it, plays any of them.</summary>
    public static void Play(string clip, float loudness, int takes = 1, float pitch = 1f)
    {
        if (here != null) here.player.Play(Take(clip, takes, ref pitch), loudness, pitch);
    }

    /// <summary>Comes from a spot, and gets softer beyond so many metres.</summary>
    public static void PlayAt(Vector3 spot, float reach, string clip, float loudness, int takes = 1, float pitch = 1f)
    {
        if (here != null) here.player.PlayAt(spot, reach, Take(clip, takes, ref pitch), loudness, pitch);
    }

    /// <summary>Keeps a sound going at a spot, and lets it fade towards this loudness by so much every second.</summary>
    public static void KeepAt(Vector3 spot, float reach, string clip, float loudness, float rate)
    {
        if (here != null) here.player.KeepAt(spot, reach, clip, loudness, rate);
    }

    /// <summary>The whole world holds its breath, or goes on.</summary>
    public static void Hush(bool on)
    {
        if (here != null) here.hushed = on;
    }

    /// <summary>
    /// Where the open shaft is, whether the player is in it, how deep (0 at either end, 1 in the middle),
    /// and whether they are past the middle or in the world beyond.
    /// </summary>
    public static void Shaft(Vector3 mouth, bool inside, float depth, bool beyond)
    {
        if (here == null) return;
        here.shaftOpen = true;
        here.mouth = mouth;
        here.inShaft = inside;
        here.depth = depth;
        here.beyond = beyond;
    }

    static string Take(string clip, int takes, ref float pitch)
    {
        if (takes == 1) return clip;
        pitch *= Random.Range(0.94f, 1.06f);
        return clip + Random.Range(0, takes);
    }

    void Awake()
    {
        player = GetComponent<SoundPlayer>();
        untilFar = 0.5f * farEvery.x;
        crateTimber = boatTimber = new Timber { up = Vector3.up, untilCreak = 0.3f };
    }

    void OnEnable() => here = this;

    void OnDisable()
    {
        if (here == this) here = null;
    }

    void Update()
    {
        // The day is left behind soon after the rim of the chest.
        float daylight = beyond ? 0f : 1f - Mathf.SmoothStep(0f, 1f, 3f * depth);
        float around = daylight * (hushed ? 0.12f : 1f);
        float highUp = Mathf.InverseLerp(3f, 14f, ears.position.y);
        player.Keep("sea", sea * around * (1f - 0.6f * highUp), 0.25f);
        player.Keep("hum", hum * around, 0.1f);
        if (inShaft) player.KeepAt(ears.position, 2f, "shaft", shaft * Mathf.Lerp(0.35f, 1f, 3f * depth), 0.3f);
        else if (shaftOpen) player.KeepAt(mouth, 1.2f, "shaft", beyond ? 0f : 0.5f * shaft, 0.3f);

        Work(ref crateTimber, crate, CrateHalf);
        Work(ref boatTimber, boat, BoatHalf);

        if (daylight < 1f || hushed) return;
        untilFar -= Time.deltaTime;
        if (untilFar > 0f) return;
        untilFar = Random.Range(farEvery.x, farEvery.y);
        Vector3 way = Quaternion.Euler(0f, Random.Range(0f, 360f), 0f) * Vector3.forward;
        PlayAt(ears.position + 40f * way, 40f, "far", 0.5f, 3);
    }

    /// <summary>Every so much leaning to and fro, a beam creaks or water slaps against the side.</summary>
    static void Work(ref Timber timber, Transform hull, Vector2 half)
    {
        if (!hull.gameObject.activeInHierarchy) return;
        timber.untilCreak -= (hull.up - timber.up).magnitude;
        timber.up = hull.up;
        if (timber.untilCreak > 0f) return;
        timber.untilCreak = Random.Range(0.15f, 0.6f);
        if (Random.value < 0.45f)
        {
            Vector3 beam = new Vector3(Random.Range(-half.x, half.x), 0f, Random.Range(-half.y, half.y));
            PlayAt(hull.TransformPoint(beam), 2.5f, "creak", Random.Range(0.2f, 0.5f), 5);
        }
        else
        {
            Vector3 side = new Vector3(Random.value < 0.5f ? -half.x : half.x, 0f, Random.Range(-half.y, half.y));
            PlayAt(hull.TransformPoint(side), 2.5f, "lap", Random.Range(0.25f, 0.5f), 3);
        }
    }
}
