// The giant: a dark shape standing in the haze. WatcherGiant.cs poses it by moving its bones. Every
// vertex names up to four of them: the whole part of a uv number is the bone, the rest nine tenths of its share.
Shader "Watcher/Giant"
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

            float4x4 _GiantBones[19];       // must match WatcherGiant.Bones

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float2 bonesA : TEXCOORD0;
                float2 bonesB : TEXCOORD1;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 normalWS : TEXCOORD1;
            };

            Varyings Vert(Attributes input)
            {
                float4 code = float4(input.bonesA, input.bonesB);
                float4 bone = floor(code);
                float4 share = (code - bone) / 0.9;
                share /= max(dot(share, 1.0), 1e-4);
                float4x4 pose = share.x * _GiantBones[(int)bone.x] + share.y * _GiantBones[(int)bone.y]
                              + share.z * _GiantBones[(int)bone.z] + share.w * _GiantBones[(int)bone.w];
                float3 position = mul(pose, float4(input.positionOS.xyz, 1.0)).xyz;
                float3 normal = mul((float3x3)pose, input.normalOS);

                Varyings output;
                output.positionWS = TransformObjectToWorld(position);
                output.positionCS = TransformWorldToHClip(output.positionWS);
                output.normalWS = TransformObjectToWorldNormal(normal);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                // Just enough shape that it reads as a body, never as a face.
                float side = dot(normalize(input.normalWS), float3(GiantBearing.y * 0.8, 0.6, -GiantBearing.x * 0.8));
                float3 dark = lerp(float3(0.0009, 0.0011, 0.0016), float3(0.0016, 0.0006, 0.0007), _WatcherSky.x);
                dark = lerp(dark, float3(0.0042, 0.0048, 0.0062), smoothstep(0.2, 1.0, side) * 0.55);
                float mist = exp(-0.022 * max(input.positionWS.y + 4.0, 0.0));
                return half4(lerp(dark, _WatcherFog.rgb, mist), 1.0);
            }
            ENDHLSL
        }
    }
}
