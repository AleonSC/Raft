using UnityEngine;

/// <summary>
/// The shaft under the chest and the ladder in it. Looking in is free; going down is up to the player.
/// It comes out in another world. Halfway, lost in the dark, the shaft and the player are taken there and
/// turned upside down together, which nobody can see: from there on, down the ladder is up to a hole in
/// the ground. The player comes out of it feet first, with the ground overhead and the sky below, and
/// hangs there until they let go.
/// </summary>
[DefaultExecutionOrder(-50)]        // before the player moves, so that both turn over in the same frame
public class Chute : Interactable
{
    [Tooltip("One length of the shaft, with its ladder and lamp. Copied all the way down.")]
    [SerializeField] Transform piece;
    [Tooltip("Stops the view where the pieces end, lost in the dark.")]
    [SerializeField] Transform end;
    [Tooltip("The part between the chest and the first piece. There is no chest at the other end.")]
    [SerializeField] GameObject top;
    [Tooltip("What is at the two ends. Leave empty to come out where one went in.")]
    [SerializeField] Worlds worlds;
    [SerializeField] float pieceLength = 3.6f;
    [Tooltip("How far below the chest the first piece starts.")]
    [SerializeField] float firstPiece = 0.34f;
    [Tooltip("The flame, measured from the middle of the top of its piece.")]
    [SerializeField] Vector3 lamp = new Vector3(-0.46f, -0.9f, -0.22f);
    [Tooltip("How many pieces to show.")]
    [SerializeField] int sight = 41;

    [Header("Climbing")]
    [SerializeField] float climbSpeed = 1.6f;
    [Tooltip("How many pieces to climb down before down becomes up. It is as far again to the other end.")]
    [SerializeField] int piecesToMiddle = 10;

    // The player's eyes, measured from the middle of the chest's bottom edge; the ladder is on the +z side.
    const float Rim = 0.36f;                    // height of the opening of the chest
    const float Middle = -0.22f;                // of the shaft, which is wider than the chest
    const float Narrow = -0.06f;                // where to keep to while passing the chest
    const float GetOn = -0.9f, GetOff = -0.35f;
    const float RungSpacing = 0.3f;
    const float WaterHole = 0.7f;               // no sea in here, although this is below sea level
    const float HelpSeconds = 10f;
    static readonly Vector3 OverTheEdge = new Vector3(0f, 0.95f, Narrow);
    static readonly Vector3 HangingOut = new Vector3(0f, 1.05f, Narrow);
    static readonly Quaternion Over = Quaternion.Euler(0f, 0f, 180f);

    enum State { Away, LookingIn, Climbing, Leaving, Hanging, Falling }

    static readonly int TopId = Shader.PropertyToID("_ChuteTop");
    static readonly int LampId = Shader.PropertyToID("_ChuteLamp");
    static readonly int LampsId = Shader.PropertyToID("_ChuteLamps");
    static readonly int HoleId = Shader.PropertyToID("_OceanHole");

    struct Gaze
    {
        public Vector3 eyes;
        public float yaw, pitch;
    }

    Transform[] pieces;
    PlayerInteraction player;
    State state, next;
    Gaze from, to;
    readonly Gaze[] outside = new Gaze[2];      // where the player stands when they are out: at this end, at the far end
    Vector3 eyes;
    float progress = 1f, seconds;
    float climbingSince;
    int rungHeard;
    bool keysReleased;
    bool turnedOver;            // the player hangs upside down in the world, and does not know it yet
    bool beyond;                // at the far end

    bool Moving => progress < 1f;

    /// <summary>How deep the shaft turns over: in the middle of a piece, so that it fits itself again.</summary>
    float HalfwayDown => firstPiece + (piecesToMiddle + 0.5f) * pieceLength;

    public override string Hint
    {
        get
        {
            if (Moving) return null;
            return state switch
            {
                State.LookingIn => "[E]  Climb down      [S]  Step back",
                State.Hanging => "[E]  Let go      [W]  Climb back up",
                State.Climbing when Time.time - climbingSince < HelpSeconds => "W  up      S  down",
                _ => null,
            };
        }
    }

    void Awake()
    {
        pieces = new Transform[Mathf.Max(sight, 2 * piecesToMiddle + 1)];
        pieces[0] = piece;
        for (int i = 1; i < pieces.Length; i++)
            pieces[i] = Instantiate(piece, transform);
        end.localPosition = TopOf(pieces.Length) + Middle * Vector3.forward;
    }

    void OnEnable()
    {
        PlacePieces();
        Light(0f);
    }

    void OnDisable() => Shader.SetGlobalVector(HoleId, Vector4.zero);

    /// <summary>The player leans over the edge, sees how far down it goes, and has to choose.</summary>
    public void LookInside(PlayerInteraction visitor)
    {
        player = visitor;
        player.Busy = this;
        FirstPersonController body = player.Controller;
        eyes = transform.InverseTransformPoint(body.Eyes);
        outside[beyond ? 1 : 0] = new Gaze { eyes = eyes, yaw = body.Yaw, pitch = Mathf.Clamp(body.Pitch, 10f, 45f) };
        MoveTo(State.LookingIn, OverTheEdge, transform.eulerAngles.y, 84f, 1.8f);
        body.Hold(transform, eyes);
        RaftSound.Play("exhale", 0.6f);
    }

    public override void Use(PlayerInteraction visitor)
    {
        if (Moving) return;
        if (state == State.LookingIn) GetOnLadder(25f);
        else if (state == State.Hanging) FallOffTheWorld();
    }

    void Update()
    {
        if (player != null) Carry();
        Light(player != null ? -eyes.y : 0f);
    }

    void Carry()
    {
        if (Moving) Glide();
        else if (state == State.LookingIn || state == State.Hanging) Choose();
        else if (state == State.Climbing) Climb();
        else
        {
            LetGo();
            return;
        }
        player.Controller.Hold(transform, eyes);
    }

    // ---------------------------------------------------------------- being moved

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

    void GetOnLadder(float pitch) =>
        MoveTo(State.Climbing, new Vector3(0f, GetOn, Lane(GetOn)), transform.eulerAngles.y, pitch, 2.2f);

    void Glide()
    {
        progress = Mathf.Min(1f, progress + Time.deltaTime / seconds);
        float t = Mathf.SmoothStep(0f, 1f, progress);
        eyes = Vector3.Lerp(from.eyes, to.eyes, t);
        if (next == State.Climbing || state == State.Climbing) eyes.z = Lane(eyes.y);
        float yaw = Mathf.LerpAngle(from.yaw, to.yaw, t);
        player.Controller.Direct(yaw, Mathf.Lerp(from.pitch, to.pitch, t));
        if (next == State.Falling) Tumble(yaw);
        if (!Moving) Arrive();
    }

    void Arrive()
    {
        state = next;
        if (state == State.Leaving)
        {
            StepBack();
            return;
        }
        player.Controller.Directed = false;
        keysReleased = false;
        climbingSince = Time.time;
    }

    void StepBack()
    {
        Gaze there = outside[beyond ? 1 : 0];
        MoveTo(State.Away, there.eyes, there.yaw, there.pitch, 1.3f);
    }

    void LetGo()
    {
        PlayerInteraction visitor = player;
        if (state == State.Falling) RaftSound.Play("land", 1f);
        state = State.Away;
        player = null;
        visitor.Controller.Stand();
        visitor.Busy = null;
        if (beyond && worlds != null) worlds.Arrive(visitor);
    }

    // ---------------------------------------------------------------- on the ladder

    void Choose()
    {
        // The key may still be down from getting here.
        float back = player.Controller.MoveInput.y * (state == State.LookingIn ? -1f : 1f);
        if (back < 0.2f) keysReleased = true;
        if (!keysReleased || back < 0.5f) return;
        if (state == State.Hanging) GetOnLadder(0f);
        else StepBack();
    }

    void Climb()
    {
        // Hand over hand: each rung is a small pull and a small sway.
        float aboveMiddle = eyes.y + HalfwayDown;
        float rung = aboveMiddle / RungSpacing * Mathf.PI;
        float pull = 1f + 0.35f * Mathf.Sin(2f * rung);
        float climb = player.Controller.MoveInput.y * climbSpeed * pull * Time.deltaTime;
        if (turnedOver) climb = -climb;
        if (aboveMiddle < 1e-4f && climb < 0f)
        {
            TurnOver();
            climb = -climb;
        }
        aboveMiddle = Mathf.Max(0f, aboveMiddle + climb);       // stops there for a frame, then turns over

        // Every other rung is heard, the deeper the lower. The middle lies between two of them, so that
        // nobody can hear the shaft turn over.
        int rungReached = Mathf.FloorToInt(0.5f * aboveMiddle / RungSpacing + 0.5f);
        if (rungReached != rungHeard) RaftSound.Play("rung", 0.7f, 4, Mathf.Lerp(0.7f, 1f, aboveMiddle / HalfwayDown));
        rungHeard = rungReached;

        eyes.y = aboveMiddle - HalfwayDown;
        eyes.x = 0.012f * Mathf.Sin(aboveMiddle / RungSpacing * Mathf.PI) * Mathf.Clamp01(GetOn - eyes.y);
        eyes.z = Lane(eyes.y);
        if (eyes.y < GetOff) return;
        if (turnedOver) MoveTo(State.Hanging, HangingOut, transform.eulerAngles.y + 180f, 6f, 3f);
        else MoveTo(State.Leaving, OverTheEdge, transform.eulerAngles.y, 20f, 1.2f);
    }

    /// <summary>Close to the ladder where the chest is narrow, in the middle of the shaft below that.</summary>
    static float Lane(float height) =>
        Mathf.Lerp(Middle, Narrow, Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-1f, -0.45f, height)));

    // ---------------------------------------------------------------- upside down

    /// <summary>
    /// Takes the shaft and the player in it to the other world, and turns them half round, about the line
    /// through the middle that the player faces along. Everything stays where it was before their eyes,
    /// only the way out is now below.
    /// </summary>
    void TurnOver()
    {
        turnedOver = !turnedOver;
        beyond = !beyond;
        if (worlds != null)
        {
            worlds.Swap(transform, beyond);
            top.SetActive(!beyond);
            if (beyond) outside[1].eyes = transform.InverseTransformPoint(worlds.Landing);
        }
        else outside[1] = outside[0];
        player.Controller.Turned = turnedOver ? Quaternion.AngleAxis(180f, transform.forward) : Quaternion.identity;
        PlacePieces();
    }

    void FallOffTheWorld()
    {
        // From here on the gaze is measured in the world, with the player hanging the wrong way up in it.
        FirstPersonController body = player.Controller;
        body.Direct(2f * transform.eulerAngles.y - body.Yaw, body.Pitch);
        MoveTo(State.Falling, outside[beyond ? 1 : 0].eyes, transform.eulerAngles.y + 180f, -4f, 3.4f);
        Tumble(body.Yaw);
        RaftSound.Play("fall", 0.7f);
    }

    /// <summary>The player drops towards the sky, but the world turns the right way up before they get there.</summary>
    void Tumble(float yaw)
    {
        eyes.y += 0.8f * Mathf.Sin(progress * Mathf.PI);
        float angle = 180f * (1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.12f, 0.92f, progress)));
        player.Controller.Turned = Quaternion.AngleAxis(angle, Quaternion.Euler(0f, yaw, 0f) * Vector3.forward);
        if (!turnedOver || progress < 0.5f) return;

        // Nobody is looking at the chest now, so the shaft can go back to how it was.
        turnedOver = false;
        PlacePieces();
    }

    // ---------------------------------------------------------------- the shaft

    Vector3 TopOf(int index) => (firstPiece + index * pieceLength) * Vector3.down;

    void PlacePieces()
    {
        for (int i = 0; i < pieces.Length; i++)
            pieces[i].SetLocalPositionAndRotation(TopOf(turnedOver ? i + 1 : i), turnedOver ? Over : Quaternion.identity);
    }

    /// <summary>
    /// The further down, the less there is to see: first the light outside dies, then the lamps that are
    /// far away. In the middle neither end of the shaft can be made out.
    /// </summary>
    void Light(float depth)
    {
        depth = Mathf.Clamp01(depth / HalfwayDown);
        bool chest = worlds == null || !beyond;
        Vector3 opening = transform.TransformPoint(new Vector3(0f, chest ? Rim : 0f, 0f));
        Vector3 middle = transform.TransformPoint(new Vector3(0f, 0f, Middle));
        Shader.SetGlobalVector(TopId, new Vector4(opening.x, opening.y, opening.z, Mathf.Lerp(pieces.Length, piecesToMiddle, depth) * pieceLength));
        RaftSound.Shaft(opening, player != null, depth, beyond);
        Shader.SetGlobalVector(HoleId, chest ? new Vector4(middle.x, middle.z, WaterHole, 0f) : Vector4.zero);

        // Lamps keep their numbers when the shaft turns over, so that none of them skips a flicker.
        int last = pieces.Length - 1, first = 0;
        Vector3 flame = TopOf(0) + lamp;
        if (turnedOver)
        {
            last = 2 * piecesToMiddle;
            first = last - pieces.Length + 1;
            flame = TopOf(last + 1) + Over * lamp;
        }
        flame = transform.TransformPoint(flame);
        Shader.SetGlobalVector(LampId, new Vector4(flame.x, flame.y, flame.z, turnedOver ? -pieceLength : pieceLength));
        Shader.SetGlobalVector(LampsId, new Vector4(first, last, 0f, 0f));

        if (worlds != null && player != null)
            worlds.Show(beyond, 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.25f, 0.75f, depth)));
    }
}
