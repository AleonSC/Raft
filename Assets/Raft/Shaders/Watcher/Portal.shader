// What is behind the door once it opens.
Shader "Watcher/Portal"
{
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Opaque" "Queue" = "Geometry" }

        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }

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
                float2 position : TEXCOORD0;
            };

            Varyings Vert(float4 positionOS : POSITION)
            {
                Varyings output;
                output.positionCS = TransformObjectToHClip(positionOS.xyz);
                output.position = positionOS.xy - float2(0.0, 1.15);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float2 p = input.position;
                float t = _WatcherSky.w;
                float r = sqrt(p.x * p.x + p.y * p.y * 0.4);
                float turn = atan2(p.y, p.x) + r * 5.0 - t * 0.35;
                float swirl = Noise(Swirl(float3(sin(turn), cos(turn), r * 2.2 - t * 0.22) * 2.1, 0.6), 5, 0.6, 0.0);
                float edge = smoothstep(0.72, 1.02, max(abs(p.x) / 0.66, abs(p.y) / 1.17));
                float3 color = smoothstep(0.50, 0.82, swirl) * float3(0.085, 0.10, 0.15);
                return half4(lerp(color, float3(0.42, 0.52, 0.75), edge * edge), 1.0);
            }
            ENDHLSL
        }
    }
}
