"""Original score and foley. The arrangement and mix share the picture's time base."""
from array import array
from functools import lru_cache
import json
import math
from pathlib import Path
import random
import subprocess
import wave

from src.audio.voices import BUILD, ROOT

RATE = 24_000
LENGTH = 90 * RATE
TAU = math.tau

# Tonic and voicing change with the story, in seconds and MIDI pitches.
HARMONY = [
    (0, 7, (38, 57, 62, 64, 69), 0.60),
    (7, 10, (43, 55, 62, 69, 71), 0.62),
    (17, 7, (38, 57, 62, 65, 69), 0.70),
    (24, 6, (36, 55, 60, 64, 67), 0.66),
    (30, 6, (43, 55, 59, 62, 69), 0.72),
    (36, 6, (41, 57, 60, 64, 69), 0.72),
    (42, 8, (46, 57, 62, 65, 69), 0.82),
    (50, 5, (38, 57, 62, 65, 68), 0.73),
    (55, 4.8, (37, 56, 62, 65), 0.86),
    (76.0, 8.2, (38, 53, 57, 64), 0.63),
    (84.7, 5.25, (38, 57, 62, 64, 69), 0.75),
]

# The climb and the interrupted answer come back as the final phrase.
MELODY = [
    (1.22, 69, 1.45), (2.87, 72, 0.88), (3.80, 74, 1.78), (5.74, 69, 0.92),
    (8.90, 67, 1.02), (10.02, 71, 1.52), (12.30, 74, 1.38), (14.21, 72, 1.79),
    (20.81, 77, 1.10), (22.15, 76, 1.20), (28.50, 72, 0.92),
    (33.81, 74, 1.20), (34.98, 79, 0.84), (39.95, 76, 1.52),
    (42.30, 69, 1.44), (43.82, 72, 0.87), (44.78, 74, 1.89), (47.02, 77, 1.65),
    (80.20, 65, 2.28), (82.65, 64, 1.34),
    (85.07, 69, 1.35), (86.65, 72, 0.77), (87.47, 74, 2.22),
]


def smooth(value):
    value = max(0.0, min(value, 1.0))
    return value * value * (3.0 - 2.0 * value)


@lru_cache(maxsize=128)
def note(kind, midi, seconds):
    """Soft modal strings, reed, and plucked harmonics with different attack shapes."""
    freq = 440 * 2 ** ((midi - 69) / 12)
    samples = array("f")
    append = samples.append
    for index in range(round(RATE * seconds)):
        t = index / RATE
        phase = TAU * freq * t
        if kind == "bow":
            swell = smooth(t / 0.58) * smooth((seconds - t) / 0.82)
            bend = 0.13 * math.sin(29.85 * t)
            value = (0.58 * math.sin(phase + bend) + 0.19 * math.sin(phase * 1.0045)
                     + 0.12 * math.sin(phase * 1.995 + bend) + 0.10 * math.sin(phase * 3.002))
            value *= swell * (0.87 + 0.13 * math.sin(3.3 * t))
        elif kind == "reed":
            breath = smooth(t / 0.19) * smooth((seconds - t) / 0.28)
            bend = (0.19 - 0.15 * math.exp(-3 * t)) * math.sin(33 * t)
            value = (math.sin(phase + bend) + 0.18 * math.sin(phase * 2.005 + bend)
                     + 0.055 * math.sin(phase * 3.997 + 1.2)) * breath * 0.76
        elif kind == "bell":
            decay = math.exp(-4.8 * t / seconds) * smooth(t / 0.016)
            value = (math.sin(phase) + 0.29 * math.sin(phase * 2.406) * math.exp(-4 * t)
                     + 0.18 * math.sin(phase * 4.09) * math.exp(-11 * t)) * decay * 0.72
        else:
            attack = smooth(t / 0.011) * math.exp(-4.2 * t / seconds)
            value = (0.73 * math.sin(phase) + 0.22 * math.sin(phase * 2.003) * math.exp(-2 * t)
                     + 0.16 * math.sin(phase * 3.008) * math.exp(-6 * t)) * attack
        append(value)
    return samples


class Bus:
    def __init__(self):
        self.left = array("f", [0.0]) * LENGTH
        self.right = array("f", [0.0]) * LENGTH

    def place(self, source, start, gain, pan=0.0):
        offset = round(start * RATE)
        a = gain * math.sqrt((1 - pan) / 2)
        b = gain * math.sqrt((1 + pan) / 2)
        left, right = self.left, self.right
        for i in range(min(len(source), LENGTH - offset)):
            value = source[i]
            left[offset + i] += value * a
            right[offset + i] += value * b

    def play(self, kind, pitch, seconds, at, gain, pan=0.0, room=True):
        source = note(kind, pitch, seconds)
        self.place(source, at, gain, pan)
        if room:
            self.place(source, at + 0.132, gain * 0.20, -pan)
            self.place(source, at + 0.251, gain * 0.095, pan * 0.6)

    def save(self, name):
        pcm = array("h")
        for left, right in zip(self.left, self.right):
            pcm.append(int(max(-1.0, min(left, 0.9999)) * 32767))
            pcm.append(int(max(-1.0, min(right, 0.9999)) * 32767))
        with wave.open(str(BUILD / name), "wb") as out:
            out.setparams((2, 2, RATE, 0, "NONE", ""))
            out.writeframes(pcm.tobytes())


def air(length, seed, kind):
    result = array("f")
    randomizer = random.Random(seed)
    fast = slow = rumble = 0.0
    for i in range(round(RATE * length)):
        t = i / RATE
        x = randomizer.uniform(-1.0, 1.0)
        fast += 0.18 * (x - fast)
        slow += 0.026 * (fast - slow)
        rumble += 0.005 * (slow - rumble)
        if kind == "wind":
            shaping = smooth(t / 3) * smooth((length - t) / 3)
            value = shaping * (3.5 * rumble + 0.7 * slow) * (0.65 + 0.35 * math.sin(1.4 * t) ** 2)
        elif kind == "cloth":
            value = (fast - slow) * smooth(t / 0.07) * math.exp(-10 * t)
        elif kind == "step":
            value = (0.50 * math.sin(TAU * (77 * t - 33 * t * t)) + fast * 1.4) * smooth(t / 0.016) * math.exp(-19 * t)
        elif kind == "water":
            value = (0.32 * math.sin(TAU * (412 * t - 128 * t * t)) + fast * 0.65) * smooth(t / 0.014) * math.exp(-7.6 * t)
        elif kind == "hit":
            value = (0.51 * math.sin(TAU * (48 * t + 8 * (1 - math.exp(-5 * t))))
                     + 1.40 * rumble + 0.07 * fast * math.exp(-21 * t)) * smooth(t / 0.022) * math.exp(-1.9 * t)
        else:
            syllable = math.sin(TAU * t * 4.17 + seed) ** 4
            value = (2.6 * slow + 0.20 * math.sin(TAU * (108 * t + 1.6 * math.sin(2.0 * t))))
            value *= syllable * smooth(t / 0.32) * smooth((length - t) / 0.40)
        result.append(value)
    return result


def score():
    music = Bus()
    for start, duration, pitches, gain in HARMONY:
        for index, pitch in enumerate(pitches):
            sign = (-1) ** index
            music.play("bow", pitch, duration - 0.05 * index, start + 0.05 * index,
                       0.075 * gain / (1 + 0.09 * index), sign * 0.18 * (index % 3), room=False)
        if start >= 76:
            continue
        for index in range(int(duration / (0.76 if start >= 50 else 1.11))):
            quarter = 0.76 if start >= 50 else 1.11
            step = (1, 3, 2, 4, 1, 2)[index % 6] % len(pitches)
            music.play("pluck", pitches[step] + (12 if index % 3 == 1 else 0),
                       min(1.4, duration - quarter * index), start + quarter * index + 0.08,
                       0.10 * gain, 0.24 if index % 2 else -0.26)
    for start, pitch, duration in MELODY:
        music.play("reed", pitch, duration, start, 0.09, -0.19)
        music.play("pluck", pitch - 12, min(1.32, duration), start + 0.20, 0.042, 0.28)
    for start, pitch in [(17.85, 81), (24.92, 79), (31.08, 86), (36.86, 84), (37.22, 88), (44.22, 81), (88.72, 81)]:
        music.play("bell", pitch, 1.50, start, 0.062, 0.28)
    for start in (55.0, 56.4, 57.65, 58.80):
        music.play("bow", 32, 1.02, start, 0.042 + (start - 55) * 0.023, 0, room=False)
    music.play("bow", 38, 2.08, 74.42, 0.17, -0.22, room=False)
    music.play("bow", 53, 1.93, 74.43, 0.087, 0.39, room=False)
    music.play("bell", 61, 2.7, 74.43, 0.094, 0.16)
    music.save("score.wav")


def foley():
    effects = Bus()
    effects.place(air(10.0, 7, "wind"), 0, 0.13, -0.38)
    effects.place(air(18.0, 13, "wind"), 7, 0.11, 0.21)
    effects.place(air(36.0, 21, "wind"), 24, 0.097, -0.10)
    effects.place(air(15.0, 5, "wind"), 60, 0.044, -0.25)
    effects.place(air(7.2, 41, "wind"), 82.8, 0.14, 0.15)
    for index, at in enumerate((8.0, 8.6, 10.4, 11.4, 13.4, 15.0, 41.7, 77.0, 78.15, 79.25)):
        effects.place(air(2.06, 51 + index, "crowd"), at, 0.047, (index % 3 - 1) * 0.55)
    for index, at in enumerate((52.78, 53.53, 54.31, 55.04, 55.63, 56.22, 56.81, 57.40,
                                81.23, 81.90, 82.57, 83.24, 83.91, 84.58)):
        effects.place(air(0.36, 80 + index, "step"), at, 0.12, (-1) ** index * 0.19)
        effects.place(air(0.31, 95 + index, "step"), at + 0.115, 0.035, (-1) ** index * 0.41)
        effects.place(air(0.31, 110 + index, "cloth"), at + 0.16, 0.059, 0.12)
    for index, at in enumerate((17.52, 24.56, 30.67, 36.72, 60.18)):
        effects.place(air(0.75, 130 + index, "water"), at, 0.112 if at < 60 else 0.15, 0.10)
        if at < 60:
            effects.play("bell", (77, 81, 84, 86)[index], 2.05, at + 0.45, 0.12, (-1) ** index * 0.31)
    for index, at in enumerate((46.81, 58.05, 72.90, 79.76)):
        effects.place(air(0.82, 161 + index, "cloth"), at, 0.17, 0.25)
    effects.place(air(3.5, 170, "hit"), 74.43, 0.47)
    effects.save("foley.wav")


def mix():
    speech = json.loads((BUILD / "dialogue.json").read_text(encoding="utf-8"))
    cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error",
           "-i", str(BUILD / "score.wav"), "-i", str(BUILD / "foley.wav")]
    graph, labels = [], []
    for index, cue in enumerate(speech):
        cmd += ["-i", str(BUILD / cue["audio"])]
        label = f"cue{index}"
        delay = round(cue["start"] * 1000)
        graph.append(f"[{index+2}:a]aformat=sample_rates=48000:channel_layouts=mono,"
                     f"acompressor=threshold=0.14:ratio=2.6:attack=5:release=130:makeup=1.4,"
                     f"pan=stereo|c0=0.87*c0|c1=0.87*c0,adelay={delay}:all=1[{label}]")
        labels.append(f"[{label}]")
    graph.extend([
        "".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,apad,atrim=duration=90,asplit[v][duck]",
        "[0:a]aresample=48000,volume=1.46[bed]",
        "[bed][duck]sidechaincompress=threshold=0.032:ratio=5:attack=38:release=360:knee=4[score]",
        "[1:a]aresample=48000,volume=1.18[effects]",
        "[score][effects][v]amix=inputs=3:normalize=0:duration=first,"
        "volume=1.26,alimiter=limit=0.89:level=0:latency=1,afade=t=out:st=89.4:d=0.6,atrim=duration=90[master]",
    ])
    cmd += ["-filter_complex", ";".join(graph), "-map", "[master]", "-ar", "48000",
            "-c:a", "pcm_s16le", str(BUILD / "master.wav")]
    subprocess.run(cmd, check=True, cwd=ROOT)


if __name__ == "__main__":
    score()
    foley()
    mix()
