using UnityEngine;
using UnityEngine.InputSystem;

/// <summary>
/// Simple first-person controller that is carried along by whatever it stands on.
/// WASD / left stick to walk, mouse / right stick to look, Space / A to jump,
/// Esc to free the mouse. Starts out sitting on a crate adrift, where there is nowhere to walk to.
/// Get out of your depth and you are put back in the boat.
/// </summary>
[RequireComponent(typeof(CharacterController))]
public class FirstPersonController : MonoBehaviour
{
    [SerializeField] Transform view;
    [SerializeField] OceanSurface ocean;

    [Header("At the start")]
    [Tooltip("What the player is adrift on.")]
    [SerializeField] Transform crate;
    [Tooltip("Where the player sits on it.")]
    [SerializeField] Vector3 perch = new Vector3(0f, 0.24f, -0.25f);

    [Header("Movement")]
    [SerializeField] float walkSpeed = 2.4f;
    [SerializeField] float acceleration = 14f;
    [SerializeField] float jumpHeight = 0.6f;
    [SerializeField] float gravity = 14f;
    [Tooltip("Metres from one footstep to the next.")]
    [SerializeField] float stride = 0.95f;
    [Tooltip("Height of the eyes above the feet when sitting down.")]
    [SerializeField] float sittingEyeHeight = 0.95f;

    [Header("Looking")]
    [SerializeField] float mouseSensitivity = 0.09f;
    [SerializeField] float stickSpeed = 150f;
    [SerializeField, Range(0f, 90f)] float maxPitch = 85f;
    [Tooltip("How much of the boat's rocking the camera feels. Lower it if you get seasick.")]
    [SerializeField, Range(0f, 1f)] float rocking = 0.4f;

    [Header("Overboard")]
    [Tooltip("How deep your feet can go under water before you are put back.")]
    [SerializeField] float overboardDepth = 0.75f;
    [Tooltip("Where that is: the boat, and the spot in it.")]
    [SerializeField] Transform boat;
    [SerializeField] Vector3 aboard = new Vector3(-0.1f, 0.15f, -1f);

    CharacterController body;
    InputAction move, look, lookStick, jump;
    Transform platform;         // what carries the player: the crate, the boat, or nothing when ashore
    bool landed;
    Transform landedOn;
    Vector3 localPosition;      // where, in the platform's own space
    float platformYaw, yaw, pitch;
    Vector3 lean = Vector3.up;
    Vector3 walk;
    float fall;
    float strode;               // since the last footstep
    bool held, facingBow, carried;
    Vector3 hold;               // where the feet are kept or climb to, in the platform's own space
    Vector3 climbFrom;
    float climbed = 1f, climbSeconds, climbArc;
    float standingEyeHeight, eyeHeight;

    /// <summary>What the player is asking for with the movement keys.</summary>
    public Vector2 MoveInput => Directed ? Vector2.zero : Vector2.ClampMagnitude(move.ReadValue<Vector2>(), 1f);

    /// <summary>How far the player is asking to turn this frame, in degrees: x to the right, y up.</summary>
    public Vector2 LookInput
    {
        get
        {
            Vector2 turn = lookStick.ReadValue<Vector2>() * (stickSpeed * Time.unscaledDeltaTime);
            if (Cursor.lockState == CursorLockMode.Locked) turn += look.ReadValue<Vector2>() * mouseSensitivity;
            return turn;
        }
    }

    /// <summary>While set, the player cannot walk or look around; <see cref="Direct"/> turns the head.</summary>
    public bool Directed { get; set; }

    /// <summary>How the player's own world is turned in the real one. Only <see cref="Chute"/> turns it over.</summary>
    public Quaternion Turned { get; set; } = Quaternion.identity;

    /// <summary>What the player is on: the crate, the boat, or nothing on solid ground.</summary>
    public Transform Platform => platform;

    /// <summary>While set, something else moves the player, with <see cref="Place"/>.</summary>
    public bool Carried
    {
        get => carried;
        set
        {
            carried = value;
            StepOnto(null);     // wherever this ends, it is not where it began
        }
    }

    /// <summary>Compass direction and downward tilt of the player's gaze, in degrees.</summary>
    public float Yaw => yaw;
    public float Pitch => pitch;

    /// <summary>Where the eyes are when standing upright.</summary>
    public Vector3 Eyes => transform.position + standingEyeHeight * Vector3.up;

    public void Direct(float toYaw, float toPitch)
    {
        yaw = toYaw;
        pitch = toPitch;
    }

    /// <summary>Puts the player somewhere. The eyes may look a little past where the player does.</summary>
    public void Place(Vector3 eyes, float toYaw, float toPitch, Quaternion gaze)
    {
        Direct(toYaw, toPitch);
        transform.SetPositionAndRotation(eyes + standingEyeHeight * Vector3.down, Quaternion.Euler(0f, toYaw, 0f));
        view.SetPositionAndRotation(eyes, gaze);
    }

    void Awake()
    {
        body = GetComponent<CharacterController>();

        yaw = transform.eulerAngles.y;
        standingEyeHeight = eyeHeight = view.localPosition.y;
        Sit(crate, perch, false);
        localPosition = perch;
        view.localPosition = new Vector3(0f, eyeHeight, 0f);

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

    /// <summary>Sit down at a spot on something, and face the way it does if asked to. Movement keys no longer walk.</summary>
    public void Sit(Transform on, Vector3 feet, bool faceBow)
    {
        KeepAt(on, feet, sittingEyeHeight);
        facingBow = faceBow;
    }

    /// <summary>
    /// Climb over to a spot on something, or on solid ground (nothing), whatever is in between. The player
    /// can look around on the way, and walk from there.
    /// </summary>
    public void Climb(Transform onto, Vector3 feet, float seconds, float arc)
    {
        KeepAt(onto, feet, standingEyeHeight);
        facingBow = false;
        climbFrom = onto != null ? localPosition : transform.position;
        climbed = 0f;
        climbSeconds = seconds;
        climbArc = arc;
    }

    /// <summary>
    /// Keeps the eyes at a spot on something upright, whatever is in the way. Movement keys no longer walk.
    /// </summary>
    public void Hold(Transform on, Vector3 eyes)
    {
        KeepAt(on, eyes + standingEyeHeight * Vector3.down, standingEyeHeight);
        facingBow = false;
    }

    void KeepAt(Transform on, Vector3 feet, float eyesAbove)
    {
        if (platform != on) StepOnto(on);
        hold = feet;
        climbed = 1f;
        eyeHeight = eyesAbove;
        held = true;
        walk = Vector3.zero;
        fall = 0f;
    }

    /// <summary>Back on the feet after <see cref="Sit"/> or <see cref="Hold"/>.</summary>
    public void Stand()
    {
        held = false;
        eyeHeight = standingEyeHeight;
    }

    void Update()
    {
        UpdateCursor();
        if (carried) return;
        RidePlatform();
        Look();
        if (climbed < 1f) ClimbOver();
        else if (held) SlideToHold();
        else Walk();

        float blend = 1f - Mathf.Exp(-9f * Time.deltaTime);
        lean = Vector3.Lerp(lean, platform != null ? platform.up : Vector3.up, blend);
        view.localPosition = new Vector3(0f, Mathf.Lerp(view.localPosition.y, eyeHeight, blend), 0f);
        view.rotation = Turned * Rocking() * Quaternion.Euler(pitch, yaw, 0f);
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

    void SlideToHold()
    {
        localPosition = Vector3.MoveTowards(localPosition, hold, 3f * Time.deltaTime);
        if (!facingBow) return;
        yaw = Mathf.MoveTowardsAngle(yaw, platformYaw, 200f * Time.deltaTime);
        facingBow = Mathf.Abs(Mathf.DeltaAngle(yaw, platformYaw)) > 0.5f;
    }

    void ClimbOver()
    {
        climbed = Mathf.Min(1f, climbed + Time.deltaTime / climbSeconds);
        float t = Mathf.SmoothStep(0f, 1f, climbed);
        Vector3 spot = Vector3.Lerp(climbFrom, hold, t) + Vector3.up * (climbArc * 4f * t * (1f - t));
        if (platform != null) localPosition = spot;
        else
        {
            transform.position = spot;
            Physics.SyncTransforms();
        }
        if (climbed < 1f) return;
        held = false;
        if (platform != null) RaftSound.Play("land", 0.5f);
        else RaftSound.Play("step_sand", 0.5f, 4);
    }

    void Look()
    {
        if (!Directed)
        {
            Vector2 turn = LookInput;
            yaw += turn.x;
            pitch = Mathf.Clamp(pitch - turn.y, -maxPitch, maxPitch);
        }
        transform.rotation = Quaternion.Euler(0f, yaw, 0f);
    }

    void Walk()
    {
        Vector2 input = MoveInput;
        Vector3 wanted = transform.rotation * new Vector3(input.x, 0f, input.y) * walkSpeed;
        walk = Vector3.MoveTowards(walk, wanted, acceleration * Time.deltaTime);

        const float HardLanding = 3f;
        if (body.isGrounded && fall < -HardLanding) RaftSound.Play("land", 0.9f);
        if (body.isGrounded)
            fall = jump.WasPressedThisFrame() && !Directed ? Mathf.Sqrt(2f * gravity * jumpHeight) : -1.5f;
        else
            fall -= gravity * Time.deltaTime;

        landed = false;
        landedOn = null;
        Vector3 before = transform.position;
        body.Move((walk + Vector3.up * fall) * Time.deltaTime);
        StepOnto(landed ? landedOn : platform);     // in the air, keep moving with the last one

        Vector3 feet = transform.position;
        float underWater = ocean.Height(feet.x, feet.z) - feet.y;
        if (landed) Tread(feet - before, underWater);
        if (underWater > overboardDepth) ClimbBackIn();
    }

    void Tread(Vector3 way, float underWater)
    {
        strode += new Vector2(way.x, way.z).magnitude;
        if (strode < stride) return;
        strode = 0f;
        if (underWater > 0.02f) RaftSound.Play("step_water", 0.3f, 4);
        else if (platform != null) RaftSound.Play("step_wood", 0.7f, 4);
        else RaftSound.Play("step_sand", 0.4f, 4);
    }

    void ClimbBackIn()
    {
        RaftSound.Play("overboard", 0.8f);
        walk = Vector3.zero;
        fall = 0f;
        platform = boat;
        platformYaw = boat.eulerAngles.y;
        localPosition = aboard + Vector3.up * 0.1f;
        RidePlatform();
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
