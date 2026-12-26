Shader "Raft/Ocean"
{
    Properties
    {
        _DeepColor ("Deep Color", Color) = (0.055, 0.25, 0.34, 1)
        _ScatterColor ("Scatter Color", Color) = (0.10, 0.55, 0.55, 1)
        _FoamColor ("Foam Color", Color) = (0.95, 0.98, 1, 1)
        [NoScaleOffset][Normal] _RippleMap ("Ripple Normals", 2D) = "bump" {}
        [NoScaleOffset] _NoiseMap ("Noise (R foam, G clouds, B cloud detail)", 2D) = "gray" {}
        _RippleStrength ("Ripple Strength", Range(0, 2)) = 1
        _Refraction ("Refraction", Range(0, 0.1)) = 0.03
    }
    SubShader
    {
        // Drawn just before transparents: it needs the depth and colour of what is behind it.
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Transparent" "Queue" = "Transparent-100" "IgnoreProjector" = "True" }

        Pass
        {
            Name "Ocean"
            Tags { "LightMode" = "UniversalForward" }
            ZWrite On
            Cull Back

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareOpaqueTexture.hlsl"
            #include "OceanCore.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _DeepColor;
                half4 _ScatterColor;
                half4 _FoamColor;
                float _RippleStrength;
                float _Refraction;
            CBUFFER_END

            float4 _OceanHole;      // xy = where, z = how wide: no water in the shaft under the chest
            float4x4 _OceanBoat;    // from the world to the hull of the boat: no water in there either

            TEXTURE2D(_RippleMap);  SAMPLER(sampler_RippleMap);
            TEXTURE2D(_NoiseMap);   SAMPLER(sampler_NoiseMap);

            struct Attributes
            {
                float4 positionOS : POSITION;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float2 restXZ : TEXCOORD1;      // where this bit of water sits when the sea is flat
                UNITY_VERTEX_OUTPUT_STEREO
            };

            Varyings Vert(Attributes input)
            {
                Varyings output = (Varyings)0;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(output);

                float3 rest = TransformObjectToWorld(input.positionOS.xyz);
                float dist = distance(rest.xz, _WorldSpaceCameraPos.xz);
                float3 offset = OceanDisplacement(rest.xz) * (1.0 - smoothstep(400.0, 1600.0, dist));

                output.restXZ = rest.xz;
                output.positionWS = rest + offset;
                output.positionCS = TransformWorldToHClip(output.positionWS);
                return output;
            }

            float2 Ripple(float2 uv)
            {
                float3 n = UnpackNormal(SAMPLE_TEXTURE2D(_RippleMap, sampler_RippleMap, uv));
                return -n.xy / max(n.z, 0.3);
            }

            float ViewDistance(float2 uv, float cosine)
            {
                return LinearEyeDepth(SampleSceneDepth(uv), _ZBufferParams) / cosine;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                clip(distance(input.positionWS.xz, _OceanHole.xy) - _OceanHole.z);
                float4 inHull = mul(_OceanBoat, float4(input.positionWS, 1.0));
                clip(inHull.w * InsideHull(inHull.xyz) > 0.5 ? -1.0 : 1.0);

                float2 xz = input.restXZ;
                float t = _RaftTime.x;
                float3 toCamera = _WorldSpaceCameraPos - input.positionWS;

                OceanInput o = (OceanInput)0;
                o.dist = length(toCamera);
                o.view = toCamera / o.dist;
                o.footprint = max(length(ddx(xz)), length(ddy(xz)));
                o.waveSlope = OceanSlope(xz, o.footprint);
                o.rippleSlope = _RippleStrength * (
                    0.55 * Ripple(xz / 13.0 + t * float2(0.021, 0.009)) +
                    0.50 * Ripple(xz.yx / 4.7 + t * float2(-0.017, 0.043)).yx +
                    0.38 * Ripple(xz / 1.55 + t * float2(0.083, -0.061)));
                o.crest = input.positionWS.y;
                o.shadow = lerp(MainLightRealtimeShadow(TransformWorldToShadowCoord(input.positionWS)), 1.0,
                                GetMainLightShadowFade(input.positionWS));

                // Bend what is seen through the water, but never pick up things in front of it.
                float2 screenUV = GetNormalizedScreenSpaceUV(input.positionCS);
                float cosine = max(dot(-o.view, -UNITY_MATRIX_V[2].xyz), 0.05);
                float straight = ViewDistance(screenUV, cosine) - o.dist;
                float2 bentUV = screenUV + (o.rippleSlope + o.waveSlope.xy) * _Refraction * saturate(straight * 2.0);
                float bent = ViewDistance(bentUV, cosine) - o.dist;
                bool useBent = bent > 0.0;
                o.thickness = max(useBent ? bent : straight, 0.0);
                o.behind = SampleSceneColor(useBent ? bentUV : screenUV);

                float2 foamUV = xz / 2.6 + o.rippleSlope * 0.05;
                o.foamNoise = 0.6 * SAMPLE_TEXTURE2D(_NoiseMap, sampler_NoiseMap, foamUV + t * 0.012).r
                            + 0.4 * SAMPLE_TEXTURE2D(_NoiseMap, sampler_NoiseMap, foamUV.yx * 2.3 - t * 0.017).r;

                float variance = OceanVariance(o.waveSlope.w, o.footprint);
                float3 mirror = OceanReflection(o.view, OceanNormal(o.waveSlope, o.rippleSlope), variance);
                float2 cloudUV = CloudUV(mirror);
                o.cloudNoise = float2(SAMPLE_TEXTURE2D_LOD(_NoiseMap, sampler_NoiseMap, cloudUV, 3).g,
                                      SAMPLE_TEXTURE2D_LOD(_NoiseMap, sampler_NoiseMap, cloudUV * 3.1, 3).b);
                o.cloudNoise = lerp(0.45, o.cloudNoise, 0.65);  // choppy water blurs its reflections

                o.deepColor = _DeepColor.rgb;
                o.scatterColor = _ScatterColor.rgb;
                o.foamColor = _FoamColor.rgb;
                return half4(ShadeOcean(o), 1.0);
            }
            ENDHLSL
        }
    }
}
