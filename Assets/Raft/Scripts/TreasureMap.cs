using System.Collections;
using UnityEngine;

/// <summary>
/// The map lying in the derelict boat. Taking it takes over the player's gaze: the map comes up to
/// their eyes, then they look up at the horizon, where the haze clears off the island it shows.
/// </summary>
public class TreasureMap : Interactable
{
    [SerializeField] Camera eyes;
    [Tooltip("Hidden until the map has been read.")]
    [SerializeField] Transform island;

    [Header("Timing, in seconds")]
    [SerializeField] float bringUp = 1.4f;
    [SerializeField] float read = 4.5f;
    [SerializeField] float lookUp = 2.8f;
    [SerializeField] float gaze = 3.5f;

    [Header("View")]
    [Tooltip("How far down the player looks at the map, in degrees.")]
    [SerializeField] float readingPitch = 38f;
    [Tooltip("Field of view while gazing at the island; smaller brings it closer.")]
    [SerializeField] float gazeFieldOfView = 42f;
    [Tooltip("How much thicker the haze is before it clears.")]
    [SerializeField] float hazeBefore = 4f;

    // Where the map is, seen from the player's eyes.
    static readonly Pose Held = new Pose(new Vector3(0f, -0.005f, 0.30f), Quaternion.Euler(-84f, 0f, 0f));
    static readonly Pose Lowered = new Pose(new Vector3(0f, -0.42f, 0.36f), Quaternion.Euler(-40f, 0f, 0f));

    bool taken;

    public override string Hint => taken ? null : "[E]  Take the map";

    public override void Use(PlayerInteraction player)
    {
        if (taken) return;
        taken = true;
        RaftSound.Play("paper", 0.45f);
        RaftSound.Hush(true);
        player.Busy = this;
        StartCoroutine(Show(player));
    }

    IEnumerator Show(PlayerInteraction player)
    {
        FirstPersonController controller = player.Controller;
        controller.Directed = true;
        transform.SetParent(eyes.transform, true);

        // Bring it up to the eyes, turning to face the way it points: up on the map is the island.
        var from = new Pose(transform.localPosition, transform.localRotation);
        float fromYaw = controller.Yaw, fromPitch = controller.Pitch;
        float turn = Mathf.Abs(Mathf.DeltaAngle(fromYaw, Bearing()));
        for (float t = 0f; t < 1f; t += Time.deltaTime / (bringUp + turn / 180f))
        {
            float ease = Mathf.SmoothStep(0f, 1f, t);
            Place(from, Held, ease);
            controller.Direct(Mathf.LerpAngle(fromYaw, Bearing(), ease), Mathf.Lerp(fromPitch, readingPitch, ease));
            yield return null;
        }

        // Nothing but the map is in view now, so the island can appear without being seen to.
        float haze = RenderSettings.fogDensity;
        RenderSettings.fogDensity = haze * hazeBefore;
        island.gameObject.SetActive(true);
        for (float t = 0f; t < read; t += Time.deltaTime)
        {
            Place(Held, Held, 0f);
            controller.Direct(Bearing(), readingPitch);
            yield return null;
        }

        // Look up, over the top edge of the map, as the haze clears.
        RaftSound.Hush(false);
        RaftSound.Play("reveal", 0.9f);
        float normalView = eyes.fieldOfView;
        for (float t = 0f; t < 1f; t += Time.deltaTime / lookUp)
        {
            float ease = Mathf.SmoothStep(0f, 1f, t);
            Place(Held, Lowered, Mathf.SmoothStep(0f, 1f, t * 1.3f));
            controller.Direct(Bearing(), Mathf.Lerp(readingPitch, Horizon(), ease));
            eyes.fieldOfView = Mathf.Lerp(normalView, gazeFieldOfView, ease);
            RenderSettings.fogDensity = haze * Mathf.Lerp(hazeBefore, 1f, Mathf.SmoothStep(0f, 1f, t * 1.4f - 0.4f));
            yield return null;
        }
        RenderSettings.fogDensity = haze;
        foreach (Renderer sheet in GetComponentsInChildren<Renderer>())
            sheet.enabled = false;
        for (float t = 0f; t < gaze; t += Time.deltaTime)
        {
            controller.Direct(Bearing(), Horizon());
            yield return null;
        }

        // Hand the view back.
        controller.Directed = false;
        player.Busy = null;
        for (float t = 0f; t < 1f; t += Time.deltaTime)
        {
            eyes.fieldOfView = Mathf.Lerp(gazeFieldOfView, normalView, Mathf.SmoothStep(0f, 1f, t));
            yield return null;
        }
        eyes.fieldOfView = normalView;
        gameObject.SetActive(false);
    }

    void Place(Pose a, Pose b, float t) =>
        transform.SetLocalPositionAndRotation(Vector3.Lerp(a.position, b.position, t), Quaternion.Slerp(a.rotation, b.rotation, t));

    float Bearing()
    {
        Vector3 way = island.position - eyes.transform.position;
        return Mathf.Atan2(way.x, way.z) * Mathf.Rad2Deg;
    }

    /// <summary>Just above the horizon, so the hills sit in the middle of the view.</summary>
    static float Horizon() => -2f;
}
