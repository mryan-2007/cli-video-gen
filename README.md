# The Weight of Words

A 40-second portrait short about how a rumor travels and what it takes to begin repairing the damage. The film uses original Canvas-drawn characters and environments, an SVG geometric ornament, and a procedural stereo soundtrack. The story uses fictional characters. The closing quotation presents the speech-related excerpt in the requested English wording. [Sahih al-Bukhari 6018](https://sunnah.com/bukhari/78/49)

## Preview on Android

From the repository root in Termux, run `npm run preview` and open **http://127.0.0.1:4173** in your phone’s browser. Node.js 22 or newer is enough for the server. The browser preview offers play, pause, mute, and timeline scrubbing. Its audio is generated when requested. Run `npm run preview -- 4180` to use another port.

## Render with GitHub Actions

Once the files are on GitHub, a push to `main` starts a preview render. You can also open **Actions → Render The Weight of Words → Run workflow**, select the branch, choose a mode, and click **Run workflow**. The workflow must be present on the repository’s default branch for manual runs.

| Mode | Resolution | FPS | Frames | Duration |
| --- | --- | ---: | ---: | ---: |
| `preview` | 540 × 960 | 15 | 600 | 40 seconds |
| `final` | 1080 × 1920 | 30 | 1,200 | 40 seconds |

Open the completed run and download **rendered-video** under **Artifacts**. Extract the ZIP to get `the-weight-of-words.mp4`. Choose **final** in **Run workflow** to render the full-resolution film. Both modes export H.264 with `yuv420p`, stereo AAC, and MP4 fast start. The separate **representative-keyframes** artifact contains one PNG from each scene. Both artifacts expire after three days.

On the runner the MP4 is saved at `output/the-weight-of-words.mp4` and checked by `ffprobe` for exact duration, frame count, frame rate, dimensions, codecs, and pixel format. Chromium streams timestamped frames to FFmpeg and saves the five inspection stills as PNGs. Ubuntu installs the renderer dependencies in CI.

## Add narration

Place an optional recording at `assets/narration.wav`. Use the cue times in [narration.txt](narration.txt) and start the file at film time zero. Commit that recording before the cloud render if you want it included in the artifact. The render mixes it over a quieter ambience bed. Captions remain on screen. With an empty assets folder apart from the ornament, the film renders with captions, wind, courtyard ambience, paper flutter, footsteps, and rain. There is no instrumental music.

## Work with the engine

- [timeline.js](src/engine/timeline.js) contains the five shot boundaries, display text, and representative frame times. It also controls dissolves between locations. The rain and apology scenes share one continuous shot.
- [cast.js](src/characters/cast.js) defines each character’s colors and hair. [poses.js](src/characters/poses.js) supplies reusable gestures and walk cycles, and [rig.js](src/characters/rig.js) draws the articulated figures.
- [architecture.js](src/scenes/architecture.js) provides reusable masonry, doors, paving, trees, and props. The scene modules compose the sets with the camera, lighting, and particle modules.
- [audio-cues.js](src/engine/audio-cues.js) sets the soundtrack envelopes and footstep times. [ambience.mjs](scripts/ambience.mjs) synthesizes the PCM WAV shared by preview and export.
- [film.js](src/engine/film.js) draws each shot at the requested time. Call `window.renderFrame(17.5)` in the preview console to inspect any instant. Each frame depends on the timestamp and fixed seeds, so frames can be rendered in any order. The logical drawing area is 540 × 960 and scales to the selected output mode.
