"""Synthesize cue audio and service-reported word boundaries on the Ubuntu runner."""
import argparse
import asyncio
import json
from pathlib import Path

import edge_tts


async def synthesize(item, target):
    timeout = 45
    for attempt in range(3):
        words = []
        audio = bytearray()
        try:
            async with asyncio.timeout(timeout):
                request = edge_tts.Communicate(
                    item["text"], item["voice"], rate=item["rate"], pitch=item["pitch"],
                    boundary="WordBoundary",
                )
                async for chunk in request.stream():
                    if chunk["type"] == "audio":
                        audio.extend(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        words.append({
                            "text": chunk["text"],
                            "start": chunk["offset"] / 10_000_000,
                            "end": (chunk["offset"] + chunk["duration"]) / 10_000_000,
                        })
            if not audio or not words:
                raise ValueError("The service returned incomplete speech metadata")
            (target / (item["id"] + ".mp3")).write_bytes(audio)
            (target / (item["id"] + ".json")).write_text(json.dumps(words), encoding="utf-8")
            print(f"Synthesized {item['id']} with {item['voice']}", flush=True)
            return
        except Exception as error:
            if attempt == 2:
                raise RuntimeError(f"Edge TTS failed for {item['voice']} after three attempts") from error
            await asyncio.sleep(2 ** (attempt + 1))


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    entries = json.loads(args.manifest.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        await synthesize(entry, args.output)


if __name__ == "__main__":
    asyncio.run(main())
