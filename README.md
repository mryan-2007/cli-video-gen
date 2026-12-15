# Unsouled · Blender animation proof of concept

A six-second portrait shot of young Wei Shi Lindon approaching a bronze ceremonial bowl and putting his fingers into the madra. The shot uses a fixed three-quarter camera, mesh deformation driven by a skinned armature, and Cycles CPU rendering.

| Shot time | Action |
| --- | --- |
| 0–2 s | Two steps with alternating support legs and arm swing |
| 2–3 s | Settle, look into the bowl and take a nervous breath |
| 3–5 s | Lift the right arm, open the fingers and lower them toward the surface |
| 5–6 s | Fingertip contact, small ripples and confusion |

## Render with GitHub Actions

After this workflow is on the repository’s default branch, open **Actions → Blender anime proof of concept → Run workflow**. Select **draft** (360 × 640), **preview** (720 × 1280) or **final** (1080 × 1920). The **benchmark only** option saves six representative images, the editable project and the rig diagnostic. A full run always benchmarks the same poses first, then renders and verifies all 180 frames. The workflow uses Blender 4.5.17 LTS and FFmpeg on Ubuntu 24.04. The runner performs the render, so Blender installation on the phone is unnecessary. [Blender 4.5 LTS](https://www.blender.org/releases/4-5/)

Download the job artifact for the selected quality mode. It contains `blender-animation-test.mp4`, `lindon-ceremony.blend`, `lindon-rig-diagnostic.mp4`, six numbered PNG stills, render timing and validation reports. The MP4 is 30 FPS constant-rate and six seconds long. The rig diagnostic shows two projections of evaluated Blender bones, target positions and fingertip vertices on every frame. Local renders also keep the 180 source PNGs in `output/frames/`.

## Render on Linux

With Blender 4.5.17, Python 3 with Pillow, FFmpeg and FFprobe on PATH, run:

```sh
python3 scripts/render.py --mode draft
```

Use `--benchmark-only` to inspect the representative frames first or `--blender /path/to/blender` to select a Blender binary. Each render automatically fetches and verifies the CC0 avatar on first use. [Asset source and license](assets/README.md)

## Open the editable scene

In Blender, select **Lindon · Armature** and enter Pose Mode. The **IK targets and pole vectors** bone collection holds the independent foot and wrist controls. The **Deformation skeleton** collection exposes hips, spine, shoulders, head, eyes and fingers. Enable **Cloth and hair** to edit the secondary motion. Facial shape keys are under **Lindon · Face**. The timeline has markers for the two heel strikes, reach and water contact.

The keyframed hair and robe follow-through is shot-specific. The model uses an adapted VRoid face and hand topology, custom weighted cloth and controlled ripple geometry. The shot assumes a silent presentation. Motion precision and visual observations are recorded with the delivered render.
