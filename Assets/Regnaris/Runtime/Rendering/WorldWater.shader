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
            #pragma target 3.0

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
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
                float waterEyeDepth : TEXCOORD1;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                VertexPositionInputs positionInputs =
                    GetVertexPositionInputs(input.positionOS.xyz);
                output.positionHCS = positionInputs.positionCS;
                output.positionWS = positionInputs.positionWS;
                output.waterEyeDepth = -TransformWorldToView(positionInputs.positionWS).z;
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

                // Sample the opaque seabed beneath the transparent water plane.
                // This produces real bathymetric colour falloff at coasts and
                // across shelves instead of assigning depth from a fake wave.
                float2 screenUV = input.positionHCS.xy / _ScaledScreenParams.xy;
                float sceneRawDepth = SampleSceneDepth(screenUV);
                float sceneEyeDepth = LinearEyeDepth(sceneRawDepth, _ZBufferParams);
                float seabedDepthMetres = max(0.0, sceneEyeDepth - input.waterEyeDepth);
                half bathymetryBlend = saturate(seabedDepthMetres / 2400.0);
                half depthBlend = saturate(bathymetryBlend * 0.90h + 0.05h + ripple * 0.05h);
                half3 color = lerp(_ShallowColor.rgb, _DeepColor.rgb, depthBlend);

                // Two analytic wave gradients give the flat ocean plane a
                // continuous lighting normal without adding dense mesh vertices.
                float slopeA = cos(phaseA) * _WaveScale;
                float slopeB = -sin(phaseB) * (_WaveScale * 1.7);
                float2 waveSlope = float2(
                    slopeA - slopeB * 0.41,
                    slopeA * 0.73 + slopeB);
                half3 waterNormal = normalize(half3(
                    -waveSlope.x * 280.0,
                    1.0,
                    -waveSlope.y * 280.0));

                half3 viewDirection = normalize(GetWorldSpaceViewDir(input.positionWS));
                half facing = saturate(dot(waterNormal, viewDirection));
                half fresnel = pow(1.0h - facing, 5.0h);
                color = lerp(color, half3(0.60h, 0.82h, 0.86h), fresnel * 0.28h);

                Light mainLight = GetMainLight();
                half3 halfVector = normalize(mainLight.direction + viewDirection);
                half specular = pow(saturate(dot(waterNormal, halfVector)), 64.0h);
                color += mainLight.color * specular * 0.22h;

                return half4(saturate(color), _Opacity);
            }
            ENDHLSL
        }
    }

    FallBack Off
}
