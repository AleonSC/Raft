#ifndef WATCHER_CORE_INCLUDED
#define WATCHER_CORE_INCLUDED

// Noise, haze and sky shared by everything in the Watcher's field. The globals are set by WatcherView.cs.
// Nothing here has textures: colours come from noise, as they did when the field was made in Blender.

float4 _WatcherFog;         // rgb = colour of the haze, w = how thick it is
float4 _WatcherSky;         // x = how red, y = how far open the eye is, z = its pupil, w = seconds
float4 _WatcherGaze;        // xy = where the eye looks
float4 _WatcherAmbient;     // rgb = light in the shade, w = how much of this world can be seen, 0 to 1

// Where the giant is, seen from anywhere: x = east, y = north. Same as WatcherGame.GiantBearing.
static const float2 GiantBearing = float2(-0.40674, 0.91355);

// ---------------------------------------------------------------- noise

uint3 Scramble(uint3 v)
{
    v = v * 1664525u + 1013904223u;
    v.x += v.y * v.z;
    v.y += v.z * v.x;
    v.z += v.x * v.y;
    v ^= v >> 16u;
    v.x += v.y * v.z;
    v.y += v.z * v.x;
    v.z += v.x * v.y;
    return v;
}

float Corner(int3 cell, float3 from)
{
    float3 slope = float3(Scramble(asuint(cell)) >> 8u) * (2.0 / 16777215.0) - 1.0;
    return dot(slope, from);
}

// Smooth random hills, about -1 to 1. They repeat every so many whole steps along x and y; 0 for never.
float Hills(float3 p, int period = 0)
{
    float3 whole = floor(p);
    float3 f = p - whole;
    int3 a = int3(whole), b = a + 1;
    if (period > 0) b.xy = int2(b.x == period ? 0 : b.x, b.y == period ? 0 : b.y);
    float3 t = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float4 low = float4(Corner(a, f), Corner(int3(b.x, a.yz), f - float3(1, 0, 0)),
                        Corner(int3(a.x, b.y, a.z), f - float3(0, 1, 0)), Corner(int3(b.xy, a.z), f - float3(1, 1, 0)));
    float4 high = float4(Corner(int3(a.xy, b.z), f - float3(0, 0, 1)), Corner(int3(b.x, a.y, b.z), f - float3(1, 0, 1)),
                         Corner(int3(a.x, b.yz), f - float3(0, 1, 1)), Corner(b, f - float3(1, 1, 1)));
    float4 z = lerp(low, high, t.z);
    float2 y = lerp(z.xy, z.zw, t.y);
    return 1.39 * lerp(y.x, y.y, t.x);
}

// Hills on hills, 0 to 1 and mostly near the middle. footprint is how much of p one pixel covers:
// whatever is too small to see turns into its average instead of flickering.
float Noise(float3 p, int octaves, float roughness, float footprint, int period = 0)
{
    float sum = 0.0, most = 0.0, size = 1.0;
    for (int k = 0; k < octaves; k++)
    {
        float visible = 1.0 - smoothstep(0.35, 0.95, footprint);
        if (visible > 0.0) sum += size * visible * Hills(p, period);
        most += size;
        size *= roughness;
        p *= 2.0;
        footprint *= 2.0;
        period *= 2;
    }
    return 0.5 * sum / most + 0.5;
}

float3 Swirl(float3 p, float amount)
{
    return p + amount * float3(Hills(p + float3(13.5, 7.1, 41.3)), Hills(p + float3(-31.7, 19.2, 3.9)), Hills(p + float3(5.3, -23.9, 11.8)));
}

// ---------------------------------------------------------------- haze and sky

float3 Haze(float3 color, float dist)
{
    return lerp(_WatcherFog.rgb, color, exp(-dist * _WatcherFog.w)) * _WatcherAmbient.w;
}

float3 FieldSky(float3 dir)
{
    float red = _WatcherSky.x;
    float up = dir.y;
    float3 zenith = lerp(float3(0.0012, 0.0016, 0.0030), float3(0.0050, 0.0009, 0.0012), red);
    float3 color = lerp(_WatcherFog.rgb, zenith, smoothstep(-0.02, 0.75, up));

    float above = max(up + 0.22, 0.05);
    float3 p = float3(dir.xz / above, _WatcherSky.w * 0.004) * 1.7;
    float cloud = smoothstep(0.38, 0.78, Noise(Swirl(p, 0.7), 5, 0.6, 0.0)) * smoothstep(0.02, 0.30, up);
    color = lerp(color, lerp(float3(0.011, 0.013, 0.018), float3(0.026, 0.006, 0.005), red), cloud * 0.75);

    float glow = pow(saturate(dot(dir, float3(GiantBearing.x * 0.93, 0.37, GiantBearing.y * 0.93))), 9.0);
    color += glow * lerp(float3(0.024, 0.029, 0.036), float3(0.036, 0.0085, 0.0075), red);
    return color * _WatcherAmbient.w;
}

#endif
