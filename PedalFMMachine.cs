// ============================================================================
// PedalFMMachine.cs — Pedal FM v1.0
//
// 4-operator FM generator, 16 voices (one per pattern track), 8 algorithms.
// Designed to be driven by Pedal Chord but works fine standalone.
//
// Every parameter follows the Core/PedalComp rules:
//   - MinValue >= 0; the DSP applies any required offset (PedalComp §2)
//   - No IsStateless=true on user-facing params (Core §25)
// Per-track note delivery uses the pvalues polling workaround (Core §14)
// to avoid silent drops when chord tracks fire on the same row.
// ============================================================================

using System;
using System.Collections.Concurrent;
using System.Linq;
using System.Reflection;
using BuzzGUI.Interfaces;
using Buzz.MachineInterface;

namespace PedalFM
{
    [MachineDecl(
        Name        = "Pedal FM",
        ShortName   = "PedalFM",
        Author      = "Pedal",
        MaxTracks   = MAX_TRACKS,
        InputCount  = 0,
        OutputCount = 1)]
    public sealed class PedalFMMachine : IBuzzMachine
    {
        public const int MAX_TRACKS = 16;
        public const int NUM_OPS    = Algorithms.OpCount;

        // Sample scale: Buzz uses ±32768 for both effects and generators
        // (PedalComp §1 — scale up at output).
        const float OUT_SCALE = 32768f;

        // ── Host plumbing ──────────────────────────────────────────────────
        readonly IBuzzMachineHost _host;
        IBuzz Buzz => _host?.Machine?.Graph?.Buzz;

        // ── Voices ─────────────────────────────────────────────────────────
        readonly Voice[] _voices = new Voice[MAX_TRACKS];

        // ── Per-track pending note delivery ────────────────────────────────
        readonly byte[] _pendingNote    = new byte[MAX_TRACKS];
        readonly bool[] _hasPendingNote = new bool[MAX_TRACKS];

        // ── Multi-track polling cache (Core §14) ───────────────────────────
        IParameter _ownNoteParam;
        ConcurrentDictionary<int,int> _ownNotePValues;

        // ── Per-op configuration mirrors (refreshed once per Work) ─────────
        readonly float[] _opRatios  = new float[NUM_OPS];
        readonly float[] _opDetunes = new float[NUM_OPS];
        readonly bool[]  _opFixed   = new bool[NUM_OPS]; // reserved for future use
        readonly float[] _opLevels  = new float[NUM_OPS];

        // ── Scratch render buffer (instance, not static — Core §22). ───────
        float[] _scratch = new float[256];

        // ────────────────────────────────────────────────────────────────────
        // Constructor — keep light; ParameterGroups not ready yet (Core §15).
        // ────────────────────────────────────────────────────────────────────
        public PedalFMMachine(IBuzzMachineHost host)
        {
            _host = host;
            for (int i = 0; i < MAX_TRACKS; i++) _voices[i] = new Voice();
        }

        // ====================================================================
        // PER-TRACK PARAMETER — Note
        // ====================================================================
        [ParameterDecl(
            Name        = "Note",
            Description = "Note to play on this voice (one voice per track).")]
        public void SetNote(Note value, int track)
        {
            if ((uint)track >= MAX_TRACKS) return;

            _pendingNote[track]    = value.Value;
            _hasPendingNote[track] = true;

            // Poll sibling tracks' pvalues to recover notes that
            // parametersChanged dropped (Core §14).
            EnsurePollFields();
            if (_ownNotePValues != null)
            {
                int noVal = _ownNoteParam.NoValue; // 0 for Note type
                for (int t = 0; t < MAX_TRACKS; t++)
                {
                    if (t == track) continue;
                    if (_hasPendingNote[t]) continue; // a real setter call wins
                    int pv;
                    if (_ownNotePValues.TryGetValue(t, out pv) && pv != noVal && pv != 0)
                    {
                        _pendingNote[t]    = (byte)pv;
                        _hasPendingNote[t] = true;
                    }
                }
            }
        }

        void EnsurePollFields()
        {
            if (_ownNotePValues != null) return;
            try
            {
                if (_ownNoteParam == null)
                {
                    var pg = _host?.Machine?.ParameterGroups;
                    if (pg == null || pg.Count < 3) return;
                    _ownNoteParam = pg[2].Parameters
                        .FirstOrDefault(p => p?.Type == ParameterType.Note);
                }
                if (_ownNoteParam == null) return;

                var fi = _ownNoteParam.GetType().GetField("pvalues",
                    BindingFlags.NonPublic | BindingFlags.Instance);
                if (fi != null)
                    _ownNotePValues =
                        fi.GetValue(_ownNoteParam) as ConcurrentDictionary<int,int>;
            }
            catch { /* never break audio for diagnostics */ }
        }

        // ====================================================================
        // GLOBAL PARAMETERS
        // ====================================================================
        [ParameterDecl(
            Name              = "Algorithm",
            MinValue          = 0,
            MaxValue          = 7,
            DefValue          = 0,
            ValueDescriptions = new[]
            {
                "1: Linear",
                "2: Dual chain",
                "3: Branched",
                "4: 3-on-1",
                "5: Mixed",
                "6: Twin pair",
                "7: Additive",
                "8: Pad+carrier",
            })]
        public int Algorithm { get; set; } = 0;

        [ParameterDecl(Name = "Output", MinValue = 0, MaxValue = 127, DefValue = 100,
                       Description = "Master output level.")]
        public int OutLevel { get; set; } = 100;

        [ParameterDecl(Name = "Voices", MinValue = 1, MaxValue = 16, DefValue = 8,
                       Description = "Maximum simultaneous voices.")]
        public int VoiceCap { get; set; } = 8;

        // Per-op parameters — declared as four blocks of seven properties.

        // ── Op 1 ──
        [ParameterDecl(Name = "Op1 Ratio",   MinValue = 0, MaxValue = 127, DefValue = 7)]   public int Op1Ratio   { get; set; } = 7;
        [ParameterDecl(Name = "Op1 Detune",  MinValue = 0, MaxValue = 100, DefValue = 50)]  public int Op1Detune  { get; set; } = 50;
        [ParameterDecl(Name = "Op1 Level",   MinValue = 0, MaxValue = 127, DefValue = 100)] public int Op1Level   { get; set; } = 100;
        [ParameterDecl(Name = "Op1 Attack",  MinValue = 0, MaxValue = 127, DefValue = 4)]   public int Op1Attack  { get; set; } = 4;
        [ParameterDecl(Name = "Op1 Decay",   MinValue = 0, MaxValue = 127, DefValue = 50)]  public int Op1Decay   { get; set; } = 50;
        [ParameterDecl(Name = "Op1 Sustain", MinValue = 0, MaxValue = 127, DefValue = 100)] public int Op1Sustain { get; set; } = 100;
        [ParameterDecl(Name = "Op1 Release", MinValue = 0, MaxValue = 127, DefValue = 40)]  public int Op1Release { get; set; } = 40;

        // ── Op 2 ──
        [ParameterDecl(Name = "Op2 Ratio",   MinValue = 0, MaxValue = 127, DefValue = 7)]   public int Op2Ratio   { get; set; } = 7;
        [ParameterDecl(Name = "Op2 Detune",  MinValue = 0, MaxValue = 100, DefValue = 50)]  public int Op2Detune  { get; set; } = 50;
        [ParameterDecl(Name = "Op2 Level",   MinValue = 0, MaxValue = 127, DefValue = 80)]  public int Op2Level   { get; set; } = 80;
        [ParameterDecl(Name = "Op2 Attack",  MinValue = 0, MaxValue = 127, DefValue = 4)]   public int Op2Attack  { get; set; } = 4;
        [ParameterDecl(Name = "Op2 Decay",   MinValue = 0, MaxValue = 127, DefValue = 50)]  public int Op2Decay   { get; set; } = 50;
        [ParameterDecl(Name = "Op2 Sustain", MinValue = 0, MaxValue = 127, DefValue = 100)] public int Op2Sustain { get; set; } = 100;
        [ParameterDecl(Name = "Op2 Release", MinValue = 0, MaxValue = 127, DefValue = 40)]  public int Op2Release { get; set; } = 40;

        // ── Op 3 ──
        [ParameterDecl(Name = "Op3 Ratio",   MinValue = 0, MaxValue = 127, DefValue = 15)]  public int Op3Ratio   { get; set; } = 15;
        [ParameterDecl(Name = "Op3 Detune",  MinValue = 0, MaxValue = 100, DefValue = 50)]  public int Op3Detune  { get; set; } = 50;
        [ParameterDecl(Name = "Op3 Level",   MinValue = 0, MaxValue = 127, DefValue = 70)]  public int Op3Level   { get; set; } = 70;
        [ParameterDecl(Name = "Op3 Attack",  MinValue = 0, MaxValue = 127, DefValue = 4)]   public int Op3Attack  { get; set; } = 4;
        [ParameterDecl(Name = "Op3 Decay",   MinValue = 0, MaxValue = 127, DefValue = 50)]  public int Op3Decay   { get; set; } = 50;
        [ParameterDecl(Name = "Op3 Sustain", MinValue = 0, MaxValue = 127, DefValue = 100)] public int Op3Sustain { get; set; } = 100;
        [ParameterDecl(Name = "Op3 Release", MinValue = 0, MaxValue = 127, DefValue = 40)]  public int Op3Release { get; set; } = 40;

        // ── Op 4 (default carrier in most algorithms) ──
        [ParameterDecl(Name = "Op4 Ratio",   MinValue = 0, MaxValue = 127, DefValue = 7)]   public int Op4Ratio   { get; set; } = 7;
        [ParameterDecl(Name = "Op4 Detune",  MinValue = 0, MaxValue = 100, DefValue = 50)]  public int Op4Detune  { get; set; } = 50;
        [ParameterDecl(Name = "Op4 Level",   MinValue = 0, MaxValue = 127, DefValue = 127)] public int Op4Level   { get; set; } = 127;
        [ParameterDecl(Name = "Op4 Attack",  MinValue = 0, MaxValue = 127, DefValue = 4)]   public int Op4Attack  { get; set; } = 4;
        [ParameterDecl(Name = "Op4 Decay",   MinValue = 0, MaxValue = 127, DefValue = 60)]  public int Op4Decay   { get; set; } = 60;
        [ParameterDecl(Name = "Op4 Sustain", MinValue = 0, MaxValue = 127, DefValue = 110)] public int Op4Sustain { get; set; } = 110;
        [ParameterDecl(Name = "Op4 Release", MinValue = 0, MaxValue = 127, DefValue = 50)]  public int Op4Release { get; set; } = 50;

        // ====================================================================
        // PARAMETER MAPPING
        // ====================================================================
        // Ratio: linear 0.125 step. value=7 -> 1.0, 15 -> 2.0, 31 -> 4.0, 127 -> 16.0.
        static float MapRatio(int v)   => (v + 1) * 0.125f;
        // Detune: ±50 cents (centred at 50).
        static float MapDetune(int v)  => v - 50;
        // Level: 0..1 linear.
        static float MapLevel(int v)   => v / 127f;
        // Sustain: 0..1 linear.
        static float MapSustain(int v) => v / 127f;
        // Time params: x^2 curve, attack max 4 s, decay/release max 8 s.
        static float MapTime(int v, float maxSec)
        {
            float n = v / 127f;
            return n * n * maxSec;
        }
        // Output level: 0..1 with a slight curve so 100 ≈ 0 dB-ish.
        static float MapOutLevel(int v) => (v / 100f) * (v / 100f) * 0.5f;

        // ====================================================================
        // WORK (generator signature)
        // ====================================================================
        public bool Work(Sample[] output, int numsamples, WorkModes mode)
        {
            if (output == null || numsamples <= 0) return false;

            // 1. Apply pending note events. Once at the start of each buffer —
            //    sub-buffer timing isn't worth the complexity for v1.
            ApplyPendingNotes();

            // 2. Refresh per-op configs and voice frequencies.
            RefreshOpConfig();
            int sr = (int)(_host?.MasterInfo?.SamplesPerSec ?? 44100);
            if (sr <= 0) sr = 44100;

            byte algo = (byte)Math.Clamp(Algorithm, 0, Algorithms.Count - 1);
            int  cap  = Math.Clamp(VoiceCap, 1, MAX_TRACKS);

            for (int v = 0; v < cap; v++)
            {
                var voice = _voices[v];
                if (voice.IsIdle()) continue;

                for (int op = 0; op < NUM_OPS; op++)
                {
                    var o = voice.Ops[op];
                    o.Level = _opLevels[op];
                    ConfigureEnvelope(op, o.Env, sr);
                }
                voice.UpdateFrequencies(_opRatios, _opDetunes, _opFixed, sr, 0);
            }

            // 3. Render. Allocate scratch lazily (instance, not static).
            if (_scratch.Length < numsamples)
                _scratch = new float[Math.Max(numsamples, _scratch.Length * 2)];
            Array.Clear(_scratch, 0, numsamples);

            bool anyActive = false;
            for (int v = 0; v < cap; v++)
            {
                var voice = _voices[v];
                if (voice.IsIdle()) continue;   // covers held, releasing, fading-cross
                anyActive = true;
                voice.Render(_scratch, numsamples, algo);
            }

            // 4. Master gain + scale to ±32768. Mono -> stereo (centred).
            float gain = MapOutLevel(OutLevel) * OUT_SCALE;
            for (int i = 0; i < numsamples; i++)
            {
                float s = _scratch[i] * gain;
                output[i].L = s;
                output[i].R = s;
            }

            return anyActive;
        }

        void ApplyPendingNotes()
        {
            int cap = Math.Clamp(VoiceCap, 1, MAX_TRACKS);
            for (int t = 0; t < MAX_TRACKS; t++)
            {
                if (!_hasPendingNote[t]) continue;
                _hasPendingNote[t] = false;
                byte b = _pendingNote[t];
                if (b == 0) continue; // NoValue — shouldn't happen but guard

                // Track index drives voice slot directly (one voice per track).
                int v = (t < cap) ? t : t % cap;
                var voice = _voices[v];

                if (b == 255)
                {
                    voice.Release();
                }
                else
                {
                    int midi = BuzzNoteToMidi(b);
                    voice.Trigger(midi, t);
                }
            }
        }

        void RefreshOpConfig()
        {
            _opRatios[0]  = MapRatio(Op1Ratio);
            _opRatios[1]  = MapRatio(Op2Ratio);
            _opRatios[2]  = MapRatio(Op3Ratio);
            _opRatios[3]  = MapRatio(Op4Ratio);

            _opDetunes[0] = MapDetune(Op1Detune);
            _opDetunes[1] = MapDetune(Op2Detune);
            _opDetunes[2] = MapDetune(Op3Detune);
            _opDetunes[3] = MapDetune(Op4Detune);

            _opLevels[0]  = MapLevel(Op1Level);
            _opLevels[1]  = MapLevel(Op2Level);
            _opLevels[2]  = MapLevel(Op3Level);
            _opLevels[3]  = MapLevel(Op4Level);

            // _opFixed[*] all false in v1
        }

        void ConfigureEnvelope(int opIndex, Envelope env, int sr)
        {
            int a, d, s, r;
            switch (opIndex)
            {
                case 0: a = Op1Attack; d = Op1Decay; s = Op1Sustain; r = Op1Release; break;
                case 1: a = Op2Attack; d = Op2Decay; s = Op2Sustain; r = Op2Release; break;
                case 2: a = Op3Attack; d = Op3Decay; s = Op3Sustain; r = Op3Release; break;
                case 3: a = Op4Attack; d = Op4Decay; s = Op4Sustain; r = Op4Release; break;
                default: return;
            }
            env.Configure(
                MapTime(a, 4f),
                MapTime(d, 8f),
                MapSustain(s),
                MapTime(r, 8f),
                sr);
        }

        // ── Note encoding helper (Core §7) ─────────────────────────────────
        static int BuzzNoteToMidi(byte b)
        {
            int oct  = (b >> 4) & 0x0F;
            int semi = (b & 0x0F) - 1;
            return oct * 12 + semi;
        }
    }
}
