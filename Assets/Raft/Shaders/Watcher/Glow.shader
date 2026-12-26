// Lamp glass and the runes on the door: nothing but light. WatcherView.cs sets the tint of each one.
// With Haze at 1 it is the far ground instead, which has already sunk into the haze.
Shader "Watcher/Glow"
{
    Properties
    {
        _Tint ("Colour (w = brightness)", Vector) = (1, 0.42, 0.12, 0.02)
        _Haze ("Haze", Range(0, 1)) = 0
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Opaque" "Queue" = "Geometry" }

        HLSLINCLUDE
        #pragma target 3.5
        #pragma editor_sync_compilation
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "WatcherCore.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _Tint;
            float _Haze;
        CBUFFER_END

        float4 Vert(float4 positionOS : POSITION) : SV_POSITION { return TransformObjectToHClip(positionOS.xyz); }
        ENDHLSL

        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            half4 Frag() : SV_Target { return half4(lerp(_Tint.rgb * _Tint.w * 12.0, _WatcherFog.rgb, _Haze), 1.0); }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ColorMask R

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            half Frag(float4 position : SV_POSITION) : SV_Target { return position.z; }
            ENDHLSL
        }
    }
}
