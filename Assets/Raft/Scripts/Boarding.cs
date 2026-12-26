using UnityEngine;

/// <summary>The outside of the boat, for getting into it from the water or from the beach.</summary>
[RequireComponent(typeof(Collider))]
public class Boarding : Interactable
{
    [SerializeField] FirstPersonController player;
    [Tooltip("The boat, and where in it the player ends up.")]
    [SerializeField] Transform boat;
    [SerializeField] Vector3 spot = new Vector3(-0.1f, 0.15f, -1f);

    Collider reach;

    public override string Hint => "[E]  Climb aboard";

    void Awake() => reach = GetComponent<Collider>();

    // Only there while the player is outside: it is in front of everything in the boat.
    void Update() => reach.enabled = player.Platform != boat;

    public override void Use(PlayerInteraction visitor) => visitor.Controller.Climb(boat, spot, 1.6f, 0.75f);
}
