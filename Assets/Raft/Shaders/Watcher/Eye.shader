// The Watcher. One flat sheet far away: everything on it is worked out here, from how far it is
// open, where it looks and how wide its pupil is.
Shader "Watcher/Eye"
{
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Transparent" "Queue" = "Transparent-10" "IgnoreProjector" = "True" }

        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Off

            HLSLPROGRAM
            #pragma target 3.5
            #pragma editor_sync_compilation
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "WatcherCore.hlsl"

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float2 uv : TEXCOORD0;
            };

            Varyings Vert(float4 positionOS : POSITION, float2 uv : TEXCOORD0)
            {
                Varyings output;
                output.positionCS = TransformObjectToHClip(positionOS.xyz);
                output.uv = uv;
                return output;
            }

            float3 Ball(float u, float v)
            {
                const float Iris = 0.335;
                float2 p = float2(u, v) - _WatcherGaze.xy - float2(0.0, 0.02);
                float r = length(p);
                float a = atan2(p.y, p.x);
                float strands = Noise(Swirl(float3(cos(a) * 5.0, sin(a) * 5.0, r * 2.4) * 3.4, 0.5), 5, 0.72, 0.0);
                float3 iris = lerp(float3(0.80, 0.27, 0.035), float3(0.26, 0.016, 0.006), smoothstep(0.25, 1.0, r / Iris));
                iris *= lerp(0.25, 1.5, smoothstep(0.3, 0.7, strands));
                iris = lerp(iris, float3(0.012, 0.002, 0.002), smoothstep(0.84, 1.0, r / Iris));
                float ragged = length(p / float2(0.030 + _WatcherSky.z * 0.10, 0.255)) + (strands - 0.5) * 0.35;
                iris *= smoothstep(0.86, 1.12, ragged);
                iris += exp(-9.0 * abs(ragged - 1.12)) * 0.6 * float3(1.0, 0.55, 0.16);

                float3 q = float3(u, v, 0.0) * 2.2;
                float veins = (1.0 - smoothstep(0.0, 0.045, abs(Noise(Swirl(q * 3.2, 1.6), 6, 0.62, 0.0) - 0.5)))
                            * smoothstep(0.22, 0.85, abs(u) + abs(v) * 0.5);
                veins += 0.5 * (1.0 - smoothstep(0.0, 0.05, abs(Noise(Swirl(q * 9.0, 2.0), 4, 0.6, 0.0) - 0.5))) * smoothstep(0.3, 0.9, abs(u));
                float3 white = lerp(float3(0.150, 0.112, 0.066), float3(0.085, 0.024, 0.014), smoothstep(0.25, 0.95, abs(u)));
                white *= lerp(0.30, 1.05, smoothstep(0.32, 0.68, Noise(q * 1.6, 5, 0.65, 0.0)));
                white = lerp(white, float3(0.105, 0.004, 0.003), saturate(veins));
                return lerp(iris, white, smoothstep(Iris - 0.006, Iris + 0.010, r));
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float u = (input.uv.x - 0.5) * 2.0, v = (input.uv.y - 0.5) * 1.4;
                float open = _WatcherSky.y;
                float wobble = (Noise(float3(u * 3.0, 1.7, 0.0) * 2.0, 3, 0.55, 0.0) - 0.5) * 0.07;
                float arch = max(1.0 - u * u * 1.18, 0.0);
                float upper = (pow(arch, 0.85) * 0.47 + wobble) * open;
                float lower = (-pow(arch, 1.25) * 0.37 + wobble * 0.6) * open;
                float inside = smoothstep(0.0, 0.022, min(upper - v, v - lower));
                float shade = smoothstep(0.0, 0.30, min(upper - v, (v - lower) * 1.5));

                // Folds of sky, pulled back around it.
                float beyond = max(v - upper, 0.0) + max(lower - v, 0.0);
                float folds = exp(-46.0 * abs(beyond - 0.055 * open - 0.012)) + 0.55 * exp(-34.0 * abs(beyond - 0.13 * open - 0.02))
                            + 0.3 * exp(-26.0 * abs(beyond - 0.23 * open - 0.03));
                float fade = 1.0 - smoothstep(0.55, 0.98, sqrt(u * u + v * v * 2.2));
                float rim = folds * fade * smoothstep(0.0, 0.12, open);
                float3 skin = lerp(float3(0.0025, 0.0007, 0.0009), float3(0.050, 0.011, 0.007), saturate(rim));
                skin += exp(-5.5 * beyond) * fade * open * float3(0.032, 0.005, 0.0025);

                float3 color = skin;
                if (inside > 0.0) color = lerp(skin, lerp(float3(0.003, 0.0005, 0.0005), Ball(u, v), shade), inside);
                float alpha = max(inside, saturate(rim * 1.1 + exp(-7.0 * beyond) * open * 1.1) * fade) * smoothstep(0.0, 0.05, open);
                return half4(color * (0.55 + 0.55 * inside), alpha);
            }
            ENDHLSL
        }
    }
}
