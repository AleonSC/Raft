using System;
using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// The lie of the land in the Watcher's field. It is a square that joins up with itself: walk
/// <see cref="Size"/> metres in a straight line and you are back. A spot in it is a Vector2, x east and
/// y north. The same maths as in Blender/build_watcher.py, which made the ground.
/// </summary>
public static class WatcherField
{
    public const float Size = 500f;
    public const float VoidGate = 98f;      // the maze entrance, metres down the path beyond the door

    static readonly Vector4[] Waves =       // whole waves per Size east and north, where they start, height
    {
        new Vector4(2, 1, 0.5f, 2f), new Vector4(-1, 3, 1.7f, 1.7f), new Vector4(5, 2, 4f, 0.9f), new Vector4(3, -6, 2.2f, 0.7f),
        new Vector4(11, 7, 0f, 0.28f), new Vector4(-9, 13, 1f, 0.24f), new Vector4(17, -4, 2f, 0.16f),
    };

    static readonly float AtDoor = Rolling(Vector2.zero);

    /// <summary>The shortest way along one side of the square, which may be over the edge.</summary>
    public static float Wrap(float distance) => Mathf.Repeat(distance + Size / 2f, Size) - Size / 2f;

    public static Vector2 Wrap(Vector2 way) => new Vector2(Wrap(way.x), Wrap(way.y));

    public static float Distance(Vector2 a, Vector2 b) => Wrap(a - b).magnitude;

    /// <summary>Height of the ground, flattened around the door.</summary>
    public static float Ground(Vector2 spot) =>
        Mathf.Lerp(AtDoor, Rolling(spot), Smooth(Wrap(spot).magnitude, 7f, 34f));

    /// <summary>Height of the path beyond the door: a landing, a long descent, then the plaza.</summary>
    public static float VoidGround(float along) => 25f * (1f - Smooth(along, 8f, 80f));

    static float Rolling(Vector2 spot)
    {
        float height = 0f;
        foreach (Vector4 wave in Waves)
            height += wave.w * Mathf.Sin(2f * Mathf.PI / Size * (wave.x * spot.x + wave.y * spot.y) + wave.z);
        return height;
    }

    /// <summary>0 before a, 1 after b, and an easy slope in between.</summary>
    public static float Smooth(float value, float a = 0f, float b = 1f)
    {
        float t = Mathf.Clamp01((value - a) / (b - a));
        return t * t * (3f - 2f * t);
    }

    /// <summary>How much of the way to a goal to go this frame, to get there at the same speed at any frame rate.</summary>
    public static float Ease(float rate, float dt) => 1f - Mathf.Exp(-rate * dt);
}

/// <summary>Where everything stands. Written by Blender/build_watcher.py as Field.json.</summary>
[Serializable]
public class WatcherLayout
{
    /// <summary>One model that is part of the scenery.</summary>
    [Serializable]
    public class Thing
    {
        public string model, material, parent;
        public Vector3 place;
        public Quaternion turn;
        public float scale;
        public bool shadow;
    }

    public Vector2[] lamps;
    [Tooltip("What cannot be walked through: xy = where, z = how wide.")]
    public Vector3[] solids;
    public Thing[] things;
}

/// <summary>Everything that stands in the way in the field, as upright pillars.</summary>
public class WatcherSolids
{
    const float CellSize = 10f;             // wider than any pillar and anyone walking into it
    const int Cells = (int)(WatcherField.Size / CellSize);

    readonly List<Vector3>[] grid = new List<Vector3>[Cells * Cells];

    public WatcherSolids(IEnumerable<Vector3> solids)
    {
        for (int i = 0; i < grid.Length; i++) grid[i] = new List<Vector3>();
        foreach (Vector3 solid in solids) grid[Cell(solid, 0, 0)].Add(solid);
    }

    /// <summary>Where someone of this width ends up who tries to stand here.</summary>
    public Vector2 Push(Vector2 spot, float radius, Vector3[] more = null)
    {
        Vector2 from = spot;
        if (more != null)
            foreach (Vector3 solid in more) spot = Push(spot, radius, solid);
        for (int i = -1; i <= 1; i++)
            for (int j = -1; j <= 1; j++)
                foreach (Vector3 solid in grid[Cell(from, i, j)]) spot = Push(spot, radius, solid);
        return spot;
    }

    static Vector2 Push(Vector2 spot, float radius, Vector3 solid)
    {
        Vector2 away = WatcherField.Wrap(spot - (Vector2)solid);
        float distance = away.magnitude, least = radius + solid.z;
        if (distance >= least) return spot;
        return spot + (distance < 1e-5f ? Vector2.right : away / distance) * (least - distance);
    }

    static int Cell(Vector2 spot, int right, int up)
    {
        int x = Mathf.FloorToInt(Mathf.Repeat(spot.x, WatcherField.Size) / CellSize) + right + Cells;
        int y = Mathf.FloorToInt(Mathf.Repeat(spot.y, WatcherField.Size) / CellSize) + up + Cells;
        return x % Cells * Cells + y % Cells;
    }
}
