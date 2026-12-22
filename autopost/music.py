"""Instrumental public-domain Christmas carols, synthesised in code (music box + soft bass).

The melodies (Jingle Bells, 1857; We Wish You a Merry Christmas and Deck the Halls,
traditional) are public domain, and the recording is made here, so there is no
copyright on the audio."""
from __future__ import annotations

import random
import wave
from pathlib import Path

import numpy as np

SR = 44100
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name: str) -> float:
    """'C5', 'F#4', 'Bb3' -> frequency."""
    pc = NOTE[name[0]]
    rest = name[1:]
    if rest.startswith("#"):
        pc, rest = pc + 1, rest[1:]
    elif rest.startswith("b"):
        pc, rest = pc - 1, rest[1:]
    midi = 12 * (int(rest) + 1) + pc
    return 440.0 * 2 ** ((midi - 69) / 12)


# melody: (note or None for rest, beats); chords: (root note, beats) for the bass
CAROLS = {
    "jingle_bells": {
        "title": "Jingle Bells", "bpm": 184, "bells": True,
        "melody": [("E5", 1), ("E5", 1), ("E5", 2), ("E5", 1), ("E5", 1), ("E5", 2),
                   ("E5", 1), ("G5", 1), ("C5", 1.5), ("D5", .5), ("E5", 4),
                   ("F5", 1), ("F5", 1), ("F5", 1.5), ("F5", .5), ("F5", 1), ("E5", 1), ("E5", 1), ("E5", .5), ("E5", .5),
                   ("G5", 1), ("G5", 1), ("F5", 1), ("D5", 1), ("C5", 4)],
        "chords": [("C3", 4), ("C3", 4), ("C3", 4), ("C3", 4), ("F2", 4), ("C3", 4), ("G2", 4), ("C3", 4)],
    },
    "we_wish_you": {
        "title": "We Wish You a Merry Christmas", "bpm": 152, "bells": False,
        "melody": [("G4", 1),
                   ("C5", 1), ("C5", .5), ("D5", .5), ("C5", .5), ("B4", .5),
                   ("A4", 1), ("A4", 1), ("A4", 1),
                   ("D5", 1), ("D5", .5), ("E5", .5), ("D5", .5), ("C5", .5),
                   ("B4", 1), ("G4", 1), ("G4", 1),
                   ("E5", 1), ("E5", .5), ("F5", .5), ("E5", .5), ("D5", .5),
                   ("C5", 1), ("A4", 1), ("G4", .5), ("G4", .5),
                   ("A4", 1), ("D5", 1), ("B4", 1),
                   ("C5", 3)],
        "chords": [(None, 1), ("C3", 3), ("F2", 3), ("D3", 3), ("G2", 3), ("E3", 3), ("A2", 3),
                   ("F2", 1.5), ("G2", 1.5), ("C3", 3)],
    },
    "deck_the_halls": {
        "title": "Deck the Halls", "bpm": 176, "bells": True,
        "melody": [("G5", 1.5), ("F5", .5), ("E5", 1), ("D5", 1),
                   ("C5", 1), ("D5", 1), ("E5", 1), ("C5", 1),
                   ("D5", .5), ("E5", .5), ("F5", .5), ("D5", .5), ("E5", 1.5), ("D5", .5),
                   ("C5", 1), ("B4", 1), ("C5", 2)] * 2,
        "chords": [("C3", 4), ("C3", 2), ("F2", 2), ("G2", 2), ("C3", 2), ("G2", 2), ("C3", 2)] * 2,
    },
}


def _envelope(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    env = np.exp(-t / decay)
    a = max(1, int(attack * SR))
    env[:a] *= np.linspace(0, 1, a)
    return env


def _bell(freq: float, dur: float, vel: float = 1.0) -> np.ndarray:
    """Music-box / celesta tone: a few slightly inharmonic partials with fast decay."""
    n = int((dur + 1.2) * SR)
    t = np.arange(n) / SR
    tone = (np.sin(2 * np.pi * freq * t)
            + 0.35 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t / 0.25)
            + 0.12 * np.sin(2 * np.pi * freq * 3.01 * t) * np.exp(-t / 0.12)
            + 0.06 * np.sin(2 * np.pi * freq * 5.4 * t) * np.exp(-t / 0.05))
    return vel * tone * _envelope(n, 0.004, 0.55)


def _bass(freq: float, dur: float) -> np.ndarray:
    n = int((dur + 0.4) * SR)
    t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * freq * 2 * t)
    env = _envelope(n, 0.02, 0.9)
    env[int(dur * SR):] *= np.linspace(1, 0, n - int(dur * SR))
    return 0.35 * tone * env


def _sleigh(n: int, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(n)
    noise = np.diff(noise, prepend=0)                    # crude high-pass
    noise = np.diff(noise, prepend=0)
    return 0.05 * noise * _envelope(n, 0.002, 0.06)


def _mix(out: np.ndarray, sig: np.ndarray, at: int) -> None:
    end = min(len(out), at + len(sig))
    out[at:end] += sig[:end - at]


def render(carol: str, path: Path, seed: int = 0, repeat: int = 1, bpm: float | None = None) -> float:
    """Write the carol as 16-bit stereo WAV. Returns its length in seconds."""
    c = dict(CAROLS[carol])
    c["melody"], c["chords"] = c["melody"] * repeat, c["chords"] * repeat
    c["bpm"] = bpm or c["bpm"]
    beat = 60 / c["bpm"]
    total_beats = sum(b for _, b in c["melody"])
    length = total_beats * beat + 1.5
    out = np.zeros(int(length * SR))
    rng = np.random.default_rng(seed)

    t = 0.0
    for note, beats in c["melody"]:
        if note:
            _mix(out, _bell(hz(note), beats * beat, 0.9), int(t * SR))
            # a quiet octave-below double for warmth
            _mix(out, 0.25 * _bell(hz(note) / 2, beats * beat), int(t * SR))
        t += beats * beat
    t = 0.0
    for root, beats in c["chords"]:
        if root:
            _mix(out, _bass(hz(root), beats * beat), int(t * SR))
            fifth = hz(root) * 1.5
            _mix(out, 0.4 * _bass(fifth, beats * beat), int(t * SR))
        t += beats * beat
    if c["bells"]:
        for k in range(int(total_beats)):
            _mix(out, _sleigh(int(0.15 * SR), rng), int(k * beat * SR))
            _mix(out, 0.6 * _sleigh(int(0.1 * SR), rng), int((k + .5) * beat * SR))

    # gentle stereo room: short delayed copies, then soft limit and fades
    left = out + 0.18 * np.roll(out, int(0.023 * SR))
    right = out + 0.18 * np.roll(out, int(0.031 * SR))
    st = np.stack([left, right], axis=1)
    st = np.tanh(1.2 * st / (np.abs(st).max() + 1e-9)) * 0.85
    fade = int(1.2 * SR)
    st[-fade:] *= np.linspace(1, 0, fade)[:, None]
    st[:int(0.01 * SR)] *= np.linspace(0, 1, int(0.01 * SR))[:, None]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())
    return length


def pick(history: list[dict]) -> str:
    last = next((h.get("music") for h in reversed(history) if h.get("music")), None)
    return random.choice([k for k in CAROLS if k != last])
