using UnityEngine;

/// <summary>The oars lying in the boat. Taking them is sitting down to row with them.</summary>
public class OarPickup : Interactable
{
    [SerializeField] Oars oars;
    [Tooltip("Hidden until the map has been read. Without it there is nowhere to row to.")]
    [SerializeField] GameObject island;

    bool Ready => island == null || island.activeSelf;

    public override string Hint => Ready ? "[E]  Take the oars and row" : "Row where?  Have a look around the boat first";

    public override void Use(PlayerInteraction player)
    {
        if (!Ready) return;
        RaftSound.Play("oars", 0.7f);
        gameObject.SetActive(false);
        oars.gameObject.SetActive(true);
        oars.Use(player);
    }
}
