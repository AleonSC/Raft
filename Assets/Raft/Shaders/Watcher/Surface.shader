// Stone, bark, iron, wood, dead grass and the ground: two colours, noise to choose between them, and
// the same noise again to roughen the surface.
Shader "Watcher/Surface"
{
    Properties
    {
        _ColorA ("One Colour", Vector) = (0.05, 0.05, 0.05, 0)
        _ColorB ("The Other", Vector) = (0.15, 0.15, 0.15, 0)
        _Stretch ("Noise per Metre (w = octaves)", Vector) = (1.6, 1.6, 1.6, 5)
        _Choice ("Noise at A, at B (z = noise roughness)", Vector) = (0, 1, 0.65, 0)
        _Grain ("Finer Noise per Metre (y = share, z = octaves)", Vector) = (0, 0, 0, 0)
        _Bump ("Bumps (x = strength, y = metres)", Vector) = (0, 0, 0, 0)
        _Roughness ("Roughness", Range(0, 1)) = 0.7
        _Shine ("Shine", Range(0, 0.5)) = 0
        [Toggle(_GROUND)] _Ground ("Is the Ground", Float) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Cull", Float) = 2
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Opaque" "Queue" = "Geometry" }
        Cull [_Cull]

        HLSLINCLUDE
        #pragma target 3.5
        #pragma editor_sync_compilation
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _ColorA;
            float4 _ColorB;
            float4 _Stretch;
            float4 _Choice;
            float4 _Grain;
            float4 _Bump;
            float _Roughness;
            float _Shine;
            float _Ground;
            float _Cull;
        CBUFFER_END

        struct Attributes
        {
            float4 positionOS : POSITION;
            float3 normalOS : NORMAL;
            UNITY_VERTEX_INPUT_INSTANCE_ID
        };
        ENDHLSL

        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            #pragma shader_feature_local_fragment _GROUND
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _CLUSTER_LIGHT_LOOP
            #include "WatcherLighting.hlsl"

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 normalWS : TEXCOORD1;
                float3 positionOS : TEXCOORD2;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            Varyings Vert(Attributes input)
            {
                Varyings output = (Varyings)0;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(output);
                output.positionWS = TransformObjectToWorld(input.positionOS.xyz);
                output.positionCS = TransformWorldToHClip(output.positionWS);
                output.normalWS = TransformObjectToWorldNormal(input.normalOS);
                output.positionOS = input.positionOS.xyz;
                return output;
            }

            half4 Frag(Varyings input, FRONT_FACE_TYPE face : FRONT_FACE_SEMANTIC) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float3 position = input.positionWS;
                float footprint = max(length(ddx(position)), length(ddy(position)));

                Matter m;
                m.normal = normalize(input.normalWS) * (IS_FRONT_VFACE(face, 1.0, -1.0));
                m.roughness = _Roughness;
                m.shine = _Shine;
                float height;
            #if defined(_GROUND)
                // Bare earth and thin moss, with grit in it. It repeats every 500 m, like the field, so that
                // it stays put when a square of ground is moved to the other side of the player.
                float3 p = float3(frac(position.xz / 500.0 + 0.5), 0.0);
                float patches = Noise(p * 26.0, 4, 0.55, footprint * 0.052, 26);
                float grit = Noise(p * 420.0, 4, 0.65, footprint * 0.84, 420);
                m.albedo = lerp(_ColorA.rgb, _ColorB.rgb, smoothstep(0.42, 0.62, patches));
                m.albedo = lerp(m.albedo, float3(0.085, 0.078, 0.066), smoothstep(0.35, 0.75, grit));
                height = grit * 0.7 + Noise(p * 1500.0, 2, 0.55, footprint * 3.0, 1500) * 0.3;
            #else
                float most = max(_Stretch.x, max(_Stretch.y, _Stretch.z));
                float choice = Noise(input.positionOS * _Stretch.xyz, (int)_Stretch.w, _Choice.z, footprint * most);
                m.albedo = lerp(_ColorA.rgb, _ColorB.rgb, saturate((choice - _Choice.x) / (_Choice.y - _Choice.x)));
                height = choice;
                if (_Grain.y > 0.0)
                    height = lerp(choice, Noise(input.positionOS * _Grain.x, (int)_Grain.z, 0.7, footprint * _Grain.x), _Grain.y);
            #endif
                if (_Bump.x > 0.0) m.normal = Bump(position, m.normal, height * _Bump.y, _Bump.x);
                return half4(Shade(m, position, input.positionCS), 1.0);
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
            #pragma multi_compile_instancing
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "WatcherShadow.hlsl"

            float4 Vert(Attributes input) : SV_POSITION
            {
                UNITY_SETUP_INSTANCE_ID(input);
                return ShadowPosition(TransformObjectToWorld(input.positionOS.xyz), TransformObjectToWorldNormal(input.normalOS));
            }

            half4 Frag() : SV_Target { return 0; }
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
            #pragma multi_compile_instancing

            float4 Vert(Attributes input) : SV_POSITION
            {
                UNITY_SETUP_INSTANCE_ID(input);
                return TransformObjectToHClip(input.positionOS.xyz);
            }

            half Frag(float4 position : SV_POSITION) : SV_Target { return position.z; }
            ENDHLSL
        }
    }
}
