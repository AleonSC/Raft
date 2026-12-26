// What the giant throws up when it lands: a ball that grows and thins out.
Shader "Watcher/Dust"
{
    Properties
    {
        _Tint ("Thickness (w)", Vector) = (1, 1, 1, 0)
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Transparent" "Queue" = "Transparent" "IgnoreProjector" = "True" }

        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off

            HLSLPROGRAM
            #pragma target 3.5
            #pragma editor_sync_compilation
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "WatcherCore.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _Tint;
            CBUFFER_END

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 normalWS : TEXCOORD1;
                float3 positionOS : TEXCOORD2;
            };

            Varyings Vert(float4 positionOS : POSITION, float3 normalOS : NORMAL)
            {
                Varyings output;
                output.positionWS = TransformObjectToWorld(positionOS.xyz);
                output.positionCS = TransformWorldToHClip(output.positionWS);
                output.normalWS = TransformObjectToWorldNormal(normalOS);
                output.positionOS = positionOS.xyz;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float3 view = normalize(_WorldSpaceCameraPos - input.positionWS);
                float facing = abs(dot(normalize(input.normalWS), view));
                float height = input.positionOS.y * 0.5 + 0.5;
                float puffs = Noise(input.positionOS * 3.2, 5, 0.6, 0.0);
                float thick = smoothstep(0.42, 1.0, puffs + facing * 0.5 - height * 0.5) * _Tint.w;
                return half4(lerp(_WatcherFog.rgb, float3(0.046, 0.036, 0.035), 0.7), thick);
            }
            ENDHLSL
        }
    }
}
