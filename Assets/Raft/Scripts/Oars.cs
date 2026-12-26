using UnityEngine;

/// <summary>
/// The pair of oars between their pegs on the boat. Sit down at them to row: each oar pushes on its own
/// side, so working them against each other turns the boat. Hidden until they have been picked up.
/// </summary>
public class Oars : Interactable
{
    [SerializeField] BoatMotion boat;
    [SerializeField] Transform leftOar;
    [SerializeField] Transform rightOar;
    [Tooltip("Where the player sits, in the boat.")]
    [SerializeField] Vector3 seat = new Vector3(0f, 0.27f, -2.1f);
    [Tooltip("Where the player stands up again.")]
    [SerializeField] Vector3 standing = new Vector3(-0.1f, 0.15f, -1f);

    [Header("Stroke")]
    [Tooltip("Seconds for one full stroke.")]
    [SerializeField] float strokeTime = 2.3f;
    [Tooltip("How far the oars swing forward and back, in degrees.")]
    [SerializeField] float swing = 28f;

    // How far the blade points down, in degrees: left alone, swinging back through the air, pushing.
    const float Resting = 14f, Raised = 10f, Dipped = 24f;
    const float HelpSeconds = 10f;
    const float LookForBeach = 0.4f;    // seconds between one look and the next

    struct Oar
    {
        public float effort;    // -1 to 1
        public float phase;     // degrees; the blade is in the water from 0 to 180
        public float ready;     // 0 = at rest, 1 = rowing

        /// <summary>Push this oar gives the boat right now.</summary>
        public float Push => effort * Mathf.Max(0f, Mathf.Sin(phase * Mathf.Deg2Rad)) * ready;
    }

    Oar left, right;
    PlayerInteraction rower;
    float satDownAt, nextLook;
    bool canLand;
    Vector3 landing;

    public override string Hint
    {
        get
        {
            if (rower == null) return "[E]  Row";
            if (canLand) return "[E]  Step ashore";
            return Time.time - satDownAt < HelpSeconds ? "W / S  row      A / D  turn      [E]  stand up" : null;
        }
    }

    public override void Use(PlayerInteraction player)
    {
        if (rower == null)
        {
            rower = player;
            satDownAt = Time.time;
            canLand = false;
            player.Busy = this;
            player.Controller.Sit(boat.transform, seat, true);
            return;
        }
        FirstPersonController body = rower.Controller;
        rower.Busy = null;
        rower = null;
        if (canLand) body.Climb(null, landing, 2.2f, 0.6f);
        else body.Climb(boat.transform, standing, 0.8f, 0.15f);
    }

    void Update()
    {
        if (rower != null && Time.time >= nextLook)
        {
            nextLook = Time.time + LookForBeach;
            canLand = boat.FindLanding(out landing);
        }

        Vector2 input = rower != null ? rower.Controller.MoveInput : Vector2.zero;
        Stroke(ref left, Mathf.Clamp(input.y + input.x, -1f, 1f));
        Stroke(ref right, Mathf.Clamp(input.y - input.x, -1f, 1f));

        // Rowing straight again after a turn: bring the two oars back into time.
        if (Mathf.Abs(left.effort - right.effort) < 0.05f)
            right.phase += Mathf.DeltaAngle(right.phase, left.phase) * Mathf.Min(1f, 2f * Time.deltaTime);

        boat.Pull(left.Push, right.Push);
        leftOar.localRotation = Pose(left, 180f, 1f);
        rightOar.localRotation = Pose(right, 0f, -1f);
    }

    void Stroke(ref Oar oar, float wanted)
    {
        oar.effort = Mathf.MoveTowards(oar.effort, wanted, 3f * Time.deltaTime);
        oar.ready = Mathf.MoveTowards(oar.ready, Mathf.Abs(wanted) > 0.05f ? 1f : 0f, 2.5f * Time.deltaTime);
        oar.phase = Mathf.Repeat(oar.phase + oar.effort * 360f / strokeTime * Time.deltaTime, 360f);
    }

    /// <summary>The oar model points along +X; outward is which way that faces on this side.</summary>
    Quaternion Pose(Oar oar, float outward, float forward)
    {
        float angle = oar.phase * Mathf.Deg2Rad;
        float depth = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-0.2f, 0.4f, Mathf.Sin(angle))) * oar.ready;
        float reach = Mathf.Cos(angle) * swing * oar.ready;
        // Blade upright while it pushes, flat while it swings back through the air.
        return Quaternion.Euler(0f, outward + forward * reach, 0f)
             * Quaternion.Euler(0f, 0f, -Mathf.Lerp(Mathf.Lerp(Resting, Raised, oar.ready), Dipped, depth))
             * Quaternion.Euler(90f * depth, 0f, 0f);
    }
}
