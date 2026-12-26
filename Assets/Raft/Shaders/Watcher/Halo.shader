// The glow in the air around a lamp (a ball), and the beam over the door (a tube, brightest at the bottom).
Shader "Watcher/Halo"
{
    Properties
    {
        _Tint ("Colour (w = brightness)", Vector) = (1, 0.40, 0.12, 0.05)
        [Toggle(_BEAM)] _Beam ("Is the Beam", Float) = 0
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Transparent" "Queue" = "Transparent" "IgnoreProjector" = "True" }

        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }
            Blend One One
            ZWrite Off

            HLSLPROGRAM
            #pragma target 3.5
            #pragma editor_sync_compilation
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma shader_feature_local_fragment _BEAM
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "WatcherCore.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _Tint;
                float _Beam;
            CBUFFER_END

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 normalWS : TEXCOORD1;
                float height : TEXCOORD2;
            };

            Varyings Vert(float4 positionOS : POSITION, float3 normalOS : NORMAL)
            {
                Varyings output;
                output.positionWS = TransformObjectToWorld(positionOS.xyz);
                output.positionCS = TransformWorldToHClip(output.positionWS);
                output.normalWS = TransformObjectToWorldNormal(normalOS);
                output.height = positionOS.y;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float3 toCamera = _WorldSpaceCameraPos - input.positionWS;
                float dist = length(toCamera);
                float facing = saturate(dot(normalize(input.normalWS), toCamera / dist));
            #if defined(_BEAM)
                float drift = Noise(float3(0.0, 0.0, input.height * 9.0 - _WatcherSky.w * 0.12) * 1.5, 2, 0.55, 0.0);
                float glow = pow(facing, 3.0) * pow(saturate(1.0 - input.height), 2.2) * (0.5 + drift) * exp(-dist * 0.003);
            #else
                float away = sqrt(saturate(1.0 - facing * facing));
                float glow = (pow(1.0 - away, 2.6) + exp(-9.0 * away) * 1.6) * exp(-dist * 0.0035);
            #endif
                return half4(_Tint.rgb * (_Tint.w * glow), 0.0);
            }
            ENDHLSL
        }
    }
}
