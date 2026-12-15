# The Weight of Words

A 40-second portrait short about a rumor and the space an apology leaves for the person it hurt. The film uses Canvas-drawn characters and environments, an SVG geometric ornament, and a procedural stereo soundtrack. The closing card uses the requested English rendering of the speech-related excerpt. [Sahih al-Bukhari 6018](https://sunnah.com/bukhari/78/49)

## Preview on Android

From the repository root in Termux, run `npm run preview` and open `http://127.0.0.1:4173` in your phone’s browser. Node.js 22 or newer is sufficient. The preview supports play, pause, mute, scrubbing, and local custom narration. Use `npm test` for the lightweight local checks.

## Render on GitHub Actions

The workflow runs on Ubuntu 24.04. A push to `main` starts a preview. Open **Actions → Render The Weight of Words → Run workflow** for manual renders.

| Mode | Resolution | FPS | Frames | Duration |
| --- | --- | ---: | ---: | ---: |
| `preview` | 540 × 960 | 30 | 1,200 | 40 seconds |
| `final` | 1080 × 1920 | 60 | 2,400 | 40 seconds |

Both modes export H.264, yuv420p, 48 kHz stereo AAC, and MP4 fast start. The final uses H.264 High Profile Level 4.2. Smooth 1080p60 playback depends on the device or social platform accepting that level and frame rate.

To publish the current source and render from Termux, run these commands after reviewing the changes. They assume a GitHub CLI session with access to the repository.

```sh
cd /storage/emulated/0/Download/cli-video-gen
git -c safe.directory=/storage/emulated/0/Download/cli-video-gen add .github README.md package.json narration.txt narration-timed.json scripts src
git -c safe.directory=/storage/emulated/0/Download/cli-video-gen commit -m "Improve animation, narration and render validation"
git -c safe.directory=/storage/emulated/0/Download/cli-video-gen push origin main

gh workflow run render.yml --ref main -f mode=final -f narration=auto -f voice=en-US-AndrewMultilingualNeural -f rate=+0% -f pitch=+0Hz -f voice_samples=true
gh run list --workflow render.yml --event workflow_dispatch --branch main --limit 5
```

Use the ID in the returned workflow URL or from the matching row in `gh run list`.

```sh
read -r RUN_ID
gh run watch "$RUN_ID" --exit-status
gh run download "$RUN_ID" -n rendered-video -D output
```

The downloaded file is `output/the-weight-of-words.mp4`. The run also offers **representative-keyframes**, **narration-script**, **rendering-validation**, and **narration-audio** when a voice is used. **voice-comparison-samples** contains the same passage spoken by Andrew Multilingual, Eric, and Ryan when sample generation is enabled. Artifacts expire after three days.

## Narration and sound

| Mode | Behavior |
| --- | --- |
| `auto` | Uses a supplied WAV or MP3 first. Otherwise synthesizes the script with Edge TTS over the network, without a key or subscription. |
| `custom` | Requires a supplied WAV or MP3. The render fails if the file is missing or invalid. |
| `none` | Uses the timed on-screen subtitles and environmental audio. |

The default neural voice is `en-US-AndrewMultilingualNeural` at `+0%` rate and `+0Hz` pitch. The workflow accepts a different English Edge voice ID and signed rate and pitch values. The equivalent runner environment variables are `NARRATION_MODE`, `NARRATION_VOICE`, `NARRATION_RATE`, and `NARRATION_PITCH`. The comparison job uses the same rate and pitch for all three voices. If Edge TTS is unavailable, an automatic synthesis run reports its error after retrying. The custom and none modes can render independently of the speech service. For a manually dispatched captions-only render without calls to Edge TTS, turn off voice sample generation too. [Edge TTS project](https://github.com/rany2/edge-tts)

To supply your own narration, paste [narration.txt](narration.txt) into your voice generator. Use [narration-timed.json](narration-timed.json) to place the phrases and pauses in a single track that starts at film time zero. Save it at `assets/narration.wav` or `assets/narration.mp3` and include it in the commit you render. WAV takes precedence when both exist. Begin and end the track with a little silence. The script file contains only spoken text. The timestamped JSON carries the Hadith attribution and link.

For a custom reading with different phrase boundaries, add `assets/narration-timing.json`. It is an object keyed by every segment ID in the timed script. Each entry has numeric `start` and `end` values in seconds, in sequence. The audio is checked for speech in those windows and subtitles follow the measured phrase edges within each window. Custom timing is waveform-based and assumes the recording follows the script. It does not transcribe the recording.

Automatic narration uses the voice service’s word boundaries together with the decoded waveform. The soundtrack keeps wind, rain, footsteps, and paper flutter audible between phrases. Speech-driven ducking and release keep the ambience underneath the voice. The artifact includes the narration stem and a timed WebVTT file. The closing card carries the quotation while the VTT includes the spoken cue.

## Render checks and reuse

- [timeline.js](src/engine/timeline.js) defines shot boundaries and dissolves. [narration-timed.json](narration-timed.json) defines the story’s text, narration windows, and closing reference.
- [film.js](src/engine/film.js) draws synchronous timestamped frames. The character rig and poses, scenery, camera, lighting, and effects live in their own modules.
- [render.mjs](scripts/render.mjs) captures complete RGBA buffers and streams them in order to FFmpeg. [formats.mjs](scripts/formats.mjs) controls resolution, rate, and encoder settings.
- [narration.mjs](scripts/narration.mjs) selects and places speech. [audio.mjs](scripts/audio.mjs) handles gain, fades, and mixing. [subtitles.js](src/engine/subtitles.js) provides cue lookup and VTT.
- [browser-qa.mjs](scripts/browser-qa.mjs) checks actual Chromium output for reproducible stills, active motion from 11–17 seconds, and subtitle fit. The runner saves a frame from each scene, plus stills around every transition and each second from 11–17.
- [validate.mjs](scripts/validate.mjs) decodes the MP4 and verifies timestamps, frame count, motion, narration timing, and AAC alignment with the mix. The quotation card permits stillness by design. Visual taste, voice performance, and pronunciation still benefit from reviewing the exported files.
