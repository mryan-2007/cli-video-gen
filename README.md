# Unsouled — The First Ceremony

A 90-second vertical anime short about Wei Shi Lindon's Spiritual Origin ceremony. The film follows his hope of becoming a Soulsmith through the four affinity trials, the still bowl, and the First Elder's verdict.

## Play and preview

Open `output/unsouled-the-first-ceremony.mp4` in a video player, or use the chapter-based browser preview with Node.js 20 or later.

```sh
node scripts/server.mjs
```

Visit [localhost:4173](http://127.0.0.1:4173). The player uses the master when it is present and the smaller render otherwise. Both exports carry the same audio and burned-in captions.

## Render locally

Requirements are Python 3.12 or later, FFmpeg with libx264 and AAC, FFprobe, and DejaVu Sans/Serif. On Ubuntu, the system packages are `ffmpeg` and `fonts-dejavu-core`. Run from the repository root.

```sh
python3 -m pip install -r scripts/requirements-render.txt
python3 -m scripts.render --mode preview
python3 -m scripts.render --mode final
```

Preview renders the entire cut at 540 × 960. Final renders 1080 × 1920. Both use an exact 2,700-frame timeline at constant 30 FPS. Each render writes an MP4, SRT, web captions, and a validation report to `output/`. The default caps concurrency at four shot encoders. Use `--jobs 2` on a memory-constrained device.

To export a still, or independently validate the master:

```sh
python3 -m scripts.render --still 1820
python3 -m scripts.validate output/unsouled-the-first-ceremony.mp4
```

The local browser preview and the final encode use the same rendered footage. Playback timing and machine speed do not affect the render. Per-shot render chunks are resumable in `.build/`.

## Artwork, dialogue, and score

The original artwork generated with ChatGPT's built-in image generation tool is cached in `assets/generated/atlases/`. The asset pass crops the atlases and keys the sprite layers into `assets/generated/plates/`. The renderer preloads these plates before producing the first frame of each shot. [Image prompts and references](assets/generated/prompts.md)

Neural dialogue clips and timing metadata are cached in `assets/generated/voice/`. The normal render reads the cache locally. To synthesize missing cues or changed dialogue, use the free Edge neural-speech endpoint through the pinned client:

```sh
python3 -m pip install -r scripts/requirements-voice.txt
python3 -m src.audio.voices
```

The original score, hall ambience, and foley are synthesized locally by `src/audio/score.py`. The mixer ducks the score from the measured voice signal and lets the bowl shot play almost silent. The cue sheet and word timings drive both the burned-in text and the SRT.

## Editing and CI

- `src/scenes/timeline.json` defines the shot order, camera moves, and chapter markers.
- `src/environments/` imports generated plates and isolated artwork.
- `src/characters/` and `src/effects/` handle performance, water, atmosphere, and compositing.
- `src/audio/` contains dialogue, voice styling, and the score and foley arrangement.
- `src/subtitles/` owns the transparent caption styling and subtitle exports.
- `scripts/` contains the browser server, renderer, and output validation.

Run **Render Unsouled** from GitHub Actions and select **preview** or **final**. The workflow verifies the file before uploading its MP4, SRT, and validation JSON.

See [the implementation report](IMPLEMENTATION.md) for the technique and runtime verification.
