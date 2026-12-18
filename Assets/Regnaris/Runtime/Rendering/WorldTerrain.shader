Shader "Regnaris/WorldTerrain"
{
    Properties
    {
        _LowColor ("Low Elevation", Color) = (0.18, 0.30, 0.19, 1)
        _HighColor ("High Elevation", Color) = (0.62, 0.60, 0.49, 1)
        _SnowColor ("Summit", Color) = (0.82, 0.84, 0.82, 1)
        _HeightScale ("Height Blend Scale", Float) = 0.0008
    }

    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Opaque" "Queue" = "Geometry" }

        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma target 2.0

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _LowColor;
                half4 _HighColor;
                half4 _SnowColor;
                float _HeightScale;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
            };

            struct Varyings
            {
                float4 positionHCS : SV_POSITION;
                half3 normalWS : TEXCOORD0;
                float heightBlend : TEXCOORD1;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                VertexPositionInputs positionInputs = GetVertexPositionInputs(input.positionOS.xyz);
                VertexNormalInputs normalInputs = GetVertexNormalInputs(input.normalOS);
                output.positionHCS = positionInputs.positionCS;
                output.normalWS = NormalizeNormalPerVertex(normalInputs.normalWS);
                output.heightBlend = saturate(input.positionOS.y * _HeightScale);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                half3 normalWS = normalize(input.normalWS);
                Light mainLight = GetMainLight();
                half ndotl = saturate(dot(normalWS, mainLight.direction));
                half3 lowToHigh = lerp(_LowColor.rgb, _HighColor.rgb, input.heightBlend);
                half summitBlend = saturate((input.heightBlend - 0.62h) * 2.6h);
                half3 surfaceColor = lerp(lowToHigh, _SnowColor.rgb, summitBlend);
                half3 ambient = SampleSH(normalWS);
                half3 direct = surfaceColor * mainLight.color * (0.22h + ndotl * 0.78h);
                return half4(saturate(direct + surfaceColor * ambient * 0.32h), 1.0h);
            }
            ENDHLSL
        }
    }

    FallBack Off
}
