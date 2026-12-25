using UnityEngine;

/// <summary>
/// Turns the day the scene is set in into night, and back: the sun becomes the moon, and the sky, the
/// sea, the haze and the light in the shade go with it. The raft is not there at night, so the only way
/// back is the way the player came. <see cref="Chute"/> does all of it out of sight.
/// </summary>
[RequireComponent(typeof(Light))]
public class DayAndNight : MonoBehaviour
{
    [SerializeField] OceanSurface ocean;

    [Header("Night (day is however the scene is set up)")]
    [SerializeField] Color moonColor = new Color(0.66f, 0.79f, 1f);
    [SerializeField] float moonIntensity = 0.6f;
    [Tooltip("Compass direction of the moon and its height above the horizon, in degrees.")]
    [SerializeField] Vector2 moonPlace = new Vector2(306f, 17f);
    [SerializeField, ColorUsage(false, true)] Color zenith = new Color(0.0035f, 0.008f, 0.024f);
    [SerializeField, ColorUsage(false, true)] Color horizon = new Color(0.020f, 0.038f, 0.075f);
    [Tooltip("What is left of the light in the shade.")]
    [SerializeField] Color shade = new Color(0.30f, 0.37f, 0.50f);
    [Tooltip("What is left of the sea's own colour.")]
    [SerializeField, Range(0f, 1f)] float seaLight = 0.04f;
    [Tooltip("Gone at night, and back where it was by day.")]
    [SerializeField] GameObject raft;

    struct Look
    {
        public Quaternion direction;
        public Color light, zenith, horizon, above, around, below, haze;
        public float intensity, stars, seaLight;
    }

    Light sun;
    Look day;

    void Awake()
    {
        sun = GetComponent<Light>();
        if (raft == null)                       // scenes from before this field existed
        {
            var found = FindAnyObjectByType<RaftMotion>();
            if (found != null) raft = found.gameObject;
        }
        day = new Look
        {
            direction = transform.rotation,
            light = sun.color,
            intensity = sun.intensity,
            zenith = ocean.SkyZenith,
            horizon = ocean.SkyHorizon,
            above = RenderSettings.ambientSkyColor,
            around = RenderSettings.ambientEquatorColor,
            below = RenderSettings.ambientGroundColor,
            haze = RenderSettings.fogColor,
            seaLight = ocean.SeaLight,
        };
    }

    Look Night() => new Look
    {
        direction = Quaternion.Euler(moonPlace.y, moonPlace.x + 180f, 0f),
        light = moonColor,
        intensity = moonIntensity,
        zenith = zenith,
        horizon = horizon,
        above = day.above * shade,
        around = day.around * shade,
        below = day.below * shade,
        haze = horizon.gamma,
        stars = 1f,
        seaLight = seaLight,
    };

    /// <summary>Day or night, and how much of its light there is: none at 0, all of it at 1.</summary>
    public void Show(bool night, float brightness)
    {
        if (raft != null && raft.activeSelf == night) raft.SetActive(!night);

        Look look = night ? Night() : day;
        transform.rotation = look.direction;
        sun.color = look.light;
        sun.intensity = look.intensity * brightness;
        ocean.SkyZenith = look.zenith * brightness;
        ocean.SkyHorizon = look.horizon * brightness;
        ocean.Stars = look.stars * brightness;
        ocean.SeaLight = look.seaLight * brightness;
        RenderSettings.ambientSkyColor = look.above * brightness;
        RenderSettings.ambientEquatorColor = look.around * brightness;
        RenderSettings.ambientGroundColor = look.below * brightness;
        RenderSettings.fogColor = look.haze * brightness;
    }
}
