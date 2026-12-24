using UnityEngine;

/// <summary>
/// Floats the raft: it rides up and down, tilts and drifts gently with the water under it.
/// </summary>
[DefaultExecutionOrder(-50)]
public class RaftFloat : MonoBehaviour
{
    [SerializeField] OceanSurface ocean;
    [Tooltip("Half the width and half the length of the raft, in metres.")]
    [SerializeField] Vector2 halfSize = new Vector2(2f, 2.7f);
    [Tooltip("Higher feels heavier: the raft reacts more slowly to the waves.")]
    [SerializeField, Range(0f, 1f)] float heaviness = 0.18f;
    [Tooltip("How far the raft slowly swings left and right, in degrees.")]
    [SerializeField] float yawSway = 5f;

    Vector3 anchor;
    float anchorYaw;
    Vector3 position, positionVelocity;
    Vector3 up = Vector3.up, upVelocity;

    void Start()
    {
        anchor = transform.position;
        anchorYaw = transform.eulerAngles.y;
        position = Sample(Heading(), out up);
        Apply();
    }

    void Update()
    {
        Vector3 target = Sample(Heading(), out Vector3 targetUp);
        position = Vector3.SmoothDamp(position, target, ref positionVelocity, heaviness);
        up = Vector3.SmoothDamp(up, targetUp, ref upVelocity, heaviness);
        Apply();
    }

    Quaternion Heading()
    {
        float sway = Mathf.Sin(Time.time * 0.13f) * 0.7f + Mathf.Sin(Time.time * 0.31f) * 0.3f;
        return Quaternion.Euler(0f, anchorYaw + sway * yawSway, 0f);
    }

    void Apply() =>
        transform.SetPositionAndRotation(position, Quaternion.FromToRotation(Vector3.up, up) * Heading());

    /// <summary>Fits a plane to the water at the four sides of the raft.</summary>
    Vector3 Sample(Quaternion heading, out Vector3 normal)
    {
        Vector3 right = heading * new Vector3(halfSize.x, 0f, 0f);
        Vector3 forward = heading * new Vector3(0f, 0f, halfSize.y);
        Vector3 e = Water(anchor + right), w = Water(anchor - right);
        Vector3 n = Water(anchor + forward), s = Water(anchor - forward);
        normal = Vector3.Cross(n - s, e - w).normalized;
        return (e + w + n + s) * 0.25f;
    }

    Vector3 Water(Vector3 rest) => rest + ocean.Displacement(rest.x, rest.z);
}
