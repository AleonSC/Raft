// The shaft under the chest. No sunlight or scene lights reach it, so it brings its own: what little
// daylight falls in from above, and a lamp in every piece, on and on. Chute.cs sets the globals.
Shader "Raft/Chute"
{
    Properties
    {
        [NoScaleOffset] _BaseMap ("Albedo", 2D) = "gray" {}
        [NoScaleOffset][Normal] _BumpMap ("Normals", 2D) = "bump" {}
        [NoScaleOffset] _MaskMap ("Mask (R lamp glass, G occlusion, A smoothness)", 2D) = "black" {}
        _LampColor ("Lamp Color", Color) = (1, 0.77, 0.50, 1)
        _Relief ("Relief", Range(0, 1)) = 0.5
        _LampStrength ("Lamp Strength", Range(0, 2)) = 0.75
        _Flicker ("Lamp Flicker", Range(0, 1)) = 0.16
        _Daylight ("Daylight", Range(0, 4)) = 1.6
        _Darkness ("Distance at which it gets dark", Float) = 42
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Opaque" "Queue" = "Geometry" }

        HLSLINCLUDE
        #pragma target 3.5
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            half4 _LampColor;
            float _Relief;
            float _LampStrength;
            float _Flicker;
            float _Daylight;
            float _Darkness;
        CBUFFER_END
        ENDHLSL

        Pass
        {
            Name "Chute"
            Tags { "LightMode" = "UniversalForward" }

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "OceanCore.hlsl"

            float4 _ChuteTop;       // xyz = middle of the opening, w = distance at which the pieces end
            float4 _ChuteLamp;      // xyz = the first flame, w = distance from one lamp to the next

            TEXTURE2D(_BaseMap);    SAMPLER(sampler_BaseMap);
            TEXTURE2D(_BumpMap);    SAMPLER(sampler_BumpMap);
            TEXTURE2D(_MaskMap);    SAMPLER(sampler_MaskMap);

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float4 tangentOS : TANGENT;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 normalWS : TEXCOORD1;
                float4 tangentWS : TEXCOORD2;
                float2 uv : TEXCOORD3;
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
                output.tangentWS = float4(TransformObjectToWorldDir(input.tangentOS.xyz), input.tangentOS.w * GetOddNegativeScale());
                output.uv = input.uv;
                return output;
            }

            float Flame(float lamp)
            {
                float t = _RaftTime.x + lamp * 17.3;
                return 1.0 - _Flicker * (0.5 + 0.5 * sin(t * 7.1 + 2.0 * sin(t * 3.7)) * sin(t * 2.3));
            }

            // Light from one lamp: straight from the flame, and thrown back by the walls around it.
            float3 Lamp(float lamp, float3 position, float3 normal, float3 view, float smoothness)
            {
                float3 to = _ChuteLamp.xyz - float3(0.0, lamp * _ChuteLamp.w, 0.0) - position;
                float square = dot(to, to);
                float3 direction = to * rsqrt(max(square, 1e-4));
                float facing = dot(normal, direction);
                float straight = saturate(facing * 0.9 + 0.1) / (square + 0.03);
                float thrownBack = 0.8 * exp(-0.75 * abs(to.y)) * (0.7 + 0.3 * facing);
                float power = exp2(2.0 + 6.0 * smoothness);
                float gleam = pow(saturate(dot(normal, normalize(direction + view))), power) * power * 0.02;
                // Lamps are lit from the opening down; there are none above it.
                return step(-0.5, lamp) * Flame(lamp) * float3(straight, thrownBack, straight * gleam);
            }

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);

                float3 position = input.positionWS;
                float3 toCamera = _WorldSpaceCameraPos - position;
                float dist = length(toCamera);
                float3 view = toCamera / dist;

                float3 n = normalize(input.normalWS);
                float3 t = normalize(input.tangentWS.xyz);
                float3 bump = UnpackNormal(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, input.uv));
                bump.xy *= _Relief;
                n = normalize(bump.x * t + bump.y * cross(n, t) * input.tangentWS.w + bump.z * n);
                float3 albedo = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, input.uv).rgb;
                float4 mask = SAMPLE_TEXTURE2D(_MaskMap, sampler_MaskMap, input.uv);
                float glass = saturate(mask.r * 2.0 - 1.0);     // iron is marked too, more faintly

                // The nearest lamp and its neighbours; the rest are too far away to matter.
                float nearest = round((_ChuteLamp.y - position.y) / _ChuteLamp.w);
                float3 lamps = Lamp(nearest - 1.0, position, n, view, mask.a)
                             + Lamp(nearest, position, n, view, mask.a)
                             + Lamp(nearest + 1.0, position, n, view, mask.a);
                float3 light = _LampColor.rgb * _LampStrength * (lamps.x * lerp(0.35, 1.0, mask.g) + lamps.y * mask.g);

                // The opening is a small bright window overhead.
                float3 up = _ChuteTop.xyz - position;
                float square = dot(up, up);
                float3 toSky = up * rsqrt(square);
                float opening = 0.42 * saturate(dot(n, toSky) * 0.8 + 0.2) * saturate(toSky.y) / (3.14 * square + 0.42);
                light += _Daylight * opening * mask.g * lerp(_RaftSkyHorizon.rgb, _RaftSkyZenith.rgb, 0.4);

                // The sun only just looks over the edge.
                float shadow = MainLightRealtimeShadow(TransformWorldToShadowCoord(position)) * (1.0 - smoothstep(0.7, 1.4, up.y));
                light += _RaftSunColor.rgb * saturate(dot(n, _RaftSunDirection.xyz)) * shadow;

                float3 color = albedo * light + _LampColor.rgb * _LampStrength * lamps.z * mask.g * saturate(4.0 * albedo.g);
                color = lerp(color, albedo * _LampColor.rgb * 5.0 * Flame(nearest), glass);

                // Everything sinks into the dark long before the pieces end.
                float end = _ChuteTop.w;
                color *= exp(-dist / _Darkness) * (1.0 - smoothstep(0.7 * end, 0.95 * end, dist));

                // Past that the way out is just a star. It keeps its size, but never gets smaller than a pixel.
                float2 aside = (_WorldSpaceCameraPos.xz - _ChuteTop.xz) + view.xz / min(view.y, -1e-4) * (_ChuteTop.y - _WorldSpaceCameraPos.y);
                float pixel = max(max(length(ddx(aside)), length(ddy(aside))), 1e-4);
                float radius = 0.32;
                float star = saturate((max(radius, pixel * 0.7) - length(aside)) / pixel + 0.5) * min(1.0, radius * radius / (0.49 * pixel * pixel) + 0.15);
                color += step(0.97 * end, dist) * step(view.y, -0.5) * star * _RaftSkyHorizon.rgb;
                return half4(color, 1.0);
            }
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

            struct Attributes
            {
                float4 positionOS : POSITION;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            Varyings Vert(Attributes input)
            {
                Varyings output = (Varyings)0;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(output);
                output.positionCS = TransformWorldToHClip(TransformObjectToWorld(input.positionOS.xyz));
                return output;
            }

            half Frag(Varyings input) : SV_Target
            {
                return input.positionCS.z;
            }
            ENDHLSL
        }
    }
}
