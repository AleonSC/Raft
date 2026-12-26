// Two pinpricks that can be made out from far away: never drawn smaller than a pixel.
Shader "Watcher/Scour Eyes"
{
    Properties
    {
        _Burn ("Burnt", Range(0, 1)) = 0
    }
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

            CBUFFER_START(UnityPerMaterial)
                float _Burn;
            CBUFFER_END

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float brightness : TEXCOORD0;
            };

            Varyings Vert(float4 positionOS : POSITION, float3 normalOS : NORMAL)
            {
                const float Radius = 0.005;
                float3 position = TransformObjectToWorld(positionOS.xyz);
                float dist = distance(position, _WorldSpaceCameraPos);
                float pixel = dist * 2.0 / (abs(UNITY_MATRIX_P._m11) * _ScreenParams.y);
                float radius = max(Radius, 0.75 * pixel);
                position += TransformObjectToWorldDir(normalOS) * (radius - Radius);

                Varyings output;
                output.positionCS = TransformWorldToHClip(position);
                output.brightness = (0.07 + min(dist * dist * 0.010, 22.0)) * (Radius * Radius) / (radius * radius) * (1.0 - _Burn) * (1.0 - _Burn);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target { return half4(float3(0.75, 0.82, 0.72) * input.brightness, 1.0); }
            ENDHLSL
        }
    }
}
