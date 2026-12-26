using System;
using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// The rules of the Watcher's field, and nothing about how it looks or sounds: light ten lamps, open the
/// door, get out. After the first lamp the Scours come, at the fifth the eye opens. Call
/// <see cref="Advance"/> every frame, then read <see cref="News"/>.
/// Spots are Vector2 (x east, y north), angles are in radians and turn right, 0 is north.
/// </summary>
public class WatcherGame
{
    // Tune the game here.
    public const int LampCount = 10;
    public const int EyeOpensAt = 5;                // lamps lit
    public const float EyeHeight = 1.7f;
    public const float Walk = 3.6f, Sprint = 6.6f;  // metres per second
    const float SprintSeconds = 6f;
    const float LightSeconds = 1.6f;                // holding E to light a lamp
    const float LampReach = 3f;

    const float BatterySeconds = 75f;               // of light on a full battery
    const float RechargeSeconds = 210f;             // while switched off
    const float RechargeByLampSeconds = 14f;
    const float LampSafe = 6f;                      // Scours do not step this close to a lit lamp

    public const int MostScours = 6;
    static readonly int[] ScoursByLamps = { 0, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6 };
    static readonly Vector2 ScourAppears = new Vector2(52f, 78f);   // metres from the player
    const float ScourLost = 115f;                   // farther away than this it appears again, closer
    const float ScourCatches = 1.6f;
    const float BurnRange = 9f;                     // how close you must be for the flashlight to work on one
    const float BurnAngle = 13f * Mathf.Deg2Rad;
    const float BurnSeconds = 0.8f;
    const bool CaughtCostsLamp = true;              // the last one lit goes out

    /// <summary>Where the giant hangs. WatcherCore.hlsl and Blender/build_watcher.py know this too.</summary>
    public const float GiantBearing = -24f * Mathf.Deg2Rad;
    public const float GiantHangs = 62f;            // metres up
    public const float GiantStarts = 500f, GiantStops = 180f;       // it never gets closer than this
    static readonly float[] GiantByLamps = { 390f, 345f, 300f, 258f, 220f, 188f };      // from the fifth on
    const float GiantStepSeconds = 3.1f;

    const float SceneSeconds = 27f;                 // the eye opens and the giant comes down
    const float PlayerRadius = 0.32f;

    static readonly Vector3[] ShutDoor =
    {
        new Vector3(-0.6f, 0f, 0.22f), new Vector3(-0.3f, 0f, 0.22f), new Vector3(0f, 0f, 0.22f),
        new Vector3(0.3f, 0f, 0.22f), new Vector3(0.6f, 0f, 0.22f),
    };

    public enum Stage { Field, EyeOpens, Caught, Void, Escaped }

    public enum What
    {
        Step, Winded, LightOn, LightOff, LightDead, LampLit, FirstLamp, LampOut, DoorOpens, BackAtDoor,
        ScourAppears, ScourWarps, ScourClicks, ScourBurns, ScourGone, ScourCatches,
        SceneBegins, EyeOpens, ChainStrains, ChainSnaps, GiantLands, GiantSteps, SceneEnds,
        EnterVoid, HalfwayDown, Escaped,
    }

    /// <summary>Something that just happened. Amount is how loud, how high or how close, if it matters.</summary>
    public struct Event
    {
        public What what;
        public int index;
        public Vector2 where;
        public float amount;
    }

    /// <summary>What the player asks for this frame.</summary>
    public struct Input
    {
        public Vector2 move;            // x right, y ahead, at most 1 long
        public Vector2 turn;            // radians, x right, y up
        public bool sprint, use, light;
    }

    public class Lamp
    {
        public Vector2 spot;
        public bool lit;
        public float progress;          // of being lit
    }

    public class Scour
    {
        public Vector2 spot;
        public bool active;
        public float burnt;             // 1 = gone
        public int pose;
        public float sinceWarp = 9f;
        internal float voice = 1f;
        internal float untilAppears = float.PositiveInfinity, untilWarp, untilClick;
    }

    struct Answer
    {
        public float seconds;
        public int scour;
    }

    public readonly List<Event> News = new List<Event>();
    public readonly Lamp[] Lamps = new Lamp[LampCount];
    public readonly Scour[] Scours = new Scour[MostScours];

    /// <summary>
    /// Where the player is. This is not wrapped: the world is moved around them instead, so that nothing
    /// shows when they cross the edge.
    /// </summary>
    public Vector2 Spot { get; private set; }
    public Vector2 Velocity { get; private set; }
    public float Yaw { get; private set; }
    public float Pitch { get; private set; }        // up is positive

    public Stage Now { get; private set; }
    public float StageSeconds { get; private set; }
    public float Seconds { get; private set; }      // played
    public int TimesCaught { get; private set; }
    public int Killer { get; private set; }

    public float Stamina { get; private set; } = 1f;
    public bool Winded { get; private set; }
    public float Battery { get; private set; } = 1f;
    public bool Light { get; private set; }
    public float Danger { get; private set; }       // 0 to 1, how close the nearest Scour is
    public float Shake { get; private set; }

    public int Lit => order.Count;
    public int MostLit { get; private set; }
    public Lamp InReach { get; private set; }
    public bool DoorOpen { get; private set; }

    public bool SceneSeen { get; private set; }     // or begun
    public float EyeOpen { get; private set; }
    public GiantState Giant { get; private set; }
    public float GiantSeconds { get; private set; } // in that state
    public float GiantDistance { get; private set; } = GiantStarts;
    public float GiantHeight { get; private set; } = GiantHangs;
    public float GiantStride { get; private set; }  // one per two steps

    readonly WatcherSolids solids;
    readonly System.Random random;
    readonly List<Lamp> order = new List<Lamp>();   // as they were lit
    readonly List<Answer> answers = new List<Answer>();
    float stride, eyeGoal;
    float orbitAngle, orbitRadius;

    public WatcherGame(WatcherLayout layout, int seed)
    {
        solids = new WatcherSolids(layout.solids);
        random = new System.Random(seed);
        for (int i = 0; i < LampCount; i++) Lamps[i] = new Lamp { spot = layout.lamps[i] };
        for (int i = 0; i < MostScours; i++) Scours[i] = new Scour { voice = 0.82f + 0.09f * i };
    }

    public float GroundHeight =>
        Now == Stage.Void || Now == Stage.Escaped ? WatcherField.VoidGround(Spot.y) : WatcherField.Ground(Spot);

    public Vector2 Ahead => Towards(Yaw);

    /// <summary>The way from the player to a spot, over the edge if that is shorter.</summary>
    public Vector2 WayTo(Vector2 spot) => WatcherField.Wrap(spot - Spot);

    public static Vector2 Towards(float yaw) => new Vector2(Mathf.Sin(yaw), Mathf.Cos(yaw));

    /// <summary>The player steps into the field here, or back into it.</summary>
    public void Arrive(Vector2 spot, float yaw, float pitch)
    {
        Spot = spot;
        Yaw = yaw;
        Pitch = pitch;
        Velocity = Vector2.zero;
    }

    /// <summary>The player is out of reach for now. Whoever was after them loses the trail.</summary>
    public void Leave()
    {
        Light = false;
        InReach = null;
        Danger = Shake = 0f;
        foreach (Lamp lamp in Lamps) lamp.progress = 0f;
        SendScoursAway(9f, 17f);
    }

    public void Advance(float dt, Input input)
    {
        StageSeconds += dt;
        Shake = Mathf.Max(0f, Shake - dt * 0.9f * (0.4f + Shake));
        if (Now <= Stage.Caught)
        {
            Seconds += dt;
            MoveGiant(dt);
        }
        switch (Now)
        {
            case Stage.Field: Play(dt, input); break;
            case Stage.EyeOpens: Watch(dt); break;
            case Stage.Caught:
                Pitch *= Mathf.Exp(-13f * dt);      // look it in the face
                if (StageSeconds >= 4.2f) WakeAtDoor();
                break;
            case Stage.Void: WalkOut(dt, input); break;
            case Stage.Escaped: DriftIn(dt); break;
        }
    }

    void Enter(Stage stage)
    {
        Now = stage;
        StageSeconds = 0f;
    }

    void Tell(What what, int index = 0, Vector2 where = default, float amount = 0f) =>
        News.Add(new Event { what = what, index = index, where = where, amount = amount });

    float Between(float a, float b) => a + (b - a) * (float)random.NextDouble();

    float Around(float middle, float spread)
    {
        double radius = Math.Sqrt(-2.0 * Math.Log(1.0 - random.NextDouble()));
        return middle + spread * (float)(radius * Math.Cos(2.0 * Math.PI * random.NextDouble()));
    }

    static float Turn(float from, float to) => Mathf.DeltaAngle(from * Mathf.Rad2Deg, to * Mathf.Rad2Deg) * Mathf.Deg2Rad;

    // ---------------------------------------------------------------- the player

    void Look(Input input)
    {
        Yaw = Mathf.Repeat(Yaw + input.turn.x, 2f * Mathf.PI);
        Pitch = Mathf.Clamp(Pitch + input.turn.y, -1.45f, 1.45f);
    }

    Vector2 Step(float dt, Input input, float pace = 1f)
    {
        Vector2 ahead = Ahead;
        Vector2 wanted = Vector2.ClampMagnitude(ahead * input.move.y + new Vector2(ahead.y, -ahead.x) * input.move.x, 1f);
        bool running = input.sprint && input.move.y > 0.1f && !Winded;
        if (running)
        {
            Stamina -= dt / SprintSeconds;
            if (Stamina <= 0f)
            {
                Stamina = 0f;
                Winded = true;
                Tell(What.Winded);
            }
        }
        else
        {
            Stamina = Mathf.Min(1f, Stamina + dt / 7f);
            if (Stamina > 0.35f) Winded = false;
        }
        Velocity += (wanted * ((running ? Sprint : Walk) * pace) - Velocity) * WatcherField.Ease(11f, dt);

        stride += Velocity.magnitude * dt;
        float length = running ? 2.3f : 1.75f;
        if (stride > length)
        {
            stride -= length;
            Tell(What.Step, running ? 1 : 0);
        }
        return Spot + Velocity * dt;
    }

    void Play(float dt, Input input)
    {
        Look(input);
        float before = WatcherField.Wrap(Spot.y);
        Spot = solids.Push(Step(dt, input), PlayerRadius, DoorOpen ? null : ShutDoor);
        if (DoorOpen)
        {
            Vector2 way = WatcherField.Wrap(Spot);
            bool through = before * way.y < 0f && Mathf.Abs(way.y) < 2f;
            if (Mathf.Abs(way.x) < 0.72f && (through || Mathf.Abs(way.y) < 0.25f))
            {
                StepThrough();
                return;
            }
        }
        UseFlashlight(dt, input);
        TendLamps(dt, input);
        if (Now == Stage.Field) MoveScours(dt);
    }

    void UseFlashlight(float dt, Input input)
    {
        if (input.light)
        {
            bool works = Light || Battery > 0.04f;
            if (works) Light = !Light;
            Tell(!works ? What.LightDead : Light ? What.LightOn : What.LightOff);
        }
        if (Light)
        {
            Battery -= dt / BatterySeconds;
            if (Battery <= 0f)
            {
                Light = false;
                Tell(What.LightDead);
            }
        }
        else Battery += dt / RechargeSeconds;
        if (ByLitLamp(Spot, LampSafe + 1f)) Battery += dt / RechargeByLampSeconds;
        Battery = Mathf.Clamp01(Battery);
    }

    bool ByLitLamp(Vector2 spot, float radius = LampSafe)
    {
        foreach (Lamp lamp in Lamps)
            if (lamp.lit && WatcherField.Distance(spot, lamp.spot) < radius) return true;
        return false;
    }

    void TendLamps(float dt, Input input)
    {
        InReach = null;
        for (int i = 0; i < LampCount; i++)
        {
            Lamp lamp = Lamps[i];
            if (lamp.lit) continue;
            Vector2 way = WayTo(lamp.spot);
            float distance = way.magnitude;
            bool near = distance < LampReach && (distance < 1.2f || Vector2.Dot(way, Ahead) / distance > 0.45f);
            if (near) InReach = lamp;
            if (near && input.use)
            {
                lamp.progress += dt / LightSeconds;
                if (lamp.progress >= 1f) LightUp(i);
            }
            else lamp.progress = Mathf.Max(0f, lamp.progress - dt * 2f);
        }
    }

    void LightUp(int index)
    {
        Lamp lamp = Lamps[index];
        lamp.lit = true;
        lamp.progress = 0f;
        InReach = null;
        order.Add(lamp);
        MostLit = Mathf.Max(MostLit, Lit);
        Tell(What.LampLit, index, lamp.spot);
        if (Lit == 1) Tell(What.FirstLamp);
        for (int i = 0; i < ScoursByLamps[MostLit]; i++)
            if (!Scours[i].active && float.IsInfinity(Scours[i].untilAppears)) Scours[i].untilAppears = Between(4f, 9f);
        if (Lit >= LampCount && !DoorOpen)
        {
            DoorOpen = true;
            Tell(What.DoorOpens);
        }
        if (Lit < EyeOpensAt || SceneSeen) return;
        SceneSeen = true;
        Light = false;
        Danger = 0f;
        SendScoursAway(2f, 6f);
        Enter(Stage.EyeOpens);
        Tell(What.SceneBegins);
    }

    void WakeAtDoor()
    {
        if (CaughtCostsLamp && Lit > 0 && !DoorOpen)
        {
            Lamp last = order[Lit - 1];
            order.RemoveAt(Lit - 1);
            last.lit = false;
            Tell(What.LampOut);
        }
        SendScoursAway(9f, 17f);
        Arrive(new Vector2(0f, -9f), 0f, 0.05f);
        Battery = Mathf.Max(Battery, 0.6f);
        Stamina = 1f;
        Winded = false;
        Danger = 0f;
        Enter(Stage.Field);
        Tell(What.BackAtDoor);
    }

    // ---------------------------------------------------------------- the Scours

    void SendAway(Scour scour, float soonest = 11f, float latest = 20f)
    {
        scour.active = false;
        scour.burnt = 0f;
        scour.untilAppears = Between(soonest, latest);
    }

    void SendScoursAway(float soonest, float latest)
    {
        foreach (Scour scour in Scours)
            if (scour.active) SendAway(scour, soonest, latest);
        answers.Clear();
    }

    /// <summary>Puts it at a distance, a little more often ahead of the player than behind.</summary>
    void Place(Scour scour)
    {
        Vector2 spot = Spot;
        for (int i = 0; i < 12; i++)
        {
            spot = Spot + Towards(Yaw + Around(0f, 1.5f)) * Between(ScourAppears.x, ScourAppears.y);
            if (!ByLitLamp(spot)) break;
        }
        scour.spot = solids.Push(spot, 0.5f);
        scour.active = true;
        scour.burnt = 0f;
        scour.pose = 0;
        scour.sinceWarp = 9f;
        scour.untilWarp = Between(3f, 5f);
        scour.untilClick = Between(0.5f, 2.5f);
    }

    void MoveScours(float dt)
    {
        float boldness = MostLit / (float)LampCount;
        float nearest = float.MaxValue;
        for (int i = 0; i < ScoursByLamps[MostLit]; i++)
        {
            Scour scour = Scours[i];
            if (!scour.active)
            {
                scour.untilAppears -= dt;
                if (scour.untilAppears > 0f) continue;
                Place(scour);
                Tell(What.ScourAppears, i, scour.spot);
                continue;
            }
            scour.sinceWarp += dt;
            float distance = WayTo(scour.spot).magnitude;
            nearest = Mathf.Min(nearest, distance);
            if (distance > ScourLost)
            {
                Place(scour);
                continue;
            }
            if (InBeam(scour, distance))
            {
                if (scour.burnt == 0f) Tell(What.ScourBurns, i, scour.spot);
                scour.burnt += dt / BurnSeconds;
                Battery = Mathf.Max(0f, Battery - dt * 0.05f);
                if (scour.burnt < 1f) continue;         // it cannot move while the light is on it
                Tell(What.ScourGone, i, scour.spot);
                SendAway(scour);
                continue;
            }
            scour.burnt = Mathf.Max(0f, scour.burnt - dt * 0.8f);
            Click(i, dt, boldness);
            Warp(i, dt, boldness, ref distance);
            if (distance >= ScourCatches || ByLitLamp(Spot)) continue;
            TimesCaught++;
            Killer = i;
            Light = false;
            InReach = null;
            Velocity = Vector2.zero;
            Enter(Stage.Caught);
            Tell(What.ScourCatches, i);
            return;
        }

        for (int i = answers.Count - 1; i >= 0; i--)
        {
            Answer answer = answers[i];
            answer.seconds -= dt;
            answers[i] = answer;
            if (answer.seconds > 0f) continue;
            answers.RemoveAt(i);
            Scour other = Scours[answer.scour];
            if (other.active) Tell(What.ScourClicks, answer.scour, other.spot, other.voice * 1.12f);
        }
        Danger += (Mathf.Clamp01(1f - (nearest - 3f) / 24f) - Danger) * WatcherField.Ease(3f, dt);
    }

    bool InBeam(Scour scour, float distance)
    {
        if (!Light || distance >= BurnRange || Mathf.Abs(Pitch) >= 0.7f) return false;
        float off = Mathf.Acos(Mathf.Clamp(Vector2.Dot(WayTo(scour.spot), Ahead) / Mathf.Max(distance, 1e-6f), -1f, 1f));
        return off < BurnAngle + 0.35f / Mathf.Max(distance, 0.6f);
    }

    /// <summary>They click to one another, and one of the others answers.</summary>
    void Click(int index, float dt, float boldness)
    {
        Scour scour = Scours[index];
        scour.untilClick -= dt;
        if (scour.untilClick > 0f) return;
        Tell(What.ScourClicks, index, scour.spot, scour.voice);
        scour.untilClick = Between(6f, 13f) * (1f - 0.35f * boldness);
        int start = random.Next(MostScours);
        for (int k = 0; k < MostScours; k++)
        {
            int other = (start + k) % MostScours;
            if (other == index || !Scours[other].active) continue;
            answers.Add(new Answer { seconds = Between(0.6f, 1.4f), scour = other });
            Scours[other].untilClick = Mathf.Max(Scours[other].untilClick, 3f);
            break;
        }
    }

    void Warp(int index, float dt, float boldness, ref float distance)
    {
        Scour scour = Scours[index];
        scour.untilWarp -= dt;
        if (scour.untilWarp > 0f) return;
        float step = Between(1.6f, 2.8f) + 1.9f * boldness;
        float pause = Between(2f, 3.4f) * (1f - 0.52f * boldness);
        if (distance < 11f)
        {
            step = Mathf.Min(step, 2.2f);
            pause = Mathf.Max(0.75f, pause * 0.62f);
        }
        step = Mathf.Min(step, Mathf.Max(0f, distance - 1.2f));
        scour.untilWarp = pause;

        Vector2 way = -WayTo(scour.spot);
        float yaw = Mathf.Atan2(way.x, way.y) + Around(0f, distance > 9f ? 0.22f : 0.05f);
        Vector2 spot = solids.Push(scour.spot + Towards(yaw) * step, 0.35f);
        if (ByLitLamp(spot)) return;
        scour.spot = spot;
        scour.sinceWarp = 0f;
        distance = WayTo(spot).magnitude;
        int pose = (scour.pose + random.Next(1, 4)) % 4;
        scour.pose = distance < 6f ? 3 : pose == 3 ? 1 : pose;      // lunging only when close
        Tell(What.ScourWarps, index, spot);
    }

    // ---------------------------------------------------------------- the eye and the giant

    void Watch(float dt)
    {
        float t = StageSeconds;
        Velocity = Vector2.zero;
        // Stagger round to the far side of the lamp, so that nothing stands between the player and it.
        if (t < 3.4f) StaggerRound(order[Lit - 1], t, dt);

        if (t < SceneSeconds - 1f)
        {
            float up = t < 11f ? 0.90f : t < 17.5f ? 0.42f : 0.36f;
            float k = WatcherField.Ease(1.5f * WatcherField.Smooth(t, 0.8f, 2.5f) + 0.01f, dt);
            Yaw += Turn(Yaw, GiantBearing) * k;
            Pitch += (up - Pitch) * k;
        }
        if (Passed(3.4f)) Tell(What.EyeOpens);
        if (t > 3.4f)
        {
            eyeGoal = t < 20f ? 1f : 0.62f;
            EyeOpen += (eyeGoal - EyeOpen) * WatcherField.Ease(0.35f + 0.9f * WatcherField.Smooth(t, 4.5f, 7f), dt);
            Shake = Mathf.Max(Shake, 0.10f * (1f - WatcherField.Smooth(t, 6f, 9f)));
        }
        if (Passed(10.6f))
        {
            Set(GiantState.Strains);
            Tell(What.ChainStrains);
        }
        if (Passed(13.4f))
        {
            Set(GiantState.Falls);
            Shake = 0.35f;
            Tell(What.ChainSnaps);
        }
        if (t < SceneSeconds) return;
        Yaw = Mathf.Repeat(Yaw, 2f * Mathf.PI);
        Enter(Stage.Field);
        Tell(What.SceneEnds);

        bool Passed(float mark) => t - dt < mark && mark <= t;
    }

    void StaggerRound(Lamp lamp, float t, float dt)
    {
        Vector2 way = WayTo(lamp.spot);
        if (t - dt <= 0f)
        {
            orbitAngle = Mathf.Atan2(-way.x, -way.y);
            orbitRadius = Mathf.Max(1f, way.magnitude);
        }
        float k = WatcherField.Smooth(t, 0.5f, 3.2f);
        Vector2 spot = Spot + way + Towards(orbitAngle + Turn(orbitAngle, GiantBearing) * k) * Mathf.Lerp(orbitRadius, 3.4f, k);
        stride += (spot - Spot).magnitude;
        Spot = spot;
        if (stride <= 1.1f) return;
        stride = 0f;
        Tell(What.Step);
    }

    void Set(GiantState state)
    {
        Giant = state;
        GiantSeconds = 0f;
    }

    /// <summary>It hangs, breaks loose, falls, rises, then walks. It never arrives.</summary>
    void MoveGiant(float dt)
    {
        GiantSeconds += dt;
        if (Now != Stage.EyeOpens && SceneSeen) EyeOpen += (eyeGoal - EyeOpen) * WatcherField.Ease(1f, dt);
        if (Giant == GiantState.Falls)
        {
            GiantHeight = Mathf.Max(0f, GiantHangs - 13.5f * GiantSeconds * GiantSeconds);
            if (GiantHeight > 0f) return;
            Set(GiantState.Lands);
            Shake = 1f;
            Tell(What.GiantLands);
        }
        else if (Giant == GiantState.Lands && GiantSeconds > 4.6f)
        {
            Set(GiantState.Walks);
            GiantStride = 0f;
        }
        else if (Giant == GiantState.Walks)
        {
            int steps = (int)(GiantStride * 2f);
            GiantStride += dt / (2f * GiantStepSeconds);
            float goal = GiantByLamps[Mathf.Clamp(Lit, EyeOpensAt, LampCount) - EyeOpensAt];
            if (GiantDistance > goal)
                GiantDistance = Mathf.Max(goal, GiantDistance - (Now == Stage.EyeOpens ? 11f : 2.4f) * dt);
            if ((int)(GiantStride * 2f) == steps) return;
            float near = Mathf.Clamp01(1f - (GiantDistance - GiantStops) / 320f);
            Shake = Mathf.Max(Shake, 0.12f + 0.30f * near);
            Tell(What.GiantSteps, 0, default, near);
        }
    }

    // ---------------------------------------------------------------- beyond the door

    void StepThrough()
    {
        Light = false;
        Danger = Shake = 0f;
        foreach (Scour scour in Scours) scour.active = false;
        Arrive(new Vector2(0f, 1.5f), 0f, -0.12f);
        Enter(Stage.Void);
        Tell(What.EnterVoid);
    }

    void WalkOut(float dt, Input input)
    {
        Look(input);
        float before = Spot.y;
        Vector2 spot = Step(dt, input, 0.95f);
        spot.y = Mathf.Max(1f, spot.y);
        float half = spot.y < 82f ? 1.5f : spot.y < WatcherField.VoidGate - 2.5f ? 6f : 1.6f;
        Spot = new Vector2(Mathf.Clamp(spot.x, -half, half), spot.y);
        if (before < 62f && Spot.y >= 62f) Tell(What.HalfwayDown);
        if (Spot.y < WatcherField.VoidGate) return;
        Velocity = Vector2.zero;
        Enter(Stage.Escaped);
        Tell(What.Escaped);
    }

    void DriftIn(float dt)
    {
        Spot = new Vector2(Spot.x * Mathf.Exp(-dt), Spot.y + 0.9f * dt * (1f - WatcherField.Smooth(StageSeconds, 2f, 5f)));
        Pitch *= Mathf.Exp(-dt);
        Yaw += Turn(Yaw, 0f) * WatcherField.Ease(1.5f, dt);
    }
}
