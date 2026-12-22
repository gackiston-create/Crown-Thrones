Shader "Regnaris/WorldWaterBathymetric"
{
    Properties
    {
        _ShallowColor ("Shallow Water", Color) = (0.12, 0.66, 0.69, 1)
        _DeepColor ("Deep Water", Color) = (0.012, 0.10, 0.25, 1)
        _FoamColor ("Coastal Foam", Color) = (0.86, 0.94, 0.90, 1)
        _HeightMap ("Per-tile Bathymetric Height", 2D) = "black" {}
        _LandWaterMask ("Polygon Land Water", 2D) = "black" {}
        _LandWaterMaskEnabled ("Polygon Land Water Enabled", Float) = 0
        _VerticalScale ("Terrain Vertical Scale", Float) = 4
        _WaterSurfaceOffset ("Water Surface Offset", Float) = 0.5
        _WaterDepthRange ("Water Depth Range (m)", Float) = 4200
        _FoamDepth ("Foam Start Depth (m)", Float) = 24
        _FoamWidth ("Foam Band Width (m)", Float) = 42
        _WaveScale ("Wave Spatial Scale", Float) = 0.00022
        _WaveSpeed ("Wave Speed", Float) = 0.22
        _WaveStrength ("Wave Normal Strength", Float) = 0.055
        _SpecularStrength ("Sun Glint Strength", Float) = 0.10
    }

    SubShader
    {
        Tags
        {
            "RenderPipeline" = "UniversalPipeline"
            "RenderType" = "Opaque"
            "Queue" = "Geometry+1"
        }

        Pass
        {
            Name "BathymetricWater"
            Tags { "LightMode" = "UniversalForward" }

            Cull Back
            ZWrite On
            ZTest LEqual
            Blend One Zero

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_fog

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _ShallowColor;
                float4 _DeepColor;
                float4 _FoamColor;
                float _VerticalScale;
                float _LandWaterMaskEnabled;
                float _WaterSurfaceOffset;
                float _WaterDepthRange;
                float _FoamDepth;
                float _FoamWidth;
                float _WaveScale;
                float _WaveSpeed;
                float _WaveStrength;
                float _SpecularStrength;
            CBUFFER_END

            TEXTURE2D(_HeightMap);
            SAMPLER(sampler_HeightMap);
            TEXTURE2D(_LandWaterMask);
            SAMPLER(sampler_LandWaterMask);

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float fogFactor : TEXCOORD1;
                float2 uv : TEXCOORD2;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                float verticalScale = max(_VerticalScale, 0.0001);
                output.uv = input.uv;

                // All water fragments lie on the zero-elevation surface.
                // The interpolated original height is retained separately to
                // clip land and derive depth directly from the RGHT samples.
                float3 waterPositionOS = input.positionOS.xyz;
                waterPositionOS.y = _WaterSurfaceOffset;
                VertexPositionInputs positionInputs = GetVertexPositionInputs(waterPositionOS);
                output.positionCS = positionInputs.positionCS;
                output.positionWS = positionInputs.positionWS;
                output.fogFactor = ComputeFogFactor(output.positionCS.z);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                // Keep only below-sea-level fragments. No Scene Depth texture,
                // screen-space depth comparison or finite water plane is used.
                float heightMetres = SAMPLE_TEXTURE2D(_HeightMap, sampler_HeightMap, input.uv).r;
                if (_LandWaterMaskEnabled < 0.5)
                    clip(-heightMetres);

                // Polygon topology overrides elevation-only coastline inference.
                // Mask PNG stores 0=water and 255=land; R8 sampling normalizes land to 1.0.
                float polygonLand = SAMPLE_TEXTURE2D(
                    _LandWaterMask, sampler_LandWaterMask, input.uv).r;
                clip(0.5 - (saturate(polygonLand) * saturate(_LandWaterMaskEnabled)));

                float depthMetres = max(-heightMetres, 0.0);
                float depth01 = saturate(depthMetres / max(_WaterDepthRange, 1.0));
                float depthBlend = smoothstep(0.0, 1.0, depth01);
                float3 color = lerp(_ShallowColor.rgb, _DeepColor.rgb, depthBlend);

                float2 worldXZ = input.positionWS.xz;
                float phaseA = dot(worldXZ, float2(_WaveScale, _WaveScale * 0.58)) +
                               _Time.y * _WaveSpeed;
                float phaseB = dot(worldXZ, float2(-_WaveScale * 0.71, _WaveScale * 1.13)) -
                               _Time.y * _WaveSpeed * 0.73;
                float waveA = sin(phaseA);
                float waveB = sin(phaseB);

                float3 waveNormal = normalize(float3(
                    cos(phaseA) * _WaveStrength,
                    1.0,
                    cos(phaseB) * _WaveStrength * 0.72));

                float foamNoise = 0.5 + 0.25 * waveA + 0.25 * waveB;
                float shoreBand = 1.0 - smoothstep(
                    _FoamDepth, _FoamDepth + max(_FoamWidth, 0.01), depthMetres);
                float foam = shoreBand * smoothstep(0.38, 0.78, foamNoise);
                color = lerp(color, _FoamColor.rgb, foam * 0.78);

                Light mainLight = GetMainLight();
                float3 viewDirection = SafeNormalize(GetWorldSpaceViewDir(input.positionWS));
                float3 lightDirection = SafeNormalize(mainLight.direction);
                float3 reflected = reflect(-lightDirection, waveNormal);
                float sunGlint = pow(saturate(dot(reflected, viewDirection)), 40.0) *
                                 _SpecularStrength;
                color += mainLight.color * sunGlint;
                color += (waveA + waveB) * 0.006;

                color = MixFog(color, input.fogFactor);
                return half4(color, 1.0);
            }
            ENDHLSL
        }
    }

    FallBack Off
}
