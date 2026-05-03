using System;

namespace PedalFM
{
    /// <summary>
    /// One polyphonic voice: 4 operators + master anti-click envelope +
    /// deferred-trigger machinery for clean retrigger of a sounding voice.
    ///
    /// The render loop is the per-sample hot path. Allocation-free.
    /// </summary>
    internal sealed class Voice
    {
        public const int OpCount = Algorithms.OpCount;

        // Anti-click fade rate. ~1.3 ms at 48 kHz, 1.5 ms at 44.1 (PedalTracker §4).
        const float FadeStep = 1f / 64f;
        const float NearZero = 1e-4f;

        // FM index scale: a modulator output of 1.0 contributes this many
        // cycles to the carrier phase. A typical "musical" range. The
        // user-visible "amount" of modulation comes from cranking modulator
        // levels up.
        public  const float ModIndex = 4.0f;

        public readonly Operator[] Ops = new Operator[OpCount];

        // Voice state
        public  bool  Active;          // voice allocated to a note (held or releasing)
        public  bool  Held;            // note still on (false during release tail)
        public  int   CurMidi = 60;
        public  uint  AgeSamples;      // increments per Render
        public  int   TrackOwner = -1; // pattern track that owns this voice

        // Anti-click master gain
        float _curGain    = 0f;
        float _targetGain = 0f;

        // Deferred-trigger state — when a new note arrives and _curGain > 0,
        // we stage the trigger, ramp gain to 0, then re-attack inline once silent.
        bool   _pendingTrigger;
        int    _pendingMidi;
        int    _pendingTrack;

        // Modulator output buffer (per-op, last sample). Updated in-place
        // inside the per-sample loop.
        readonly float[] _opOut = new float[OpCount];

        public Voice()
        {
            for (int i = 0; i < OpCount; i++) Ops[i] = new Operator();
        }

        /// <summary>Trigger a note; safe whether voice is idle, held, or releasing.</summary>
        public void Trigger(int midi, int trackOwner)
        {
            // If the voice is already audible, do a fade-cross retrigger.
            if (_curGain > NearZero)
            {
                _pendingTrigger = true;
                _pendingMidi    = midi;
                _pendingTrack   = trackOwner;
                _targetGain     = 0f;     // fade out; re-attack happens in Render
                return;
            }
            ApplyTriggerNow(midi, trackOwner);
        }

        void ApplyTriggerNow(int midi, int trackOwner)
        {
            CurMidi    = midi;
            TrackOwner = trackOwner;
            Active     = true;
            Held       = true;
            AgeSamples = 0;
            _targetGain = 1f;
            // _curGain remains where it was (typically 0 here) — Render ramps it up.

            for (int i = 0; i < OpCount; i++)
            {
                Ops[i].Phase = 0;       // align ops at phase 0 for consistent attack
                Ops[i].Env.NoteOn();
            }
        }

        /// <summary>Release the voice's envelopes. Voice continues to render until ops idle.</summary>
        public void Release()
        {
            if (!Active) return;
            Held = false;
            for (int i = 0; i < OpCount; i++)
                Ops[i].Env.NoteOff();
        }

        /// <summary>Hard kill — fade gain to 0; voice drops when silent.</summary>
        public void Stop()
        {
            _targetGain = 0f;
            Held = false;
        }

        /// <summary>True when this voice can be safely freed by the allocator.</summary>
        public bool IsIdle()
        {
            if (_pendingTrigger) return false;
            if (_curGain > NearZero) return false;
            for (int i = 0; i < OpCount; i++)
                if (Ops[i].Env.IsActive) return false;
            return !Held;
        }

        /// <summary>Update per-op increments — call when note or ratios change.</summary>
        public void UpdateFrequencies(float[] opRatios, float[] opDetunes, bool[] opFixed,
                                      int sampleRate, int pitchBendCents)
        {
            float baseHz = MidiToHz(CurMidi, pitchBendCents);
            for (int i = 0; i < OpCount; i++)
            {
                Ops[i].Ratio       = opRatios[i];
                Ops[i].DetuneCents = opDetunes[i];
                Ops[i].Fixed       = opFixed[i];
                Ops[i].UpdateIncrement(baseHz, sampleRate);
            }
        }

        /// <summary>Render n samples, mixing into dst (mono buffer) starting at offset 0.</summary>
        public void Render(float[] dst, int n, byte algo)
        {
            if (!Active && !_pendingTrigger && _curGain <= NearZero) return;

            byte[,] modMaskTbl = Algorithms.ModMask;
            byte    carrierMsk = Algorithms.CarrierMask[algo];

            for (int s = 0; s < n; s++)
            {
                // Anti-click gain ramp toward target
                if (_curGain < _targetGain)
                {
                    _curGain += FadeStep;
                    if (_curGain > _targetGain) _curGain = _targetGain;
                }
                else if (_curGain > _targetGain)
                {
                    _curGain -= FadeStep;
                    if (_curGain < _targetGain) _curGain = _targetGain;
                }

                // Inline-fire deferred trigger when fade-out reaches silence
                if (_pendingTrigger && _curGain <= NearZero && _targetGain == 0f)
                {
                    _pendingTrigger = false;
                    ApplyTriggerNow(_pendingMidi, _pendingTrack);
                    // NB: we don't refresh frequencies here. The machine will
                    // detect the new CurMidi next Work() and refresh. Slight
                    // latency (one buffer ~= a few ms) but no click.
                }

                // Forward-pass operator render
                float voiceSample = 0f;
                for (int op = 0; op < OpCount; op++)
                {
                    var o = Ops[op];

                    // Sum modulator contributions (in cycles, scaled by ModIndex)
                    float modCycles = 0f;
                    byte mask = modMaskTbl[algo, op];
                    if (mask != 0)
                    {
                        if ((mask & 0b0001) != 0) modCycles += _opOut[0];
                        if ((mask & 0b0010) != 0) modCycles += _opOut[1];
                        if ((mask & 0b0100) != 0) modCycles += _opOut[2];
                    }

                    // Phase + modulation. Convert modCycles -> phase fraction.
                    uint modPhase = o.Phase;
                    if (modCycles != 0f)
                    {
                        long modOff = (long)(modCycles * ModIndex * 4294967296.0);
                        modPhase = unchecked((uint)((long)o.Phase + modOff));
                    }

                    float opSample = SineTable.Lookup(modPhase) * o.Level * o.Env.Process();
                    _opOut[op] = opSample;

                    if ((carrierMsk & (1 << op)) != 0)
                        voiceSample += opSample;

                    o.Phase = unchecked(o.Phase + o.Inc);
                }

                dst[s] += voiceSample * _curGain;
            }

            AgeSamples += (uint)n;

            // Finalise voice if everything has gone quiet.
            if (!_pendingTrigger && _curGain <= NearZero && !Held)
            {
                bool anyEnvActive = false;
                for (int i = 0; i < OpCount; i++)
                    if (Ops[i].Env.IsActive) { anyEnvActive = true; break; }
                if (!anyEnvActive)
                {
                    Active     = false;
                    TrackOwner = -1;
                }
            }
        }

        public static float MidiToHz(int midi, int bendCents = 0)
        {
            // 440 Hz at MIDI 69 (A4)
            float semis = midi - 69 + bendCents / 100f;
            return 440f * MathF.Pow(2f, semis / 12f);
        }
    }
}
