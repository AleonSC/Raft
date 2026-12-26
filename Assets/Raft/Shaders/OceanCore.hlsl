#ifndef RAFT_OCEAN_CORE_INCLUDED
#define RAFT_OCEAN_CORE_INCLUDED

// Sky and water maths shared by Sky.shader and Ocean.shader.
// All of these globals are set by OceanSurface.cs.

#define OCEAN_WAVE_COUNT 5

float4 _OceanWaves[OCEAN_WAVE_COUNT];   // xy = direction, z = wavenumber, w = amplitude
float4 _OceanPhases[OCEAN_WAVE_COUNT];  // x = phase (radians)
float4 _OceanShelter;                   // xy = middle of the island, z = calm out to here, w = open sea from here
float4 _RaftSkyZenith;
float4 _RaftSkyHorizon;
float4 _RaftSunDirection;               // towards the sun
float4 _RaftSunColor;
float4 _RaftTime;                       // x = seconds

// ---------------------------------------------------------------- sky

float2 CloudUV(float3 dir)
{
    return dir.xz / (max(dir.y, 0.0) + 0.16) * 0.11 + _RaftTime.x * float2(0.0011, 0.0004);
}

// cloudNoise: x = big shapes, y = detail, both 0..1
float3 SkyColor(float3 dir, float2 cloudNoise)
{
    float up = max(dir.y, 0.0);
    float sun = saturate(dot(dir, _RaftSunDirection.xyz));

    float3 color = lerp(_RaftSkyHorizon.rgb, _RaftSkyZenith.rgb, 1.0 - exp(-up * 3.4));
    color += _RaftSunColor.rgb * (0.10 * pow(sun, 6.0) * exp(-up * 3.0) + 0.16 * pow(sun, 90.0));

    float density = cloudNoise.x * 0.72 + cloudNoise.y * 0.28;
    float cover = smoothstep(0.50, 0.80, density) * smoothstep(0.015, 0.22, dir.y);
    float shade = smoothstep(0.55, 0.85, density);
    float3 cloud = _RaftSkyHorizon.rgb * 0.72
                 + _RaftSunColor.rgb * lerp(0.30, 0.17, shade) * (1.0 + 1.6 * pow(sun, 12.0));
    return lerp(color, cloud, cover * 0.88);
}

float3 SunDisc(float3 dir)
{
    float sun = dot(dir, _RaftSunDirection.xyz);
    return _RaftSunColor.rgb * 40.0 * smoothstep(0.99990, 0.99996, sun);
}

// ---------------------------------------------------------------- waves

// Waves die down in the shallows around the island. Same maths as OceanSurface.Shelter.
float OceanShelter(float2 xz)
{
    float t = saturate((distance(xz, _OceanShelter.xy) - _OceanShelter.z) / max(_OceanShelter.w - _OceanShelter.z, 1.0));
    return lerp(0.15, 1.0, t * t * (3.0 - 2.0 * t));
}

// Sum of Gerstner waves. The same sum is evaluated in OceanSurface.Displacement so
// that things float exactly on the water that is drawn.
float3 OceanDisplacement(float2 xz)
{
    float3 offset = 0.0;
    for (int i = 0; i < OCEAN_WAVE_COUNT; i++)
    {
        float4 w = _OceanWaves[i];
        float theta = dot(w.xy, xz) * w.z - _OceanPhases[i].x;
        offset.xz += w.xy * (w.w * cos(theta));
        offset.y += w.w * sin(theta);
    }
    return offset * OceanShelter(xz);
}

// Returns the surface slope (xz), the horizontal squeeze of the crests (z) and the slope
// variance of waves too small for this pixel (w), which is turned into extra roughness.
float4 OceanSlope(float2 xz, float footprint)
{
    float2 slope = 0.0;
    float squeeze = 0.0;
    float lost = 0.0;
    float shelter = OceanShelter(xz);
    for (int i = 0; i < OCEAN_WAVE_COUNT; i++)
    {
        float4 w = _OceanWaves[i];
        float theta = dot(w.xy, xz) * w.z - _OceanPhases[i].x;
        float steep = w.z * w.w * shelter;
        float fade = 1.0 - smoothstep(0.03, 0.12, footprint * w.z / 6.2832);
        slope += w.xy * (steep * cos(theta) * fade);
        squeeze += steep * sin(theta) * fade;
        lost += 0.5 * steep * steep * (1.0 - fade * fade);
    }
    return float4(slope / max(1.0 - squeeze, 0.2), squeeze, lost);
}

// ---------------------------------------------------------------- boat

// 1 between the planks of the boat, 0 outside. Same shape as hull() in Blender/build_boat.py, but out to the
// middle of the overlapping planks, so that they hide the edge. x = right, y = up, z = towards the bow.
float InsideHull(float3 p)
{
    p = float3(max(abs(p.x) - 0.015, 0.0), p.y + 0.02, p.z);
    float t = (p.z + 2.95) / 6.1;                       // 0 = stern, 1 = bow
    float aft = saturate((0.42 - t) / 0.42), fore = saturate((t - 0.42) / 0.58);
    float breadth = 1.05 * (1.0 - 0.22 * aft * aft - pow(fore, 2.4));

    float low = saturate((0.45 - t) / 0.45), high = saturate((t - 0.45) / 0.55);
    float rail = 0.50 + 0.10 * low * low + 0.48 * high * high;
    float back = saturate((0.40 - t) / 0.40);
    float keel = -0.34 + 0.10 * back * back + 0.85 * pow(saturate((t - 0.72) / 0.28), 2.6);

    float r = sqrt(saturate((p.y - keel) / (rail - keel)));
    float width = r * (0.4981 + r * (3.9403 + r * (-7.8758 + r * (6.7303 - 2.2949 * r))));
    return t > 0.0 && t < 1.0 && p.y > keel && p.x < breadth * width ? 1.0 : 0.0;
}

// ---------------------------------------------------------------- shading

struct OceanInput
{
    float3 view;            // surface -> camera, normalised
    float dist;             // distance to the camera
    float4 waveSlope;       // from OceanSlope
    float2 rippleSlope;     // from the scrolling normal maps
    float footprint;        // metres of water covered by this pixel
    float crest;            // height above the mean level
    float shadow;           // 1 = lit
    float thickness;        // metres of water between the surface and what is behind it
    float3 behind;          // colour of what is behind it
    float foamNoise;        // 0..1
    float2 cloudNoise;      // looked up with OceanReflection()
    float3 deepColor;
    float3 scatterColor;
    float3 foamColor;
};

float3 OceanNormal(float4 waveSlope, float2 rippleSlope)
{
    float2 s = waveSlope.xy + rippleSlope;
    return normalize(float3(-s.x, 1.0, -s.y));
}

float OceanVariance(float lost, float footprint)
{
    // Ripples blur out of the normal map's mips with distance; put them back as roughness.
    return 0.0009 + lost + 0.016 * smoothstep(0.004, 0.6, footprint);
}

float3 OceanReflection(float3 view, float3 normal, float variance)
{
    float3 r = reflect(-view, normal);
    r.y = abs(r.y) + sqrt(variance) * 0.9;
    return normalize(r);
}

float3 ShadeOcean(OceanInput i)
{
    float3 normal = OceanNormal(i.waveSlope, i.rippleSlope);
    float3 sunDir = _RaftSunDirection.xyz;
    float variance = OceanVariance(i.waveSlope.w, i.footprint);
    float sigma = sqrt(variance);
    float nv = max(dot(normal, i.view), 0.02);

    // Fresnel for a rough sea (Bruneton et al. 2010).
    float fresnel = 0.02 + 0.98 * pow(1.0 - nv, 5.0 * exp(-2.69 * sigma)) / (1.0 + 22.7 * pow(sigma, 1.5));

    float3 reflection = SkyColor(OceanReflection(i.view, normal, variance), i.cloudNoise);

    // Light leaving the water: ambient, plus sun shining through the thin wave crests.
    float lit = lerp(0.45, 1.0, i.shadow);
    float through = pow(saturate(dot(i.view, normalize(float3(-sunDir.x, 0.15, -sunDir.z)))), 3.0);
    float crest = saturate(i.crest * 0.55 + 0.45);
    float3 body = i.deepColor * lerp(0.7, 1.3, crest) * lit;
    body += i.scatterColor * _RaftSunColor.rgb * lit
          * (0.045 * crest + 0.16 * through * crest * crest + 0.07 * saturate(normal.x * sunDir.x + normal.z * sunDir.z));
    float3 transmit = exp(-i.thickness * float3(1.35, 0.55, 0.42));
    body = lerp(body, i.behind * float3(0.78, 0.92, 0.90), transmit);

    float3 color = lerp(body, reflection, saturate(fresnel));

    // Sun glitter.
    float3 h = normalize(sunDir + i.view);
    float nh = max(dot(normal, h), 0.001);
    float tan2 = (1.0 - nh * nh) / (nh * nh);
    float width = variance + 0.0011;
    float glint = exp(-tan2 / (2.0 * width)) / (6.2832 * width * nh * nh * nh * nh);
    float fh = 0.02 + 0.98 * pow(1.0 - saturate(dot(h, i.view)), 5.0);
    color += _RaftSunColor.rgb * min(glint * fh / (4.0 * nv), 24.0) * saturate(sunDir.y * 4.0) * i.shadow;

    // Foam: flecks on the steep crests and a lacy edge where the water meets the logs.
    float edge = saturate(1.0 - i.thickness / 0.14);
    float crestFoam = smoothstep(0.085, 0.20, i.waveSlope.z) * 0.62 * (1.0 - smoothstep(0.15, 1.2, i.footprint));
    float amount = saturate(max(edge * 0.62, crestFoam));
    float foam = smoothstep(1.0 - amount, 1.25 - amount * 0.6, i.foamNoise + 0.12) * saturate(amount * 3.0);
    float3 foamLit = i.foamColor * (_RaftSkyZenith.rgb * 0.55 + _RaftSkyHorizon.rgb * 0.35
                                  + _RaftSunColor.rgb * 0.30 * i.shadow);
    color = lerp(color, foamLit, foam * 0.85);

    // Haze: fades to the sky right at the horizon so the sea has no visible end.
    float haze = 1.0 - exp(-pow(i.dist / 3200.0, 1.6));
    float3 horizon = SkyColor(normalize(float3(-i.view.x, 0.0, -i.view.z)), 0.0);
    return lerp(color, horizon, haze);
}

#endif
