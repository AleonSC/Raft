using System.Collections;
using UnityEngine;

/// <summary>The chest at the cross on the map. Opens once and stays open.</summary>
public class TreasureChest : Interactable
{
    [SerializeField] Transform lid;
    [Tooltip("The lid's solid shape. Off while it swings, so that it cannot knock the player over.")]
    [SerializeField] Collider lidShape;
    [Tooltip("Sunlight thrown back by the gold. Comes up as the lid opens.")]
    [SerializeField] Light glow;
    [SerializeField] float openAngle = 105f;
    [SerializeField] float openSeconds = 2.4f;

    bool opened;

    public override string Hint => opened ? null : "[E]  Open the chest";

    public override void Use(PlayerInteraction player)
    {
        if (opened) return;
        opened = true;
        StartCoroutine(Open());
    }

    IEnumerator Open()
    {
        lidShape.enabled = false;
        float shine = glow.intensity;
        glow.enabled = true;
        Quaternion closed = lid.localRotation;
        for (float t = 0f; t < 1f; t += Time.deltaTime / openSeconds)
        {
            lid.localRotation = closed * Quaternion.Euler(Angle(t), 0f, 0f);
            glow.intensity = shine * Mathf.SmoothStep(0f, 1f, t);
            yield return null;
        }
        lid.localRotation = closed * Quaternion.Euler(openAngle, 0f, 0f);
        glow.intensity = shine;
        lidShape.enabled = true;
    }

    /// <summary>Sticks for a moment on rusty hinges, swings open and bounces once against them.</summary>
    float Angle(float t)
    {
        const float Stuck = 5f, Freed = 0.3f, Landed = 0.75f;
        if (t < Freed) return Mathf.SmoothStep(0f, Stuck, t / (Freed * 0.5f));
        if (t < Landed)
        {
            float swing = (t - Freed) / (Landed - Freed);
            return Mathf.Lerp(Stuck, openAngle, swing * swing);
        }
        float bounce = (t - Landed) / (1f - Landed);
        return openAngle - 7f * 4f * bounce * (1f - bounce);
    }
}
