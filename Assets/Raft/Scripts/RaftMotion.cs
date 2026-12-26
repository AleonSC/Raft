using UnityEngine;

/// <summary>
/// Moves the raft across the sea. A slow current carries it to the derelict boat and holds it
/// alongside; once the oars are aboard the current lets go and only rowing moves it.
/// It cannot be rowed through the boat, and runs aground on the island's beach.
/// </summary>
[DefaultExecutionOrder(-60)]
[RequireComponent(typeof(Floater))]
public class RaftMotion : MonoBehaviour
{
    [SerializeField] Floater boat;
    [Tooltip("The ground of the island.")]
    [SerializeField] Collider shore;

    [Header("Current")]
    [Tooltip("Metres per second. The boat starts about 150 m away.")]
    [SerializeField] float currentSpeed = 3.3f;
    [Tooltip("Space left between the raft and the boat, in metres.")]
    [SerializeField] float berthGap = 0.3f;

    [Header("Rowing")]
    [Tooltip("Push of both oars together at the strongest point of a stroke.")]
    [SerializeField] float strokePower = 5f;
    [Tooltip("Turning push when the oars work against each other.")]
    [SerializeField] float strokeTurn = 60f;
    [SerializeField] float drag = 0.26f;
    [SerializeField] float sidewaysDrag = 0.9f;
    [SerializeField] float turnDrag = 0.75f;

    static readonly Vector2 RaftHalf = new Vector2(2.1f, 2.95f);
    const float Draft = 0.35f;          // needs this much water under it, in metres
    const float Shallows = 0.6f;        // with less than this to spare, the sea floor slows it down
    const float ShallowsDrag = 4f;
    const float BoatHalfWidth = 1.1f;

    // The boat seen from above, stern to bow: x = half its width, y = distance along it.
    static readonly Vector2[] BoatOutline =
    {
        new Vector2(0.9f, -3f), new Vector2(1.08f, -1.4f), new Vector2(1.1f, 0.4f),
        new Vector2(0.98f, 1.3f), new Vector2(0.6f, 2.3f), new Vector2(0.06f, 3.25f)
    };

    readonly Vector3[] hull = new Vector3[BoatOutline.Length * 2];

    Floater raft;
    Vector3 velocity;
    float turnSpeed;
    float leftPull, rightPull;
    bool drifting = true;

    void Awake() => raft = GetComponent<Floater>();

    /// <summary>The current stops carrying the raft; from here on it is up to the oars.</summary>
    public void CastOff() => drifting = false;

    /// <summary>How hard each oar pushes the raft forward right now, -1 to 1.</summary>
    public void Pull(float left, float right)
    {
        leftPull = left;
        rightPull = right;
    }

    void Update()
    {
        if (drifting) Drift(Time.deltaTime);
        else Row(Time.deltaTime);

        raft.Place += velocity * Time.deltaTime;
        raft.Course += turnSpeed * Time.deltaTime;
        StayClearOfBoat();
        StayAfloat();
    }

    void Drift(float dt)
    {
        // Aim for a spot beside the boat, on whichever side the raft is already on.
        Vector3 abeam = Quaternion.Euler(0f, boat.Course, 0f) * Vector3.right;
        float side = Vector3.Dot(raft.Place - boat.Place, abeam) < 0f ? -1f : 1f;
        Vector3 berth = boat.Place + abeam * (side * (BoatHalfWidth + RaftHalf.x + berthGap));
        Vector3 way = berth - raft.Place;
        float distance = way.magnitude;

        // Ease off on arrival, and swing round to lie parallel to the boat.
        float speed = Mathf.Min(currentSpeed, distance * 0.4f);
        velocity = Vector3.MoveTowards(velocity, way.normalized * speed, 1.5f * dt);

        float turn = 0f;
        if (distance < 30f)
        {
            float parallel = Mathf.DeltaAngle(raft.Course, boat.Course);
            if (Mathf.Abs(parallel) > 90f) parallel = Mathf.DeltaAngle(raft.Course, boat.Course + 180f);
            turn = Mathf.Clamp(parallel * 0.4f, -5f, 5f);
        }
        turnSpeed = Mathf.MoveTowards(turnSpeed, turn, 4f * dt);
    }

    void Row(float dt)
    {
        Quaternion heading = Quaternion.Euler(0f, raft.Course, 0f);
        Vector3 forward = heading * Vector3.forward, right = heading * Vector3.right;

        // The raft slides forward more easily than sideways, so it carves through a turn.
        float ahead = Vector3.Dot(velocity, forward) + (leftPull + rightPull) * 0.5f * strokePower * dt;
        float aside = Vector3.Dot(velocity, right);
        velocity = forward * (ahead * Mathf.Exp(-drag * dt)) + right * (aside * Mathf.Exp(-sidewaysDrag * dt));

        turnSpeed += (leftPull - rightPull) * 0.5f * strokeTurn * dt;
        turnSpeed *= Mathf.Exp(-turnDrag * dt);
    }

    /// <summary>
    /// Finds the direction in which the raft and the boat overlap the least and moves the raft out
    /// that way. If any direction shows a gap between them, they are not touching.
    /// </summary>
    void StayClearOfBoat()
    {
        if ((raft.Place - boat.Place).sqrMagnitude > 50f) return;

        Quaternion heading = Quaternion.Euler(0f, raft.Course, 0f);
        Quaternion toRaft = Quaternion.Inverse(heading);
        Quaternion boatHeading = Quaternion.Euler(0f, boat.Course, 0f);
        int last = hull.Length - 1;
        for (int i = 0; i < BoatOutline.Length; i++)
        {
            Vector2 p = BoatOutline[i];
            hull[i] = toRaft * (boat.Place + boatHeading * new Vector3(p.x, 0f, p.y) - raft.Place);
            hull[last - i] = toRaft * (boat.Place + boatHeading * new Vector3(-p.x, 0f, p.y) - raft.Place);
        }

        float depth = float.MaxValue;
        Vector3 push = Vector3.zero;
        if (!Overlap(Vector3.right, ref depth, ref push) || !Overlap(Vector3.forward, ref depth, ref push)) return;
        for (int i = 0; i <= last; i++)
        {
            Vector3 edge = hull[i == last ? 0 : i + 1] - hull[i];
            if (!Overlap(new Vector3(edge.z, 0f, -edge.x).normalized, ref depth, ref push)) return;
        }

        PushOut(heading * push, depth, "bump");
    }

    void PushOut(Vector3 direction, float distance, string sound)
    {
        raft.Place += direction * distance;
        float into = Vector3.Dot(velocity, direction);
        if (into < 0f) velocity -= direction * into;
        if (into < -0.15f) RaftSound.PlayAt(raft.transform.position - RaftHalf.x * direction, 4f, sound, Mathf.Clamp(-into, 0.3f, 0.9f));
    }

    /// <summary>
    /// Feels for the sea floor around the raft's edge. The shallows slow the raft down, so that it slides
    /// onto the beach instead of stopping dead, and it backs off where it is too shallow.
    /// </summary>
    void StayAfloat()
    {
        if (shore == null || !shore.gameObject.activeInHierarchy) return;
        Bounds land = shore.bounds;
        if (raft.Place.x < land.min.x || raft.Place.x > land.max.x ||
            raft.Place.z < land.min.z || raft.Place.z > land.max.z) return;

        Quaternion heading = Quaternion.Euler(0f, raft.Course, 0f);
        float spare = Shallows;         // water left under the shallowest spot
        Vector3 back = Vector3.zero;
        for (int x = -1; x <= 1; x++)
        {
            for (int z = -1; z <= 1; z++)
            {
                Vector3 edge = raft.Place + heading * new Vector3(x * RaftHalf.x, 0f, z * RaftHalf.y);
                if (!shore.Raycast(new Ray(edge + Vector3.up * 100f, Vector3.down), out RaycastHit floor, 200f)) continue;
                float left = -floor.point.y - Draft;
                if (left >= spare) continue;
                spare = left;
                back = new Vector3(floor.normal.x, 0f, floor.normal.z);     // downhill, towards deeper water
            }
        }
        if (spare >= Shallows) return;
        if (back.sqrMagnitude < 0.0001f) back = raft.Place - land.center;
        back.y = 0f;
        back.Normalize();

        float ashore = -Vector3.Dot(velocity, back);
        float grip = ShallowsDrag * (1f - Mathf.Max(spare, 0f) / Shallows);
        if (ashore > 0f) velocity += back * (ashore * (1f - Mathf.Exp(-grip * Time.deltaTime)));
        if (spare < 0f) PushOut(back, Mathf.Min(-spare * 4f, 0.5f), "beach");
    }

    bool Overlap(Vector3 axis, ref float depth, ref Vector3 push)
    {
        float raftReach = Mathf.Abs(axis.x) * RaftHalf.x + Mathf.Abs(axis.z) * RaftHalf.y;
        float min = float.MaxValue, max = float.MinValue;
        foreach (Vector3 corner in hull)
        {
            float at = Vector3.Dot(corner, axis);
            min = Mathf.Min(min, at);
            max = Mathf.Max(max, at);
        }
        float back = raftReach - min, forward = max + raftReach;
        if (back <= 0f || forward <= 0f) return false;
        if (back < depth) { depth = back; push = -axis; }
        if (forward < depth) { depth = forward; push = axis; }
        return true;
    }
}
