using System;

namespace PedalFM
{
    /// <summary>
    /// Single FM operator: phase accumulator + level + envelope.
    /// Plain class with public fields — Voice.Render() reads/writes these
    /// directly, no property dispatch in the hot path.
    /// </summary>
    internal sealed class Operator
    {
        // Phase as a 32-bit unsigned integer. Free wrap on overflow.
        // Cycles per second = (Inc / 2^32) * SR, so Inc = freqHz * 2^32 / SR.
        public uint  Phase;
        public uint  Inc;       // per-sample phase increment

        // Output level (linear gain 0..1).
        public float Level;

        // Per-op ADSR.
        public readonly Envelope Env = new Envelope();

        // Per-op parameter snapshot (kept here so Voice can update Inc when
        // the note changes without holding all 4 ops' state separately).
        public float Ratio;       // multiplier applied to base frequency
        public float DetuneCents; // ± cents added on top of ratio
        public bool  Fixed;       // if true, frequency is fixed (Ratio interpreted as Hz)

        // Cached inputs to dirty-check Inc recompute.
        float _cBaseHz = -1f;
        float _cRatio  = -2f;
        float _cDet    = -1f;
        bool  _cFixed  = false;
        int   _cSr     = -1;

        public void Reset()
        {
            Phase = 0;
            Inc   = 0;
            Env.Reset();
        }

        /// <summary>
        /// Recompute Inc from baseHz, Ratio, DetuneCents, Fixed, sample rate.
        /// No-op when all inputs unchanged.
        /// </summary>
        public void UpdateIncrement(float baseHz, int sampleRate)
        {
            if (baseHz == _cBaseHz && Ratio == _cRatio && DetuneCents == _cDet
                && Fixed == _cFixed && sampleRate == _cSr)
                return;

            _cBaseHz = baseHz;
            _cRatio  = Ratio;
            _cDet    = DetuneCents;
            _cFixed  = Fixed;
            _cSr     = sampleRate;

            float hz;
            if (Fixed)
            {
                // In fixed mode, "ratio" param is interpreted as hertz.
                hz = Ratio;
            }
            else
            {
                hz = baseHz * Ratio;
                if (DetuneCents != 0f)
                    hz *= MathF.Pow(2f, DetuneCents / 1200f);
            }

            // freqHz * 2^32 / SR — clamp to prevent overflow for rogue values.
            double incD = (double)hz * 4294967296.0 / sampleRate;
            if (incD < 0) incD = 0;
            if (incD > uint.MaxValue) incD = uint.MaxValue;
            Inc = (uint)incD;
        }
    }
}
