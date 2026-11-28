using System;
using System.IO;

namespace ArenaMapPort.Editor.Import
{
    // Unity-independent policy so the packed-normal regression can run without launching Editor.
    public static class NormalTextureImportPolicy
    {
        public sealed class Usage
        {
            public int NormalSlots, ClothMaskSlots, ImpostorDataSlots, UnsupportedSlots;
            public bool HasDxt1Keyword;
            public bool AllNormalReadersUseRgb = true;
            /// <summary>True while every normal slot seen is p0/Reflective/Bumped Specular SMap _BumpMap without the DXT1_NM keyword
            /// (the packed reader; Prison's Cobblestone_corner_N is the one reviewed RGB24 texture on it, see Classify).</summary>
            public bool AllNormalReadersAreSmapBump = true;

            // AirPit (Arena 0.6.0) shader slots verified against the live source on 2026-10-12: the
            // ANGRYMESH rock shader's three normal slots carry ordinary packed DXT5 normals, and
            // Passenger_ladder_02_part_02 binds its packed _BumpMap texture a second time as _SpecMap on
            // the same SMap shader. That co-usage reads the same preserved bytes Arena reads, so it is
            // neither a normal reader nor an unsupported slot.
            const string RockShader = "ANGRYMESH/PBR Rocks/PBR BlendTopDetail (Legacy)";
            const string SpecMapShader = "p0/Reflective/Bumped Specular SMap";
            // Arena's two cloth shader variants share the property set and read their normal maps as RGB; the
            // backface variant appeared as a normal reader with Bowl (City_Antisniper_tarps binds City_Tarp_01_N,
            // the same sRGB DXT1 RGB normal AirPit's Cloth/ClothShader uses, on _NormalMap2; measured 2026-10-18:
            // unit length 1.006 +/- 0.013 over all 1024 x 1024 pixels, B 231..255, alpha 255).
            const string ClothShader = "Cloth/ClothShader";
            const string ClothBackfaceShader = "Cloth/ClothShader_backface";
            static bool IsClothShader(string shader) => shader == ClothShader || shader == ClothBackfaceShader;
            // Iceberg (Arena 0.6.1, 2026-10-30): the canyon rocks use EFT's MK4 rock shaders. Their normal slots are
            // _Normalmap (both variants) and, on MK4/Rock only, _DetailBump and _MaskBump; all 18 textures bound there
            // are ordinary packed DXT5 normals (R = 255 everywhere, X in alpha, Y in green, |G - B| <= 6; RockGr*_n,
            // Detail_01/02_nmp, Ground_04_nmp; iceberg-release.md), so they take the PackedRaG route like any _BumpMap.
            const string Mk4RockShader = "MK4/Rock";
            const string Mk4RockSimpleShader = "MK4/Rock Simple";
            // Yard (Arena 0.6.2, 2026-11-21; yard-release.md): two trees use Amplify Impostors' shaders. What those
            // shaders read is inferred from the package's pixels; neither shader source is in this repository. The
            // bark material (Impostors/Examples/StandardCrossfade) binds BarkNormal on _Normal: the layout of an
            // ordinary packed DXT5 normal (512 x 1024, R = 255 in every pixel, |G - B| <= 6, alpha 0..255), so it
            // takes the PackedRaG route like any _BumpMap. The impostor material (Hidden/Amplify Impostors/Octahedron
            // Impostor) binds Tree_Impostor_NormalDepth on _Normals: NOT a tangent-space normal but, by its content,
            // the baked atlas of the impostor: a full-sphere vector in RGB (decoded as 2x - 1: length 0.962 +/- 0.064
            // over the non-empty texels of 2048 x 2048, 0.985 +/- 0.146 with the 3.04 percent empty texels 0,0,0,0
            // counted; 53 percent of the texels have blue below 128) and a second quantity in alpha (0..248, taken
            // to be the depth). The extractor's normal flag is a name heuristic; this texture is data whose four
            // channels are preserved as they are (linear DXT5), never routed through a normal reader.
            const string StandardCrossfadeShader = "Impostors/Examples/StandardCrossfade";
            const string OctahedronImpostorShader = "Hidden/Amplify Impostors/Octahedron Impostor";

            public void Add(string shader, string property, bool dxt1Keyword)
            {
                switch (property)
                {
                    case "_BumpMap":
                    case "_BumpMap0":
                    case "_BumpMap1":
                    case "_BumpMap2":
                    case "_NormalMap1":
                    case "_NormalMap2":
                    case "_BaseNormalMap" when shader == RockShader:
                    case "_TopNormalMap" when shader == RockShader:
                    case "_DetailNormalMap" when shader == RockShader:
                    case "_Normalmap" when shader == Mk4RockShader || shader == Mk4RockSimpleShader:
                    case "_DetailBump" when shader == Mk4RockShader:
                    case "_MaskBump" when shader == Mk4RockShader:
                    case "_Normal" when shader == StandardCrossfadeShader:
                        NormalSlots++;
                        HasDxt1Keyword |= dxt1Keyword;
                        AllNormalReadersAreSmapBump &= shader == SpecMapShader && property == "_BumpMap" && !dxt1Keyword;
                        AllNormalReadersUseRgb &= dxt1Keyword ||
                            (IsClothShader(shader) && (property == "_NormalMap1" || property == "_NormalMap2"));
                        break;
                    case "_NormalsMask" when IsClothShader(shader):
                        ClothMaskSlots++;
                        break;
                    case "_Normals" when shader == OctahedronImpostorShader:
                        ImpostorDataSlots++;
                        break;
                    case "_SpecMap" when shader == SpecMapShader:
                        break; // co-usage of a normal texture; the normal slot decides the plan
                    default:
                        UnsupportedSlots++;
                        break;
                }
            }
        }

        public sealed class Pixels
        {
            public long Count { get; private set; }
            public int MinR { get; private set; } = 255;
            public int MaxR { get; private set; }
            public int MinB { get; private set; } = 255;
            public int MinA { get; private set; } = 255;
            public int MaxGreenBlueDifference { get; private set; }
            /// <summary>Pixels whose blue is below 128 (for an RGB normal: texels whose vector leans backward).</summary>
            public long BelowHalfBlue { get; private set; }

            public void Add(byte r, byte g, byte b, byte a)
            {
                Count++;
                MinR = Math.Min(MinR, r);
                MaxR = Math.Max(MaxR, r);
                MinB = Math.Min(MinB, b);
                MinA = Math.Min(MinA, a);
                MaxGreenBlueDifference = Math.Max(MaxGreenBlueDifference, Math.Abs(g - b));
                if (b < 128) BelowHalfBlue++;
            }
        }

        public sealed class Plan
        {
            public string Encoding { get; }
            public string Compression { get; }
            public bool Srgb { get; }
            internal Plan(string encoding, string compression, bool srgb)
            {
                Encoding = encoding;
                Compression = compression;
                Srgb = srgb;
            }
        }

        public static Plan Classify(string textureId, string sourceFormat, string colorSpace, string dimension,
            int width, int height, Pixels pixels, Usage usage)
        {
            // Exactly one kind of reader may bind a texture: normal slots, the cloth mask slot or the impostor data slot.
            int readerKinds = usage == null ? 0 :
                (usage.NormalSlots != 0 ? 1 : 0) + (usage.ClothMaskSlots != 0 ? 1 : 0) + (usage.ImpostorDataSlots != 0 ? 1 : 0);
            if (dimension != "Tex2D" || width <= 0 || height <= 0 || width > 16384 || height > 16384
                || pixels == null || pixels.Count != (long)width * height || usage == null
                || usage.UnsupportedSlots != 0 || readerKinds != 1)
                throw Rejected(textureId, "invalid dimensions/pixels or unsupported/mixed material usage");

            // Yard's Amplify impostor atlas (see Usage): a vector in RGB and a second quantity in alpha, linear DXT5.
            // All four source channels are kept as they are. What admits a texture here is the shader and slot it is
            // bound to; the pixel bounds only keep two known other layouts out: an opaque texture (the atlas uses
            // its alpha) and a packed normal (R = 255 everywhere).
            if (usage.ImpostorDataSlots > 0)
            {
                if (sourceFormat == "DXT5" && colorSpace == "Linear" && pixels.MinA < 255 && pixels.MinR < 255)
                    return new Plan("ImpostorNormalDepth", "DXT5", false);
                throw Rejected(textureId, "unverified impostor atlas encoding: format=" + sourceFormat + ", colorSpace=" +
                    colorSpace + ", R=" + pixels.MinR + ".." + pixels.MaxR + ", minA=" + pixels.MinA);
            }

            // The extractor's normal flag is a heuristic. Cloth's _NormalsMask is an authored
            // color-space mask, not a normal vector texture; never normal-repack this false positive.
            if (usage.ClothMaskSlots > 0 && sourceFormat == "DXT5" && colorSpace == "sRGB")
                return new Plan("ClothNormalsMask", "DXT5", true);
            // AirPit (Arena 0.6.0) authors the same Cloth _NormalsMask as an opaque DXT1 sRGB grey mask
            // (Lighthouse_tarp_02 / mask2: R = G = B radial falloff, alpha 255 everywhere, on the
            // tarpaulin_wall_01/03 renderers). Preserve it as DXT1 sRGB exactly like the DXT5 case;
            // the alpha and grey bounds keep a packed normal from slipping through this branch.
            if (usage.ClothMaskSlots > 0 && sourceFormat == "DXT1" && colorSpace == "sRGB"
                && pixels.MinA == 255 && pixels.MaxGreenBlueDifference <= 16)
                return new Plan("ClothNormalsMask", "DXT1", true);

            if (usage.NormalSlots > 0 && colorSpace == "Linear" && !usage.HasDxt1Keyword)
            {
                // Source TextureFormat 29 is DXT5Crunched; the older extractor labels it Format29.
                // PNG already holds its decoded top mip. Re-encode as ordinary DXT5, never repack.
                if ((sourceFormat == "DXT5" || sourceFormat == "DXT5Crunched" || sourceFormat == "Format29")
                    && pixels.MinR == 255 && pixels.MinA < 255)
                    return new Plan("PackedRaG", "DXT5", false);

                // Verified BC7 sources have the same packed channels with small compression error
                // in the nominally white R and duplicated G/B. Bounds deliberately reject other
                // layouts rather than guessing from a texture's name. Original RGBA is preserved.
                // The G/B bound was 16 (AirPit's ten BC7 normals); Bowl's City_Signs_Road_Metal_01_N
                // (1024 x 1024) has ONE pixel at 18 with a mean G/B difference of 0.00 (2026-10-18,
                // bowl-release.md), so 24 covers the BC7 outlier while an RGB normal (G/B differences of
                // 100 and more, B near 255) stays rejected here.
                if (sourceFormat == "BC7" && pixels.MinR >= 239 && pixels.MaxR == 255
                    && pixels.MaxGreenBlueDifference <= 24 && pixels.MinA < 255)
                    return new Plan("PackedRaG", "BC7", false);
            }

            // Prison (Arena 0.6.2, 2026-11-28; prison-release.md): Cobblestone_corner_N is the one normal texture of the package that
            // matches no plan above: source format RGB24 (uncompressed, 2048 x 2048), colour space sRGB, an RGB tangent-space normal
            // (R 0..255, G 0..255, B 128..255, alpha 255 in every pixel; unit length 1.0002 +/- 0.0019, 0.993 to 1.006), bound once, on
            // the SMap material Cobblestone_Corner (223 renderers), slot _BumpMap, no DXT1_NM keyword. The reader is the packed one
            // (x = R * A, y = G, z rebuilt): with alpha 255 it reads x = R and y = G, which IS the authored vector. Measured on the
            // package pixels: the z that this reader rebuilds differs from the authored blue by 0.0018 on average (99th percentile
            // 0.0087, largest 0.096 at the 0.37 percent of texels whose xy length passes 1). It is not repacked into the R = 255 layout,
            // and it is not squeezed into DXT1: 6.3 percent of its 4 x 4 blocks span more than 64 levels in a channel, and Arena ships it
            // uncompressed. The plan therefore keeps the pixels as they are, as RGBA32 (RgbNormal / RGBA32), with Arena's sRGB flag; the
            // project is in Gamma colour space (ProjectSettings m_ActiveColorSpace 0), where the flag decides nothing: in a Linear project
            // the RGB would be decoded (unit length 1.22 +/- 0.15) and the row would be wrong. The row is scoped by the reader (SMap
            // _BumpMap, no keyword), the source format RGB24 and the pixel bounds; no other texture takes it.
            if (usage.NormalSlots > 0 && usage.AllNormalReadersAreSmapBump && !usage.HasDxt1Keyword && sourceFormat == "RGB24"
                && colorSpace == "sRGB" && pixels.MinA == 255 && pixels.BelowHalfBlue == 0)
                return new Plan("RgbNormal", "RGBA32", true);

            // A real RGB-normal route must consume RGB, not the default packed R*A/G route.
            // City_Tarp_01_N is this source-authored sRGB DXT1 case, on Cloth/_NormalMap1 (AirPit) and on
            // Cloth_backface/_NormalMap2 (Bowl, City_Antisniper_tarps).
            // The blue bound was "every pixel at 128 or more" (City_Tarp_01_N: B 231..255). Yard's Cloth_for_tree_N
            // (2048 x 2048, sRGB DXT1, on Cloth_backface/_NormalMap1; 2026-11-21) is the same kind of RGB normal
            // (unit length 1.002 +/- 0.014, alpha 255, mean B 247.5), but 1,639 of its 4,194,304 pixels (0.039
            // percent) lie in deep folds whose vector leans backward (B down to 57). The bound is therefore a share:
            // at most one pixel in a thousand below 128. With no such pixel it is the old rule. The gate of this
            // route is the reader (AllNormalReadersUseRgb: the DXT1_NM keyword or a cloth normal slot); the blue
            // share only refuses a texture on such a slot whose content is plainly not an RGB normal, and a bright
            // colour or gloss map would pass it (three such DXT1 maps of Yard do, none of them on such a slot).
            if (usage.NormalSlots > 0 && usage.AllNormalReadersUseRgb && sourceFormat == "DXT1"
                && (colorSpace == "Linear" || colorSpace == "sRGB") && pixels.MinA == 255
                && pixels.BelowHalfBlue * 1000L <= pixels.Count)
                return new Plan("RgbNormal", "DXT1", colorSpace == "sRGB");

            throw Rejected(textureId, "unverified normal encoding: format=" + sourceFormat + ", colorSpace=" +
                colorSpace + ", R=" + pixels.MinR + ".." + pixels.MaxR + ", minA=" + pixels.MinA +
                ", minB=" + pixels.MinB + ", belowHalfBlue=" + pixels.BelowHalfBlue + "/" + pixels.Count +
                ", maxGreenBlueDifference=" + pixels.MaxGreenBlueDifference + ", DXT1_NM=" + usage.HasDxt1Keyword);
        }

        static InvalidDataException Rejected(string textureId, string reason) =>
            new InvalidDataException("Normal texture " + textureId + " rejected: " + reason +
                ". Preserve/verify the source encoding before adding an import policy; no NormalMap fallback is allowed.");
    }
}
