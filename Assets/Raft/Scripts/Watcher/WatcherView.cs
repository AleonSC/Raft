using UnityEngine;

/// <summary>
/// Shows what <see cref="WatcherGame"/> says is going on: the field that is moved around the player, the
/// lamps, the door, the Scours, the giant, the eye and the flashlight. Decides nothing itself.
/// </summary>
public class WatcherView : MonoBehaviour
{
    [SerializeField] GameObject field;
    [Tooltip("Squares of ground, lamps and the door: each is moved to the other side when it is too far behind.")]
    [SerializeField] Transform[] tiles;

    [Header("Lamps, in the same order as in the layout")]
    [SerializeField] MeshRenderer[] lampGlass;
    [SerializeField] MeshRenderer[] lampHalos;
    [SerializeField] Light[] lampLights;

    [Header("Door")]
    [SerializeField] MeshRenderer[] glyphs;
    [SerializeField] Light[] doorLights;
    [SerializeField] Transform doorLeaf;
    [SerializeField] GameObject portal;
    [SerializeField] MeshRenderer beam;

    [Header("Scours")]
    [Tooltip("Each with its eyes as its only child.")]
    [SerializeField] MeshRenderer[] scours;
    [SerializeField] Mesh[] poses;
    [SerializeField] Mesh[] posesOfEyes;

    [Header("Sky, which stays around the player")]
    [SerializeField] Transform sky;
    [SerializeField] MeshRenderer giant;
    [Tooltip("What the giant hangs from.")]
    [SerializeField] Transform chain;
    [SerializeField] MeshRenderer dust;
    [SerializeField] Transform eye;

    [Header("Flashlight")]
    [SerializeField] Transform flashlight;
    [Tooltip("The beam, its spill, and the part that reaches far.")]
    [SerializeField] Light[] flashes;

    [Header("Beyond the door")]
    [SerializeField] GameObject beyond;

    /// <summary>How far below the field the path beyond the door is.</summary>
    public const float BeyondHeight = -600f;

    /// <summary>What a light of one watt in Blender is here.</summary>
    public const float Watt = 1f / (4f * Mathf.PI * Mathf.PI);
    const float LampWatts = 2300f;
    const float ShadowRange = 40f;          // of the lamp nearest to the player; the others cast none

    // Red, green, blue and how thick the haze is.
    static readonly Vector4 Haze = new Vector4(0.0125f, 0.0155f, 0.0215f, 0.0135f);
    static readonly Vector4 RedHaze = new Vector4(0.0150f, 0.0074f, 0.0082f, 0.0135f);
    static readonly Vector4 HazeBeyond = new Vector4(0.0070f, 0.0076f, 0.0100f, 0.0042f);
    static readonly Vector4 Shade = 0.020f * new Vector4(0.50f, 0.62f, 0.90f, 0f);

    static readonly int HazeId = Shader.PropertyToID("_WatcherFog");
    static readonly int SkyId = Shader.PropertyToID("_WatcherSky");
    static readonly int GazeId = Shader.PropertyToID("_WatcherGaze");
    static readonly int AmbientId = Shader.PropertyToID("_WatcherAmbient");
    static readonly int BonesId = Shader.PropertyToID("_GiantBones");
    static readonly int TintId = Shader.PropertyToID("_Tint");
    static readonly int BurnId = Shader.PropertyToID("_Burn");

    readonly Matrix4x4[] bones = new Matrix4x4[WatcherGiant.Bones];
    MaterialPropertyBlock block;
    MeshRenderer[] scourEyes;
    Vector2[] homes;                        // of the tiles
    float[] lampGlow, glyphGlow, flashPower;
    Vector3 chainHome;
    Quaternion aim = Quaternion.identity;
    float seconds, red, flicker, pulse, swing;
    float sinceSnapped = float.MaxValue, sinceLanded = float.MaxValue;
    Vector2 gaze, gazeGoal;
    float untilGlance, untilBlink = 12f, pupil = 0.2f;
    bool left;                              // through the door

    /// <summary>How much of the light of this world gets through, 0 to 1.</summary>
    public float Brightness { get; set; } = 1f;

    void Awake()
    {
        block = new MaterialPropertyBlock();
        homes = System.Array.ConvertAll(tiles, tile => new Vector2(tile.position.x, tile.position.z));
        lampGlow = new float[lampGlass.Length];
        glyphGlow = new float[glyphs.Length];
        flashPower = System.Array.ConvertAll(flashes, flash => flash.intensity);
        scourEyes = System.Array.ConvertAll(scours, scour => scour.transform.GetChild(0).GetComponent<MeshRenderer>());
        chainHome = chain.localPosition;
        // Its shader moves it, which the culling does not know about.
        giant.localBounds = new Bounds(100f * Vector3.up, 900f * Vector3.one);
        foreach (MeshRenderer scour in scours) scour.gameObject.SetActive(false);
        eye.gameObject.SetActive(false);
        dust.gameObject.SetActive(false);
        portal.SetActive(false);
        beyond.SetActive(false);
    }

    public void Happen(WatcherGame.Event news)
    {
        switch (news.what)
        {
            case WatcherGame.What.SceneBegins:
                flicker = 3.2f;
                eye.gameObject.SetActive(true);
                break;
            case WatcherGame.What.ChainSnaps: sinceSnapped = 0f; break;
            case WatcherGame.What.GiantLands: sinceLanded = 0f; break;
            case WatcherGame.What.DoorOpens: portal.SetActive(true); break;
            case WatcherGame.What.EnterVoid:
                left = true;
                field.SetActive(false);
                beyond.SetActive(true);
                break;
        }
    }

    public void Show(WatcherGame game, float dt, Vector3 eyes, Quaternion gaze)
    {
        seconds += dt;
        ShowFlashlight(game, dt, eyes, gaze);
        Shader.SetGlobalVector(AmbientId, Shade + new Vector4(0f, 0f, 0f, Brightness));
        if (left)
        {
            Shader.SetGlobalVector(HazeId, HazeBeyond);
            Shader.SetGlobalVector(SkyId, new Vector4(0f, 0f, 0f, seconds));
            return;
        }
        MoveTiles(game.Spot);
        ShowLamps(game, dt);
        ShowDoor(game, dt);
        ShowScours(game, eyes, gaze);
        ShowSky(game, dt, gaze);
    }

    void MoveTiles(Vector2 middle)
    {
        for (int i = 0; i < tiles.Length; i++)
        {
            Vector3 place = tiles[i].position;
            // A little slack stops tiles at the seam from flipping back and forth.
            const float Far = WatcherField.Size / 2f + 6f;
            if (Mathf.Abs(place.x - middle.x) < Far && Mathf.Abs(place.z - middle.y) < Far) continue;
            Vector2 spot = middle + WatcherField.Wrap(homes[i] - middle);
            tiles[i].position = new Vector3(spot.x, place.y, spot.y);
        }
    }

    void Tint(Renderer thing, Vector3 color, float brightness)
    {
        block.SetVector(TintId, new Vector4(color.x, color.y, color.z, brightness));
        thing.SetPropertyBlock(block);
    }

    // ---------------------------------------------------------------- light

    void ShowFlashlight(WatcherGame game, float dt, Vector3 eyes, Quaternion gaze)
    {
        aim = Quaternion.Slerp(aim, gaze, WatcherField.Ease(16f, dt));      // the hand lags behind the eyes
        flashlight.SetPositionAndRotation(eyes, aim);
        float power = 0f;
        if (game.Light)
        {
            power = 1f;
            float weak = Mathf.Clamp01(1f - game.Battery / 0.16f);
            if (Random.value < 0.3f * weak) power = Random.Range(0.05f, 0.6f);
            if (game.Danger > 0.72f && Random.value < 0.1f) power *= Random.Range(0.3f, 0.8f);
            power *= Mathf.Lerp(1f, 0.55f, weak);
        }
        for (int i = 0; i < flashes.Length; i++) Set(flashes[i], flashPower[i] * power);

        // Just enough to see what has caught the player.
        if (game.Now != WatcherGame.Stage.Caught || game.StageSeconds > ScareSeconds) return;
        flashlight.rotation = gaze;
        Set(flashes[1], 26f * Watt * (Random.value < 0.8f ? 1f : 0.1f));
    }

    static void Set(Light light, float intensity)
    {
        light.intensity = intensity;
        light.enabled = intensity > 0f;
    }

    void ShowLamps(WatcherGame game, float dt)
    {
        flicker = Mathf.Max(0f, flicker - dt);
        int nearest = -1;
        float least = ShadowRange;
        for (int i = 0; i < lampGlow.Length; i++)
        {
            WatcherGame.Lamp lamp = game.Lamps[i];
            float glow = Mathf.MoveTowards(lampGlow[i], lamp.lit ? 1f : 0f, dt * (lamp.lit ? 1.1f : 1.5f));
            float light = glow;
            lampGlow[i] = glow;
            if (lamp.lit)
            {
                if (glow < 1f) light *= OneOf(0.25f, 0.8f, 1f, 1.2f);       // it catches
                light *= 1f + 0.05f * Mathf.Sin(seconds * 9f + i) * Mathf.Sin(seconds * 5.3f + 2f * i);
                if (flicker > 0f) light *= OneOf(0.08f, 0.3f, 1f, 1f);
            }
            else if (lamp.progress > 0f) light = Mathf.Max(light, lamp.progress * Random.Range(0.05f, 0.5f));

            float distance = game.WayTo(lamp.spot).magnitude;
            float ember = 0.035f + 0.018f * Mathf.Sin(seconds * 1.7f + i * 2.1f);
            Tint(lampGlass[i], Vector3.Lerp(new Vector3(1f, 0.30f, 0.07f), new Vector3(1f, 0.50f, 0.17f), light), Mathf.Max(ember, light * 1.1f));
            Tint(lampHalos[i], new Vector3(1f, 0.46f, 0.15f), ember * 1.6f + light * 0.55f);
            // The halo grows with the distance, so that a lamp can always be made out.
            lampHalos[i].transform.localScale = Mathf.Lerp(0.55f, 1.75f, light * 1.4f) * (1f + distance * (0.008f + 0.012f * Mathf.Min(1f, light))) * Vector3.one;
            Set(lampLights[i], light * LampWatts * Watt);
            lampLights[i].shadows = LightShadows.None;
            if (light <= 0f || distance >= least) continue;
            least = distance;
            nearest = i;
        }
        if (nearest >= 0) lampLights[nearest].shadows = LightShadows.Soft;
    }

    static float OneOf(float a, float b, float c, float d) => Random.Range(0, 4) switch { 0 => a, 1 => b, 2 => c, _ => d };

    void ShowDoor(WatcherGame game, float dt)
    {
        int lit = game.DoorOpen ? glyphs.Length : game.Lit;
        float sum = 0f;
        for (int i = 0; i < glyphs.Length; i++)
        {
            float glow = glyphGlow[i], flash = 1f;
            if (i < lit && glow < 1f)
            {
                glow = Mathf.Min(1f, glow + dt * 0.55f);
                flash += 5f * Mathf.Exp(-Mathf.Pow((glow - 0.35f) / 0.12f, 2f));
                pulse = flash - 1f;
            }
            else if (i >= lit && glow > 0f)
            {
                glow = Mathf.Max(0f, glow - dt);
                pulse = 0f;
            }
            glyphGlow[i] = glow;
            sum += glow;
            Tint(glyphs[i], Vector3.Lerp(new Vector3(0.30f, 0.62f, 0.70f), new Vector3(0.36f, 0.74f, 0.88f), glow), 0.004f + 0.32f * glow * flash);
        }
        if (game.DoorOpen) swing = Mathf.Min(1f, swing + dt / 4.5f);
        float open = WatcherField.Smooth(swing);
        doorLeaf.localRotation = Quaternion.Euler(0f, 118f * open, 0f);
        foreach (Light light in doorLights) Set(light, sum > 0f ? (9f + 6f * sum + 40f * pulse + 120f * open) * Watt : 0f);
        float beamed = game.Now == WatcherGame.Stage.EyeOpens ? 0f : 0.014f * sum + 0.010f * pulse;
        beam.enabled = beamed > 0f;
        Tint(beam, new Vector3(0.42f, 0.74f, 1f), beamed);
    }

    // ---------------------------------------------------------------- those who live there

    const float ScareSeconds = 1.45f;

    void ShowScours(WatcherGame game, Vector3 eyes, Quaternion gaze)
    {
        bool caught = game.Now == WatcherGame.Stage.Caught;
        for (int i = 0; i < scours.Length; i++)
        {
            WatcherGame.Scour scour = game.Scours[i];
            bool killer = caught && game.Killer == i;
            bool there = killer ? game.StageSeconds < ScareSeconds : scour.active;
            if (scours[i].gameObject.activeSelf != there) scours[i].gameObject.SetActive(there);
            if (!there) continue;
            Wear(i, killer ? 3 : scour.pose, killer ? 0f : scour.burnt);
            if (killer)
            {
                HoldUp(scours[i].transform, game.StageSeconds, eyes, gaze);
                continue;
            }
            Vector2 way = game.WayTo(scour.spot), spot = game.Spot + way;
            float yaw = Mathf.Atan2(way.x, way.y) * Mathf.Rad2Deg;          // the models face south
            if (scour.burnt > 0f)
            {
                yaw += Random.Range(-3.4f, 3.4f);
                spot.x += Random.Range(-0.03f, 0.03f);
            }
            float k = WatcherField.Smooth(scour.sinceWarp, 0f, 0.13f);      // it stretches into place
            Transform body = scours[i].transform;
            body.SetPositionAndRotation(new Vector3(spot.x, WatcherField.Ground(spot) - 0.03f, spot.y), Quaternion.Euler(0f, yaw, 0f));
            body.localScale = new Vector3(Mathf.Lerp(0.15f, 1f, k), Mathf.Lerp(1.35f, 1f, k), Mathf.Lerp(0.4f, 1f, k));
        }
    }

    void Wear(int index, int pose, float burnt)
    {
        scours[index].GetComponent<MeshFilter>().sharedMesh = poses[pose];
        scourEyes[index].GetComponent<MeshFilter>().sharedMesh = posesOfEyes[pose];
        block.SetFloat(BurnId, burnt);
        scours[index].SetPropertyBlock(block);
        scourEyes[index].SetPropertyBlock(block);
    }

    /// <summary>Face to face with the one that caught the player.</summary>
    static void HoldUp(Transform body, float time, Vector3 eyes, Quaternion gaze)
    {
        Vector3 ahead = gaze * Vector3.forward;
        ahead.y = 0f;
        ahead.Normalize();
        float shiver = 0.02f * (1f + time);
        float distance = Mathf.Lerp(1.7f, 0.44f, WatcherField.Smooth(time, 0f, 0.16f)) + Random.Range(-0.015f, 0.015f);
        Vector3 place = eyes + ahead * (distance + 0.5f) + 1.99f * Vector3.down;
        place += new Vector3(Random.Range(-shiver, shiver), Random.Range(-shiver, shiver), Random.Range(-shiver, shiver));
        body.SetPositionAndRotation(place, Quaternion.LookRotation(ahead) * Quaternion.Euler(Random.Range(-0.7f, 0.7f), 0f, Random.Range(-1f, 1f)));
        body.localScale = Vector3.one;
    }

    void ShowSky(WatcherGame game, float dt, Quaternion looking)
    {
        bool scene = game.Now == WatcherGame.Stage.EyeOpens;
        sky.position = new Vector3(game.Spot.x, 0f, game.Spot.y);
        float redGoal = !game.SceneSeen ? 0f : scene ? WatcherField.Smooth(game.StageSeconds, 3.4f, 12f) : 0.8f;
        red += (redGoal - red) * WatcherField.Ease(1.2f, dt);

        float drop = WatcherGiant.Bend(game.Giant, game.GiantSeconds, game.GiantStride, bones);
        Shader.SetGlobalMatrixArray(BonesId, bones);
        Vector2 place = WatcherGame.Towards(WatcherGame.GiantBearing) * game.GiantDistance;
        giant.transform.localPosition = new Vector3(place.x, game.GiantHeight + drop, place.y);
        SwingChain(dt);
        BlowDust(dt);

        float lid = 1f;
        if (game.EyeOpen > 0f) lid = MoveEye(game, dt, looking);
        Shader.SetGlobalVector(HazeId, Vector4.Lerp(Haze, RedHaze, red));
        Shader.SetGlobalVector(SkyId, new Vector4(red, game.EyeOpen * lid, pupil, seconds));
        Shader.SetGlobalVector(GazeId, gaze);
    }

    /// <summary>What is left of the giant's chain jumps up, and swings for a while.</summary>
    void SwingChain(float dt)
    {
        if (sinceSnapped > 40f) return;
        float t = sinceSnapped += dt;
        float up = 46f * (1f - Mathf.Exp(-5f * t)) * (1f + 0.5f * Mathf.Exp(-1.1f * t) * Mathf.Cos(7f * t));
        float still = Mathf.Exp(-0.1f * t);
        chain.localPosition = chainHome + up * Vector3.up;
        chain.localRotation = WatcherGiant.Turn(new Vector3(
            0.035f * still * Mathf.Sin(1.1f * t), 0.05f * still * Mathf.Sin(0.83f * t), -WatcherGame.GiantBearing));
    }

    void BlowDust(float dt)
    {
        const float Seconds = 6.8f;
        bool there = sinceLanded < Seconds;
        if (dust.gameObject.activeSelf != there) dust.gameObject.SetActive(there);
        if (!there) return;
        float t = sinceLanded += dt, k = 1f - Mathf.Exp(-0.9f * t);
        dust.transform.localScale = new Vector3(60f + 290f * k, 18f + 60f * k, 60f + 290f * k);
        Tint(dust, Vector3.one, 0.95f * WatcherField.Smooth(t, 0f, 0.25f) * (1f - WatcherField.Smooth(t, 1.5f, Seconds)));
    }

    /// <summary>It looks around, but at the player as soon as they look at it. Returns how far its lid is up.</summary>
    float MoveEye(WatcherGame game, float dt, Quaternion looking)
    {
        bool scene = game.Now == WatcherGame.Stage.EyeOpens;
        bool seen = Vector3.Dot(looking * Vector3.forward, eye.localPosition.normalized) > 0.88f;
        float t = game.StageSeconds;
        untilGlance -= dt;
        if (scene) gazeGoal = t > 6.2f && t < 7.4f ? new Vector2(-0.30f, 0.02f) : t >= 7.4f && t < 8.6f ? new Vector2(0.28f, 0.05f) : new Vector2(0f, -0.05f);
        else if (seen) gazeGoal = new Vector2(0f, -0.06f);
        else if (untilGlance < 0f)
        {
            untilGlance = Random.Range(0.8f, 3.2f);
            gazeGoal = new Vector2(Random.Range(-0.24f, 0.24f), Random.Range(-0.09f, 0.02f));
        }
        gaze = Vector2.Lerp(gaze, gazeGoal, WatcherField.Ease(9f, dt));
        pupil = Mathf.Lerp(pupil, scene && t > 4f && t < 8.8f ? 0.75f : seen ? 0.10f : 0.4f, WatcherField.Ease(4f, dt));

        untilBlink -= dt;
        if (untilBlink < -0.1f) untilBlink = Random.Range(7f, 19f);
        return scene || untilBlink >= 0.5f ? 1f : Mathf.Clamp01(Mathf.Abs(untilBlink - 0.2f) / 0.3f);
    }
}
