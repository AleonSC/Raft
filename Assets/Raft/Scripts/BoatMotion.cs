using UnityEngine;

/// <summary>
/// Moves the old boat across the sea. Nothing but rowing moves it. It slides over the water more easily
/// than sideways through it, and runs aground on the island's beach.
/// </summary>
[DefaultExecutionOrder(-60)]
[RequireComponent(typeof(Floater))]
public class BoatMotion : MonoBehaviour
{
    [Tooltip("The ground of the island.")]
    [SerializeField] Collider shore;

    [Header("Rowing")]
    [Tooltip("Push of both oars together at the strongest point of a stroke.")]
    [SerializeField] float strokePower = 5f;
    [Tooltip("Turning push when the oars work against each other.")]
    [SerializeField] float strokeTurn = 60f;
    [SerializeField] float drag = 0.26f;
    [SerializeField] float sidewaysDrag = 0.9f;
    [SerializeField] float turnDrag = 0.75f;

    [Header("Looks")]
    [Tooltip("The hull. No sea is drawn inside it, although it lies deeper than that.")]
    [SerializeField] Transform hull;

    // The part of the bottom that touches first: half its width, and how far it reaches back and ahead. The bow is
    // higher than that, and slides up over the sand.
    const float KeelWidth = 0.5f, KeelStern = -2.8f, KeelBow = 1.7f;
    const float Draft = 0.27f;          // needs this much water under it, in metres
    const float Shallows = 0.6f;        // with less than this to spare, the sea floor slows it down
    const float ShallowsDrag = 4f;
    const float SandReach = 7f;         // how far from the middle of the boat one can still step ashore

    static readonly int HullId = Shader.PropertyToID("_OceanBoat");

    Floater boat;
    Vector3 velocity;
    float turnSpeed;
    float leftPull, rightPull;

    /// <summary>Metres per second.</summary>
    public Vector3 Velocity => velocity;

    void Awake() => boat = GetComponent<Floater>();

    /// <summary>How hard each oar pushes the boat forward right now, -1 to 1.</summary>
    public void Pull(float left, float right)
    {
        leftPull = left;
        rightPull = right;
    }

    void Update()
    {
        Row(Time.deltaTime);
        boat.Place += velocity * Time.deltaTime;
        boat.Course += turnSpeed * Time.deltaTime;
        StayAfloat();
    }

    void LateUpdate() => Shader.SetGlobalMatrix(HullId, hull.worldToLocalMatrix);

    void OnDisable() => Shader.SetGlobalMatrix(HullId, Matrix4x4.zero);

    void Row(float dt)
    {
        Quaternion heading = Quaternion.Euler(0f, boat.Course, 0f);
        Vector3 forward = heading * Vector3.forward, right = heading * Vector3.right;

        // It moves ahead more easily than sideways, so it carves through a turn.
        float ahead = Vector3.Dot(velocity, forward) + (leftPull + rightPull) * 0.5f * strokePower * dt;
        float aside = Vector3.Dot(velocity, right);
        velocity = forward * (ahead * Mathf.Exp(-drag * dt)) + right * (aside * Mathf.Exp(-sidewaysDrag * dt));

        turnSpeed += (leftPull - rightPull) * 0.5f * strokeTurn * dt;
        turnSpeed *= Mathf.Exp(-turnDrag * dt);
    }

    /// <summary>
    /// Feels for the sea floor under the boat. The shallows slow it down, so that it slides onto the beach
    /// instead of stopping dead, and it backs off where it is too shallow.
    /// </summary>
    void StayAfloat()
    {
        if (shore == null || !shore.gameObject.activeInHierarchy) return;
        Bounds land = shore.bounds;
        if (boat.Place.x < land.min.x || boat.Place.x > land.max.x ||
            boat.Place.z < land.min.z || boat.Place.z > land.max.z) return;

        Quaternion heading = Quaternion.Euler(0f, boat.Course, 0f);
        float spare = Shallows;         // water left under the shallowest spot
        Vector3 back = Vector3.zero;
        for (int x = -1; x <= 1; x++)
        {
            for (int z = 0; z <= 3; z++)
            {
                Vector3 spot = boat.Place + heading * new Vector3(x * KeelWidth, 0f, Mathf.Lerp(KeelStern, KeelBow, z / 3f));
                if (!GroundAt(spot, out RaycastHit floor)) continue;
                float left = -floor.point.y - Draft;
                if (left >= spare) continue;
                spare = left;
                back = new Vector3(floor.normal.x, 0f, floor.normal.z);     // downhill, towards deeper water
            }
        }
        if (spare >= Shallows) return;
        if (back.sqrMagnitude < 0.0001f) back = boat.Place - land.center;
        back.y = 0f;
        back.Normalize();

        float ashore = -Vector3.Dot(velocity, back);
        float grip = ShallowsDrag * (1f - Mathf.Max(spare, 0f) / Shallows);
        if (ashore > 0f) velocity += back * (ashore * (1f - Mathf.Exp(-grip * Time.deltaTime)));
        if (spare < 0f) RunAground(back, Mathf.Min(-spare * 4f, 0.5f));
    }

    void RunAground(Vector3 back, float distance)
    {
        boat.Place += back * distance;
        float into = Vector3.Dot(velocity, back);
        if (into < 0f) velocity -= back * into;
        if (into < -0.15f) RaftSound.PlayAt(boat.transform.position - KeelBow * back, 4f, "beach", Mathf.Clamp(-into, 0.3f, 0.9f));
    }

    /// <summary>The nearest dry sand to step out onto, if the beach is close.</summary>
    public bool FindLanding(out Vector3 spot)
    {
        const float Dry = 0.12f, Nearest = 2.2f;
        spot = Vector3.zero;
        if (shore == null || !shore.gameObject.activeInHierarchy) return false;
        if (shore.bounds.SqrDistance(new Vector3(boat.Place.x, shore.bounds.center.y, boat.Place.z)) > SandReach * SandReach) return false;
        for (float reach = Nearest; reach <= SandReach; reach += 0.4f)
        {
            // Ahead first, then further and further to the sides.
            for (int turn = 0; turn <= 12; turn++)
            {
                float side = (turn % 2 == 0 ? 1f : -1f) * ((turn + 1) / 2) * 30f;
                Vector3 way = Quaternion.Euler(0f, boat.Course + side, 0f) * Vector3.forward;
                if (!GroundAt(boat.Place + way * reach, out RaycastHit ground) || ground.point.y < Dry || ground.normal.y < 0.8f)
                    continue;
                if (Inside(ground.point)) continue;
                spot = ground.point;
                return true;
            }
        }
        return false;
    }

    /// <summary>Whether that would be under the boat, or too close to it to stand.</summary>
    bool Inside(Vector3 point)
    {
        Vector3 local = Quaternion.Euler(0f, -boat.Course, 0f) * (point - boat.Place);
        return Mathf.Abs(local.x) < 1.5f && Mathf.Abs(local.z) < 3.8f;
    }

    bool GroundAt(Vector3 place, out RaycastHit ground) =>
        shore.Raycast(new Ray(new Vector3(place.x, 100f, place.z), Vector3.down), out ground, 200f);
}
