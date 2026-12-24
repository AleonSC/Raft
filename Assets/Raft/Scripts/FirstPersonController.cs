using UnityEngine;
using UnityEngine.InputSystem;

/// <summary>
/// Simple first-person controller that is carried along by a moving raft.
/// WASD / left stick to walk, mouse / right stick to look, Space / A to jump,
/// Esc to free the mouse. Fall overboard and you are put back on deck.
/// </summary>
[RequireComponent(typeof(CharacterController))]
public class FirstPersonController : MonoBehaviour
{
    [SerializeField] Transform view;
    [SerializeField] Transform raft;

    [Header("Movement")]
    [SerializeField] float walkSpeed = 2.4f;
    [SerializeField] float acceleration = 14f;
    [SerializeField] float jumpHeight = 0.6f;
    [SerializeField] float gravity = 14f;

    [Header("Looking")]
    [SerializeField] float mouseSensitivity = 0.09f;
    [SerializeField] float stickSpeed = 150f;
    [SerializeField, Range(0f, 90f)] float maxPitch = 85f;
    [Tooltip("How much of the raft's rocking the camera feels. Lower it if you get seasick.")]
    [SerializeField, Range(0f, 1f)] float rocking = 0.4f;

    [Header("Overboard")]
    [Tooltip("How far below the deck you can fall before being put back.")]
    [SerializeField] float overboardDepth = 1.1f;

    CharacterController body;
    InputAction move, look, lookStick, jump;
    Vector3 raftPosition;       // where the player stands, in the raft's own space
    Vector3 deckSpawn;
    float raftYaw, yaw, pitch;
    Vector3 walk;
    float fall;

    void Awake()
    {
        body = GetComponent<CharacterController>();

        // Done here rather than in Start: by then the raft has already moved onto the waves.
        raftPosition = deckSpawn = raft.InverseTransformPoint(transform.position);
        raftYaw = raft.eulerAngles.y;
        yaw = transform.eulerAngles.y;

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

    void Update()
    {
        UpdateCursor();
        RideRaft();
        Look();
        Walk();
        view.rotation = Rocking() * Quaternion.Euler(pitch, yaw, 0f);
    }

    void RideRaft()
    {
        // The raft has already moved this frame; stay on the same plank.
        transform.position = raft.TransformPoint(raftPosition);
        yaw += Mathf.DeltaAngle(raftYaw, raft.eulerAngles.y);
        raftYaw = raft.eulerAngles.y;
        Physics.SyncTransforms();
    }

    void Look()
    {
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
        Vector2 input = Vector2.ClampMagnitude(move.ReadValue<Vector2>(), 1f);
        Vector3 wanted = transform.rotation * new Vector3(input.x, 0f, input.y) * walkSpeed;
        walk = Vector3.MoveTowards(walk, wanted, acceleration * Time.deltaTime);

        if (body.isGrounded)
            fall = jump.WasPressedThisFrame() ? Mathf.Sqrt(2f * gravity * jumpHeight) : -1.5f;
        else
            fall -= gravity * Time.deltaTime;

        body.Move((walk + Vector3.up * fall) * Time.deltaTime);
        raftPosition = raft.InverseTransformPoint(transform.position);

        if (raftPosition.y < deckSpawn.y - overboardDepth)
        {
            raftPosition = deckSpawn + Vector3.up * 0.1f;
            walk = Vector3.zero;
            fall = 0f;
            RideRaft();
        }
    }

    Quaternion Rocking() =>
        Quaternion.Slerp(Quaternion.identity, Quaternion.FromToRotation(Vector3.up, raft.up), rocking);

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
