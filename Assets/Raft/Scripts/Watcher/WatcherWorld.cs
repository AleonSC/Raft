using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

/// <summary>
/// The Watcher's field, at the other end of the shaft under the chest. While the player is in it, it moves
/// them instead of <see cref="FirstPersonController"/>: it asks <see cref="WatcherGame"/> what happens, and
/// lets <see cref="WatcherView"/>, <see cref="WatcherSound"/> and <see cref="WatcherScreen"/> show it.
/// </summary>
[DefaultExecutionOrder(10)]         // after the player has read the keys
[RequireComponent(typeof(WatcherView), typeof(WatcherSound), typeof(WatcherScreen))]
public class WatcherWorld : Interactable
{
    [Tooltip("Field.json, written by Blender/build_watcher.py.")]
    [SerializeField] TextAsset layout;
    [Tooltip("The way back: the hole that the player came out of.")]
    [SerializeField] Chute chute;
    [SerializeField] Camera eyes;
    [Tooltip("How this world's light is put on the screen. Fades from the look of the island as the field gets closer.")]
    [SerializeField] Volume look;
    [SerializeField] Material skyBeyond;
    [Tooltip("Across the longer side of the screen, in degrees.")]
    [SerializeField] float fieldOfView = 82f;

    const float LongestStep = 0.05f;
    const float HoleReach = 2.8f;
    const float ShadowsHere = 60f, ShadowsBeyond = 320f;
    // Exposure, contrast and bloom. The field was made for another way of putting light on a screen (AgX) than
    // the island has (ACES). With LookBelow the two look the same, so nobody sees them change places.
    static readonly Vector3 LookBelow = new Vector3(-0.5f, 1.55f, 0.35f), LookHere = new Vector3(1.1f, 1.193f, 0f);
    static readonly Vector2 Hole = new Vector2(0f, -19f);          // as in build_watcher.py

    WatcherGame game;
    WatcherView view;
    WatcherSound sound;
    WatcherScreen screen;
    InputAction run, light;
    PlayerInteraction player;
    UniversalRenderPipelineAsset pipeline;
    ColorAdjustments colors;
    Tonemapping tones;
    Bloom bloom;
    float homeFieldOfView, homeShadows;
    float seconds, stride, roll, zoom, untilHeartbeat;
    bool welcomed, paused, mouseWasOurs;
    Vector3 head;
    Quaternion gaze = Quaternion.identity;

    /// <summary>Where the player's eyes end up when they come out of the hole.</summary>
    public Vector3 Landing
    {
        get
        {
            Vector2 spot = Hole + new Vector2(0f, 1.9f);
            return new Vector3(spot.x, WatcherField.Ground(spot) + WatcherGame.EyeHeight, spot.y);
        }
    }

    /// <summary>How much of this world's light, look and sound there is, 0 to 1.</summary>
    public float Brightness { get; private set; }

    public void SetBrightness(float brightness)
    {
        Brightness = brightness;
        Vector3 now = Vector3.Lerp(LookBelow, LookHere, brightness);
        colors.postExposure.value = now.x;
        tones.agxContrast.value = now.y;
        bloom.intensity.value = now.z;
        view.Brightness = brightness;
        screen.Strength = brightness;
    }

    public override string Hint
    {
        get
        {
            if (paused) return null;
            if (game.Now == WatcherGame.Stage.Escaped) return game.StageSeconds > 7f ? "[E]  Wake up" : null;
            return AtHole ? "[E]  Look down the hole" : null;
        }
    }

    bool AtHole
    {
        get
        {
            if (game.Now != WatcherGame.Stage.Field || game.InReach != null) return false;
            Vector2 way = game.WayTo(Hole);
            return way.magnitude < HoleReach && Vector2.Dot(way.normalized, game.Ahead) > 0.6f;
        }
    }

    void Awake()
    {
        view = GetComponent<WatcherView>();
        sound = GetComponent<WatcherSound>();
        screen = GetComponent<WatcherScreen>();
        game = new WatcherGame(JsonUtility.FromJson<WatcherLayout>(layout.text), System.Environment.TickCount);
        Vector3 landing = Landing;
        game.Arrive(new Vector2(landing.x, landing.z), 0f, 0f);
        look.profile.TryGet(out colors);
        look.profile.TryGet(out tones);
        look.profile.TryGet(out bloom);
        homeFieldOfView = eyes.fieldOfView;
        run = new InputAction("Run", InputActionType.Button, "<Keyboard>/shift");
        run.AddBinding("<Gamepad>/leftStickPress");
        light = new InputAction("Flashlight", InputActionType.Button, "<Keyboard>/f");
        light.AddBinding("<Gamepad>/rightShoulder");
    }

    void OnEnable()
    {
        run.Enable();
        light.Enable();
        pipeline = GraphicsSettings.currentRenderPipeline as UniversalRenderPipelineAsset;
        if (pipeline == null) return;
        homeShadows = pipeline.shadowDistance;
        pipeline.shadowDistance = ShadowsHere;
    }

    void OnDisable()
    {
        run.Disable();
        light.Disable();
        AudioListener.pause = false;
        if (eyes != null) eyes.fieldOfView = homeFieldOfView;
        if (pipeline != null) pipeline.shadowDistance = homeShadows;    // it is a file: in the editor this would stay
    }

    void OnDestroy()
    {
        run.Dispose();
        light.Dispose();
    }

    void OnApplicationFocus(bool focused)
    {
        if (!focused) Pause();
    }

    // ---------------------------------------------------------------- coming and going

    /// <summary>The player has let go of the ladder and stands in the field.</summary>
    public void Take(PlayerInteraction visitor)
    {
        player = visitor;
        player.Busy = this;
        FirstPersonController body = player.Controller;
        body.Carried = true;
        Vector3 spot = body.Eyes;
        game.Arrive(new Vector2(spot.x, spot.z), body.Yaw * Mathf.Deg2Rad, -body.Pitch * Mathf.Deg2Rad);
        head = spot;
        zoom = eyes.fieldOfView;
        stride = roll = 0f;
        mouseWasOurs = Cursor.lockState == CursorLockMode.Locked;
        screen.Playing = true;
        if (welcomed) return;
        welcomed = true;
        screen.ShowTitle();
        screen.Say("Find a lamp. Look for the embers.", 19f);   // most of it behind the title
    }

    public override void Use(PlayerInteraction visitor)
    {
        if (paused) return;
        if (game.Now == WatcherGame.Stage.Escaped)
        {
            if (game.StageSeconds > 7f) SceneManager.LoadScene(gameObject.scene.path);
            return;
        }
        if (!AtHole) return;
        game.Leave();
        screen.Playing = false;
        player.Controller.Carried = false;
        player = null;
        chute.LookInside(visitor);
    }

    // ---------------------------------------------------------------- every frame

    void Update()
    {
        float dt = Time.deltaTime;
        if (player != null)
        {
            if (Interrupted()) return;
            Play(dt);
            MoveHead(dt);
        }
        else
        {
            head = eyes.transform.position;
            gaze = eyes.transform.rotation;
            zoom = Mathf.Lerp(eyes.fieldOfView, homeFieldOfView, WatcherField.Ease(5f, dt));
        }
        eyes.fieldOfView = zoom;
        seconds += dt;
        view.Show(game, dt, head, gaze);
        screen.Show(game, dt);
        KeepSounding(dt);
    }

    /// <summary>Esc stops everything until a click. That click is not for the flashlight.</summary>
    bool Interrupted()
    {
        if (Keyboard.current != null && Keyboard.current.escapeKey.wasPressedThisFrame) Pause();
        else if (Gamepad.current != null && Gamepad.current.startButton.wasPressedThisFrame)
        {
            if (paused) Resume();
            else Pause();
        }
        else if (paused && Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame)
        {
            Resume();
            return true;
        }
        return paused;
    }

    void Pause()
    {
        if (player == null || game.Now == WatcherGame.Stage.Escaped) return;
        paused = screen.Paused = AudioListener.pause = true;
        mouseWasOurs = false;
    }

    void Resume() => paused = screen.Paused = AudioListener.pause = false;

    void Play(float dt)
    {
        FirstPersonController body = player.Controller;
        bool click = Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame && mouseWasOurs;
        mouseWasOurs = Cursor.lockState == CursorLockMode.Locked;
        var input = new WatcherGame.Input
        {
            move = body.MoveInput,
            turn = body.LookInput * Mathf.Deg2Rad,
            sprint = run.IsPressed(),
            use = player.Using,
            light = light.WasPressedThisFrame() || click,
        };
        for (float left = dt; left > 0f; left -= LongestStep)
        {
            game.Advance(Mathf.Min(left, LongestStep), input);
            foreach (WatcherGame.Event news in game.News) Happen(news);
            game.News.Clear();
            input.turn = Vector2.zero;
            input.light = false;
        }
    }

    void MoveHead(float dt)
    {
        WatcherGame.Stage now = game.Now;
        bool walking = now == WatcherGame.Stage.Field || now == WatcherGame.Stage.Void;
        float speed = walking ? game.Velocity.magnitude : 0f;
        stride += dt * (1.2f + 1.55f * speed);
        float bob = 0.008f + 0.011f * Mathf.Min(speed, 7f) / 3.6f;
        float t = seconds, shake = game.Shake;

        var right = new Vector2(game.Ahead.y, -game.Ahead.x);
        roll = Mathf.Lerp(roll, -0.0035f * speed * Vector2.Dot(game.Velocity.normalized, right), WatcherField.Ease(7f, dt));
        Vector2 spot = game.Spot + right * (1.1f * bob * Mathf.Cos(stride));
        float ground = game.GroundHeight + (now >= WatcherGame.Stage.Void ? WatcherView.BeyondHeight : 0f);
        head = new Vector3(spot.x, ground + WatcherGame.EyeHeight + 2.4f * bob * Mathf.Abs(Mathf.Sin(stride)), spot.y)
             + shake * new Vector3(0.10f * Jitter(31f, 1f), 0.16f * Jitter(37f, 3f), 0.10f * Jitter(27f, 2f));

        float up = game.Pitch + 0.004f * Mathf.Sin(0.9f * t) + 0.022f * shake * Jitter(33f, 4f);
        float turn = game.Yaw - 0.003f * Mathf.Sin(0.61f * t) + 0.020f * shake * Jitter(29f, 5f);
        float tilt = roll + 0.02f * shake * Jitter(23f, 6f);
        gaze = Quaternion.Euler(-up * Mathf.Rad2Deg, turn * Mathf.Rad2Deg, tilt * Mathf.Rad2Deg);
        player.Controller.Place(head, game.Yaw * Mathf.Rad2Deg, -game.Pitch * Mathf.Rad2Deg, gaze);

        float wide = fieldOfView + (speed > 5f ? 7f : 0f);
        if (now == WatcherGame.Stage.EyeOpens)
        {
            float s = game.StageSeconds;
            wide = fieldOfView - 6f * WatcherField.Smooth(s, 1f, 4f)
                 - 20f * WatcherField.Smooth(s, 11f, 14f) * (1f - WatcherField.Smooth(s, 15.2f, 18f));
        }
        float high = 2f * Mathf.Atan(Mathf.Tan(0.5f * wide * Mathf.Deg2Rad) / Mathf.Max(1f, eyes.aspect)) * Mathf.Rad2Deg;
        zoom = Mathf.Lerp(zoom, high, WatcherField.Ease(5f, dt));

        float Jitter(float rate, float start) => Mathf.Sin(t * rate + start) * Mathf.Sin(t * rate * 0.37f + start * 2f);
    }

    // ---------------------------------------------------------------- what happens, in sound and words

    void Happen(WatcherGame.Event news)
    {
        view.Happen(news);
        switch (news.what)
        {
            case WatcherGame.What.Step: sound.Play("step" + Random.Range(0, 4), news.index == 1 ? 0.34f : 0.20f, Random.Range(0.88f, 1.12f)); break;
            case WatcherGame.What.Winded: sound.Play("breath", 0.5f); break;
            case WatcherGame.What.LightOn: sound.Play("switch", 0.5f); break;
            case WatcherGame.What.LightOff: sound.Play("switch", 0.5f, 0.85f); break;
            case WatcherGame.What.LightDead: sound.Play("switch_dead", 0.5f); break;

            case WatcherGame.What.LampLit:
                sound.PlayAt(At(news.where, 3.8f), 8f, "ignite", 0.8f);
                // Heard from anywhere: a quiet bell in the head, a louder one from the door.
                string chime = $"chime{game.Lit:00}";
                sound.Play(chime, 0.34f);
                sound.PlayAt(At(Vector2.zero, 3f), 55f, chime, 0.9f);
                screen.ShowLamps();
                if (game.Lit > 1 && game.Lit != WatcherGame.EyeOpensAt && game.Lit < WatcherGame.LampCount)
                    screen.Say($"Somewhere, the door answers.   {game.Lit} / {WatcherGame.LampCount}");
                break;
            case WatcherGame.What.FirstLamp: screen.Say("Something out there clicks.", 6f); break;
            case WatcherGame.What.LampOut:
                sound.Play("lamp_out", 0.7f);
                screen.ShowLamps();
                break;
            case WatcherGame.What.BackAtDoor:
                screen.Fade(Color.black, 1f, 0f, 0.5f);
                screen.Say(game.DoorOpen || game.MostLit == 0 ? "Again." : "One of your lights has gone out.", 6f);
                break;

            case WatcherGame.What.ScourAppears: sound.PlayAt(At(news.where, 1.8f), 12f, "warp", 0.35f, 0.6f); break;
            case WatcherGame.What.ScourWarps: sound.PlayAt(At(news.where, 1.8f), 7f, "warp", 0.55f, Random.Range(0.8f, 1.2f)); break;
            case WatcherGame.What.ScourClicks:
                sound.PlayAt(At(news.where, 2.3f), 17f, "click" + (news.index * 2 + Random.Range(0, 2)) % 6, 0.95f, news.amount * Random.Range(0.95f, 1.05f));
                break;
            case WatcherGame.What.ScourGone:
                sound.PlayAt(At(news.where, 1.8f), 9f, "banish", 0.75f, Random.Range(0.9f, 1.1f));
                screen.Disturb(0.22f);
                break;
            case WatcherGame.What.ScourCatches:
                sound.Play("scare");
                screen.Disturb(0.5f);
                break;

            case WatcherGame.What.SceneBegins:
                screen.Hush();
                sound.Play("lamp_out", 0.6f, 0.6f);
                break;
            case WatcherGame.What.EyeOpens: sound.Play("eye_open"); break;
            case WatcherGame.What.ChainStrains: sound.Play("chain_strain", 0.85f, 0.8f); break;
            case WatcherGame.What.ChainSnaps: sound.Play("chain_snap", 1f, 0.85f); break;
            case WatcherGame.What.GiantLands:
                sound.Play("giant_land");
                screen.Disturb(0.10f);
                break;
            case WatcherGame.What.GiantSteps:
                Vector2 way = 40f * WatcherGame.Towards(WatcherGame.GiantBearing);
                sound.PlayAt(head + new Vector3(way.x, 0f, way.y), 40f, "giant_step", 0.40f + 0.45f * news.amount, Random.Range(0.94f, 1.04f));
                break;
            case WatcherGame.What.SceneEnds: screen.Say("It sees you. Keep lighting them.", 6f); break;

            case WatcherGame.What.DoorOpens:
                sound.Play("door_open", 0.55f);
                sound.PlayAt(At(Vector2.zero, 1.8f), 50f, "door_open");
                screen.Say("The door is open. Run.", 7f);
                break;
            case WatcherGame.What.EnterVoid:
                RenderSettings.skybox = skyBeyond;
                if (pipeline != null) pipeline.shadowDistance = ShadowsBeyond;
                screen.Fade(new Color(0.86f, 0.92f, 1f), 1f, 0f, 0.32f);
                screen.Hush();
                sound.Play("ending", 0.55f);
                break;
            case WatcherGame.What.HalfwayDown:
                sound.Play("whisper", 0.7f);
                sound.PlayAt(new Vector3(0f, WatcherView.BeyondHeight + 5f, WatcherField.VoidGate + 25f), 14f, "click3", 0.8f, 0.7f);
                break;
            case WatcherGame.What.Escaped:
                screen.Fade(Color.black, 0f, 1f, 0.30f);
                sound.Play("chime01", 0.5f, 0.5f);
                break;
        }
    }

    /// <summary>A spot in the field, the short way round from the player, and so far above the ground.</summary>
    Vector3 At(Vector2 spot, float up)
    {
        Vector2 near = game.Spot + game.WayTo(spot);
        return new Vector3(near.x, WatcherField.Ground(spot) + up, near.y);
    }

    void KeepSounding(float dt)
    {
        WatcherGame.Stage now = game.Now;
        bool beyond = now >= WatcherGame.Stage.Void, scene = now == WatcherGame.Stage.EyeOpens;
        bool silent = beyond || now == WatcherGame.Stage.Caught && game.StageSeconds > 1.4f;
        sound.Keep("wind", silent ? 0f : (scene ? 0.15f : 0.40f) * Brightness, 0.3f);
        sound.Keep("drone", silent ? 0f : (0.20f + 0.02f * game.MostLit) * Brightness, 0.2f);
        sound.Keep("dread", game.SceneSeen && !beyond && !scene ? 0.34f * Brightness : 0f, 0.12f);
        sound.Keep("void", beyond ? 0.55f : 0f, 0.25f);

        bool burning = false;
        foreach (WatcherGame.Scour scour in game.Scours) burning |= scour.active && scour.burnt > 0f;
        sound.Keep("burn", burning && now == WatcherGame.Stage.Field ? 0.6f : 0f, 6f);
        KeepNearestLamp("lamp_hum", true, beyond ? 0f : 0.5f);
        KeepNearestLamp("ember", false, beyond ? 0f : 0.55f);

        untilHeartbeat -= dt;
        if (game.Danger <= 0.30f || now != WatcherGame.Stage.Field || untilHeartbeat > 0f) return;
        untilHeartbeat = Mathf.Lerp(1.15f, 0.48f, game.Danger);
        sound.Play("heart", 0.25f + 0.6f * game.Danger);
    }

    void KeepNearestLamp(string clip, bool lit, float loudness)
    {
        WatcherGame.Lamp nearest = null;
        foreach (WatcherGame.Lamp lamp in game.Lamps)
            if (lamp.lit == lit && (nearest == null || game.WayTo(lamp.spot).sqrMagnitude < game.WayTo(nearest.spot).sqrMagnitude)) nearest = lamp;
        if (nearest == null) sound.Keep(clip, 0f, 1f);
        else sound.KeepAt(At(nearest.spot, 3.8f), 2.6f, clip, loudness, 0.5f);
    }
}
