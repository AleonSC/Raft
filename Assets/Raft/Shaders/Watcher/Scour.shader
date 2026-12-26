// A Scour: tar-black, with skin showing on the face and hands (u says how much). Held in the
// flashlight it burns away, from _Burn 0 to 1.
Shader "Watcher/Scour"
{
    Properties
    {
        _Burn ("Burnt", Range(0, 1)) = 0
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "TransparentCutout" "Queue" = "AlphaTest" }

        HLSLINCLUDE
        #pragma target 3.5
        #pragma editor_sync_compilation
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "WatcherCore.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float _Burn;
        CBUFFER_END

        struct Attributes
        {
            float4 positionOS : POSITION;
            float3 normalOS : NORMAL;
            float2 uv : TEXCOORD0;
        };

        struct Varyings
        {
            float4 positionCS : SV_POSITION;
            float3 positionWS : TEXCOORD0;
            float3 normalWS : TEXCOORD1;
            float3 positionOS : TEXCOORD2;
            float pale : TEXCOORD3;
        };

        Varyings Place(Attributes input)
        {
            Varyings output = (Varyings)0;
            output.positionWS = TransformObjectToWorld(input.positionOS.xyz);
            output.positionCS = TransformWorldToHClip(output.positionWS);
            output.normalWS = TransformObjectToWorldNormal(input.normalOS);
            output.positionOS = input.positionOS.xyz;
            output.pale = input.uv.x;
            return output;
        }

        // How far a spot is from being burnt through; what is below zero is gone.
        float Left(float3 positionOS)
        {
            if (_Burn <= 0.0) return 1.0;
            return smoothstep(0.28, 0.72, Noise(positionOS * 9.0, 5, 0.62, 0.0)) - (_Burn * 1.40 - 0.24);
        }
        ENDHLSL

        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }

            HLSLPROGRAM
            #pragma vertex Place
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _CLUSTER_LIGHT_LOOP
            #include "WatcherLighting.hlsl"

            half4 Frag(Varyings input) : SV_Target
            {
                float left = Left(input.positionOS);
                clip(left);

                float3 p = input.positionOS;
                float footprint = max(length(ddx(p)), length(ddy(p)));
                float wet = Noise(p * 34.0, 4, 0.6, footprint * 34.0);
                float vein = smoothstep(0.0, 0.035, abs(Noise(p * 21.0, 3, 0.55, footprint * 21.0) - 0.5));
                float3 skin = lerp(float3(0.060, 0.022, 0.022), float3(0.205, 0.180, 0.162), vein);
                float3 tar = lerp(float3(0.0045, 0.0040, 0.0045), float3(0.020, 0.016, 0.016), smoothstep(0.3, 0.7, wet));

                Matter m;
                m.albedo = lerp(tar, skin, input.pale * lerp(0.30, 1.0, smoothstep(0.2, 0.6, wet)));
                m.roughness = lerp(0.46, 0.85, smoothstep(0.3, 0.7, wet));
                m.shine = 0.022;
                float height = wet + Noise(p * 150.0, 4, 0.7, footprint * 150.0) * 0.6;
                m.normal = Bump(input.positionWS, normalize(input.normalWS), height * 0.010, 0.9);

                float3 color = Shade(m, input.positionWS, input.positionCS);
                float edge = _Burn > 0.0 ? 1.0 - smoothstep(0.01, 0.16, left) : 0.0;
                return half4(lerp(color, float3(9.0, 2.7, 0.63), edge), 1.0);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode" = "ShadowCaster" }
            ColorMask 0

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "WatcherShadow.hlsl"

            Varyings Vert(Attributes input)
            {
                Varyings output = Place(input);
                output.positionCS = ShadowPosition(output.positionWS, output.normalWS);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                clip(Left(input.positionOS));
                return 0;
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ColorMask R

            HLSLPROGRAM
            #pragma vertex Place
            #pragma fragment Frag

            half Frag(Varyings input) : SV_Target
            {
                clip(Left(input.positionOS));
                return input.positionCS.z;
            }
            ENDHLSL
        }
    }
}
