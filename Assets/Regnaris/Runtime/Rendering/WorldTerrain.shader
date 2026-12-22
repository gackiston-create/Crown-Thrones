Shader "Regnaris/WorldTerrain"
{
    Properties
    {
        _LowColor ("Low Elevation", Color) = (0.30, 0.42, 0.25, 1)
        _HighColor ("High Elevation", Color) = (0.58, 0.56, 0.40, 1)
        _RockColor ("Exposed Rock", Color) = (0.56, 0.54, 0.49, 1)
        _HeightScale ("Height Blend Scale", Float) = 0.00018
        _RockSlopeStart ("Rock Slope Start", Range(0, 1)) = 0.80
        _RockSlopeEnd ("Rock Slope End", Range(0, 1)) = 0.95
        _DetailScale ("Surface Detail Scale", Float) = 0.00016
        _DetailStrength ("Surface Detail Strength", Range(0, 0.2)) = 0.08
        _NaturalMask ("Natural Land Cover", 2D) = "black" {}
        _NaturalMaskEnabled ("Natural Land Cover Enabled", Float) = 0
        _NaturalMaskStrength ("Natural Land Cover Blend", Range(0, 1)) = 0.74
        _LandWaterMask ("Polygon Land Water", 2D) = "black" {}
        _LandWaterMaskEnabled ("Polygon Land Water Enabled", Float) = 0
        _OceanFloorColor ("Ocean Floor", Color) = (0.055, 0.19, 0.24, 1)
        _RockAlbedo ("CC0 Rock Albedo", 2D) = "white" {}
        _RockRoughness ("CC0 Rock Roughness", 2D) = "gray" {}
        _GroundAlbedo ("CC0 Ground Albedo", 2D) = "white" {}
        _GroundRoughness ("CC0 Ground Roughness", 2D) = "gray" {}
        _RockNormal ("CC0 Rock Normal", 2D) = "bump" {}
        _GroundNormal ("CC0 Ground Normal", 2D) = "bump" {}
        _PbrNormalStrength ("PBR Normal Strength", Range(0, 1)) = 0.34
        _PbrTextureScale ("PBR World Texture Scale", Float) = 0.0015
        _PbrTextureStrength ("PBR Texture Strength", Range(0, 1)) = 0.62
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
            // Derivatives filter material detail at the actual screen footprint.
            #pragma target 3.0
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile_fragment _ _SHADOWS_SOFT

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _LowColor;
                half4 _HighColor;
                half4 _RockColor;
                half4 _OceanFloorColor;
                float _HeightScale;
                float _RockSlopeStart;
                float _RockSlopeEnd;
                float _DetailScale;
                float _DetailStrength;
                float _NaturalMaskEnabled;
                float _LandWaterMaskEnabled;
                float _NaturalMaskStrength;
                float _LandWaterMaskEnabled;
                float _PbrTextureScale;
                float _PbrTextureStrength;
                float _PbrNormalStrength;
            CBUFFER_END

            TEXTURE2D(_NaturalMask);
            TEXTURE2D(_LandWaterMask);
            SAMPLER(sampler_LandWaterMask);
            TEXTURE2D(_LandWaterMask);
            SAMPLER(sampler_LandWaterMask);
            SAMPLER(sampler_NaturalMask);
            TEXTURE2D(_RockAlbedo); SAMPLER(sampler_RockAlbedo);
            TEXTURE2D(_RockRoughness); SAMPLER(sampler_RockRoughness);
            TEXTURE2D(_GroundAlbedo); SAMPLER(sampler_GroundAlbedo);
            TEXTURE2D(_GroundRoughness); SAMPLER(sampler_GroundRoughness);
            TEXTURE2D(_RockNormal); SAMPLER(sampler_RockNormal);
            TEXTURE2D(_GroundNormal); SAMPLER(sampler_GroundNormal);
            float4 _RegnarisWorldOrigin;

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionHCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                half3 normalWS : TEXCOORD1;
                float heightBlend : TEXCOORD2;
                float2 uv : TEXCOORD3;
                float4 shadowCoord : TEXCOORD4;
            };

            float Hash31(float3 p)
            {
                p = frac(p * 0.1031);
                p += dot(p, p.yzx + 33.33);
                return frac((p.x + p.y) * p.z);
            }

            float ValueNoise(float3 p)
            {
                float3 cell = floor(p);
                float3 local = frac(p);
                local = local * local * (3.0 - 2.0 * local);

                float n000 = Hash31(cell);
                float n100 = Hash31(cell + float3(1, 0, 0));
                float n010 = Hash31(cell + float3(0, 1, 0));
                float n110 = Hash31(cell + float3(1, 1, 0));
                float n001 = Hash31(cell + float3(0, 0, 1));
                float n101 = Hash31(cell + float3(1, 0, 1));
                float n011 = Hash31(cell + float3(0, 1, 1));
                float n111 = Hash31(cell + float3(1, 1, 1));

                float z0 = lerp(
                    lerp(n000, n100, local.x),
                    lerp(n010, n110, local.x),
                    local.y);
                float z1 = lerp(
                    lerp(n001, n101, local.x),
                    lerp(n011, n111, local.x),
                    local.y);
                return lerp(z0, z1, local.z);
            }

            Varyings Vert(Attributes input)
            {
                Varyings output;
                float3 terrainPositionOS = input.positionOS.xyz;
                float polygonLand = SAMPLE_TEXTURE2D_LOD(_LandWaterMask, sampler_LandWaterMask, input.uv, 0).r;
                if (_LandWaterMaskEnabled > 0.5)
                    terrainPositionOS.y = polygonLand > 0.5 ? max(terrainPositionOS.y, 0.0) : min(terrainPositionOS.y, 0.0);
                VertexPositionInputs positionInputs = GetVertexPositionInputs(terrainPositionOS);
                VertexNormalInputs normalInputs = GetVertexNormalInputs(input.normalOS);
                output.positionHCS = positionInputs.positionCS;
                output.positionWS = positionInputs.positionWS;
                output.normalWS = NormalizeNormalPerVertex(normalInputs.normalWS);
                output.shadowCoord = GetShadowCoord(positionInputs);
                output.heightBlend = saturate(terrainPositionOS.y * _HeightScale);
                output.uv = input.uv;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                half3 normalWS = normalize(input.normalWS);
                Light mainLight = GetMainLight(input.shadowCoord);

                half3 lowToHigh = lerp(
                    _LowColor.rgb,
                    _HighColor.rgb,
                    smoothstep(0.08h, 0.82h, input.heightBlend));

                half rockBySlope = 1.0h - smoothstep(
                    _RockSlopeStart,
                    max(_RockSlopeStart + 0.001, _RockSlopeEnd),
                    normalWS.y);

                half3 terrainColor = lerp(lowToHigh, _RockColor.rgb, rockBySlope * 0.82h);
                float polygonLand = SAMPLE_TEXTURE2D(_LandWaterMask, sampler_LandWaterMask, input.uv).r;
                if (_LandWaterMaskEnabled > 0.5) clip(polygonLand - 0.5);

                // The polygon hierarchy, not interpolated elevation sign, is the
                // authoritative land/water classification at the coastline.
                float polygonLand = SAMPLE_TEXTURE2D(
                    _LandWaterMask, sampler_LandWaterMask, input.uv).r;
                half polygonWaterBlend = (1.0h - saturate(polygonLand)) *
                    saturate(_LandWaterMaskEnabled);
                terrainColor = lerp(
                    terrainColor, _OceanFloorColor.rgb, polygonWaterBlend);

                float3 stablePositionWS = input.positionWS + float3(
                    _RegnarisWorldOrigin.x, 0.0, _RegnarisWorldOrigin.y);
                // Broad mineral/soil variation is tied to projected world metres,
                // not tile UVs, so neighbouring tiles share a continuous pattern.
                // Fade each octave before it falls below the pixel sampling limit.
                float2 footprintXZ = fwidth(input.positionWS.xz);
                float footprint = max(footprintXZ.x, footprintXZ.y);
                float cyclesPerPixelA = footprint * _DetailScale;
                float cyclesPerPixelB = footprint * _DetailScale * 2.7;
                float cyclesPerPixelC = footprint * _DetailScale * 6.5;
                half fadeA = 1.0h - (half)smoothstep(0.12, 0.40, cyclesPerPixelA);
                half fadeB = 1.0h - (half)smoothstep(0.12, 0.40, cyclesPerPixelB);
                // A third, finer octave adds resolved mineral grain in the
                // foreground, but fades before it aliases at regional scale.
                half fadeC = 1.0h - (half)smoothstep(0.10, 0.34, cyclesPerPixelC);
                float detailA = ValueNoise(stablePositionWS * _DetailScale);
                float detailB = ValueNoise(stablePositionWS * (_DetailScale * 2.7));
                float detailC = ValueNoise(stablePositionWS * (_DetailScale * 6.5));
                half detail = (half)((detailA - 0.5) * 0.55) * fadeA +
                              (half)((detailB - 0.5) * 0.30) * fadeB +
                              (half)((detailC - 0.5) * 0.15) * fadeC;

                terrainColor *= 1.0h + detail * _DetailStrength;
                terrainColor *= 1.0h - rockBySlope * 0.08h;

                float3 triWeights = pow(abs(normalWS), 4.0);
                triWeights /= max(0.0001, triWeights.x + triWeights.y + triWeights.z);
                float2 uvX = stablePositionWS.zy * _PbrTextureScale;
                float2 uvY = stablePositionWS.xz * _PbrTextureScale;
                float2 uvZ = stablePositionWS.xy * _PbrTextureScale;
                float textureFootprint = max(fwidth(stablePositionWS.x), fwidth(stablePositionWS.z)) * _PbrTextureScale;
                half textureFade = 1.0h - (half)smoothstep(0.35, 1.25, textureFootprint);
                half3 rockAlbedo =
                    SAMPLE_TEXTURE2D(_RockAlbedo, sampler_RockAlbedo, uvX).rgb * triWeights.x +
                    SAMPLE_TEXTURE2D(_RockAlbedo, sampler_RockAlbedo, uvY).rgb * triWeights.y +
                    SAMPLE_TEXTURE2D(_RockAlbedo, sampler_RockAlbedo, uvZ).rgb * triWeights.z;
                half3 groundAlbedo =
                    SAMPLE_TEXTURE2D(_GroundAlbedo, sampler_GroundAlbedo, uvX).rgb * triWeights.x +
                    SAMPLE_TEXTURE2D(_GroundAlbedo, sampler_GroundAlbedo, uvY).rgb * triWeights.y +
                    SAMPLE_TEXTURE2D(_GroundAlbedo, sampler_GroundAlbedo, uvZ).rgb * triWeights.z;
                half rockRoughness =
                    SAMPLE_TEXTURE2D(_RockRoughness, sampler_RockRoughness, uvX).r * triWeights.x +
                    SAMPLE_TEXTURE2D(_RockRoughness, sampler_RockRoughness, uvY).r * triWeights.y +
                    SAMPLE_TEXTURE2D(_RockRoughness, sampler_RockRoughness, uvZ).r * triWeights.z;
                half groundRoughness =
                    SAMPLE_TEXTURE2D(_GroundRoughness, sampler_GroundRoughness, uvX).r * triWeights.x +
                    SAMPLE_TEXTURE2D(_GroundRoughness, sampler_GroundRoughness, uvY).r * triWeights.y +
                    SAMPLE_TEXTURE2D(_GroundRoughness, sampler_GroundRoughness, uvZ).r * triWeights.z;
                half3 pbrColor = lerp(terrainColor * groundAlbedo * 1.65h,
                                      terrainColor * rockAlbedo * 1.65h, rockBySlope);
                half pbrBlend = saturate(_PbrTextureStrength * textureFade);
                terrainColor = lerp(terrainColor, pbrColor, pbrBlend);
                half smoothness = 1.0h - lerp(groundRoughness, rockRoughness, rockBySlope);

                half3 rockN_X = UnpackNormal(SAMPLE_TEXTURE2D(_RockNormal, sampler_RockNormal, uvX));
                half3 rockN_Y = UnpackNormal(SAMPLE_TEXTURE2D(_RockNormal, sampler_RockNormal, uvY));
                half3 rockN_Z = UnpackNormal(SAMPLE_TEXTURE2D(_RockNormal, sampler_RockNormal, uvZ));
                half3 groundN_X = UnpackNormal(SAMPLE_TEXTURE2D(_GroundNormal, sampler_GroundNormal, uvX));
                half3 groundN_Y = UnpackNormal(SAMPLE_TEXTURE2D(_GroundNormal, sampler_GroundNormal, uvY));
                half3 groundN_Z = UnpackNormal(SAMPLE_TEXTURE2D(_GroundNormal, sampler_GroundNormal, uvZ));

                // Rotate tangent-space normal vectors into the three world-space
                // triplanar projection bases before blending them by geometric slope.
                half3 rockWorldNormal = normalize(
                    half3(rockN_X.z * sign(normalWS.x), rockN_X.y, rockN_X.x) * triWeights.x +
                    half3(rockN_Y.x, rockN_Y.z * sign(normalWS.y), rockN_Y.y) * triWeights.y +
                    half3(rockN_Z.x, rockN_Z.y, rockN_Z.z * sign(normalWS.z)) * triWeights.z);
                half3 groundWorldNormal = normalize(
                    half3(groundN_X.z * sign(normalWS.x), groundN_X.y, groundN_X.x) * triWeights.x +
                    half3(groundN_Y.x, groundN_Y.z * sign(normalWS.y), groundN_Y.y) * triWeights.y +
                    half3(groundN_Z.x, groundN_Z.y, groundN_Z.z * sign(normalWS.z)) * triWeights.z);
                half3 materialNormal = normalize(lerp(groundWorldNormal, rockWorldNormal, rockBySlope));
                normalWS = normalize(lerp(normalWS, materialNormal,
                    saturate(_PbrNormalStrength * pbrBlend)));

                half ndotl = saturate(dot(normalWS, mainLight.direction));
                half3 viewDirection = normalize(GetWorldSpaceViewDir(input.positionWS));
                half3 halfDirection = normalize(mainLight.direction + viewDirection);
                half specular = pow(saturate(dot(normalWS, halfDirection)),
                                    lerp(8.0h, 96.0h, smoothness)) *
                                smoothness * pbrBlend * 0.16h;

                half4 naturalMask = SAMPLE_TEXTURE2D(_NaturalMask, sampler_NaturalMask, input.uv);
                half forestSignal = saturate((naturalMask.g - naturalMask.r * 3.0h) * 40.0h);
                forestSignal *= 1.0h - step(naturalMask.g * 0.90h, naturalMask.b);

                float canopyA = ValueNoise(float3(stablePositionWS.xz * 0.0018, 17.3));
                float canopyB = ValueNoise(float3(stablePositionWS.xz * 0.0047, 73.1));
                half canopy = lerp(0.70h, 1.22h, smoothstep(0.24, 0.78, canopyA));
                canopy *= lerp(0.92h, 1.08h, canopyB);
                half3 naturalColor = naturalMask.rgb * lerp(1.0h, canopy, forestSignal);
                terrainColor = lerp(terrainColor, naturalColor,
                    saturate(naturalMask.a * _NaturalMaskEnabled * _NaturalMaskStrength));

                half3 ambient = SampleSH(normalWS);
                half directLighting = 0.14h + ndotl * mainLight.shadowAttenuation * 0.86h;
                half3 direct = terrainColor * mainLight.color * directLighting;
                half3 shaded = direct + terrainColor * ambient * 0.26h + mainLight.color * specular;
                return half4(saturate(shaded), 1.0h);
            }
            ENDHLSL
        }
    }

    FallBack Off
}
