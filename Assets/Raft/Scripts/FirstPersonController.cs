using UnityEngine;
using UnityEngine.InputSystem;

/// <summary>
/// Simple first-person controller that is carried along by whatever it stands on.
/// WASD / left stick to walk, mouse / right stick to look, Space / A to jump,
/// Esc to free the mouse. Get out of your depth and you are put back on the raft.
/// </summary>
[RequireComponent(typeof(CharacterController))]
public class FirstPersonController : MonoBehaviour
{
    [SerializeField] Transform view;
    [SerializeField] Transform raft;
    [SerializeField] OceanSurface ocean;

    [Header("Movement")]
    [SerializeField] float walkSpeed = 2.4f;
    [SerializeField] float acceleration = 14f;
    [SerializeField] float jumpHeight = 0.6f;
    [SerializeField] float gravity = 14f;
    [Tooltip("Height of the eyes above the deck when sitting down.")]
    [SerializeField] float sittingEyeHeight = 0.95f;

    [Header("Looking")]
    [SerializeField] float mouseSensitivity = 0.09f;
    [SerializeField] float stickSpeed = 150f;
    [SerializeField, Range(0f, 90f)] float maxPitch = 85f;
    [Tooltip("How much of the deck's rocking the camera feels. Lower it if you get seasick.")]
    [SerializeField, Range(0f, 1f)] float rocking = 0.4f;

    [Header("Overboard")]
    [Tooltip("How deep your feet can go under water before you are put back.")]
    [SerializeField] float overboardDepth = 0.75f;

    CharacterController body;
    InputAction move, look, lookStick, jump;
    Transform platform;         // what carries the player: the raft, the boat, or nothing when ashore
    bool landed;
    Transform landedOn;
    Vector3 localPosition;      // where, in the platform's own space
    Vector3 deckSpawn;
    float platformYaw, yaw, pitch;
    Vector3 lean = Vector3.up;
    Vector3 walk;
    float fall;
    bool sitting, facingBow;
    Vector3 seat;
    float standingEyeHeight;

    /// <summary>What the player is asking for with the movement keys.</summary>
    public Vector2 MoveInput => Directed ? Vector2.zero : Vector2.ClampMagnitude(move.ReadValue<Vector2>(), 1f);

    /// <summary>While set, the player cannot walk or look around; <see cref="Direct"/> turns the head.</summary>
    public bool Directed { get; set; }

    /// <summary>Compass direction and downward tilt of the player's gaze, in degrees.</summary>
    public float Yaw => yaw;
    public float Pitch => pitch;

    public void Direct(float toYaw, float toPitch)
    {
        yaw = toYaw;
        pitch = toPitch;
    }

    void Awake()
    {
        body = GetComponent<CharacterController>();

        // Done here rather than in Start: by then the raft has already moved onto the waves.
        if (ocean == null) ocean = FindAnyObjectByType<OceanSurface>();   // scenes from before this field existed
        platform = raft;
        localPosition = deckSpawn = raft.InverseTransformPoint(transform.position);
        platformYaw = raft.eulerAngles.y;
        yaw = transform.eulerAngles.y;
        standingEyeHeight = view.localPosition.y;

        move = new InputAction("Move", InputActionType.Value);
        move.AddCompositeBinding("2DVector")
            .With("Up", "<Keyboard>/w").With("Down", "<Keyboard>/s")
            .With("Left", "<Keyboard>/a").With("Right", "<Keyboard>/d");
        move.AddCompositeBinding("2DVector")
            .With("Up", "<Keyboard>/upArrow").With("Down", "<Keyboard>/downArrow")
            .With("Left", "<Keyboard>/leftArrow").With("Right", "<Keyboard>/rightArrow");
        move.AddBinding("<Gamepad>/leftStick");
        look = new InputAction("Look", InputActionType.Value, "<Mouse>/delta");
        lookStick = new InputAction("Look (stick)", InputActionType.Value, "<Gamepad>/rightStick");
        jump = new InputAction("Jump", InputActionType.Button, "<Keyboard>/space");
        jump.AddBinding("<Gamepad>/buttonSouth");
    }

    void OnEnable()
    {
        move.Enable();
        look.Enable();
        lookStick.Enable();
        jump.Enable();
    }

    void OnDisable()
    {
        move.Disable();
        look.Disable();
        lookStick.Disable();
        jump.Disable();
        LockCursor(false);
    }

    void OnDestroy()
    {
        move.Dispose();
        look.Dispose();
        lookStick.Dispose();
        jump.Dispose();
    }

    void Start() => LockCursor(true);

    /// <summary>Sit down at a spot on the raft, facing forward. Movement keys no longer walk.</summary>
    public void Sit(Vector3 spotOnRaft)
    {
        StepOnto(raft);
        seat = spotOnRaft;
        sitting = facingBow = true;
        walk = Vector3.zero;
        fall = 0f;
    }

    public void Stand() => sitting = false;

    void Update()
    {
        UpdateCursor();
        RidePlatform();
        Look();
        if (sitting) SlideToSeat();
        else Walk();

        float blend = 1f - Mathf.Exp(-9f * Time.deltaTime);
        lean = Vector3.Lerp(lean, platform != null ? platform.up : Vector3.up, blend);
        Vector3 eyes = view.localPosition;
        eyes.y = Mathf.Lerp(eyes.y, sitting ? sittingEyeHeight : standingEyeHeight, blend);
        view.localPosition = eyes;
        view.rotation = Rocking() * Quaternion.Euler(pitch, yaw, 0f);
    }

    void RidePlatform()
    {
        if (platform == null) return;

        // The platform has already moved this frame; stay on the same plank.
        transform.position = platform.TransformPoint(localPosition);
        yaw += Mathf.DeltaAngle(platformYaw, platform.eulerAngles.y);
        platformYaw = platform.eulerAngles.y;
        Physics.SyncTransforms();
    }

    void StepOnto(Transform next)
    {
        platform = next;
        if (next == null) return;
        platformYaw = next.eulerAngles.y;
        localPosition = next.InverseTransformPoint(transform.position);
    }

    void SlideToSeat()
    {
        localPosition = Vector3.MoveTowards(localPosition, seat, 3f * Time.deltaTime);
        if (!facingBow) return;
        yaw = Mathf.MoveTowardsAngle(yaw, platformYaw, 200f * Time.deltaTime);
        facingBow = Mathf.Abs(Mathf.DeltaAngle(yaw, platformYaw)) > 0.5f;
    }

    void Look()
    {
        if (Directed)
        {
            transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            return;
        }
        if (Cursor.lockState == CursorLockMode.Locked)
        {
            Vector2 mouse = look.ReadValue<Vector2>() * mouseSensitivity;
            yaw += mouse.x;
            pitch -= mouse.y;
        }
        Vector2 stick = lookStick.ReadValue<Vector2>() * (stickSpeed * Time.deltaTime);
        yaw += stick.x;
        pitch = Mathf.Clamp(pitch - stick.y, -maxPitch, maxPitch);
        transform.rotation = Quaternion.Euler(0f, yaw, 0f);
    }

    void Walk()
    {
        Vector2 input = MoveInput;
        Vector3 wanted = transform.rotation * new Vector3(input.x, 0f, input.y) * walkSpeed;
        walk = Vector3.MoveTowards(walk, wanted, acceleration * Time.deltaTime);

        if (body.isGrounded)
            fall = jump.WasPressedThisFrame() && !Directed ? Mathf.Sqrt(2f * gravity * jumpHeight) : -1.5f;
        else
            fall -= gravity * Time.deltaTime;

        landed = false;
        landedOn = null;
        body.Move((walk + Vector3.up * fall) * Time.deltaTime);
        StepOnto(landed ? landedOn : platform);     // in the air, keep moving with the last one

        Vector3 feet = transform.position;
        if (feet.y < ocean.Height(feet.x, feet.z) - overboardDepth)
        {
            platform = raft;
            platformYaw = raft.eulerAngles.y;
            localPosition = deckSpawn + Vector3.up * 0.1f;
            walk = Vector3.zero;
            fall = 0f;
            RidePlatform();
        }
    }

    // Called by body.Move for everything it touches.
    void OnControllerColliderHit(ControllerColliderHit hit)
    {
        if (hit.normal.y < 0.6f) return;
        landed = true;
        if (hit.rigidbody != null)
            landedOn = hit.rigidbody.transform;     // solid ground has no rigidbody
    }

    Quaternion Rocking() =>
        Quaternion.Slerp(Quaternion.identity, Quaternion.FromToRotation(Vector3.up, lean), rocking);

    static void UpdateCursor()
    {
        if (Keyboard.current != null && Keyboard.current.escapeKey.wasPressedThisFrame)
            LockCursor(false);
        else if (Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame)
            LockCursor(true);
    }

    static void LockCursor(bool locked)
    {
        Cursor.lockState = locked ? CursorLockMode.Locked : CursorLockMode.None;
        Cursor.visible = !locked;
    }
}
