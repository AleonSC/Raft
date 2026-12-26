using UnityEngine;

/// <summary>
/// Everything that is drawn over the picture in the Watcher's field: dark corners, grain and static,
/// fades, the title, messages, the battery and the ending.
/// </summary>
public class WatcherScreen : MonoBehaviour
{
    [Tooltip("Uses the shader Watcher/Screen.")]
    [SerializeField] Material effects;

    static readonly int FadeId = Shader.PropertyToID("_Fade");
    static readonly int EffectsId = Shader.PropertyToID("_Effects");
    static readonly Color Pale = new Color(0.80f, 0.82f, 0.84f);
    static readonly Color Amber = new Color(0.95f, 0.72f, 0.40f);

    static readonly string[] Story = { "Light all ten lamps. The door will open.", "They come after the first one." };
    static readonly string[,] Keys =
    {
        { "SHIFT", "run" }, { "F  or  CLICK", "flashlight - up close, it drives them off" },
        { "HOLD E", "light a lamp" }, { "ESC", "pause" },
    };
    const float TitleSeconds = 12f;

    WatcherGame game;
    GUIStyle style;
    float seconds;
    float titleSince = float.MaxValue;
    string message;
    float messageLeft, messageSince, lampsLeft;
    Color blind;                    // what the picture fades to or from
    float blindness, blindnessGoal, blindnessRate;
    float snow;

    /// <summary>How much of the effects there is: they come with this world's light.</summary>
    public float Strength { get; set; } = 1f;

    /// <summary>Whether the player is in the field, and not on the ladder on the way to it.</summary>
    public bool Playing { get; set; }

    public bool Paused { get; set; }

    public void Say(string words, float time = 4.5f)
    {
        message = words;
        messageLeft = time;
        messageSince = 0f;
    }

    public void Hush() => messageLeft = 0f;

    public void ShowTitle() => titleSince = 0f;

    public void ShowLamps() => lampsLeft = 7f;

    public void Disturb(float amount) => snow = amount;

    /// <summary>From one share of the picture hidden by a colour to another, by so much every second.</summary>
    public void Fade(Color color, float from, float to, float rate)
    {
        blind = color;
        blindness = from;
        blindnessGoal = to;
        blindnessRate = rate;
    }

    public void Show(WatcherGame shown, float dt)
    {
        game = shown;
        seconds += dt;
        titleSince += dt;
        messageLeft -= dt;
        messageSince += dt;
        lampsLeft -= dt;
        snow = Mathf.Max(0f, snow - 0.28f * dt);
        blindness = Mathf.MoveTowards(blindness, blindnessGoal, blindnessRate * dt);
    }

    void OnGUI()
    {
        if (game == null || Event.current.type != EventType.Repaint) return;
        GUI.depth = 1;              // behind the hints
        style ??= new GUIStyle(GUI.skin.label) { wordWrap = false, clipping = TextClipping.Overflow, padding = new RectOffset() };

        ShowEffects();
        if (!Playing) return;
        if (Paused)
        {
            Box(0f, 0f, Screen.width / Unit, 1080f, new Color(0f, 0f, 0f, 0.72f));
            Write("PAUSED", 475f, 46f, Pale, 0.3f);
            Write("click to go on", 572f, 23f, Fainter(Pale, 0.75f));
            return;
        }
        if (game.Now == WatcherGame.Stage.Escaped) ShowEnding();
        if (game.Now != WatcherGame.Stage.Field && game.Now != WatcherGame.Stage.Void) return;
        if (game.Now == WatcherGame.Stage.Field) ShowBattery();
        if (game.InReach != null) ShowProgress(game.InReach.progress);
        if (titleSince < TitleSeconds) ShowTitleCard();
        else if (messageLeft > 0f)
            Write(message, 800f, 27f, Fainter(Pale, 0.9f * Mathf.Min(1f, messageLeft) * WatcherField.Smooth(messageSince, 0f, 0.6f)), 0.05f);
        if (lampsLeft > 0f) ShowLampsLit(Mathf.Min(1f, lampsLeft));
    }

    void ShowEffects()
    {
        float danger = game.Now == WatcherGame.Stage.Field ? game.Danger : 0f;
        Color hidden = blind;
        hidden.a = WatcherField.Smooth(blindness);
        if (game.Now == WatcherGame.Stage.Caught)
        {
            float t = game.StageSeconds;
            hidden = t < 0.07f ? new Color(0.5f, 0.02f, 0.02f, 0.5f)
                               : new Color(0f, 0f, 0f, t > 1.45f ? 1f : Random.value < 0.12f ? 0.35f : 0f);
        }
        effects.SetVector(FadeId, hidden);
        effects.SetVector(EffectsId, new Vector4(seconds % 100f, (0.30f + 0.35f * danger) * Strength,
            (0.85f + 0.25f * danger) * Strength, snow + 0.35f * Mathf.Max(0f, danger - 0.6f)));
        Graphics.DrawTexture(new Rect(0f, 0f, Screen.width, Screen.height), Texture2D.whiteTexture, effects);
    }

    void ShowTitleCard()
    {
        float gone = 1f - WatcherField.Smooth(titleSince, TitleSeconds - 1.5f, TitleSeconds);
        Write("ESCAPE THE WATCHER", 400f, 74f, Fainter(Pale, WatcherField.Smooth(titleSince, 0.6f, 2.6f) * gone), 0.34f);
        float shown = WatcherField.Smooth(titleSince, 1.8f, 3.6f) * gone;
        for (int i = 0; i < Story.Length; i++) Write(Story[i], 498f + 38f * i, 25f, Fainter(Pale, 0.75f * shown));
        for (int i = 0; i < Keys.GetLength(0); i++)
        {
            Write(Keys[i, 0], 720f + 34f * i, 20f, Fainter(Amber, shown), 0f, -24f);
            Write(Keys[i, 1], 720f + 34f * i, 20f, Fainter(Pale, 0.8f * shown), 0f, 8f);
        }
    }

    void ShowProgress(float progress)
    {
        Write("hold E", 682f, 24f, Fainter(Pale, 0.8f));
        if (progress <= 0f) return;
        float left = Screen.width / Unit / 2f - 70f;
        Box(left, 704f, 140f, 3f, new Color(1f, 1f, 1f, 0.15f));
        Box(left, 704f, 140f * progress, 3f, new Color(1f, 0.66f, 0.30f, 0.95f));
    }

    void ShowLampsLit(float strength)
    {
        for (int i = 0; i < WatcherGame.LampCount; i++)
            Box(Screen.width / Unit / 2f + (i - 4.5f) * 26f - 5f, 98f, 10f, 10f,
                i < game.Lit ? new Color(0.45f, 0.85f, 1f, strength) : new Color(1f, 1f, 1f, 0.13f * strength));
    }

    void ShowBattery()
    {
        const float Top = 1012f, Width = 92f, Height = 20f, Line = 2f;
        float left = Screen.width / Unit - 150f;
        float charge = game.Battery;
        Color color = new Color(0.85f, 0.87f, 0.80f, game.Light ? 0.85f : 0.42f);
        if (charge < 0.16f) color = new Color(1f, 0.28f, 0.18f, color.a * ((int)(seconds * 4f) % 2 == 0 ? 0.35f : 1f));
        Box(left, Top, Width, Line, color);
        Box(left, Top + Height - Line, Width, Line, color);
        Box(left, Top + Line, Line, Height - 2f * Line, color);
        Box(left + Width - Line, Top + Line, Line, Height - 2f * Line, color);
        Box(left + Width, Top + 0.28f * Height, 5f, 0.44f * Height, color);
        Box(left + 5f, Top + 5f, (Width - 10f) * charge, Height - 10f, color);
        if (game.Stamina < 0.98f)
            Box(left, Top + Height + 9f, Width * game.Stamina, 3f, game.Winded ? new Color(1f, 0.3f, 0.2f, 0.6f) : new Color(0.7f, 0.75f, 0.8f, 0.4f));
    }

    void ShowEnding()
    {
        float t = game.StageSeconds;
        Write("YOU ESCAPED THE WATCHER", 455f, 58f, Fainter(Pale, WatcherField.Smooth(t, 4f, 6.5f)), 0.28f);
        Write("Something built this place to be lost in.", 553f, 26f, Fainter(Pale, 0.75f * WatcherField.Smooth(t, 6.5f, 8.5f)));
        int played = (int)game.Seconds;
        Write($"{played / 60}:{played % 60:00}     caught {game.TimesCaught}x", 662f, 22f, Fainter(Pale, 0.6f * WatcherField.Smooth(t, 9f, 11f)));
    }

    // ---------------------------------------------------------------- drawing, on a screen 1080 high

    static float Unit => Screen.height / 1080f;

    static Color Fainter(Color color, float strength) => new Color(color.r, color.g, color.b, color.a * strength);

    static void Box(float x, float y, float width, float height, Color color)
    {
        GUI.color = color;
        GUI.DrawTexture(new Rect(x * Unit, y * Unit, width * Unit, height * Unit), Texture2D.whiteTexture);
        GUI.color = Color.white;
    }

    /// <summary>
    /// A line of text around a height: in the middle, or ending (below 0) or starting (above 0) so far
    /// from it. Spread moves the letters apart, in letter heights.
    /// </summary>
    void Write(string words, float y, float size, Color color, float spread = 0f, float beside = 0f)
    {
        if (color.a <= 0f) return;
        style.fontSize = Mathf.Max(1, Mathf.RoundToInt(size * Unit));
        style.normal.textColor = color;
        float middle = Screen.width / 2f + beside * Unit;
        var line = new Rect(middle, (y - size) * Unit, 0f, 2f * size * Unit);
        if (spread <= 0f)
        {
            style.alignment = beside < 0f ? TextAnchor.MiddleRight : beside > 0f ? TextAnchor.MiddleLeft : TextAnchor.MiddleCenter;
            GUI.Label(line, words, style);
            return;
        }
        style.alignment = TextAnchor.MiddleLeft;
        float gap = spread * size * Unit, width = -gap;
        foreach (char letter in words) width += Width(letter) + gap;
        line.x = middle - width / 2f;
        foreach (char letter in words)
        {
            GUI.Label(line, letter.ToString(), style);
            line.x += Width(letter) + gap;
        }
    }

    float Width(char letter) => letter == ' ' ? 0.35f * style.fontSize : style.CalcSize(new GUIContent(letter.ToString())).x;
}
