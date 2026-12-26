#ifndef WATCHER_LIGHTING_INCLUDED
#define WATCHER_LIGHTING_INCLUDED

#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
#include "WatcherCore.hlsl"

struct Matter
{
    float3 albedo;
    float3 normal;
    float roughness;
    float shine;            // how much it mirrors at a right angle, 0 for none
};

// Tilts a normal by a height in metres that is only known pixel by pixel.
float3 Bump(float3 position, float3 normal, float height, float strength)
{
    float3 dx = ddx(position), dy = ddy(position);
    float3 a = cross(dy, normal), b = cross(normal, dx);
    float size = dot(dx, a);
    float3 slope = (size < 0.0 ? -1.0 : 1.0) * (ddx(height) * a + ddy(height) * b);
    float3 bent = abs(size) * normal - slope;
    float len = dot(bent, bent);
    return len > 1e-20 ? normalize(lerp(normal, bent * rsqrt(len), strength)) : normal;
}

float3 LightFrom(Light light, Matter m, float3 view)
{
    float facing = saturate(dot(m.normal, light.direction));
    float3 reflected = m.albedo;
    if (m.shine > 0.0)
    {
        float3 h = normalize(light.direction + view);
        float nh = saturate(dot(m.normal, h)), lh = saturate(dot(light.direction, h));
        float a = m.roughness * m.roughness;
        float d = nh * nh * (a * a - 1.0) + 1.0;
        reflected += m.shine * a * a / (d * d * max(0.1, lh * lh) * (4.0 * a + 2.0));
    }
    return reflected * light.color * (facing * light.distanceAttenuation * light.shadowAttenuation);
}

// All the light there is: the moon, the flashlight, the lamps, the door. Then the haze.
float3 Shade(Matter m, float3 position, float4 positionCS)
{
    float3 toCamera = _WorldSpaceCameraPos - position;
    float dist = length(toCamera);
    float3 view = toCamera / dist;

    float3 color = m.albedo * _WatcherAmbient.rgb * (0.8 + 0.2 * m.normal.y);
    Light moon = GetMainLight();
    moon.shadowAttenuation = lerp(MainLightRealtimeShadow(TransformWorldToShadowCoord(position)), 1.0, GetMainLightShadowFade(position));
    color += LightFrom(moon, m, view);

    InputData inputData = (InputData)0;         // the names that the loop expects
    inputData.positionWS = position;
    inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(positionCS);
    uint count = GetAdditionalLightsCount();
    LIGHT_LOOP_BEGIN(count)
        color += LightFrom(GetAdditionalLight(lightIndex, position, half4(1, 1, 1, 1), true), m, view);
    LIGHT_LOOP_END
    return Haze(color, dist);
}

#endif
