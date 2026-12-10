#!/usr/bin/env python3
"""
Pedal FM preset bank generator (v2 — categorised, ~80 presets).

Design notes
------------
- Preset names are prefixed with their category followed by " - " so they
  group alphabetically in the ReBuzz preset menu:
      Bass - Donk, Bass - Reese, ..., Bell - Crystal, ..., Pad - Choir, ...
- Each preset is a dict with sparse keys; anything not specified falls back
  to the DEFAULTS. Op rows are (ratio, detune, level, attack, decay,
  sustain, release).
- Percussive bass recipe (heavily represented): short/sharp modulator env
  (D=15-25, S=0, R=20), long carrier env (D=70, S=120, R=40), Op1 feedback
  30-70 for saw-like character, high Op1 VelSens (50-80) so harder hits are
  brighter. Algo 0 or 1 preferred.

Parameter mapping reminder (from PedalFMMachine.cs)
----------------------------------------------------
- Ratio: (v+1) * 0.125  → v=7 -> 1.0x, v=15 -> 2.0x, v=31 -> 4.0x, v=63 -> 8.0x
- Detune: v-50 cents    → 50 = 0 cents, 25 = -25c, 75 = +25c
- Level: v/127          → 0..1
- Time: (v/127)^2 * max → A max 4s, D/R max 8s
      v=4  -> 4ms A, 8ms D
      v=15 -> 56ms A, 112ms D
      v=30 -> 220ms A, 450ms D
      v=50 -> 620ms A, 1240ms D
      v=80 -> 1.6s A, 3.2s D
"""
import xml.etree.ElementTree as ET

MACHINE_NAME = "Pedal FM"

# Parameter declaration order (must match PedalFMMachine.cs exactly).
PARAM_ORDER = [
    ("Algorithm",    0),
    ("Output",       1),
    ("Voices",       2),
    ("Op1 Ratio",    3),  ("Op1 Detune",   4),  ("Op1 Level",   5),
    ("Op1 Attack",   6),  ("Op1 Decay",    7),  ("Op1 Sustain", 8),  ("Op1 Release",  9),
    ("Op2 Ratio",   10),  ("Op2 Detune",  11),  ("Op2 Level",  12),
    ("Op2 Attack",  13),  ("Op2 Decay",   14),  ("Op2 Sustain",15),  ("Op2 Release", 16),
    ("Op3 Ratio",   17),  ("Op3 Detune",  18),  ("Op3 Level",  19),
    ("Op3 Attack",  20),  ("Op3 Decay",   21),  ("Op3 Sustain",22),  ("Op3 Release", 23),
    ("Op4 Ratio",   24),  ("Op4 Detune",  25),  ("Op4 Level",  26),
    ("Op4 Attack",  27),  ("Op4 Decay",   28),  ("Op4 Sustain",29),  ("Op4 Release", 30),
    # v1.1
    ("Op1 Feedback", 31),
    ("Compound Mod", 32),
    # v1.2
    ("Glide",        33),
    ("LFO Rate",     34),
    ("LFO Shape",    35),  # 0=Sine 1=Tri 2=Sqr 3=Saw 4=S&H
    ("LFO Pitch",    36),
    ("LFO Mod",      37),
    ("Op1 VelSens",  38),
    ("Op2 VelSens",  39),
    ("Op3 VelSens",  40),
    ("Op4 VelSens",  41),
]

# Default value per parameter (used when a preset doesn't specify).
DEFAULTS = {
    "Algorithm": 0, "Output": 100, "Voices": 8,
    "Op1 Ratio": 7, "Op1 Detune": 50, "Op1 Level": 100,
    "Op1 Attack": 4, "Op1 Decay": 50, "Op1 Sustain": 100, "Op1 Release": 40,
    "Op2 Ratio": 7, "Op2 Detune": 50, "Op2 Level": 80,
    "Op2 Attack": 4, "Op2 Decay": 50, "Op2 Sustain": 100, "Op2 Release": 40,
    "Op3 Ratio": 15, "Op3 Detune": 50, "Op3 Level": 70,
    "Op3 Attack": 4, "Op3 Decay": 50, "Op3 Sustain": 100, "Op3 Release": 40,
    "Op4 Ratio": 7, "Op4 Detune": 50, "Op4 Level": 127,
    "Op4 Attack": 4, "Op4 Decay": 60, "Op4 Sustain": 110, "Op4 Release": 50,
    "Op1 Feedback": 0, "Compound Mod": 32,
    "Glide": 0, "LFO Rate": 60, "LFO Shape": 0, "LFO Pitch": 0, "LFO Mod": 0,
    "Op1 VelSens": 0, "Op2 VelSens": 0, "Op3 VelSens": 0, "Op4 VelSens": 0,
}


def P(name, algo, voices, op1, op2, op3, op4, *,
      output=100, feedback=0, compound=32, glide=0,
      lfo_rate=60, lfo_shape=0, lfo_pitch=0, lfo_mod=0,
      vs=(0, 0, 0, 0), comment=""):
    """Build a preset dict from positional op rows + sparse keyword overrides."""
    r1, d1, l1, a1, dc1, s1, rl1 = op1
    r2, d2, l2, a2, dc2, s2, rl2 = op2
    r3, d3, l3, a3, dc3, s3, rl3 = op3
    r4, d4, l4, a4, dc4, s4, rl4 = op4
    return dict(
        _name=name, _comment=comment,
        Algorithm=algo, Output=output, Voices=voices,
        **{"Op1 Ratio": r1, "Op1 Detune": d1, "Op1 Level": l1,
           "Op1 Attack": a1, "Op1 Decay": dc1, "Op1 Sustain": s1, "Op1 Release": rl1,
           "Op2 Ratio": r2, "Op2 Detune": d2, "Op2 Level": l2,
           "Op2 Attack": a2, "Op2 Decay": dc2, "Op2 Sustain": s2, "Op2 Release": rl2,
           "Op3 Ratio": r3, "Op3 Detune": d3, "Op3 Level": l3,
           "Op3 Attack": a3, "Op3 Decay": dc3, "Op3 Sustain": s3, "Op3 Release": rl3,
           "Op4 Ratio": r4, "Op4 Detune": d4, "Op4 Level": l4,
           "Op4 Attack": a4, "Op4 Decay": dc4, "Op4 Sustain": s4, "Op4 Release": rl4,
           "Op1 Feedback": feedback, "Compound Mod": compound,
           "Glide": glide, "LFO Rate": lfo_rate, "LFO Shape": lfo_shape,
           "LFO Pitch": lfo_pitch, "LFO Mod": lfo_mod,
           "Op1 VelSens": vs[0], "Op2 VelSens": vs[1],
           "Op3 VelSens": vs[2], "Op4 VelSens": vs[3]})


# =============================================================================
# PRESETS — grouped by category, prefixed for alphabetic menu grouping
# =============================================================================
PRESETS = [

    # ========================================================================
    # BASS — 18 presets, heavy emphasis on percussive
    # ========================================================================

    # ─── Heavy percussive bass ──────────────────────────────────────────────
    P("Bass - Donk", algo=0, voices=1,
      op1=( 7, 50,  95, 2, 15,   0, 20),   # mod: sharp donk transient
      op2=( 7, 50,  55, 2, 25,   0, 25),
      op3=(15, 50,  40, 2, 20,   0, 20),
      op4=( 7, 50, 127, 2, 70, 120, 40),   # carrier: clean body
      feedback=50, glide=10, vs=(70, 40, 30, 10),
      comment="Classic FM donk bass. Sharp modulator decay + saw feedback for the signature attack."),

    P("Bass - Punch Kick", algo=1, voices=1,
      op1=(15, 50, 110, 2, 10,   0, 15),   # click: high-ratio burst
      op2=( 7, 50, 110, 2, 65, 115, 30),   # click carrier (body 1)
      op3=( 7, 50,  50, 2, 18,   0, 20),
      op4=( 3, 50, 127, 2, 75, 120, 45),   # deep carrier body
      feedback=25, vs=(75, 35, 50, 15),
      comment="Kick-bass hybrid. Transient click up top, deep sub body under it."),

    P("Bass - Snap", algo=0, voices=1,
      op1=(23, 50, 115, 2,  8,   0, 12),   # very short, high-ratio snap
      op2=( 7, 50,  70, 2, 18,   0, 18),
      op3=( 7, 50,  45, 2, 25,   0, 25),
      op4=( 7, 50, 127, 2, 60, 115, 35),
      feedback=35, glide=8, vs=(80, 50, 30, 10),
      comment="Aggressive snappy percussive bass. Ultra-short modulator chain."),

    P("Bass - Thump", algo=1, voices=1,
      op1=( 7, 50,  95, 2, 22,   0, 25),
      op2=( 3, 50, 120, 2, 85, 125, 50),   # deep thump body
      op3=(11, 50,  85, 2, 12,   0, 15),   # tight click modulator
      op4=( 3, 50, 127, 2, 90, 127, 55),
      feedback=30, vs=(50, 30, 65, 20),
      comment="Deep thump with tight click. Dual-carrier sub layer."),

    P("Bass - FM Donk Detroit", algo=0, voices=1,
      op1=(11, 50, 100, 2, 18,   0, 22),
      op2=( 7, 50,  65, 2, 22,   0, 22),
      op3=( 7, 50,  50, 2, 28,   0, 28),
      op4=( 7, 50, 127, 2, 75, 120, 42),
      feedback=55, glide=15, vs=(70, 50, 40, 15),
      comment="Detroit-style FM bass. Heavier feedback, longer donk tail."),

    P("Bass - Click Bass", algo=1, voices=1,
      op1=(31, 50, 120, 2,  6,   0, 10),   # very bright, very short click
      op2=( 7, 50, 127, 2, 65, 118, 35),   # carrier 1 body
      op3=(15, 50,  55, 2, 18,   0, 18),
      op4=( 3, 50, 100, 2, 80, 125, 50),   # carrier 2 sub
      feedback=20, vs=(85, 30, 50, 15),
      comment="Hard click on top of a deep sub. Dual-chain algo for clean separation."),

    P("Bass - Metal Punch", algo=2, voices=1,
      op1=(15, 50, 110, 2, 15,   0, 18),
      op2=(11, 50,  85, 2, 18,   0, 20),
      op3=( 7, 50,  70, 2, 22,   0, 22),
      op4=( 7, 50, 127, 2, 65, 115, 40),
      feedback=65, compound=80, glide=8, vs=(75, 55, 40, 15),
      comment="Dirty metallic percussive bass. High feedback and compound mod open the harmonics up."),

    P("Bass - Sub Punch", algo=1, voices=1,
      op1=( 7, 50,  80, 2, 20,   0, 22),
      op2=( 3, 50, 127, 2, 75, 125, 48),   # fat sub body
      op3=( 7, 50,  60, 2, 16,   0, 18),
      op4=( 3, 50, 127, 2, 85, 127, 55),
      feedback=20, vs=(55, 20, 55, 15),
      comment="Punchy sub bass. Keeps the low-end weight with a tight transient."),

    P("Bass - Woof", algo=5, voices=1,
      op1=(11, 50, 100, 2, 25,  40, 30),
      op2=( 7, 50,  75, 2, 30,  30, 28),
      op3=( 7, 48,  95, 4, 70, 115, 45),
      op4=( 7, 52,  95, 4, 70, 115, 45),
      feedback=40, compound=55, glide=20, vs=(60, 40, 35, 25),
      comment="Fat woof bass. Twin-pair detuned for weight and width."),

    P("Bass - Growl", algo=5, voices=1,
      op1=(11, 50, 110, 2, 40,  60, 40),
      op2=( 7, 50,  80, 2, 30,  40, 30),
      op3=( 7, 47, 100, 4, 65, 120, 45),
      op4=( 7, 53, 100, 4, 65, 120, 45),
      feedback=60, compound=70, glide=18,
      lfo_rate=48, lfo_shape=0, lfo_pitch=0, lfo_mod=30,
      vs=(50, 40, 30, 30),
      comment="Animated growl bass. Slow LFO on levels adds motion."),

    # ─── Sustained / played bass ────────────────────────────────────────────
    P("Bass - Reese", algo=5, voices=1,
      op1=(11, 50,  90, 4, 45, 100, 50),
      op2=( 7, 50,  65, 4, 50, 100, 40),
      op3=( 7, 46, 110, 6, 60, 127, 50),   # detuned carrier A
      op4=( 7, 54, 110, 6, 60, 127, 50),   # detuned carrier B
      feedback=55, compound=60, glide=25,
      vs=(45, 35, 25, 25),
      comment="Classic Reese bass. Detuned twin-pair with sustained movement."),

    P("Bass - Sub Deep", algo=1, voices=1,
      op1=( 7, 50,  50, 4, 40,  70, 35),
      op2=( 3, 50, 127, 4, 60, 127, 50),   # deep sub carrier
      op3=( 7, 50,  35, 4, 40,  60, 30),
      op4=( 3, 50, 127, 4, 60, 127, 50),
      feedback=10, glide=20, vs=(30, 10, 30, 10),
      comment="Pure sub bass. Minimal harmonics for clean low end."),

    P("Bass - FM Round", algo=0, voices=1,
      op1=( 7, 50,  85, 4, 45,  50, 40),
      op2=( 7, 50,  70, 4, 45,  70, 40),
      op3=( 7, 50,  60, 4, 50,  80, 40),
      op4=( 7, 50, 127, 4, 60, 120, 45),
      feedback=20, glide=25, vs=(40, 40, 40, 20),
      comment="Round-sounding played FM bass. Classic linear chain for musical tone."),

    P("Bass - Pluck Bass", algo=0, voices=1,
      op1=(15, 50,  90, 2, 25,   0, 20),
      op2=( 7, 50,  70, 2, 35,  20, 25),
      op3=( 7, 50,  55, 2, 40,  30, 28),
      op4=( 7, 50, 127, 2, 70,  70, 35),
      feedback=35, glide=12, vs=(60, 50, 40, 20),
      comment="Bright plucked bass. Short envelopes all the way down."),

    P("Bass - Rubber", algo=2, voices=1,
      op1=(15, 50,  95, 2, 30,  20, 25),
      op2=( 7, 50,  75, 2, 40,  40, 30),
      op3=( 7, 50,  65, 4, 45,  60, 35),
      op4=( 7, 50, 127, 4, 65, 110, 45),
      feedback=40, compound=50, glide=18, vs=(55, 50, 35, 20),
      comment="Bouncy rubber bass. Branched algo adds squelch to the decay."),

    P("Bass - Wobble", algo=1, voices=1,
      op1=(11, 50,  85, 4, 40,  80, 40),
      op2=( 7, 50, 110, 6, 50, 120, 50),
      op3=(15, 50,  65, 4, 40,  70, 35),
      op4=( 3, 50, 127, 6, 60, 127, 55),
      feedback=50, glide=15,
      lfo_rate=50, lfo_shape=0, lfo_pitch=0, lfo_mod=80,
      vs=(40, 30, 40, 20),
      comment="Wobble bass. LFO Mod cranked to drive the signature level swings."),

    P("Bass - Acid", algo=0, voices=1,
      op1=(15, 50, 105, 2, 25,   0, 22),
      op2=( 7, 50,  75, 2, 40,  30, 30),
      op3=(11, 50,  60, 2, 35,  20, 25),
      op4=( 7, 50, 127, 2, 70, 110, 40),
      feedback=70, compound=65, glide=30, vs=(65, 55, 40, 20),
      comment="Squelchy acid-style bass. Max feedback for that 303 bite."),

    P("Bass - Organ Sub", algo=6, voices=1,
      op1=( 3, 50,  90, 4, 30, 127, 45),   # sub (0.5x)
      op2=( 7, 50, 110, 4, 30, 127, 45),   # fundamental
      op3=(15, 50,  60, 4, 35, 127, 45),   # 2nd harmonic
      op4=(23, 50,  35, 4, 40, 127, 45),   # 3rd harmonic
      glide=15, vs=(20, 20, 20, 20),
      comment="Additive organ-style sustained bass. Drawbar-balanced harmonics."),

    # ========================================================================
    # BELL — 8 presets
    # ========================================================================
    P("Bell - Crystal", algo=3, voices=8,
      op1=(23, 50,  75, 0, 55,   0, 50),
      op2=(31, 50,  70, 0, 55,   0, 50),
      op3=(47, 50,  60, 0, 55,   0, 50),
      op4=( 7, 50, 127, 0, 90,   0, 90),
      vs=(55, 55, 45, 10),
      comment="Three inharmonic mods on one carrier. Pure crystalline bell."),

    P("Bell - Tubular", algo=3, voices=6,
      op1=(15, 50,  70, 0, 60,  10, 55),
      op2=(31, 50,  65, 0, 60,  10, 55),
      op3=(63, 50,  55, 0, 55,   0, 50),
      op4=( 7, 50, 127, 0, 90,  20, 80),
      feedback=15, vs=(50, 50, 45, 15),
      comment="Church-bell-like tubular tone. Deeper fundamental, long decay."),

    P("Bell - Glass", algo=0, voices=8,
      op1=(31, 50,  60, 0, 50,   0, 45),
      op2=(15, 50,  55, 0, 55,   0, 50),
      op3=( 7, 50,  50, 0, 60,   0, 55),
      op4=( 7, 50, 127, 0, 85,  15, 70),
      vs=(60, 55, 45, 15),
      comment="Fragile glass bell. Linear chain with inharmonic op1."),

    P("Bell - Marimba", algo=0, voices=8,
      op1=(15, 50,  75, 0, 25,   0, 25),
      op2=( 7, 50,  60, 0, 30,   0, 30),
      op3=( 7, 50,  50, 0, 35,   0, 35),
      op4=( 7, 50, 127, 0, 50,  25, 40),
      vs=(45, 45, 50, 15),
      comment="Wooden marimba. Short decay, no sustain."),

    P("Bell - Vibraphone", algo=0, voices=8,
      op1=( 7, 50,  60, 0, 55,  30, 70),
      op2=( 7, 50,  70, 0, 55,  40, 70),
      op3=(15, 50,  55, 0, 60,  35, 70),
      op4=( 7, 50, 127, 2, 75,  70, 90),
      lfo_rate=75, lfo_shape=0, lfo_pitch=25, lfo_mod=0,
      vs=(35, 35, 45, 15),
      comment="Vibraphone with pitch vibrato. Slow motor-style tremolo."),

    P("Bell - Hard", algo=2, voices=8,
      op1=(31, 50,  90, 0, 45,   0, 40),
      op2=(15, 50,  80, 0, 45,   0, 40),
      op3=( 7, 50,  70, 0, 55,  10, 50),
      op4=( 7, 50, 127, 0, 80,  40, 70),
      feedback=20, vs=(60, 55, 50, 15),
      comment="Aggressive hard bell. Branched algo with extra bite."),

    P("Bell - Soft Chime", algo=3, voices=8,
      op1=(23, 50,  55, 0, 70,  15, 75),
      op2=(31, 50,  45, 0, 75,  15, 75),
      op3=(47, 50,  35, 0, 65,  10, 70),
      op4=( 7, 50, 120, 4, 100, 40, 95),
      vs=(45, 45, 40, 10),
      comment="Gentle sustained chime. Long, airy decay."),

    P("Bell - Dulcimer", algo=0, voices=8,
      op1=(15, 52,  70, 0, 35,   0, 30),
      op2=( 7, 48,  65, 0, 40,   0, 35),
      op3=( 7, 52,  55, 0, 45,  15, 40),
      op4=( 7, 50, 127, 2, 70,  50, 60),
      feedback=10, vs=(50, 45, 45, 20),
      comment="Dulcimer-like stringed bell. Slight detune for shimmer."),

    # ========================================================================
    # BRASS — 6 presets
    # ========================================================================
    P("Brass - Stab", algo=1, voices=8,
      op1=( 7, 50,  85, 4, 35,  80, 30),
      op2=(15, 50,  80, 4, 40, 110, 40),
      op3=( 7, 50,  70, 4, 35,  80, 30),
      op4=(15, 50,  80, 4, 40, 110, 40),
      feedback=25, vs=(60, 50, 50, 20),
      comment="Classic brass stab. Dual chain for a rich attack."),

    P("Brass - Hit", algo=2, voices=8,
      op1=(15, 50,  95, 4, 25,  30, 25),
      op2=( 7, 50,  90, 4, 40,  70, 35),
      op3=(15, 50,  80, 4, 35,  60, 30),
      op4=( 7, 50, 127, 4, 50, 100, 45),
      feedback=35, compound=45, vs=(60, 55, 55, 20),
      comment="Punchy brass hit. Branched algo adds grit on the attack."),

    P("Brass - Section", algo=1, voices=8,
      op1=( 7, 50,  75, 8, 45,  90, 50),
      op2=(15, 50,  85, 8, 55, 115, 60),
      op3=( 7, 48,  75, 8, 45,  90, 50),
      op4=(15, 52,  85, 8, 55, 115, 60),
      feedback=15, vs=(45, 40, 45, 20),
      comment="Brass section. Slightly slower attack, dual-pair width."),

    P("Brass - Fanfare", algo=1, voices=6,
      op1=( 7, 50,  80, 4, 40, 100, 40),
      op2=(15, 50,  90, 4, 45, 120, 50),
      op3=(23, 50,  70, 4, 40,  90, 35),
      op4=(15, 50,  95, 4, 50, 125, 55),
      feedback=20, vs=(55, 60, 50, 25),
      comment="Bright heroic brass fanfare."),

    P("Brass - Tuba", algo=0, voices=4,
      op1=( 3, 50,  80, 4, 35,  90, 40),
      op2=( 3, 50,  70, 4, 35,  90, 40),
      op3=( 7, 50,  70, 4, 40, 100, 45),
      op4=( 3, 50, 127, 4, 60, 125, 55),
      feedback=10, vs=(45, 40, 40, 15),
      comment="Low tuba-like brass. Sub-octave carrier."),

    P("Brass - Synth", algo=4, voices=8,
      op1=(15, 50,  90, 2, 25,  60, 30),
      op2=( 7, 50, 100, 4, 40, 115, 40),
      op3=( 7, 50,  90, 4, 40, 110, 40),
      op4=(15, 50,  80, 4, 35, 100, 40),
      feedback=25, vs=(55, 45, 45, 30),
      comment="Synthetic brass. Mixed algo — carrier bite plus parallel colour."),

    # ========================================================================
    # EP — 5 presets
    # ========================================================================
    P("EP - Tine", algo=0, voices=8,
      op1=( 7, 50,  40, 0, 30,   0, 30),
      op2=( 7, 50,  60, 0, 40,  30, 40),
      op3=(111, 50, 85, 0, 30,  10, 30),   # 14x tine
      op4=( 7, 50, 120, 0, 80,  50, 60),
      vs=(40, 30, 80, 20),
      comment="DX electric piano. Op3 at 14x ratio gives the metallic tine attack."),

    P("EP - Rhodes Soft", algo=0, voices=8,
      op1=( 7, 50,  30, 0, 50,  30, 50),
      op2=( 7, 50,  55, 0, 55,  50, 50),
      op3=(95, 50,  55, 0, 30,   0, 30),
      op4=( 7, 50, 120, 0, 80,  70, 60),
      vs=(35, 35, 70, 20),
      comment="Soft Rhodes. Lower tine level, longer body sustain."),

    P("EP - Wurly", algo=0, voices=8,
      op1=(15, 50,  60, 0, 25,   0, 25),
      op2=( 7, 50,  75, 0, 40,  40, 40),
      op3=(31, 50,  50, 0, 25,   0, 25),
      op4=( 7, 50, 120, 0, 65,  55, 50),
      feedback=15, vs=(55, 40, 55, 20),
      comment="Wurlitzer-style EP. Reedier than Rhodes."),

    P("EP - DX Bright", algo=0, voices=8,
      op1=(15, 50,  70, 0, 25,  10, 25),
      op2=(15, 50,  75, 0, 35,  40, 35),
      op3=(47, 50,  75, 0, 30,   0, 30),
      op4=( 7, 50, 127, 0, 75,  60, 55),
      feedback=10, vs=(50, 50, 60, 20),
      comment="Bright 80s DX EP. More modulator level across the board."),

    P("EP - Lounge", algo=0, voices=8,
      op1=( 7, 50,  30, 0, 55,  40, 55),
      op2=( 7, 50,  50, 0, 55,  60, 55),
      op3=(63, 50,  40, 0, 35,  10, 35),
      op4=( 7, 50, 120, 2, 85,  80, 70),
      lfo_rate=70, lfo_shape=0, lfo_pitch=12, lfo_mod=0,
      vs=(30, 30, 55, 15),
      comment="Lounge-style sustained EP with subtle vibrato."),

    # ========================================================================
    # KEY — 5 presets
    # ========================================================================
    P("Key - Clav", algo=2, voices=8,
      op1=(15, 50,  90, 0, 25,   0, 22),
      op2=(23, 50,  75, 0, 25,   0, 22),
      op3=(31, 50,  60, 0, 20,   0, 20),
      op4=( 7, 50, 127, 0, 40,  60, 40),
      feedback=30, vs=(60, 50, 50, 25),
      comment="Clavinet-style funky key. Branched algo for complex harmonics."),

    P("Key - Harpsichord", algo=0, voices=8,
      op1=(23, 50,  75, 0, 30,   0, 25),
      op2=(15, 50,  70, 0, 30,   0, 25),
      op3=(31, 50,  60, 0, 25,   0, 22),
      op4=( 7, 50, 127, 0, 50,  40, 45),
      feedback=20, vs=(45, 45, 45, 15),
      comment="Harpsichord. Bright plucked-key tone, no sustain tail."),

    P("Key - Toy Piano", algo=3, voices=8,
      op1=(15, 50,  70, 0, 25,   0, 20),
      op2=(31, 50,  60, 0, 25,   0, 20),
      op3=(47, 50,  50, 0, 25,   0, 20),
      op4=( 7, 50, 120, 0, 55,  30, 45),
      vs=(50, 50, 45, 20),
      comment="Toy piano. Inharmonic bells on a short carrier."),

    P("Key - Synth Grand", algo=1, voices=8,
      op1=( 7, 50,  65, 0, 40,  20, 40),
      op2=(15, 50, 100, 0, 50,  50, 55),
      op3=( 7, 48,  65, 0, 40,  20, 40),
      op4=(15, 52, 100, 0, 50,  50, 55),
      feedback=15, vs=(50, 50, 50, 20),
      comment="Synth grand piano. Dual-chain detuned for width."),

    P("Key - Celeste", algo=0, voices=8,
      op1=(31, 50,  55, 0, 55,  10, 55),
      op2=(15, 50,  60, 0, 60,  15, 60),
      op3=(23, 50,  55, 0, 55,  10, 55),
      op4=( 7, 50, 120, 0, 85,  40, 80),
      vs=(45, 45, 45, 15),
      comment="Celeste. Sweet bell-piano hybrid, long airy tail."),

    # ========================================================================
    # LEAD — 10 presets
    # ========================================================================
    P("Lead - Bright", algo=0, voices=1,
      op1=(15, 50,  70, 2, 40,  60, 45),
      op2=( 7, 50,  80, 2, 45,  90, 45),
      op3=( 7, 50,  70, 2, 45,  90, 45),
      op4=( 7, 50, 127, 2, 55, 120, 50),
      feedback=20, glide=20, vs=(50, 50, 50, 20),
      comment="Bright lead. Classic linear FM chain, mono + glide."),

    P("Lead - Hard", algo=0, voices=1,
      op1=(15, 50,  95, 2, 30,  50, 35),
      op2=(15, 50,  85, 2, 35,  70, 40),
      op3=( 7, 50,  70, 2, 35,  75, 40),
      op4=( 7, 50, 127, 2, 45, 115, 45),
      feedback=75, compound=50, glide=35,
      lfo_rate=95, lfo_shape=0, lfo_pitch=20, lfo_mod=0,
      vs=(45, 45, 35, 15),
      comment="Hard-hitting lead. Near-saw feedback, singing vibrato."),

    P("Lead - Funky", algo=2, voices=1,
      op1=(15, 50,  85, 2, 25,  40, 30),
      op2=( 7, 50,  80, 2, 35,  70, 40),
      op3=(11, 50,  70, 2, 30,  60, 35),
      op4=( 7, 50, 127, 2, 50, 110, 45),
      feedback=55, glide=25,
      lfo_rate=90, lfo_shape=0, lfo_pitch=15, lfo_mod=0,
      vs=(50, 40, 30, 10),
      comment="Funky mid-range lead. Branched algo + feedback bite."),

    P("Lead - Hollow", algo=4, voices=1,
      op1=( 7, 50,  35, 2, 60, 100, 50),
      op2=(15, 50, 100, 2, 50, 115, 45),
      op3=(23, 50,  50, 2, 60,  70, 55),
      op4=( 7, 50, 110, 2, 55, 120, 50),
      glide=20, vs=(30, 40, 35, 25),
      comment="Hollow pure-tone lead. Mixed algo, multiple carriers."),

    P("Lead - Whistle", algo=6, voices=1,
      op1=( 7, 50,  70, 4, 50, 100, 50),
      op2=( 7, 48,  40, 4, 50, 100, 50),
      op3=(15, 50,  25, 4, 50,  80, 50),
      op4=( 7, 52,  65, 4, 50, 100, 50),
      glide=35,
      lfo_rate=85, lfo_shape=0, lfo_pitch=30, lfo_mod=0,
      vs=(25, 25, 30, 15),
      comment="Whistle lead. Additive algo keeps it pure."),

    P("Lead - Saw", algo=0, voices=1,
      op1=( 7, 50, 110, 2, 40, 110, 40),
      op2=( 7, 50,  80, 2, 40, 100, 40),
      op3=( 7, 50,  70, 2, 40,  90, 40),
      op4=( 7, 50, 127, 2, 45, 120, 45),
      feedback=100, glide=30, vs=(40, 40, 30, 20),
      comment="Saw lead via max feedback. Classic sawtooth rasp from pure sines."),

    P("Lead - Square", algo=0, voices=1,
      op1=( 7, 50,  60, 2, 40, 100, 40),
      op2=( 7, 50,  50, 2, 40, 100, 40),
      op3=( 7, 50,  40, 2, 40,  90, 40),
      op4=( 7, 50, 127, 2, 45, 120, 45),
      feedback=35, compound=85, glide=25, vs=(35, 35, 30, 20),
      comment="Square-ish mellow lead. Balanced odd-harmonic mod depth."),

    P("Lead - Flute", algo=1, voices=1,
      op1=( 7, 50,  35, 4, 50, 100, 55),
      op2=( 7, 50, 110, 4, 55, 125, 55),
      op3=(15, 50,  30, 4, 50,  90, 55),
      op4=( 7, 50,  90, 4, 55, 115, 55),
      glide=15,
      lfo_rate=80, lfo_shape=0, lfo_pitch=18, lfo_mod=10,
      vs=(25, 25, 25, 15),
      comment="Breathy flute lead. Dual-chain with gentle vibrato."),

    P("Lead - Screamer", algo=2, voices=1,
      op1=(23, 50, 105, 2, 30,  60, 35),
      op2=(15, 50,  90, 2, 35,  70, 40),
      op3=(11, 50,  75, 2, 30,  65, 35),
      op4=( 7, 50, 127, 2, 40, 115, 40),
      feedback=90, compound=75, glide=20,
      lfo_rate=100, lfo_shape=0, lfo_pitch=25, lfo_mod=0,
      vs=(55, 50, 40, 15),
      comment="Screaming lead. Max feedback, open compound mod, wide vibrato."),

    P("Lead - Vintage Mono", algo=0, voices=1,
      op1=( 7, 50,  55, 2, 45,  80, 45),
      op2=( 7, 50,  60, 2, 45,  90, 45),
      op3=( 7, 50,  55, 2, 45,  85, 45),
      op4=( 7, 50, 127, 2, 55, 125, 50),
      feedback=40, glide=40,
      lfo_rate=75, lfo_shape=0, lfo_pitch=10, lfo_mod=0,
      vs=(45, 45, 40, 20),
      comment="Vintage-mono lead. Smooth glide, warm feedback character."),

    # ========================================================================
    # ORGAN — 4 presets
    # ========================================================================
    P("Organ - Pure", algo=6, voices=8,
      op1=( 7, 50,  90, 4, 15, 127, 25),
      op2=(15, 50,  70, 4, 15, 127, 25),
      op3=(23, 50,  55, 4, 15, 127, 25),
      op4=(31, 50,  40, 4, 15, 127, 25),
      vs=(15, 15, 15, 15),
      comment="Pure additive organ. Clean harmonic series, instant attack."),

    P("Organ - Hammond", algo=6, voices=8,
      op1=( 3, 50, 100, 2, 10, 127, 20),   # sub drawbar
      op2=( 7, 50,  95, 2, 10, 127, 20),   # 8'
      op3=(15, 50,  80, 2, 10, 127, 20),   # 4'
      op4=(31, 50,  60, 2, 10, 127, 20),   # 2'
      vs=(10, 10, 10, 10),
      comment="Hammond-style drawbars. Sub+8'+4'+2' balance."),

    P("Organ - Pipe", algo=6, voices=8,
      op1=( 7, 50, 110, 8, 30, 125, 50),
      op2=(15, 50,  85, 8, 30, 125, 50),
      op3=(31, 50,  65, 8, 30, 125, 50),
      op4=(47, 50,  45, 8, 30, 125, 50),
      vs=(15, 15, 15, 15),
      comment="Pipe organ. Slower swell attack, long release."),

    P("Organ - Rock", algo=4, voices=8,
      op1=(15, 50,  60, 2, 20, 100, 30),
      op2=( 7, 50, 110, 2, 20, 127, 30),
      op3=( 7, 50,  95, 2, 20, 127, 30),
      op4=(15, 50,  80, 2, 20, 120, 30),
      feedback=25, vs=(30, 25, 25, 25),
      comment="Rock organ. Mixed algo adds bite + body."),

    # ========================================================================
    # PAD — 10 presets
    # ========================================================================
    P("Pad - Warm", algo=4, voices=12,
      op1=( 7, 50,  55, 20, 60, 110, 70),
      op2=( 7, 50,  80, 20, 60, 120, 70),
      op3=( 7, 50,  75, 20, 60, 115, 70),
      op4=( 7, 50, 100, 20, 60, 125, 70),
      feedback=10, vs=(20, 20, 20, 20),
      comment="Warm classic pad. Slow attack and release, mellow harmonics."),

    P("Pad - Choir", algo=1, voices=12,
      op1=( 7, 50,  55, 30, 60, 115, 75),
      op2=( 7, 50,  95, 30, 60, 125, 75),
      op3=( 7, 48,  55, 30, 60, 115, 75),
      op4=( 7, 52,  95, 30, 60, 125, 75),
      feedback=8,
      lfo_rate=50, lfo_shape=0, lfo_pitch=18, lfo_mod=15,
      vs=(15, 15, 15, 15),
      comment="Choir pad. Detuned dual pair with slow chorus LFO."),

    P("Pad - Strings", algo=1, voices=12,
      op1=( 7, 50,  65, 25, 55, 110, 70),
      op2=(15, 50,  90, 25, 55, 120, 70),
      op3=( 7, 48,  65, 25, 55, 110, 70),
      op4=(15, 52,  90, 25, 55, 120, 70),
      feedback=15,
      lfo_rate=55, lfo_shape=0, lfo_pitch=12, lfo_mod=10,
      vs=(25, 25, 25, 20),
      comment="Bowed strings pad. Brighter than Choir, same detuned structure."),

    P("Pad - Glass", algo=3, voices=10,
      op1=(23, 50,  55, 20, 65,  90, 75),
      op2=(31, 50,  50, 20, 65,  85, 75),
      op3=(15, 50,  55, 20, 65,  85, 75),
      op4=( 7, 50, 110, 20, 70, 115, 80),
      vs=(25, 25, 25, 15),
      comment="Glassy shimmer pad. Inharmonic mods for crystalline edge."),

    P("Pad - Bright", algo=4, voices=10,
      op1=(15, 50,  75, 15, 55, 110, 65),
      op2=( 7, 50, 100, 15, 55, 120, 65),
      op3=(15, 50,  70, 15, 55, 115, 65),
      op4=(23, 50,  60, 15, 55, 100, 65),
      feedback=20, vs=(30, 30, 30, 25),
      comment="Bright articulate pad. Multiple carriers for presence."),

    P("Pad - Sci-fi", algo=5, voices=8,
      op1=(23, 50,  65, 25, 65,  90, 75),
      op2=(15, 50,  75, 25, 65, 105, 75),
      op3=(11, 47,  80, 25, 65, 115, 75),
      op4=(11, 53,  80, 25, 65, 115, 75),
      feedback=40, compound=70,
      lfo_rate=40, lfo_shape=0, lfo_pitch=0, lfo_mod=35,
      vs=(30, 30, 25, 25),
      comment="Evolving sci-fi pad. Twin pair + level LFO for movement."),

    P("Pad - Metallic", algo=3, voices=10,
      op1=(31, 50,  65, 15, 60,  85, 70),
      op2=(47, 50,  55, 15, 60,  80, 70),
      op3=(23, 50,  60, 15, 60,  80, 70),
      op4=( 7, 50, 120, 15, 65, 110, 75),
      feedback=15, vs=(30, 30, 30, 15),
      comment="Metallic pad. Inharmonic mods create sheet-metal shimmer."),

    P("Pad - Sweep", algo=7, voices=10,
      op1=( 7, 50,  50, 40, 60, 110, 80),
      op2=(15, 50,  80, 40, 60, 115, 80),
      op3=(23, 50,  60, 40, 60, 100, 80),
      op4=( 7, 50, 100, 40, 60, 125, 80),
      feedback=20,
      lfo_rate=30, lfo_shape=0, lfo_pitch=10, lfo_mod=25,
      vs=(30, 30, 30, 20),
      comment="Slowly sweeping pad. Very slow LFO on levels."),

    P("Pad - Dark", algo=1, voices=12,
      op1=( 3, 50,  45, 30, 65, 100, 80),
      op2=( 3, 50,  90, 30, 65, 125, 80),
      op3=( 7, 48,  55, 30, 65, 105, 80),
      op4=( 7, 52,  95, 30, 65, 125, 80),
      feedback=20, vs=(20, 20, 20, 20),
      comment="Dark low-register pad. Sub-octave carriers, long attack."),

    P("Pad - Air", algo=6, voices=12,
      op1=(15, 50,  40, 35, 65,  95, 85),
      op2=(23, 50,  35, 35, 65,  90, 85),
      op3=( 7, 50,  80, 35, 65, 120, 85),
      op4=( 7, 50,  60, 35, 65, 115, 85),
      lfo_rate=42, lfo_shape=0, lfo_pitch=14, lfo_mod=18,
      vs=(20, 20, 20, 20),
      comment="Breathy airy pad. Additive algo, slow chorus."),

    # ========================================================================
    # PLUCK — 6 presets
    # ========================================================================
    P("Pluck - Standard", algo=0, voices=8,
      op1=(15, 50,  75, 0, 25,   0, 25),
      op2=( 7, 50,  65, 0, 30,   0, 30),
      op3=( 7, 50,  55, 0, 30,   0, 30),
      op4=( 7, 50, 127, 0, 50,  25, 40),
      feedback=15, vs=(55, 50, 45, 20),
      comment="Standard plucked tone. Short, clean decay."),

    P("Pluck - Glass", algo=0, voices=8,
      op1=(23, 50,  70, 0, 25,   0, 25),
      op2=(15, 50,  60, 0, 25,   0, 25),
      op3=( 7, 50,  50, 0, 30,   0, 30),
      op4=( 7, 50, 125, 0, 50,  20, 40),
      vs=(60, 55, 50, 20),
      comment="Glassy pluck. Inharmonic mod chain."),

    P("Pluck - Wood", algo=2, voices=8,
      op1=(11, 50,  85, 0, 20,   0, 22),
      op2=( 7, 50,  70, 0, 25,   0, 25),
      op3=(15, 50,  60, 0, 25,   0, 25),
      op4=( 7, 50, 120, 0, 45,  15, 38),
      feedback=20, vs=(55, 45, 45, 20),
      comment="Woody pluck. Branched algo + feedback for body knock."),

    P("Pluck - Nylon", algo=0, voices=8,
      op1=( 7, 50,  55, 0, 35,  15, 35),
      op2=(15, 50,  55, 0, 35,  20, 35),
      op3=( 7, 50,  45, 0, 35,  20, 35),
      op4=( 7, 50, 120, 0, 55,  40, 50),
      feedback=10, vs=(40, 40, 40, 20),
      comment="Nylon-string pluck. Softer, slightly sustained."),

    P("Pluck - Koto", algo=0, voices=8,
      op1=(15, 52,  80, 0, 20,   0, 20),
      op2=( 7, 48,  70, 0, 25,   0, 25),
      op3=( 7, 52,  55, 0, 30,   0, 30),
      op4=( 7, 50, 127, 0, 45,  20, 40),
      feedback=15, vs=(55, 50, 45, 20),
      comment="Koto-like plucked string. Slight detune for Eastern character."),

    P("Pluck - Bass Pluck", algo=0, voices=1,
      op1=(15, 50,  85, 0, 22,   0, 22),
      op2=( 7, 50,  70, 0, 28,   0, 28),
      op3=( 7, 50,  60, 0, 32,  10, 30),
      op4=( 3, 50, 127, 0, 55,  40, 45),
      feedback=25, glide=15, vs=(60, 50, 45, 20),
      comment="Plucked bass hybrid. Sub carrier with bright pluck transient."),

    # ========================================================================
    # STAB — 5 presets
    # ========================================================================
    P("Stab - Bright", algo=3, voices=8,
      op1=(15, 50,  95, 0, 20,  10, 25),
      op2=(23, 50,  80, 0, 20,  10, 25),
      op3=(11, 50,  85, 0, 20,  10, 25),
      op4=( 7, 50, 127, 0, 40,  60, 40),
      feedback=15, vs=(50, 45, 50, 15),
      comment="Bright stab. Three-on-one cluster for rich attack."),

    P("Stab - Aggressive", algo=2, voices=8,
      op1=(15, 50, 110, 0, 20,  30, 30),
      op2=(11, 50,  90, 0, 25,  30, 30),
      op3=( 7, 50,  80, 0, 25,  40, 30),
      op4=( 7, 50, 127, 0, 50,  90, 45),
      feedback=50, compound=50, vs=(55, 50, 50, 25),
      comment="Aggressive stab. Branched algo + feedback for grit."),

    P("Stab - Orchestra", algo=1, voices=8,
      op1=( 7, 50,  75, 4, 30,  70, 35),
      op2=(15, 50,  90, 4, 35, 100, 40),
      op3=( 7, 48,  75, 4, 30,  70, 35),
      op4=(15, 52,  90, 4, 35, 100, 40),
      feedback=20, vs=(45, 45, 45, 25),
      comment="Orchestral hit stab. Detuned dual chain for size."),

    P("Stab - Dark", algo=1, voices=8,
      op1=( 3, 50,  80, 0, 35,  50, 40),
      op2=( 3, 50, 100, 0, 40,  90, 45),
      op3=( 7, 50,  75, 0, 35,  60, 40),
      op4=( 3, 50, 120, 0, 45, 100, 50),
      feedback=35, vs=(40, 40, 40, 20),
      comment="Dark low stab. Sub-octave carriers."),

    P("Stab - FM Classic", algo=3, voices=8,
      op1=(23, 50,  85, 0, 25,  30, 30),
      op2=(15, 50,  75, 0, 25,  30, 30),
      op3=(11, 50,  70, 0, 25,  40, 30),
      op4=( 7, 50, 127, 0, 45,  70, 42),
      feedback=20, compound=45, vs=(50, 50, 45, 20),
      comment="Classic FM stab. Inharmonic cluster with musical decay."),

    # ========================================================================
    # FX — 5 presets
    # ========================================================================
    P("FX - Sweep Up", algo=7, voices=4,
      op1=( 7, 50,  75, 40, 80, 100, 90),
      op2=(15, 50,  90, 40, 80, 115, 90),
      op3=( 7, 50,  70, 40, 80,  95, 90),
      op4=(23, 50,  70, 40, 80, 110, 90),
      feedback=30,
      lfo_rate=25, lfo_shape=3, lfo_pitch=50, lfo_mod=30,
      vs=(25, 25, 25, 25),
      comment="Sweep-up FX. Very slow saw LFO on pitch for rising motion."),

    P("FX - Siren", algo=0, voices=4,
      op1=( 7, 50,  65, 2, 50, 110, 50),
      op2=( 7, 50,  70, 2, 50, 110, 50),
      op3=( 7, 50,  65, 2, 50, 100, 50),
      op4=( 7, 50, 127, 2, 55, 125, 55),
      feedback=40, glide=30,
      lfo_rate=70, lfo_shape=1, lfo_pitch=80, lfo_mod=0,
      vs=(30, 30, 30, 15),
      comment="Siren. Triangle LFO cranked for wide pitch sweep."),

    P("FX - Drop", algo=0, voices=1,
      op1=( 7, 50,  80, 2, 30,  40, 35),
      op2=(15, 50,  70, 2, 35,  50, 35),
      op3=( 7, 50,  65, 2, 35,  50, 35),
      op4=( 7, 50, 127, 2, 50, 100, 45),
      feedback=60, glide=100,
      lfo_rate=20, lfo_shape=3, lfo_pitch=70, lfo_mod=0,
      vs=(40, 40, 30, 20),
      comment="Dropping-pitch FX. Max glide + slow saw LFO pulling down."),

    P("FX - Insect", algo=5, voices=4,
      op1=(47, 50,  70, 2, 40,  60, 40),
      op2=(31, 50,  65, 2, 40,  60, 40),
      op3=(23, 50,  70, 2, 40,  80, 40),
      op4=(31, 50,  70, 2, 40,  80, 40),
      feedback=50, compound=90,
      lfo_rate=105, lfo_shape=2, lfo_pitch=20, lfo_mod=40,
      vs=(30, 30, 25, 25),
      comment="Chirping insect FX. Fast square LFO for the chatter."),

    P("FX - Bell Random", algo=3, voices=6,
      op1=(31, 50,  70, 0, 60,  10, 60),
      op2=(47, 50,  60, 0, 60,  10, 60),
      op3=(23, 50,  55, 0, 60,  10, 60),
      op4=( 7, 50, 120, 0, 80,  30, 80),
      lfo_rate=70, lfo_shape=4, lfo_pitch=35, lfo_mod=20,
      vs=(40, 40, 40, 15),
      comment="Random-pitch bell cluster. Sample-and-hold LFO."),
]


# =============================================================================
# XML EMISSION
# =============================================================================
def emit(presets, out_path):
    root = ET.Element("PresetDictionary")
    for p in presets:
        item = ET.SubElement(root, "Item", attrib={"Key": p["_name"]})
        preset = ET.SubElement(item, "Preset", attrib={"Machine": MACHINE_NAME})
        params = ET.SubElement(preset, "Parameters")
        for name, idx in PARAM_ORDER:
            val = p.get(name, DEFAULTS[name])
            ET.SubElement(params, "Parameter", attrib={
                "Name":  name,
                "Group": "1",
                "Index": str(idx),
                "Track": "0",
                "Value": str(val),
            })
        ET.SubElement(preset, "Attributes")
        c = ET.SubElement(preset, "Comment")
        c.text = p.get("_comment", "")

    ET.indent(root, "  ")
    xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    # Enforce BOM — ReBuzz preset loader needs UTF-8 BOM per PedalTracker notes.
    with open(out_path, "wb") as f:
        f.write(b"\xef\xbb\xbf")
        f.write(xml_bytes)
    print(f"Wrote {len(presets)} presets to {out_path}")

    # Category breakdown
    from collections import Counter
    cats = Counter(p["_name"].split(" - ")[0] for p in presets)
    print("Breakdown:")
    for cat, n in sorted(cats.items()):
        print(f"  {cat:<10} {n}")


if __name__ == "__main__":
    import sys
    # §3.1 auto-load form: filename exactly equal to the machine name + .prs.xml.
    out = sys.argv[1] if len(sys.argv) > 1 else "Pedal FM.prs.xml"
    emit(PRESETS, out)
