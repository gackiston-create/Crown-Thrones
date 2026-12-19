Shader "Regnaris/WorldTerrain"
{
    Properties
    {
        _LowColor ("Low Elevation", Color) = (0.29, 0.28, 0.25, 1)
        _HighColor ("High Elevation", Color) = (0.48, 0.43, 0.32, 1)
        _RockColor ("Exposed Rock", Color) = (0.38, 0.36, 0.32, 1)
        _HeightScale ("Height Blend Scale", Float) = 0.00018
        _RockSlopeStart ("Rock Slope Start", Range(0, 1)) = 0.68
        _RockSlopeEnd ("Rock Slope End", Range(0, 1)) = 0.90
        _DetailScale ("Surface Detail Scale", Float) = 0.00016
        _DetailStrength ("Surface Detail Strength", Range(0, 0.2)) = 0.10
        _NaturalMask ("Natural Land Cover", 2D) = "black" {}
        _NaturalMaskEnabled ("Natural Land Cover Enabled", Float) = 0
        _NaturalMaskStrength ("Natural Land Cover Blend", Range(0, 1)) = 0.58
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

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _LowColor;
                half4 _HighColor;
                half4 _RockColor;
                float _HeightScale;
                float _RockSlopeStart;
                float _RockSlopeEnd;
                float _DetailScale;
                float _DetailStrength;
                float _NaturalMaskEnabled;
                float _NaturalMaskStrength;
            CBUFFER_END

            TEXTURE2D(_NaturalMask);
            SAMPLER(sampler_NaturalMask);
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
                VertexPositionInputs positionInputs = GetVertexPositionInputs(input.positionOS.xyz);
                VertexNormalInputs normalInputs = GetVertexNormalInputs(input.normalOS);
                output.positionHCS = positionInputs.positionCS;
                output.positionWS = positionInputs.positionWS;
                output.normalWS = NormalizeNormalPerVertex(normalInputs.normalWS);
                output.heightBlend = saturate(input.positionOS.y * _HeightScale);
                output.uv = input.uv;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                half3 normalWS = normalize(input.normalWS);
                Light mainLight = GetMainLight();
                half ndotl = saturate(dot(normalWS, mainLight.direction));

                half3 lowToHigh = lerp(
                    _LowColor.rgb,
                    _HighColor.rgb,
                    smoothstep(0.08h, 0.82h, input.heightBlend));

                half rockBySlope = 1.0h - smoothstep(
                    _RockSlopeStart,
                    max(_RockSlopeStart + 0.001, _RockSlopeEnd),
                    normalWS.y);

                half3 terrainColor = lerp(lowToHigh, _RockColor.rgb, rockBySlope * 0.82h);

                float3 stablePositionWS = input.positionWS + float3(
                    _RegnarisWorldOrigin.x, 0.0, _RegnarisWorldOrigin.y);
                // Broad mineral/soil variation is tied to projected world metres,
                // not tile UVs, so neighbouring tiles share a continuous pattern.
                // Fade each octave before it falls below the pixel sampling limit.
                float2 footprintXZ = fwidth(input.positionWS.xz);
                float footprint = max(footprintXZ.x, footprintXZ.y);
                float cyclesPerPixelA = footprint * _DetailScale;
                float cyclesPerPixelB = footprint * _DetailScale * 2.7;
                half fadeA = 1.0h - (half)smoothstep(0.12, 0.40, cyclesPerPixelA);
                half fadeB = 1.0h - (half)smoothstep(0.12, 0.40, cyclesPerPixelB);
                float detailA = ValueNoise(stablePositionWS * _DetailScale);
                float detailB = ValueNoise(stablePositionWS * (_DetailScale * 2.7));
                half detail = (half)((detailA - 0.5) * 0.65) * fadeA +
                              (half)((detailB - 0.5) * 0.35) * fadeB;

                // Break the single beige material into subtle cool exposed rock
                // and warmer weathered ground. The pattern remains deterministic
                // across tile boundaries and uses no extra texture downloads.
                half mineralBlend = smoothstep(0.28h, 0.72h, (half)detailA);
                half3 coolMineral = terrainColor * half3(0.88h, 0.94h, 1.04h);
                half3 warmSoil = terrainColor * half3(1.08h, 1.01h, 0.90h);
                terrainColor = lerp(coolMineral, warmSoil, mineralBlend);
                terrainColor *= 1.0h + detail * _DetailStrength;
                terrainColor *= 1.0h - rockBySlope * 0.08h;

                half4 naturalMask = SAMPLE_TEXTURE2D(_NaturalMask, sampler_NaturalMask, input.uv);
                terrainColor = lerp(
                    terrainColor,
                    naturalMask.rgb,
                    saturate(naturalMask.a * _NaturalMaskEnabled * _NaturalMaskStrength));

                half3 ambient = SampleSH(normalWS);
                half directLighting = 0.20h + ndotl * 0.80h;
                half3 direct = terrainColor * mainLight.color * directLighting;
                half3 shaded = direct + terrainColor * ambient * 0.34h;
                return half4(saturate(shaded), 1.0h);
            }
            ENDHLSL
        }
    }

    FallBack Off
}
