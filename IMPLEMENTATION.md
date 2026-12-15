# Implementation report

The film uses 25 shots across 12 scenes, from the valley through the Spiritual Origin ceremony to the final threshold. The same cast sheet and hall references guided the built-in image generation calls. Twelve original generated PNGs are cached with SHA-256 provenance, including the casting atlas, location boards, four affinity demonstrations, portrait and gesture studies, atmosphere layers, and the closing keyframe.

The renderer combines independent atmosphere, depth-sensitive warping, a keyed walk cycle with timed footfalls, a keyframed arm over a clean bowl plate, local facial blinks and posture motion, and separate refractive movement for the quiet water. The walk uses illustrated phase poses. Close-ups use localized 2D deformation, with performance expressed through staging, breath, eyelines, and cuts. The artwork has a mix of source resolutions due to the shot atlases. The 576 × 1024 working composition is scaled to the 1080 × 1920 master. Dialogue timing drives editorial cuts and subtitles. Character close-ups have subtle movement and no phoneme-level lip animation.

The custom score uses a recurring reed and plucked-string phrase with bowed harmony. The arrangement thins at 60 seconds and hits the verdict at 74.43 seconds. The closing phrase returns in a quieter register. Three neural voices provide narration, Lindon, and the First Elder. Whispered crowd texture, steps, water, cloth, and magical cues sit in an independent foley and ambience layer. Captions use warm-white sans serif with a glyph outline and shadow, placed at about 78% of frame height.

Render time is a pure function of frame index. Asset files preload per shot, completed chunks are cached, and failed chunks are retried. The renderer checks raw frame uniqueness across all 25 shots. Validation decodes the entire finished video, checks every presentation timestamp, confirms sample and stream durations, and verifies uniqueness again on the encoded frames.

GitHub Actions uses Ubuntu 24.04, pinned Python, Pillow, the speech client, and versioned actions. FFmpeg and fonts come from the runner distribution. The workflow provides 540 × 960 preview and 1080 × 1920 master options and uploads the MP4, SRT, and validation report.

The local mix measured −17.5 LUFS integrated and −2.5 dBTP before AAC encoding. The held moment from 61.0 to 64.8 seconds measured −48.1 dBFS on average.
