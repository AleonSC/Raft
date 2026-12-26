using UnityEngine;

/// <summary>
/// The cargo adrift on the sea. A slow current carries the crate that the player clings to towards the old
/// boat and holds it alongside. The rest of the cargo drifts the same way, some of it slower than the rest,
/// and comes to rest when the crate does. Whatever gets in the way of the boat later is pushed aside.
/// </summary>
[DefaultExecutionOrder(-55)]        // after the boat has moved, before anything floats
public class Cargo : MonoBehaviour
{
    [SerializeField] Floater crate;
    [SerializeField] Floater boat;
    [SerializeField] FirstPersonController player;

    [Header("Current")]
    [Tooltip("Metres per second. The boat is about 150 m away.")]
    [SerializeField] float currentSpeed = 3.3f;
    [Tooltip("Space left between the crate and the boat, in metres.")]
    [SerializeField] float berthGap = 0.35f;
    [Tooltip("How far behind the middle of the boat the crate comes alongside.")]
    [SerializeField] float berthAstern = 0.9f;

    [Header("The rest of it")]
    [SerializeField] Floater[] pieces;
    [Tooltip("How fast each piece drifts, as a part of the speed of the crate.")]
    [SerializeField] float[] paces;

    const float BoatHalfWidth = 1.1f, BoatHalfLength = 3.1f, CrateHalfWidth = 0.68f;
    const float PieceRadius = 0.65f;
    const float Drag = 0.5f, FastDrag = 0.4f;       // the second for every metre per second

    Vector3[] shoved;           // speed that the boat has given each piece; the crate comes last
    float[] spin;
    BoatMotion rowing;
    Vector3 velocity;
    float turnSpeed;
    float nextBump;
    bool left;

    void Awake()
    {
        rowing = boat.GetComponent<BoatMotion>();
        shoved = new Vector3[pieces.Length + 1];
        spin = new float[pieces.Length + 1];
    }

    void Update()
    {
        float dt = Time.deltaTime;
        if (!left && player.Platform != crate.transform) PushOff();
        if (left)
        {
            velocity = Vector3.MoveTowards(velocity, Vector3.zero, 0.15f * dt);
            Drift(crate, pieces.Length, 0f, dt);
        }
        else Approach(dt);
        for (int i = 0; i < pieces.Length; i++)
            Drift(pieces[i], i, paces[i], dt);
    }

    /// <summary>Carries the crate to a spot beside the boat, on whichever side it is already on.</summary>
    void Approach(float dt)
    {
        Quaternion heading = Quaternion.Euler(0f, boat.Course, 0f);
        Vector3 abeam = heading * Vector3.right;
        float side = Vector3.Dot(crate.Place - boat.Place, abeam) < 0f ? -1f : 1f;
        Vector3 berth = boat.Place + abeam * (side * (BoatHalfWidth + CrateHalfWidth + berthGap)) - heading * Vector3.forward * berthAstern;
        Vector3 way = berth - crate.Place;
        float distance = way.magnitude;

        // Ease off on arrival, and swing round to lie parallel to the boat.
        float speed = Mathf.Min(currentSpeed, distance * 0.4f);
        velocity = Vector3.MoveTowards(velocity, way.normalized * speed, 1.5f * dt);

        float turn = 0f;
        if (distance < 30f)
        {
            float parallel = Mathf.DeltaAngle(crate.Course, boat.Course);
            if (Mathf.Abs(parallel) > 90f) parallel = Mathf.DeltaAngle(crate.Course, boat.Course + 180f);
            turn = Mathf.Clamp(parallel * 0.4f, -5f, 5f);
        }
        turnSpeed = Mathf.MoveTowards(turnSpeed, turn, 4f * dt);

        crate.Place += velocity * dt;
        crate.Course += turnSpeed * dt;
    }

    /// <summary>Climbing out of it gives the crate a shove away from the boat.</summary>
    void PushOff()
    {
        left = true;
        Vector3 away = crate.Place - boat.Place;
        away.y = 0f;
        shoved[pieces.Length] = away.normalized * 1.3f;
        spin[pieces.Length] = -8f;
    }

    void Drift(Floater piece, int index, float pace, float dt)
    {
        MakeWay(piece, index, dt);
        shoved[index] *= Mathf.Exp(-(Drag + FastDrag * shoved[index].magnitude) * dt);
        spin[index] *= Mathf.Exp(-Drag * dt);
        piece.Place += (velocity * pace + shoved[index]) * dt;
        piece.Course += spin[index] * dt;
    }

    /// <summary>The boat pushes water ahead of it that starts to move a piece, and then the hull itself does.</summary>
    void MakeWay(Floater piece, int index, float dt)
    {
        Vector3 offset = piece.Place - boat.Place;
        if (offset.x * offset.x + offset.z * offset.z > 49f) return;

        Quaternion heading = Quaternion.Euler(0f, boat.Course, 0f);
        Vector3 local = Quaternion.Inverse(heading) * offset;
        const float Wide = BoatHalfWidth + PieceRadius, Long = BoatHalfLength + PieceRadius;
        float close = Mathf.Sqrt(local.x * local.x / (Wide * Wide) + local.z * local.z / (Long * Long));
        const float WaterMoves = 1.5f;
        if (close >= WaterMoves) return;

        // Out of the oval that the boat takes up, and to one side: the bow is sharp.
        const float Sideways = 0.6f;
        var way = new Vector3(local.x / Wide + (local.x < 0f ? -Sideways : Sideways), 0f, local.z / Long);
        way = heading * way.normalized;
        float speed = rowing.Velocity.magnitude;
        shoved[index] += way * ((0.9f + speed) * (WaterMoves - close) * dt);
        if (close >= 1f) return;

        piece.Place += way * Mathf.Min((1f - close) * Wide, (2f + speed) * dt);
        float into = Vector3.Dot(shoved[index] - rowing.Velocity, way);
        if (into < 0.4f) shoved[index] += way * (0.4f - into);
        if (into < -0.15f && Time.time >= nextBump)
        {
            nextBump = Time.time + 0.8f;
            RaftSound.PlayAt(piece.transform.position, 4f, "bump", Mathf.Clamp(-0.3f * into, 0.3f, 0.9f));
        }
        spin[index] = Mathf.MoveTowards(spin[index], local.x > 0f ? 14f : -14f, 40f * dt);
    }
}
