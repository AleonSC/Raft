using System.Collections;
using UnityEngine;

/// <summary>
/// The chest at the cross on the map. Opens once and stays open. There is no treasure in it, and no
/// floor either: what is under it is up to <see cref="Chute"/>.
/// </summary>
public class TreasureChest : Interactable
{
    [SerializeField] Transform lid;
    [Tooltip("The lid's solid shape. Off while it swings, so that it cannot knock the player over.")]
    [SerializeField] Collider lidShape;
    [Tooltip("Hidden until the chest is opened.")]
    [SerializeField] Chute chute;
    [SerializeField] float openAngle = 105f;
    [SerializeField] float openSeconds = 2.4f;

    const float Freed = 0.3f, Landed = 0.75f;       // parts of openSeconds

    bool opening, opened;

    // Scenes from before there was a chute have nothing to look at.
    public override string Hint =>
        opening || chute == null ? null : opened ? "[E]  Look inside" : "[E]  Open the chest";

    public override void Use(PlayerInteraction player)
    {
        if (opening || chute == null) return;
        if (opened) chute.LookInside(player);
        else StartCoroutine(Open(player));
    }

    void Update() => RaftSound.KeepAt(transform.position, 1.2f, "murmur", opening || opened ? 0f : 0.45f, 0.6f);

    IEnumerator Open(PlayerInteraction player)
    {
        opening = true;
        player.Busy = this;
        FirstPersonController body = player.Controller;
        body.Directed = true;
        float fromYaw = body.Yaw, fromPitch = body.Pitch;
        chute.gameObject.SetActive(true);
        lidShape.enabled = false;
        Quaternion closed = lid.localRotation;
        bool thudded = false;
        RaftSound.PlayAt(lid.position, 3f, "hinge", 0.7f);
        for (float t = 0f; t < 1f; t += Time.deltaTime / openSeconds)
        {
            lid.localRotation = closed * Quaternion.Euler(Angle(t), 0f, 0f);
            if (!thudded && t > Landed)
            {
                thudded = true;
                RaftSound.PlayAt(lid.position, 3f, "lid", 1f);
            }

            Vector3 gaze = lid.position - body.Eyes;
            float turn = Mathf.SmoothStep(0f, 1f, 2.5f * t);
            float yaw = Mathf.Atan2(gaze.x, gaze.z) * Mathf.Rad2Deg;
            float pitch = -Mathf.Atan2(gaze.y, new Vector2(gaze.x, gaze.z).magnitude) * Mathf.Rad2Deg;
            body.Direct(Mathf.LerpAngle(fromYaw, yaw, turn), Mathf.Lerp(fromPitch, pitch, turn));
            yield return null;
        }
        lid.localRotation = closed * Quaternion.Euler(openAngle, 0f, 0f);
        lidShape.enabled = true;
        opening = false;
        opened = true;
        chute.LookInside(player);
    }

    /// <summary>Sticks for a moment on rusty hinges, swings open and bounces once against them.</summary>
    float Angle(float t)
    {
        const float Stuck = 5f;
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
