using System;
using UnityEngine;

/// <summary>
/// The two ends of the shaft under the chest: the island by day, and the Watcher's field. Only one of them
/// is there at a time. <see cref="Chute"/> swaps them where nobody can see it, and fades the light of the
/// one that the player is on the way from or to.
/// </summary>
public class Worlds : MonoBehaviour
{
    [Header("By day (it looks however the scene is set up)")]
    [SerializeField] OceanSurface ocean;
    [SerializeField] Light sun;
    [Tooltip("What is only there by day.")]
    [SerializeField] GameObject[] island;

    [Header("The Watcher's field")]
    [SerializeField] WatcherWorld field;
    [Tooltip("Where the shaft comes out.")]
    [SerializeField] Transform hole;
    [SerializeField] Material sky;
    [Tooltip("What little light falls down the hole.")]
    [SerializeField, ColorUsage(false, true)] Color light = new Color(0.010f, 0.013f, 0.020f);

    struct Look
    {
        public Material sky;
        public Color zenith, horizon, above, around, below, haze;
        public float sun;
    }

    Look day;
    Transform home;             // of the shaft
    Vector3 homePosition;
    Quaternion homeRotation;

    /// <summary>Where the player's eyes end up when they come out into the field.</summary>
    public Vector3 Landing => field.Landing;

    void Awake()
    {
        day = new Look
        {
            sky = RenderSettings.skybox,
            zenith = ocean.SkyZenith,
            horizon = ocean.SkyHorizon,
            above = RenderSettings.ambientSkyColor,
            around = RenderSettings.ambientEquatorColor,
            below = RenderSettings.ambientGroundColor,
            haze = RenderSettings.fogColor,
            sun = sun.intensity,
        };
    }

    /// <summary>Takes one world away, puts the other in its place, and moves the shaft there with whoever is in it.</summary>
    public void Swap(Transform shaft, bool toField)
    {
        // The shaft is never switched off on the way, or it would forget who is in it.
        if (toField)
        {
            home = shaft.parent;
            shaft.GetLocalPositionAndRotation(out homePosition, out homeRotation);
            field.gameObject.SetActive(true);
            shaft.SetParent(hole, false);
            shaft.SetLocalPositionAndRotation(Vector3.zero, Quaternion.identity);
        }
        else
        {
            Array.ForEach(island, thing => thing.SetActive(true));
            shaft.SetParent(home, false);
            shaft.SetLocalPositionAndRotation(homePosition, homeRotation);
            field.gameObject.SetActive(false);
        }
        if (toField) Array.ForEach(island, thing => thing.SetActive(false));

        // The sea itself stays: it keeps the time for everything that moves by itself.
        ocean.GetComponent<MeshRenderer>().enabled = !toField;
        sun.enabled = !toField;
        RenderSettings.skybox = toField ? sky : day.sky;
        RenderSettings.fog = !toField;                      // the field has its own
        Show(toField, 0f);
    }

    /// <summary>How much of a world's light there is: none at 0, all of it at 1.</summary>
    public void Show(bool ofField, float brightness)
    {
        if (ofField) field.SetBrightness(brightness);
        float daylight = ofField ? 0f : brightness;
        sun.intensity = day.sun * daylight;
        ocean.SkyZenith = ofField ? light * brightness : day.zenith * daylight;
        ocean.SkyHorizon = ofField ? light * brightness : day.horizon * daylight;
        RenderSettings.ambientSkyColor = day.above * daylight;
        RenderSettings.ambientEquatorColor = day.around * daylight;
        RenderSettings.ambientGroundColor = day.below * daylight;
        RenderSettings.fogColor = day.haze * daylight;
    }

    /// <summary>The player stands in the field and does as they please.</summary>
    public void Arrive(PlayerInteraction player) => field.Take(player);
}
