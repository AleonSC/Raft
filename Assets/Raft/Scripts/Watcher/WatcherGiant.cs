using System.Collections.Generic;
using UnityEngine;

public enum GiantState { Hangs, Strains, Falls, Lands, Walks }

/// <summary>
/// How the giant holds itself. Its bones are moved here and handed to Giant.shader, which bends the body
/// to them. Angles are in radians, as they were in Blender: x bows forward and swings a limb back,
/// y rolls, z twists.
/// </summary>
public static class WatcherGiant
{
    enum Bone
    {
        Root, Spine, Chest, Neck, Head, Chain, ChainEnd,
        ArmL, ForearmL, HandL, ThighL, ShinL, FootL, ArmR, ForearmR, HandR, ThighR, ShinR, FootR,
    }

    /// <summary>Must match Giant.shader, and the order in Blender/watcher_meshes.py.</summary>
    public const int Bones = 19;

    static readonly int[] Parents = { -1, 0, 1, 2, 3, 3, 5, 2, 7, 8, 0, 10, 11, 2, 13, 14, 0, 16, 17 };

    // The joint that each bone turns about, in metres, standing upright at the origin and facing south.
    static readonly Vector3[] Joints =
    {
        new Vector3(0, 118, 0), new Vector3(0, 134, 0), new Vector3(0, 162, 3), new Vector3(0, 200, 2),
        new Vector3(0, 215, -3), new Vector3(0, 212, 9), new Vector3(0, 252, 9),
        new Vector3(-36, 193, 4), new Vector3(-49, 140, 6), new Vector3(-54, 86, 0),
        new Vector3(-13, 116, 0), new Vector3(-16, 62, -3), new Vector3(-16, 9, 3),
        new Vector3(36, 193, 4), new Vector3(49, 140, 6), new Vector3(54, 86, 0),
        new Vector3(13, 116, 0), new Vector3(16, 62, -3), new Vector3(16, 9, 3),
    };

    class Pose : Dictionary<Bone, Vector3>
    {
        public void Add(Bone bone, float x, float y, float z) => this[bone] = new Vector3(x, y, z);

        public Vector3 Of(Bone bone) => TryGetValue(bone, out Vector3 angles) ? angles : Vector3.zero;
    }

    static readonly Pose Hanging = new Pose
    {
        { Bone.Head, 0.95f, 0.34f, 0.1f }, { Bone.ArmL, 0.04f, -0.10f, 0 }, { Bone.ArmR, -0.03f, 0.12f, 0 },
        { Bone.ForearmL, -0.10f, 0, 0 }, { Bone.ForearmR, -0.16f, 0, 0 }, { Bone.ThighL, -0.03f, 0.04f, 0 },
        { Bone.ThighR, 0.05f, -0.05f, 0 }, { Bone.ShinL, 0.10f, 0, 0 }, { Bone.ShinR, 0.06f, 0, 0 },
        { Bone.FootL, 1.05f, 0, 0.1f }, { Bone.FootR, 0.95f, 0, -0.15f },
    };

    static readonly Pose Grabbing = new Pose
    {
        { Bone.Head, -0.25f, 0.10f, 0 }, { Bone.ArmL, -2.45f, -0.42f, 0 }, { Bone.ArmR, -2.40f, 0.42f, 0 },
        { Bone.ForearmL, -1.05f, 0.30f, 0 }, { Bone.ForearmR, -1.10f, -0.30f, 0 }, { Bone.ThighL, -0.42f, 0, 0 },
        { Bone.ThighR, -0.12f, 0, 0 }, { Bone.ShinL, 0.7f, 0, 0 }, { Bone.ShinR, 0.35f, 0, 0 },
        { Bone.FootL, 0.9f, 0, 0 }, { Bone.FootR, 0.8f, 0, 0 }, { Bone.Chest, -0.08f, 0, 0 },
    };

    static readonly Pose Dropping = new Pose
    {
        { Bone.Head, 0.3f, 0.3f, 0 }, { Bone.ArmL, -2.0f, -0.9f, 0 }, { Bone.ArmR, -2.3f, 0.8f, 0 },
        { Bone.ForearmL, -0.4f, 0, 0 }, { Bone.ForearmR, -0.3f, 0, 0 }, { Bone.ThighL, -0.35f, 0, 0 },
        { Bone.ThighR, -0.1f, 0, 0 }, { Bone.ShinL, 0.5f, 0, 0 }, { Bone.ShinR, 0.4f, 0, 0 },
        { Bone.FootL, 0.5f, 0, 0 }, { Bone.FootR, 0.5f, 0, 0 }, { Bone.Chain, -0.5f, 0, 0 }, { Bone.ChainEnd, -0.6f, 0.3f, 0 },
    };

    static readonly Pose Crouching = new Pose
    {
        { Bone.Root, 0.30f, 0, 0 }, { Bone.Spine, 0.42f, 0, 0 }, { Bone.Chest, 0.35f, 0, 0 }, { Bone.Neck, 0.3f, 0, 0 },
        { Bone.Head, 0.6f, 0.3f, 0 }, { Bone.ArmL, -1.15f, -0.25f, 0 }, { Bone.ArmR, -1.05f, 0.35f, 0 },
        { Bone.ForearmL, -0.15f, 0, 0 }, { Bone.ForearmR, -0.3f, 0, 0 }, { Bone.ThighL, -1.75f, -0.10f, 0 },
        { Bone.ThighR, -1.45f, 0.10f, 0 }, { Bone.ShinL, 2.05f, 0, 0 }, { Bone.ShinR, 1.95f, 0, 0 },
        { Bone.FootL, -0.6f, 0, 0 }, { Bone.FootR, -0.7f, 0, 0 }, { Bone.Chain, -2.0f, 0.2f, 0 }, { Bone.ChainEnd, -0.6f, 0.1f, 0 },
    };

    static Pose Walking(float strides)
    {
        float w = 2f * Mathf.PI * strides;
        float s = Mathf.Sin(w), c = Mathf.Cos(w), lag = Mathf.Sin(w - 0.7f);
        return new Pose
        {
            { Bone.Root, 0.05f, 0.045f * s, 0.10f * c }, { Bone.Spine, 0.10f, -0.05f * s, -0.07f * c },
            { Bone.Chest, 0.13f, -0.03f * s, -0.08f * c }, { Bone.Neck, 0.16f, 0, 0 },
            { Bone.Head, 0.42f + 0.07f * Mathf.Sin(2f * w - 0.9f), 0.52f + 0.10f * lag, 0 },
            { Bone.ArmL, -0.22f + 0.30f * lag, -0.06f, 0 }, { Bone.ArmR, -0.22f - 0.30f * lag, 0.06f, 0 },
            { Bone.ForearmL, -0.18f + 0.12f * Mathf.Sin(w - 1.4f), 0, 0 }, { Bone.ForearmR, -0.18f - 0.12f * Mathf.Sin(w - 1.4f), 0, 0 },
            { Bone.ThighL, -0.08f - 0.40f * c, 0, 0 }, { Bone.ThighR, -0.08f + 0.40f * c, 0, 0 },
            { Bone.ShinL, 0.10f + 0.85f * Lift(w + Mathf.PI), 0, 0 }, { Bone.ShinR, 0.10f + 0.85f * Lift(w), 0, 0 },
            { Bone.FootL, -0.05f + 0.4f * Lift(w + Mathf.PI - 0.5f), 0, 0 }, { Bone.FootR, -0.05f + 0.4f * Lift(w - 0.5f), 0, 0 },
            { Bone.Chain, -2.75f, 0.25f * lag, 0 }, { Bone.ChainEnd, -0.25f, 0.30f * Mathf.Sin(w - 1.6f), 0 },
        };

        static float Lift(float angle) => Mathf.Pow(Mathf.Max(0f, Mathf.Sin(angle)), 1.3f);
    }

    static Pose Mix(Pose a, Pose b, float k)
    {
        var mixed = new Pose();
        for (var bone = Bone.Root; bone <= Bone.FootR; bone++) mixed[bone] = Vector3.LerpUnclamped(a.Of(bone), b.Of(bone), k);
        return mixed;
    }

    /// <summary>
    /// Fills in how every bone has moved from where the model has it. Returns how far to lower the whole
    /// giant so that its lowest foot is on the ground.
    /// </summary>
    public static float Bend(GiantState state, float seconds, float strides, Matrix4x4[] bones)
    {
        Pose pose;
        float drop = 0f;
        switch (state)
        {
            case GiantState.Hangs:
                pose = Hanging;
                break;
            case GiantState.Strains:
                pose = Mix(Hanging, Grabbing, WatcherField.Smooth(seconds, 0.2f, 1.9f));
                float shiver = 0.035f * WatcherField.Smooth(seconds, 1.7f, 2.2f) * Mathf.Sin(seconds * 47f);
                pose[Bone.Spine] = new Vector3(shiver, shiver * 0.6f, 0f);
                pose[Bone.Head] += shiver * Vector3.one;
                break;
            case GiantState.Falls:
                pose = Mix(Grabbing, Dropping, WatcherField.Smooth(seconds, 0f, 0.8f));
                break;
            case GiantState.Lands:
                pose = Mix(Dropping, Crouching, WatcherField.Smooth(seconds, 0f, 0.28f));
                pose = Mix(pose, Walking(0f), WatcherField.Smooth(seconds, 1.3f, 4.5f));
                drop = Hips(pose) * WatcherField.Smooth(seconds, 0f, 0.2f);
                break;
            default:
                pose = Walking(strides);
                drop = Hips(pose);
                break;
        }
        for (int i = 0; i < Bones; i++)
        {
            Matrix4x4 bend = Matrix4x4.Translate(Joints[i]) * Matrix4x4.Rotate(Turn(pose.Of((Bone)i))) * Matrix4x4.Translate(-Joints[i]);
            bones[i] = Parents[i] < 0 ? bend : bones[Parents[i]] * bend;
        }
        return drop;
    }

    /// <summary>
    /// A turn as Blender has it (about x first, then y, then z, which is up there), done here. Its axes are
    /// this world's x, z and y, and it turns the other way about them.
    /// </summary>
    public static Quaternion Turn(Vector3 angles)
    {
        angles *= -Mathf.Rad2Deg;
        return Quaternion.AngleAxis(angles.z, Vector3.up) * Quaternion.AngleAxis(angles.y, Vector3.forward)
             * Quaternion.AngleAxis(angles.x, Vector3.right);
    }

    static float Hips(Pose pose)
    {
        return Mathf.Max(Leg(Bone.ThighL, Bone.ShinL), Leg(Bone.ThighR, Bone.ShinR)) - 107f;

        float Leg(Bone thigh, Bone shin)
        {
            float angle = pose.Of(Bone.Root).x + pose.Of(thigh).x;
            return 54f * Mathf.Cos(angle) + 53f * Mathf.Cos(angle + pose.Of(shin).x);
        }
    }
}
