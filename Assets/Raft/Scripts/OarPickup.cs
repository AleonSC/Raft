using UnityEngine;

/// <summary>The oars lying in the derelict boat.</summary>
public class OarPickup : Interactable
{
    [SerializeField] Oars oars;

    public override string Hint => "[E]  Take the oars";

    public override void Use(PlayerInteraction player)
    {
        oars.BringAboard();
        RaftSound.Play("oars", 0.7f);
        gameObject.SetActive(false);
    }
}
