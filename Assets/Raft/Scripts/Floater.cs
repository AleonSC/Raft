using UnityEngine;

/// <summary>
/// Floats an object: it rides up and down, tilts and sways with the water under it.
/// Move it across the sea with <see cref="Place"/> and <see cref="Course"/>.
/// </summary>
[DefaultExecutionOrder(-50)]
public class Floater : MonoBehaviour
{
    [SerializeField] OceanSurface ocean;
    [Tooltip("Half the width and half the length, in metres.")]
    [SerializeField] Vector2 halfSize = new Vector2(2f, 2.7f);
    [Tooltip("Higher feels heavier: it reacts more slowly to the waves.")]
    [SerializeField, Range(0f, 1f)] float heaviness = 0.18f;
    [Tooltip("How much the waves carry it back and forth.")]
    [SerializeField, Range(0f, 1f)] float surge = 0.35f;
    [Tooltip("How far it slowly swings left and right, in degrees.")]
    [SerializeField] float yawSway = 5f;

    Vector3 lift, liftVelocity;     // what the waves add on top of Place
    Vector3 up = Vector3.up, upVelocity;

    /// <summary>Where it would be on a flat sea.</summary>
    public Vector3 Place { get; set; }

    /// <summary>Compass direction it points in, in degrees.</summary>
    public float Course { get; set; }

    void Awake()
    {
        Place = new Vector3(transform.position.x, 0f, transform.position.z);
        Course = transform.eulerAngles.y;
    }

    void Start()
    {
        lift = Sample(out up);
        Apply();
    }

    void Update()
    {
        Vector3 targetLift = Sample(out Vector3 targetUp);
        lift = Vector3.SmoothDamp(lift, targetLift, ref liftVelocity, heaviness);
        up = Vector3.SmoothDamp(up, targetUp, ref upVelocity, heaviness);
        Apply();
    }

    Quaternion Heading()
    {
        float sway = Mathf.Sin(Time.time * 0.13f) * 0.7f + Mathf.Sin(Time.time * 0.31f) * 0.3f;
        return Quaternion.Euler(0f, Course + sway * yawSway, 0f);
    }

    void Apply() =>
        transform.SetPositionAndRotation(Place + lift, Quaternion.FromToRotation(Vector3.up, up) * Heading());

    /// <summary>Fits a plane to the water at the four sides.</summary>
    Vector3 Sample(out Vector3 normal)
    {
        Quaternion heading = Heading();
        Vector3 centre = new Vector3(Place.x + lift.x, 0f, Place.z + lift.z);
        Vector3 right = heading * new Vector3(halfSize.x, 0f, 0f);
        Vector3 forward = heading * new Vector3(0f, 0f, halfSize.y);
        Vector3 e = Water(centre + right), w = Water(centre - right);
        Vector3 n = Water(centre + forward), s = Water(centre - forward);
        normal = Vector3.Cross(n - s, e - w).normalized;

        Vector3 push = ocean.Displacement(Place.x, Place.z);
        return new Vector3(push.x * surge, (e.y + w.y + n.y + s.y) * 0.25f, push.z * surge);
    }

    Vector3 Water(Vector3 point) => new Vector3(point.x, ocean.Height(point.x, point.z), point.z);
}
