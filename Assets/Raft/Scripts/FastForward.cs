#if UNITY_EDITOR || DEVELOPMENT_BUILD
using UnityEngine;
using UnityEngine.InputSystem;

/// <summary>
/// For testing: F1 makes time run 2, 4 and 8 times as fast, then normal again. Adds itself to
/// whatever scene is played, and is not part of release builds.
/// </summary>
public class FastForward : MonoBehaviour
{
    const int Fastest = 8;
    // The game cannot keep up with longer steps than this. Just enough for full speed at 60 frames a second.
    const float LongestStep = 0.14f;

    int speed = 1;
    GUIStyle style;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Create() => DontDestroyOnLoad(new GameObject("Fast Forward (F1)", typeof(FastForward)));

    void OnDisable() => Time.timeScale = 1f;

    void Update()
    {
        if (Keyboard.current != null && Keyboard.current.f1Key.wasPressedThisFrame)
        {
            speed = speed < Fastest ? speed * 2 : 1;
            Time.timeScale = speed;
        }
        if (speed > 1)
            Time.timeScale = Mathf.Clamp(LongestStep / Time.unscaledDeltaTime, 1f, speed);
    }

    void OnGUI()
    {
        if (speed == 1) return;
        style ??= new GUIStyle(GUI.skin.label) { fontStyle = FontStyle.Bold };
        style.fontSize = Mathf.Max(14, Screen.height / 36);
        style.normal.textColor = Color.yellow;
        GUI.Label(new Rect(16f, 12f, Screen.width, style.fontSize * 2f), $"{speed}x speed  (F1)", style);
    }
}
#endif
