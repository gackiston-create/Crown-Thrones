Shader "Regnaris/WorldWater"
{
    Properties
    {
        _ShallowColor ("Shallow Water", Color) = (0.10, 0.36, 0.43, 0.92)
        _DeepColor ("Deep Water", Color) = (0.015, 0.10, 0.19, 0.97)
        _WaveScale ("Wave Scale", Float) = 0.00018
        _WaveSpeed ("Wave Speed", Float) = 0.12
        _Opacity ("Opacity", Range(0, 1)) = 0.94
    }

    SubShader
    {
        Tags
        {
            "RenderPipeline" = "UniversalPipeline"
            "RenderType" = "Transparent"
            "Queue" = "Transparent"
        }

        Pass
        {
            Name "WaterSurface"
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            ZTest LEqual
            Cull Back

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma target 2.0

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            float4 _RegnarisWorldOrigin;

            CBUFFER_START(UnityPerMaterial)
                half4 _ShallowColor;
                half4 _DeepColor;
                float _WaveScale;
                float _WaveSpeed;
                half _Opacity;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
            };

            struct Varyings
            {
                float4 positionHCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                VertexPositionInputs positionInputs =
                    GetVertexPositionInputs(input.positionOS.xyz);
                output.positionHCS = positionInputs.positionCS;
                output.positionWS = positionInputs.positionWS;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float2 stablePosition = input.positionWS.xz + _RegnarisWorldOrigin.xy;
                float phaseA = (stablePosition.x + stablePosition.y * 0.73) *
                               _WaveScale + _Time.y * _WaveSpeed;
                float phaseB = (stablePosition.y - stablePosition.x * 0.41) *
                               (_WaveScale * 1.7) - _Time.y * (_WaveSpeed * 0.68);

                half ripple = (sin(phaseA) + cos(phaseB)) * 0.5h;
                half depthBlend = saturate(0.52h + ripple * 0.18h);
                half3 color = lerp(_DeepColor.rgb, _ShallowColor.rgb, depthBlend);

                half3 viewDirection = normalize(GetWorldSpaceViewDir(input.positionWS));
                half fresnel = pow(1.0h - saturate(viewDirection.y), 3.0h);
                color = lerp(color, half3(0.60h, 0.82h, 0.86h), fresnel * 0.24h);

                return half4(color, _Opacity);
            }
            ENDHLSL
        }
    }

    FallBack Off
}
