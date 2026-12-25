using UnityEngine;

/// <summary>Something the player can look at and use. Needs a trigger collider to be found by.</summary>
public abstract class Interactable : MonoBehaviour
{
    /// <summary>What the on-screen hint says.</summary>
    public abstract string Hint { get; }

    public abstract void Use(PlayerInteraction player);
}
