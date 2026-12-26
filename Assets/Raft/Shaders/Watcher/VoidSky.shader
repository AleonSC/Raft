Shader "Watcher/Void Sky"
{
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Background" "RenderType" = "Background" "PreviewType" = "Skybox" }
        Cull Off
        ZWrite Off

        Pass
        {
            Name "Sky"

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
                float3 direction : TEXCOORD0;
            };

            Varyings Vert(float4 positionOS : POSITION)
            {
                Varyings output;
                output.positionCS = TransformObjectToHClip(positionOS.xyz);
                output.direction = positionOS.xyz;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float3 dir = normalize(input.direction);
                float star = smoothstep(0.80, 0.88, Noise(dir * 260.0, 1, 0.5, 0.0)) * smoothstep(0.02, 0.35, dir.y);
                float cloud = smoothstep(0.50, 0.85, Noise(Swirl(dir * 2.2, 1.0), 6, 0.62, 0.0));
                float3 color = lerp(_WatcherFog.rgb, 0.0, smoothstep(-0.02, 0.30, dir.y));
                color += cloud * 0.8 * float3(0.010, 0.011, 0.018) + star * float3(0.30, 0.33, 0.40);
                return half4(color, 1.0);
            }
            ENDHLSL
        }
    }
}
