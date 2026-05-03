# Pedal FM v1.0

A 4-operator FM generator for ReBuzz, designed to be driven by Pedal Chord
but works fine standalone or from a regular pattern.

## Design

- **4 operators per voice** — DX21/TX81Z lineage. Enough for rich timbres
  (chord stabs, EPs, pads, brass, bells); much faster to finish than 6-op.
- **8 algorithms**, all forward-pass (no feedback in v1). Linear chain, dual
  chain, branched, stacks, mixed, additive. See `Algorithms.cs`.
- **16 voices, one per pattern track.** Fits the Pedal Chord use case where
  each chord note has its own track. No cross-track stealing — voice index
  = track index. Cap is configurable (`Voices` parameter).
- **Sine-only operators** (8192-entry LUT with linear interp). Harmonic
  richness comes from the modulation chain itself; non-sine shapes are a
  TX81Z-style extension for later.
- **Anti-click fade-cross retrigger** (PedalTracker §4 pattern). When a new
  note arrives on a still-sounding voice, gain ramps to silence (~1.5 ms)
  then re-attacks inline. Inaudible click, audible attack restart.

## File layout

| File                   | Purpose |
|------------------------|---------|
| `PedalFM.csproj`       | Build config; deploys `.dll` to ReBuzz Generators |
| `SineTable.cs`         | Static 8192-entry sine LUT |
| `Algorithms.cs`        | 8-algorithm modulator/carrier topology table |
| `Envelope.cs`          | Per-op ADSR (linear A, exp D/R, level S) |
| `Operator.cs`          | Phase accumulator + envelope + level |
| `Voice.cs`             | 4-op render loop, anti-click envelope, deferred-trigger |
| `PedalFMMachine.cs`    | `IBuzzMachine`, parameters, multi-track note polling, Work |

## Parameters

### Per-track (pattern column)
- **Note** — z=C-4, s=C#-4 etc. (standard Buzz piano grid)

### Global (rack)
- **Algorithm** (1–8) — modulation topology
- **Output** (0–127) — master level
- **Voices** (1–16) — voice cap

### Per operator (×4: Op1, Op2, Op3, Op4)
- **Ratio** (0–127) — frequency multiplier in 0.125 steps. Value 7 = 1.0,
  15 = 2.0, 31 = 4.0, 127 = 16.0.
- **Detune** (0–100, centred at 50) — ±50 cents fine adjustment
- **Level** (0–127) — operator output gain (linear). For a modulator,
  this controls FM depth; for a carrier, audio level.
- **Attack** (0–127) — 0 to 4 s, x² curve
- **Decay** (0–127) — 0 to 8 s, x² curve
- **Sustain** (0–127) — 0 to 1.0 (level, not rate)
- **Release** (0–127) — 0 to 8 s, x² curve

The default patch (Algorithm 1, linear chain) is a generic EP-ish bell.
For a punchy chord stab, try **Algorithm 4** (3-on-1) with all three
modulator levels around 60–90 and short decays (~30).

## Notes on the implementation

### Multi-track chord delivery
Pedal Chord fires multiple notes simultaneously across tracks. ReBuzz's
`parametersChanged` only retains the last writer per parameter, which would
silently drop all but one chord note. `SetNote` polls `pvalues` for sibling
tracks (Core §14) so every note in the chord arrives intact.

### Voice-per-track
With one voice per track and `MaxTracks=16`, the machine auto-scales to
the chord size Pedal Chord is firing. Track 0 always owns voice 0, etc.
If `Voices` is set lower than the chord size, tracks beyond the cap wrap
modulo the cap and steal each other (with anti-click).

### Audio scale
Output is written at ±32768 (PedalComp §1). Internal DSP is at ±1.0.

### Threading
- `Work` runs on the audio thread.
- All parameter setters run on the audio thread (via `Tick()`).
- No UI thread interactions in v1 (no GUI yet).
- No `Song.Machines` access from the audio thread.

## Known v1 limitations / future work

1. **Operator feedback** — none. DX7-style self-modulation on op4 would
   add raspy/sawtooth character.
2. **Op fixed-frequency mode** — placeholder field exists (`_opFixed`)
   but no parameter exposes it. Useful for inharmonic bell tones.
3. **GUI** — none. Algorithm diagram + per-op envelope/ratio readouts
   would make patching much easier.
4. **Velocity** — uniform velocity 1.0.
5. **Glide/portamento** — not implemented.
6. **One-buffer pitch glitch on retrigger** — when a deferred trigger
   fires inline mid-buffer, the operator phase increments are still set
   to the previous note's frequencies until the next `Work()` call
   refreshes them. Audible only as a ~few-ms blip at low gain.
7. **Sub-tick timing** — notes are applied once at the start of each
   `Work()` buffer (typically a few ms quantisation).

## Build

```
dotnet build PedalFM.csproj -c Release
```

The post-build step copies `Pedal FM.NET.dll` to
`C:\Program Files\ReBuzz\Gear\Generators\`. Restart ReBuzz to pick up
changes.
