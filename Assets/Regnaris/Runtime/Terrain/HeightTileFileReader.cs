using System;
using System.IO;
using System.IO.Compression;
using UnityEngine;

namespace Regnaris.Terrain
{
    /// <summary>
    /// Decoded terrain payload from a REGNARIS RGHT version 1 tile.
    /// Raster row zero is the north edge. NaN samples represent NoData.
    /// </summary>
    public sealed class RuntimeHeightTileData
    {
        public int Width { get; }
        public int Height { get; }
        public float MinimumElevation { get; }
        public float MaximumElevation { get; }
        public bool HasNoData { get; }
        public float[] Samples { get; }
        public uint Crc32 { get; }

        internal RuntimeHeightTileData(
            int width,
            int height,
            float minimumElevation,
            float maximumElevation,
            bool hasNoData,
            float[] samples,
            uint crc32)
        {
            Width = width;
            Height = height;
            MinimumElevation = minimumElevation;
            MaximumElevation = maximumElevation;
            HasNoData = hasNoData;
            Samples = samples;
            Crc32 = crc32;
        }
    }

    /// <summary>
    /// RGHT version 1 header, little-endian, 32 bytes:
    /// magic[4], version u16, flags u16, width u32, height u32,
    /// minimum f32, maximum f32, NoData f32, payload CRC32 u32.
    ///
    /// Flag bit 0 means raw DEFLATE compression. CRC32 is calculated over
    /// the uncompressed float32 sample payload.
    /// </summary>
    public static class HeightTileFileReader
    {
        public const int HeaderSize = 32;
        public const ushort CurrentVersion = 1;
        public const int MaximumRuntimeResolution = 1025;
        private const ushort DeflateFlag = 1;

        private static readonly byte[] Magic = { 0x52, 0x47, 0x48, 0x54 };

        public static RuntimeHeightTileData Load(string path)
        {
            if (string.IsNullOrWhiteSpace(path))
                throw new ArgumentException("Tile path is empty.", nameof(path));

            byte[] bytes = File.ReadAllBytes(path);
            if (!TryDecode(bytes, out RuntimeHeightTileData data, out string error))
                throw new InvalidDataException(error);

            return data;
        }

        public static bool TryDecode(
            byte[] bytes,
            out RuntimeHeightTileData data,
            out string error)
        {
            data = null;
            error = null;

            if (bytes == null || bytes.Length < HeaderSize)
            {
                error = "Tile is shorter than the 32-byte RGHT header.";
                return false;
            }

            for (int i = 0; i < Magic.Length; i++)
            {
                if (bytes[i] != Magic[i])
                {
                    error = "Tile magic is not RGHT.";
                    return false;
                }
            }

            ushort version = ReadUInt16(bytes, 4);
            ushort flags = ReadUInt16(bytes, 6);
            if (version != CurrentVersion)
            {
                error = "Unsupported RGHT tile version: " + version;
                return false;
            }

            if ((flags & ~DeflateFlag) != 0)
            {
                error = "Unsupported RGHT tile flags: " + flags;
                return false;
            }

            uint widthValue = ReadUInt32(bytes, 8);
            uint heightValue = ReadUInt32(bytes, 12);
            if (widthValue < 2 || heightValue < 2 ||
                widthValue > MaximumRuntimeResolution ||
                heightValue > MaximumRuntimeResolution)
            {
                error = "Tile dimensions are outside the supported runtime range.";
                return false;
            }

            int width = (int)widthValue;
            int height = (int)heightValue;
            long sampleCountLong = (long)width * height;
            long expectedPayloadLength = sampleCountLong * sizeof(float);
            long expectedFileLength = HeaderSize + expectedPayloadLength;

            if (expectedPayloadLength > int.MaxValue)
            {
                error = "Tile payload is too large for this runtime.";
                return false;
            }

            byte[] payload;
            if ((flags & DeflateFlag) != 0)
            {
                if (bytes.Length <= HeaderSize)
                {
                    error = "Compressed tile has an empty payload.";
                    return false;
                }

                if (!TryDecompressPayload(
                        bytes,
                        HeaderSize,
                        bytes.Length - HeaderSize,
                        (int)expectedPayloadLength,
                        out payload,
                        out error))
                {
                    return false;
                }
            }
            else
            {
                if (expectedFileLength != bytes.Length)
                {
                    error = "Tile payload length does not match the dimensions.";
                    return false;
                }

                payload = new byte[(int)expectedPayloadLength];
                Buffer.BlockCopy(bytes, HeaderSize, payload, 0, payload.Length);
            }

            float minimum = ReadSingle(bytes, 16);
            float maximum = ReadSingle(bytes, 20);
            float noData = ReadSingle(bytes, 24);
            uint expectedCrc = ReadUInt32(bytes, 28);

            if (float.IsNaN(minimum) || float.IsInfinity(minimum) ||
                float.IsNaN(maximum) || float.IsInfinity(maximum) ||
                minimum > maximum || !float.IsNaN(noData))
            {
                error = "Tile elevation metadata is invalid.";
                return false;
            }

            uint actualCrc = ComputeCrc32(payload, 0, payload.Length);
            if (actualCrc != expectedCrc)
            {
                error = "Tile payload CRC32 does not match the header.";
                return false;
            }

            int sampleCount = (int)sampleCountLong;
            var samples = new float[sampleCount];
            bool hasNoData = false;
            float observedMinimum = float.PositiveInfinity;
            float observedMaximum = float.NegativeInfinity;

            for (int index = 0; index < sampleCount; index++)
            {
                float value = ReadSingle(payload, index * sizeof(float));
                if (float.IsInfinity(value))
                {
                    error = "Tile contains an infinite elevation sample.";
                    return false;
                }

                samples[index] = value;
                if (float.IsNaN(value))
                {
                    hasNoData = true;
                    continue;
                }

                if (value < observedMinimum) observedMinimum = value;
                if (value > observedMaximum) observedMaximum = value;
            }

            if (float.IsPositiveInfinity(observedMinimum))
            {
                error = "Tile contains no valid elevation samples.";
                return false;
            }

            const float metadataTolerance = 0.05f;
            if (Mathf.Abs(observedMinimum - minimum) > metadataTolerance ||
                Mathf.Abs(observedMaximum - maximum) > metadataTolerance)
            {
                error = "Tile min/max metadata does not match its samples.";
                return false;
            }

            data = new RuntimeHeightTileData(
                width,
                height,
                minimum,
                maximum,
                hasNoData,
                samples,
                expectedCrc);
            return true;
        }

        private static bool TryDecompressPayload(
            byte[] compressedBytes,
            int offset,
            int count,
            int expectedLength,
            out byte[] payload,
            out string error)
        {
            payload = null;
            error = null;

            try
            {
                using (var compressedStream =
                       new MemoryStream(compressedBytes, offset, count, false))
                using (var deflate = new DeflateStream(
                           compressedStream,
                           CompressionMode.Decompress,
                           false))
                using (var output = new MemoryStream(expectedLength))
                {
                    byte[] buffer = new byte[81920];
                    int read;

                    while ((read = deflate.Read(buffer, 0, buffer.Length)) > 0)
                    {
                        if (output.Length + read > expectedLength)
                        {
                            error = "Decompressed tile payload exceeds the expected size.";
                            return false;
                        }

                        output.Write(buffer, 0, read);
                    }

                    if (output.Length != expectedLength)
                    {
                        error = "Decompressed tile payload length does not match the dimensions.";
                        return false;
                    }

                    payload = output.ToArray();
                    return true;
                }
            }
            catch (InvalidDataException exception)
            {
                error = "Compressed tile payload is invalid: " + exception.Message;
                return false;
            }
            catch (IOException exception)
            {
                error = "Compressed tile payload could not be read: " + exception.Message;
                return false;
            }
        }

        private static ushort ReadUInt16(byte[] bytes, int offset)
        {
            return (ushort)(bytes[offset] | (bytes[offset + 1] << 8));
        }

        private static uint ReadUInt32(byte[] bytes, int offset)
        {
            return (uint)bytes[offset] |
                   ((uint)bytes[offset + 1] << 8) |
                   ((uint)bytes[offset + 2] << 16) |
                   ((uint)bytes[offset + 3] << 24);
        }

        private static float ReadSingle(byte[] bytes, int offset)
        {
            if (BitConverter.IsLittleEndian)
                return BitConverter.ToSingle(bytes, offset);

            var reversed = new byte[sizeof(float)];
            for (int i = 0; i < reversed.Length; i++)
                reversed[i] = bytes[offset + reversed.Length - 1 - i];

            return BitConverter.ToSingle(reversed, 0);
        }

        private static uint ComputeCrc32(byte[] bytes, int offset, int count)
        {
            uint crc = 0xFFFFFFFFu;

            for (int i = 0; i < count; i++)
            {
                crc ^= bytes[offset + i];
                for (int bit = 0; bit < 8; bit++)
                {
                    uint mask = (uint)-(int)(crc & 1u);
                    crc = (crc >> 1) ^ (0xEDB88320u & mask);
                }
            }

            return ~crc;
        }
    }
}
