Shader "Raft/Sky"
{
    Properties
    {
        [NoScaleOffset] _NoiseMap ("Noise (G clouds, B cloud detail)", 2D) = "gray" {}
    }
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
            #pragma vertex Vert
            #pragma fragment Frag

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "OceanCore.hlsl"

            TEXTURE2D(_NoiseMap);   SAMPLER(sampler_NoiseMap);

            struct Attributes
            {
                float4 positionOS : POSITION;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 direction : TEXCOORD0;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            Varyings Vert(Attributes input)
            {
                Varyings output = (Varyings)0;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(output);
                output.positionCS = TransformObjectToHClip(input.positionOS.xyz);
                output.direction = input.positionOS.xyz;
                return output;
            }

            float4 Hash(float3 p)
            {
                float4 q = frac(p.xyzx * float4(0.1031, 0.1030, 0.0973, 0.1099));
                q += dot(q, q.wzxy + 33.33);
                return frac((q.xxyz + q.yzzw) * q.zywx);
            }

            // One star at most in every cell of a cube around the viewer, drawn no smaller than a pixel.
            float3 Stars(float3 dir, float pixel)
            {
                const float Cells = 44.0;
                float3 size = abs(dir);
                float3 face = size.x > max(size.y, size.z) ? dir.yzx : size.y > size.z ? dir.zxy : dir;
                float2 grid = face.xy / abs(face.z) * Cells;
                float side = (size.x > max(size.y, size.z) ? 0.0 : size.y > size.z ? 2.0 : 4.0) + step(0.0, face.z);
                float4 random = Hash(float3(floor(grid) + 100.0, side * 7.0 + 1.0));

                float2 star = floor(grid) + 0.15 + 0.7 * random.xy;
                float3 there = normalize(float3(star / Cells, sign(face.z)));
                float away = length(cross(normalize(face), there));
                float blur = max(0.0007, 0.62 * pixel);
                float glow = exp(-away * away / (2.0 * blur * blur)) * min(1.0, 0.0011 * 0.0011 / (blur * blur));

                float brightness = min(0.034 * pow(1.0 - random.z + 1e-5, -0.8), 5.0);      // few bright ones, many faint
                float twinkle = 1.0 + 0.35 * exp(-3.0 * max(dir.y, 0.0)) * sin(_RaftTime.x * (3.0 + 5.0 * random.w) + 40.0 * random.x);
                return glow * brightness * twinkle * lerp(float3(1.0, 0.80, 0.62), float3(0.72, 0.84, 1.0), random.w);
            }

            // xyz = colour, w = how much of what is behind it can be seen
            float4 Moon(float3 dir)
            {
                const float Radius = 0.021;
                float3 middle = _RaftSunDirection.xyz;
                float3 right = normalize(cross(float3(0.0, 1.0, 0.0), middle));
                float2 p = float2(dot(dir, right), dot(dir, cross(middle, right))) / Radius;
                float edge = length(p);
                float soft = max(fwidth(edge), 1e-3);
                float disc = saturate((1.0 - edge) / soft + 0.5) * step(0.0, dot(dir, middle));
                float seas = SAMPLE_TEXTURE2D_LOD(_NoiseMap, sampler_NoiseMap, p * 0.055 + float2(0.31, 0.62), 0).g;
                float3 color = float3(1.0, 0.95, 0.86) * lerp(1.7, 0.8, smoothstep(0.45, 0.66, seas)) * (0.75 + 0.25 * sqrt(saturate(1.0 - edge * edge)));
                return float4(color * disc, 1.0 - disc);
            }

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float3 dir = normalize(input.direction);
                float2 uv = CloudUV(dir);
                float2 noise = float2(SAMPLE_TEXTURE2D_LOD(_NoiseMap, sampler_NoiseMap, uv, 0).g,
                                      SAMPLE_TEXTURE2D_LOD(_NoiseMap, sampler_NoiseMap, uv * 3.1, 0).b);
                float3 color = SkyColor(dir, noise) + SunDisc(dir);
                if (_RaftNight.x > 0.0)
                {
                    float clear = (1.0 - CloudCover(dir, noise)) * _RaftNight.x;
                    float4 moon = Moon(dir);
                    float band = dot(dir, normalize(float3(0.62, 0.35, 0.70)));
                    float haze = SAMPLE_TEXTURE2D_LOD(_NoiseMap, sampler_NoiseMap, dir.xz * 0.45 + 0.2, 0).g;
                    float3 milkyWay = float3(0.013, 0.016, 0.024) * exp(-band * band * 14.0) * smoothstep(0.25, 0.75, haze);
                    float3 stars = (Stars(dir, length(fwidth(dir))) + milkyWay) * smoothstep(0.0, 0.22, dir.y);
                    color += clear * (moon.rgb + stars * moon.w);
                }
                return half4(color, 1.0);
            }
            ENDHLSL
        }
    }
}
