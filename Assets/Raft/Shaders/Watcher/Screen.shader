// Drawn over everything by WatcherScreen.cs: dark corners, grain, static, and fades to a colour.
Shader "Watcher/Screen"
{
    Properties
    {
        _MainTex ("Unused", 2D) = "white" {}
    }
    SubShader
    {
        Tags { "Queue" = "Overlay" "IgnoreProjector" = "True" }
        Cull Off
        ZWrite Off
        ZTest Always
        Blend One SrcAlpha          // added light, and how much of the picture is left

        Pass
        {
            CGPROGRAM
            #pragma target 3.5
            #pragma editor_sync_compilation
            #pragma vertex Vert
            #pragma fragment Frag
            #include "UnityCG.cginc"

            float4 _Fade;           // colour (linear), and how much of it
            float4 _Effects;        // x = seconds, y = grain, z = dark corners, w = static

            struct Varyings
            {
                float4 position : SV_POSITION;
                float2 uv : TEXCOORD0;
            };

            Varyings Vert(float4 vertex : POSITION, float2 uv : TEXCOORD0)
            {
                Varyings output;
                output.position = UnityObjectToClipPos(vertex);
                output.uv = uv;
                return output;
            }

            float Speck(float2 p)
            {
                float3 q = frac(p.xyx * 0.1031);
                q += dot(q, q.yzx + 33.33);
                return frac((q.x + q.y) * q.z);
            }

            float4 Frag(Varyings input) : SV_Target
            {
                float2 uv = input.uv;
                float2 c = (uv - 0.5) * float2(1.15, 1.0);
                float r = dot(c, c) * 2.2;
                float corners = saturate(smoothstep(0.18, 1.0, r) * _Effects.z);
                float speck = Speck(floor(uv * _ScreenParams.xy / 2.0) + floor(_Effects.x * 24.0) * 17.13);
                float tear = step(0.985, Speck(float2(floor(uv.y * 90.0), floor(_Effects.x * 18.0)))) * _Effects.w;
                float dark = corners + (1.0 - corners) * _Effects.y * (0.5 + r) * speck;    // grain only ever darkens
                float snow = saturate(_Effects.w * _Effects.w + tear * 0.4) * speck;
                float3 light = float3(0.55, 0.56, 0.60) * snow * (1.0 - _Fade.a) + _Fade.rgb * _Fade.a;
                float left = (1.0 - dark) * (1.0 - snow) * (1.0 - _Fade.a);
                return float4(light, left);     // blended as light, not as shades on a screen
            }
            ENDCG
        }
    }
}
