"""Cached no-key neural dialogue with phrase timing for caption and audio mixing."""
import asyncio
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
DIALOGUE = ROOT / "src/audio/dialogue.json"
CACHE = ROOT / "assets/generated/voice"
BUILD = ROOT / ".build"
VOICES = {
    "narrator": ("en-US-ChristopherNeural", "-6%", "+4Hz"),
    "lindon": ("en-US-AnaNeural", "-9%", "-4Hz"),
    "elder": ("en-GB-RyanNeural", "-13%", "-14Hz"),
}


def pronounce(text):
    for written, spoken in {
        "Wei Shi": "Way Shih",
        "madra": "MAH-druh",
        "Soulsmith": "soulsmith",
        "Unsouled": "un-souled",
    }.items():
        text = text.replace(written, spoken)
    return text


def cache_paths(cue):
    signature = (pronounce(cue["text"]), *VOICES[cue["voice"]])
    digest = hashlib.sha256(repr(signature).encode()).hexdigest()[:10]
    base = CACHE / f'{cue["id"]}-{digest}'
    return base.with_suffix(".mp3"), base.with_suffix(".json")


async def fetch(cue, semaphore):
    audio_path, data_path = cache_paths(cue)
    if audio_path.exists() and data_path.exists():
        return
    import edge_tts

    name, rate, pitch = VOICES[cue["voice"]]
    async with semaphore:
        for attempt in range(3):
            try:
                audio, words = bytearray(), []
                async with asyncio.timeout(30):
                    request = edge_tts.Communicate(
                        pronounce(cue["text"]), name, rate=rate, pitch=pitch,
                        boundary="WordBoundary",
                    )
                    async for chunk in request.stream():
                        if chunk["type"] == "audio":
                            audio.extend(chunk["data"])
                        elif chunk["type"] == "WordBoundary":
                            words.append([chunk["offset"] / 1e7, chunk["duration"] / 1e7])
                if not audio or not words:
                    raise ValueError("Incomplete neural TTS response")
                audio_path.write_bytes(audio)
                data_path.write_text(json.dumps(words), encoding="utf-8")
                print(f'{cue["id"]} / {name}', flush=True)
                return
            except Exception as error:
                if attempt == 2:
                    raise RuntimeError(f'Speech synthesis failed for cue {cue["id"]}') from error
                await asyncio.sleep(2 ** attempt)


async def fetch_missing(cues):
    semaphore = asyncio.Semaphore(4)
    await asyncio.gather(*(fetch(cue, semaphore) for cue in cues))


def timing(cues):
    result = []
    for cue in cues:
        audio_path, data_path = cache_paths(cue)
        words = json.loads(data_path.read_text(encoding="utf-8"))
        raw_duration = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nk=1:nw=1", str(audio_path),
        ]))
        first = max(0, words[0][0] - 0.07)
        finish = min(raw_duration, sum(words[-1]) + 0.16)
        duration = finish - first
        tempo = max(1.0, duration / (cue["limit"] - cue["start"]))
        if tempo > 1.65:
            raise ValueError(f'{cue["id"]} needs a revised script or voice rate ({tempo:.2f}x)')
        base = cue["start"]
        last = base + duration / tempo
        full = cue["text"].split()
        captions = []
        word_index = 0
        for phrase in cue["captions"]:
            ratio = word_index / len(full)
            position = min(len(words) - 1, round(ratio * len(words)))
            start = base if word_index == 0 else base + (words[position][0] - first) / tempo
            captions.append({"start": round(start, 3), "text": phrase})
            word_index += len(phrase.split())
        for index, caption in enumerate(captions):
            stop = captions[index + 1]["start"] if index + 1 < len(captions) else min(cue["limit"], last + 0.20)
            caption["end"] = round(stop, 3)
        normalized = BUILD / f'voice-{cue["id"]}.wav'
        subprocess.run([
            "ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(audio_path),
            "-af", f"atrim=start={first:.5f}:end={finish:.5f},asetpts=PTS-STARTPTS,atempo={tempo:.6f},highpass=f=80",
            "-ac", "1", "-ar", "48000", str(normalized),
        ], check=True)
        result.append({
            **cue, "audio": normalized.name, "end": round(last, 3), "tempo": round(tempo, 3),
            "captions": captions,
        })
    return result


def prepare():
    BUILD.mkdir(exist_ok=True)
    CACHE.mkdir(exist_ok=True, parents=True)
    cues = json.loads(DIALOGUE.read_text(encoding="utf-8"))
    asyncio.run(fetch_missing(cues))
    manifest = timing(cues)
    (BUILD / "dialogue.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    prepare()
