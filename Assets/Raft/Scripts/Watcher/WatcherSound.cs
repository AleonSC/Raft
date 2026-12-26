using System.Collections.Generic;
using UnityEngine;

/// <summary>Plays the sounds of the Watcher's field by name, from a spot or straight into the ears.</summary>
public class WatcherSound : MonoBehaviour
{
    [SerializeField] AudioClip[] clips;
    [SerializeField, Range(0f, 1f)] float volume = 0.9f;

    class Loop
    {
        public AudioSource source;
        public float volume, goal, rate;
    }

    readonly Dictionary<string, AudioClip> byName = new Dictionary<string, AudioClip>();
    readonly List<AudioSource> sources = new List<AudioSource>();
    readonly Dictionary<string, Loop> loops = new Dictionary<string, Loop>();

    void Awake()
    {
        foreach (AudioClip clip in clips) byName[clip.name] = clip;
    }

    void OnEnable()
    {
        foreach (Loop loop in loops.Values) loop.source.Play();
    }

    /// <summary>Near or far, it sounds the same.</summary>
    public void Play(string clip, float loudness = 1f, float pitch = 1f)
    {
        AudioSource source = Free();
        source.spatialBlend = 0f;
        Begin(source, clip, loudness, pitch);
    }

    /// <summary>Comes from a spot, and gets softer beyond so many metres.</summary>
    public void PlayAt(Vector3 spot, float reach, string clip, float loudness = 1f, float pitch = 1f)
    {
        AudioSource source = Free();
        Put(source, spot, reach);
        Begin(source, clip, loudness, pitch);
    }

    /// <summary>Keeps a sound going and lets it swell or fade towards this loudness, by so much every second.</summary>
    public void Keep(string clip, float loudness, float rate)
    {
        if (!loops.TryGetValue(clip, out Loop loop))
        {
            if (loudness <= 0f) return;
            loop = loops[clip] = new Loop { source = NewSource() };
            loop.source.loop = true;
            Begin(loop.source, clip, 0f, 1f);
        }
        loop.goal = loudness;
        loop.rate = rate;
    }

    public void KeepAt(Vector3 spot, float reach, string clip, float loudness, float rate)
    {
        Keep(clip, loudness, rate);
        if (loops.TryGetValue(clip, out Loop loop)) Put(loop.source, spot, reach);
    }

    void Update()
    {
        foreach (Loop loop in loops.Values)
        {
            loop.volume = Mathf.MoveTowards(loop.volume, loop.goal, loop.rate * Time.deltaTime);
            loop.source.volume = loop.volume * volume;
        }
    }

    void Begin(AudioSource source, string clip, float loudness, float pitch)
    {
        source.clip = byName[clip];
        source.volume = loudness * volume;
        source.pitch = pitch;
        source.Play();
    }

    static void Put(AudioSource source, Vector3 spot, float reach)
    {
        source.transform.position = spot;
        source.spatialBlend = 1f;
        source.minDistance = reach;
    }

    AudioSource Free()
    {
        foreach (AudioSource source in sources)
            if (!source.isPlaying) return source;
        AudioSource another = NewSource();
        sources.Add(another);
        return another;
    }

    AudioSource NewSource()
    {
        var source = new GameObject("Sound").AddComponent<AudioSource>();
        source.transform.SetParent(transform, false);
        source.playOnAwake = false;
        source.dopplerLevel = 0f;
        source.rolloffMode = AudioRolloffMode.Logarithmic;
        source.maxDistance = 1000f;
        return source;
    }
}
