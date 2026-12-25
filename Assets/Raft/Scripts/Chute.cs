using UnityEngine;

/// <summary>
/// The shaft under the chest and the ladder in it. Looking in is free; going down is up to the player.
/// It has no bottom: the pieces it is made of stay around the player, so there is always more of it
/// below, and as much above as has been climbed.
/// </summary>
public class Chute : Interactable
{
    [Tooltip("One length of the shaft, with its ladder and lamp. Copied above and below the player.")]
    [SerializeField] Transform piece;
    [Tooltip("Stops the view where the pieces end, lost in the dark.")]
    [SerializeField] Transform end;
    [SerializeField] float pieceLength = 3.6f;
    [Tooltip("How far below the chest the first piece starts.")]
    [SerializeField] float firstPiece = 0.34f;
    [Tooltip("The flame, measured from the middle of the top of its piece.")]
    [SerializeField] Vector3 lamp = new Vector3(-0.46f, -0.9f, -0.22f);
    [Tooltip("How many pieces to show in each direction.")]
    [SerializeField] int sight = 40;

    [Header("Climbing")]
    [SerializeField] float climbSpeed = 1.6f;

    // The player's eyes, measured from the middle of the chest's bottom edge; the ladder is on the +z side.
    const float Rim = 0.36f;                    // height of the opening
    const float Middle = -0.22f;                // of the shaft, which is wider than the chest
    const float Narrow = -0.06f;                // where to keep to while passing the chest
    const float GetOn = -0.9f, GetOff = -0.35f;
    const float RungSpacing = 0.3f;
    const float WaterHole = 0.7f;               // no sea in here, although this is below sea level
    const float HelpSeconds = 10f;
    static readonly Vector3 OverTheEdge = new Vector3(0f, 0.95f, Narrow);

    enum State { Away, LookingIn, Climbing, Leaving }

    static readonly int TopId = Shader.PropertyToID("_ChuteTop");
    static readonly int LampId = Shader.PropertyToID("_ChuteLamp");
    static readonly int HoleId = Shader.PropertyToID("_OceanHole");

    struct Gaze
    {
        public Vector3 eyes;
        public float yaw, pitch;
    }

    Transform[] pieces;
    Transform upperEnd;
    int shownAround = -1;
    PlayerInteraction player;
    State state, next;
    Gaze from, to, outside;
    Vector3 eyes;
    float progress = 1f, seconds;
    float climbingSince;
    bool keysReleased;

    bool Moving => progress < 1f;

    public override string Hint
    {
        get
        {
            if (Moving) return null;
            if (state == State.LookingIn) return "[E]  Climb down      [S]  Step back";
            return state == State.Climbing && Time.time - climbingSince < HelpSeconds ? "W  up      S  down" : null;
        }
    }

    void Awake()
    {
        pieces = new Transform[2 * sight + 1];
        pieces[0] = piece;
        for (int i = 1; i < pieces.Length; i++)
            pieces[i] = Instantiate(piece, transform);
        upperEnd = Instantiate(end, transform);
        StayAround(0f);
    }

    void OnEnable()
    {
        Vector3 top = transform.TransformPoint(new Vector3(0f, Rim, 0f));
        Vector3 flame = transform.TransformPoint(lamp + firstPiece * Vector3.down);
        Vector3 middle = transform.TransformPoint(new Vector3(0f, 0f, Middle));
        Shader.SetGlobalVector(TopId, new Vector4(top.x, top.y, top.z, sight * pieceLength));
        Shader.SetGlobalVector(LampId, new Vector4(flame.x, flame.y, flame.z, pieceLength));
        Shader.SetGlobalVector(HoleId, new Vector4(middle.x, middle.z, WaterHole, 0f));
    }

    void OnDisable() => Shader.SetGlobalVector(HoleId, new Vector4(0f, 0f, 0f, 0f));

    /// <summary>The player leans over the edge, sees how far down it goes, and has to choose.</summary>
    public void LookInside(PlayerInteraction visitor)
    {
        player = visitor;
        player.Busy = this;
        FirstPersonController body = player.Controller;
        eyes = transform.InverseTransformPoint(body.Eyes);
        outside = new Gaze { eyes = eyes, yaw = body.Yaw, pitch = Mathf.Clamp(body.Pitch, 10f, 45f) };
        MoveTo(State.LookingIn, OverTheEdge, transform.eulerAngles.y, 84f, 1.8f);
    }

    public override void Use(PlayerInteraction visitor)
    {
        if (state != State.LookingIn || Moving) return;
        var ladder = new Vector3(0f, GetOn, Lane(GetOn));
        MoveTo(State.Climbing, ladder, transform.eulerAngles.y, 25f, 2.2f);
    }

    void Update()
    {
        if (player == null) return;

        if (Moving) Glide();
        else if (state == State.LookingIn) Choose();
        else if (state == State.Climbing) Climb();
        else
        {
            LetGo();
            return;
        }
        player.Controller.Hold(transform, eyes);
        StayAround(-eyes.y);
    }

    void MoveTo(State then, Vector3 spot, float yaw, float pitch, float time)
    {
        FirstPersonController body = player.Controller;
        body.Directed = true;
        from = new Gaze { eyes = eyes, yaw = body.Yaw, pitch = body.Pitch };
        to = new Gaze { eyes = spot, yaw = yaw, pitch = pitch };
        next = then;
        seconds = time;
        progress = 0f;
    }

    void Glide()
    {
        progress = Mathf.Min(1f, progress + Time.deltaTime / seconds);
        float t = Mathf.SmoothStep(0f, 1f, progress);
        eyes = Vector3.Lerp(from.eyes, to.eyes, t);
        if (next == State.Climbing || state == State.Climbing) eyes.z = Lane(eyes.y);
        player.Controller.Direct(Mathf.LerpAngle(from.yaw, to.yaw, t), Mathf.Lerp(from.pitch, to.pitch, t));
        if (!Moving) Arrive();
    }

    void Arrive()
    {
        state = next;
        if (state == State.Leaving)
        {
            MoveTo(State.Away, outside.eyes, outside.yaw, outside.pitch, 1.3f);
            return;
        }
        player.Controller.Directed = false;
        keysReleased = false;
        climbingSince = Time.time;
    }

    void LetGo()
    {
        player.Controller.Stand();
        player.Busy = null;
        player = null;
    }

    void Choose()
    {
        // The key may still be down from walking up to the chest.
        float back = -player.Controller.MoveInput.y;
        if (back < 0.2f) keysReleased = true;
        if (keysReleased && back > 0.5f)
            MoveTo(State.Away, outside.eyes, outside.yaw, outside.pitch, 1.3f);
    }

    void Climb()
    {
        // Hand over hand: each rung is a small pull and a small sway.
        float rung = eyes.y / RungSpacing * Mathf.PI;
        float pull = 1f + 0.35f * Mathf.Sin(2f * rung);
        eyes.y += player.Controller.MoveInput.y * climbSpeed * pull * Time.deltaTime;
        eyes.x = 0.012f * Mathf.Sin(rung) * Mathf.Clamp01(GetOn - eyes.y);
        eyes.z = Lane(eyes.y);
        if (eyes.y > GetOff)
            MoveTo(State.Leaving, OverTheEdge, transform.eulerAngles.y, 20f, 1.2f);
    }

    /// <summary>Close to the ladder where the chest is narrow, in the middle of the shaft below that.</summary>
    static float Lane(float height) =>
        Mathf.Lerp(Middle, Narrow, Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-1f, -0.45f, height)));

    void StayAround(float depth)
    {
        int middle = Mathf.Max(0, Mathf.FloorToInt((depth - firstPiece) / pieceLength));
        if (middle == shownAround) return;
        shownAround = middle;
        for (int i = 0; i < pieces.Length; i++)
        {
            int k = middle + i - sight;
            pieces[i].gameObject.SetActive(k >= 0);
            pieces[i].localPosition = PieceAt(k);
        }
        end.localPosition = PieceAt(middle + sight + 1) + Middle * Vector3.forward;
        upperEnd.localPosition = PieceAt(middle - sight) + Middle * Vector3.forward;
        upperEnd.gameObject.SetActive(middle > sight);
    }

    Vector3 PieceAt(int index) => (firstPiece + index * pieceLength) * Vector3.down;
}
