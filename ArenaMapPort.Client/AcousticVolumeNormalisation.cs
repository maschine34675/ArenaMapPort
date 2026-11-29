#nullable disable
using System;

namespace ArenaMapPort.Client
{
    /// <summary>
    /// The sign flip that gives a mirrored acoustic trigger volume an equivalent transform without a negative scale. Unity-free on
    /// purpose (plain numbers), so the xunit project links this file; <see cref="NativeSpatialAudio"/> applies it while it builds the
    /// inactive hierarchy. It is the companion of <see cref="AcousticVolumeRules"/>, which decides WHICH nodes may be mirrored.
    ///
    /// What vanilla and the source do: Arena authors some AudioTriggerArea volumes mirrored (Iceberg ten, Fort two; a scale of -1.467
    /// on X or -7.17 on Z, collider centre 0, size 1). The graph keeps that sign, and EFT reads the volume only through the
    /// transform, so the box itself is right. Unity, however, does not like a negative scale on a BoxCollider: its native code
    /// logs "BoxCollider does not support negative scale or size. The effective box size has been forced positive ..." (a Warning of
    /// the Unity Log, with the scene hierarchy path of the node). On Fort that line came twice in one millisecond, about 30 s into
    /// a raid with bots, when the first player or bot collider entered the two mirrored areas of Outdoor_gates (the trigger stay
    /// callback of EFT's ServerRoomColliderArea reads BoxCollider.size / center); graph build, activation and the room-bounds read
    /// at initialisation never logged it. That moment is inferred, not proven offline.
    ///
    /// What this does: a node with a negative scale component gets the same component with its sign flipped (scale F*S, F the
    /// diagonal of signs), and the centre of every BoxCollider on it gets the same flip (F*c). The node's world matrix becomes W*F, so
    /// a point of the box's local space (c + h) goes to W*F*(F*c + h') = W*(c + F*h'): the box's corner set is the same set (h ranges
    /// over the symmetric half sizes, F*h does too), hence the world box, Collider.bounds, the physics trigger shape and the
    /// InverseTransformPoint test of AIUtility.PointInOABB (it subtracts the centre in local space and compares unsigned half
    /// sizes: the local point and the centre are both multiplied by F) are identical. The equivalence needs a node with no child and
    /// no component that reads the signed scale: AcousticVolumeRules.MirroredVolumeNodes guarantees both for every node that may be
    /// negative at all. A node without a negative component is not touched (identity flip, the same floats as before).
    ///
    /// Host verification pending (docs/progress/spatial-audio.md, "2026-11-29 - mirrored trigger volumes").
    /// </summary>
    internal static class AcousticVolumeNormalisation
    {
        /// <summary>The signs (1 or -1) of a node's scale axes and whether any axis is mirrored.</summary>
        internal readonly struct Flip
        {
            internal readonly float X, Y, Z;
            internal Flip(float x, float y, float z) { X = x; Y = y; Z = z; }
            internal bool IsIdentity => X > 0 && Y > 0 && Z > 0;
        }

        internal static readonly Flip None = new Flip(1f, 1f, 1f);

        /// <summary>The flip of a node scale: -1 on every axis with a negative component, otherwise 1 (zero is not negative).</summary>
        internal static Flip FlipOf(float sx, float sy, float sz) => new Flip(sx < 0 ? -1f : 1f, sy < 0 ? -1f : 1f, sz < 0 ? -1f : 1f);

        /// <summary>The scale to build the node with: the absolute value of every axis (the same floats back for a node that has no negative component).</summary>
        internal static void NormalisedScale(float sx, float sy, float sz, out float x, out float y, out float z)
        {
            x = sx < 0 ? -sx : sx; y = sy < 0 ? -sy : sy; z = sz < 0 ? -sz : sz;
        }

        /// <summary>The collider centre to build with on a node that has this flip.</summary>
        internal static void FlippedCenter(Flip flip, float cx, float cy, float cz, out float x, out float y, out float z)
        {
            x = cx * flip.X; y = cy * flip.Y; z = cz * flip.Z;
        }

        /// <summary>
        /// True when the node can take the flip: it has a negative component and every axis it flips is finite and non-zero. The caller
        /// has already established that the node is a mirrored volume without children (<see cref="AcousticVolumeRules"/>).
        /// </summary>
        internal static bool CanNormalise(float sx, float sy, float sz) =>
            (sx < 0 || sy < 0 || sz < 0) && sx != 0 && sy != 0 && sz != 0 &&
            !float.IsNaN(sx) && !float.IsNaN(sy) && !float.IsNaN(sz) && !float.IsInfinity(sx) && !float.IsInfinity(sy) && !float.IsInfinity(sz);
    }
}
