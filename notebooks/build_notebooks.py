"""Regenerate the self-contained notebooks from the shared renderer sources."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

CONFIG = '''# @title Project and render settings
SOURCE = "upload"  # @param ["upload", "github_artifact", "github_zip"]
SOURCE_PATH = ""  # @param {type:"string"}
BLEND_MEMBER = ""  # @param {type:"string"}

# Direct Actions download reads GITHUB_TOKEN from notebook Secrets.
GITHUB_REPO = "mryan-2007/cli-video-gen"  # @param {type:"string"}
GITHUB_ARTIFACT_ID = 16876944337  # @param {type:"integer"}
GITHUB_ZIP_URL = ""  # @param {type:"string"}

PRESET = "draft"  # @param ["draft", "preview", "final"]
GPU_BACKEND = "auto"  # @param ["auto", "optix", "cuda"]
COMPARE_BOTH_CYCLES = True  # @param {type:"boolean"}
COMPARE_EEVEE = True  # @param {type:"boolean"}
COMPARE_CPU = False  # @param {type:"boolean"}
GPU_DENOISE = True  # @param {type:"boolean"}
EEVEE_RAYTRACING = True  # @param {type:"boolean"}
CYCLES_SAMPLES = 0  # @param {type:"integer"}
EEVEE_SAMPLES = 0  # @param {type:"integer"}

# Optional earlier checkpoint ZIP or a mounted folder with profile.json and frames/.
RESUME_FROM = ""  # @param {type:"string"}
'''

SETUP = '''# @title Install Blender, detect GPU, and open the saved project
scratch = Path(SCRATCH_PATH)
scratch.mkdir(parents=True, exist_ok=True)
gpus = detect_nvidia()
print("NVIDIA GPUs (model, driver, VRAM)")
print(gpus)
blender = install_tools(scratch, COMPARE_EEVEE)
storage = notebook_storage()
if SOURCE == "upload":
    source = Path(SOURCE_PATH) if SOURCE_PATH else notebook_upload(scratch)
elif SOURCE == "github_artifact":
    source = github_artifact(GITHUB_REPO, GITHUB_ARTIFACT_ID, notebook_secret(),
                             scratch / "actions-artifact.zip")
elif SOURCE == "github_zip":
    if urlsplit(GITHUB_ZIP_URL).hostname not in ("github.com", "codeload.github.com",
                                                 "raw.githubusercontent.com"):
        raise ValueError("Use an HTTPS GitHub ZIP URL.")
    source = get_https(GITHUB_ZIP_URL, scratch / "github-project.zip", 4 * GIB)
else:
    raise ValueError("Select upload, github_artifact or github_zip.")
blend = select_blend(source, scratch, BLEND_MEMBER)
JOB = prepare(scratch, storage, blend, gpus, blender, WORKER_CODE, PRESET,
              CYCLES_SAMPLES, EEVEE_SAMPLES, EEVEE_RAYTRACING, GPU_DENOISE)
print(f"Frame storage · {JOB.folder}")
'''

BENCHMARK = '''# @title Benchmark frames 029, 124 and 174
BENCH = benchmark(JOB, GPU_BACKEND, COMPARE_EEVEE, COMPARE_BOTH_CYCLES, COMPARE_CPU)
'''

RENDER = '''# @title Render one chunk after reviewing the benchmark
APPROVE_RENDER = False  # @param {type:"boolean"}
ENGINE = "cycles"  # @param ["cycles", "eevee"]
CHUNK_FRAMES = 45  # @param {type:"integer"}
FIRST_FRAME = 1  # @param {type:"integer"}
LAST_FRAME = 180  # @param {type:"integer"}

ACTIVE_PROFILE = profile_for(JOB, ENGINE)
if APPROVE_RENDER:
    ACTIVE_PROFILE = render_chunk(JOB, BENCH, ENGINE, FIRST_FRAME, LAST_FRAME,
                                  CHUNK_FRAMES, RESUME_FROM)
    RESUME_FROM = ""
else:
    print("Review the benchmark, set APPROVE_RENDER to True, and run this cell.")
'''

EXPORT = '''# @title Encode the MP4 or export a checkpoint
EXPORT_CHECKPOINT = False  # @param {type:"boolean"}
DOWNLOAD_NOW = False  # @param {type:"boolean"}

video = assemble_video(ACTIVE_PROFILE, JOB.settings["dimensions"], JOB.scratch)
archive = checkpoint(ACTIVE_PROFILE, JOB.settings["dimensions"], JOB.scratch) if EXPORT_CHECKPOINT else None
for file in (video, archive):
    if file:
        notebook_download(file, DOWNLOAD_NOW)
'''

INTRO = """This notebook renders the existing six-second Blender scene. It uses the saved armature, weighted meshes, facial keys, camera and materials. It opens the Blender project in background mode and writes its results in a separate folder.

| Preset | Size | Cycles samples |
| --- | --- | ---: |
| draft | 360 × 640 | 3 |
| preview | 720 × 1280 | 8 |
| final | 1080 × 1920 | 12 |

Each preset renders frames 1–180 at a constant 30 FPS. Start with draft to check the GPU and the scene. A sample override of zero uses the preset. GPU access is subject to free-tier availability and account limits.
"""

SOURCE_HELP = """Use **upload** for the downloaded Actions artifact ZIP or a packed Blender file. The [verified draft artifact](https://github.com/mryan-2007/cli-video-gen/actions/runs/49534551829) includes **lindon-ceremony.blend** and packed textures. A project ZIP can also contain relative linked assets. Set **BLEND_MEMBER** if the ZIP contains several project files.

For direct GitHub download, choose **github_artifact** and set **GITHUB_REPO** and **GITHUB_ARTIFACT_ID**. Make a repository-scoped, fine-grained GitHub token with **Actions read** and put it in notebook **Secrets** as **GITHUB_TOKEN**. GitHub Actions artifacts expire. You can also select **github_zip** for a public GitHub ZIP that contains the actual Blender file. [Artifact downloads and permissions](https://docs.github.com/en/rest/actions/artifacts#download-an-artifact)
"""

COMPARE = """### Benchmark and choose an engine

Frames 029, 124 and 174 cover a stride, the reach and contact with the ensuing reaction. The notebook reports frame times, warm means excluding the first frame, and speed relative to the selected Cycles backend. Auto mode chooses between successful OptiX and CUDA benchmarks by warm mean when both are enabled. The optional CPU benchmark uses the same Cycles settings and can be slow at 1080 × 1920. The artifact ZIP's saved CPU benchmark is shown when the matching stills and preset are available.

Compare the face and hair edges, robe shading, contact shadows, bowl reflections and water ripples in the image rows. RGB delta is an average pixel difference from Cycles. Judge the differences using the images and full-size PNGs. Eevee is a candidate when the probe confirms NVIDIA graphics in Blender. Cycles compute can be available in sessions where Eevee graphics are unavailable. Eevee's shadows, transparency, reflections and haze can differ. Choose **cycles** to retain the established look. [Cycles GPU support](https://docs.blender.org/manual/en/4.5/render/cycles/gpu_rendering.html) · [Eevee shader support](https://docs.blender.org/manual/en/4.5/render/eevee/limitations/nodes_support.html)
"""

CHUNKS = """### Render chunks

Set **APPROVE_RENDER** to **True** and run the cell below. The default renders up to 45 new frames and reuses any matching benchmark PNGs. Repeat the cell until 180/180 are ready. Keep the project, preset, engine and sample settings the same to resume. Each finished PNG is published to your output folder after Blender completes it. Cycles CUDA and OptiX share the same profile, so a later NVIDIA session can continue if its preferred backend changes. Eevee has a separate profile. Timestamped benchmark folders keep the measured stills for comparison.
"""

PLATFORMS = {
    "colab": {
        "name": "Google Colab",
        "setup_help": """1. Open this notebook in [Colab](https://colab.research.google.com/) using **File → Upload notebook**. On Android, Chrome's **Desktop site** can make the menus easier to reach.
2. Use **Runtime → Change runtime type → GPU**, then connect. Keep **USE_DRIVE** enabled to save completed frames to Google Drive. Authorize the Drive mount when prompted.
3. Run the cells in order. For upload, leave **SOURCE_PATH** empty to pick a ZIP or Blender file on Android, or set it to a file already in My Drive. For GitHub, open the key icon and enable notebook access for the secret. [Colab runtime and Drive documentation](https://research.google.com/colaboratory/faq.html)
""",
        "config": '''\nUSE_DRIVE = True  # @param {type:"boolean"}
DRIVE_OUTPUT = "MyDrive/LindonGPU"  # @param {type:"string"}
''',
        "adapter": '''# @title Connect Colab storage and source handling
from google.colab import drive, files, userdata

SCRATCH_PATH = "/content/lindon-gpu"

def notebook_storage():
    if USE_DRIVE:
        drive.mount("/content/drive")
        return Path("/content/drive") / DRIVE_OUTPUT
    return Path("/content/lindon-output")

def notebook_upload(scratch):
    upload = scratch / "phone-upload"
    upload.mkdir(exist_ok=True)
    selected = files.upload(target_dir=str(upload))
    if len(selected) != 1:
        raise ValueError("Select one Actions artifact ZIP or packed .blend.")
    return Path(next(iter(selected)))


def notebook_secret():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        try:
            token = userdata.get("GITHUB_TOKEN")
        except (userdata.SecretNotFoundError, userdata.NotebookAccessError, userdata.TimeoutException):
            pass
    return token

def notebook_download(path, now):
    print(path)
    if now:
        files.download(str(path))
''',
        "finish": """### Download or resume on Android

After encoding, open **Google Drive → My Drive → LindonGPU → your render profile** and download **blender-animation-test.mp4**. You can also enable **DOWNLOAD_NOW** for a browser download. To move a partial render between platforms, enable **EXPORT_CHECKPOINT**, rerun this cell, and download the ZIP.

After a disconnect, reconnect to a GPU, run setup and benchmark, and rerun the render cell with the same settings and Drive folder. Drive keeps the completed PNGs. If Drive was disabled, import a downloaded checkpoint ZIP with **RESUME_FROM** or stay in the same live session.
""",
    },
    "kaggle": {
        "name": "Kaggle Notebooks",
        "setup_help": """1. Sign in at [Kaggle](https://www.kaggle.com/code), create a notebook, then use **File → Import Notebook** and pick this file. On Android, Chrome's **Desktop site** can make the editor menus easier to reach.
2. In notebook settings, choose an **NVIDIA GPU** accelerator and turn **Internet** on for Blender installation and GitHub downloads.
3. For upload, create or attach a **private Dataset** containing the ZIP or Blender file using **Add Input**. The notebook finds a single project under **/kaggle/input**. For multiple inputs, copy the file's path into **SOURCE_PATH**. For direct GitHub access, put the token in **Add-ons → Secrets** and attach it to the notebook. [Kaggle notebook documentation](https://www.kaggle.com/docs/notebooks)
""",
        "config": "",
        "adapter": '''# @title Connect Kaggle storage and source handling
SCRATCH_PATH = "/tmp/lindon-gpu"

def notebook_storage():
    return Path("/kaggle/working/lindon-render")

def notebook_upload(scratch):
    return kaggle_project()

def notebook_secret():
    from kaggle_secrets import UserSecretsClient
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        try:
            token = UserSecretsClient().get_secret("GITHUB_TOKEN")
        except Exception:
            print("Attach GITHUB_TOKEN in Kaggle Secrets or use a private Dataset input.")
    return token

def notebook_download(path, now):
    from IPython.display import FileLink, display
    print(path)
    if now:
        display(FileLink(os.path.relpath(path, Path.cwd())))
''',
        "finish": """### Save or resume on Android

Completed files appear in **/kaggle/working/lindon-render**. For a live session, use the **Output** file browser to download **blender-animation-test.mp4** or an exported checkpoint. **DOWNLOAD_NOW** also displays a link where Kaggle's notebook file links are available.

Keep a portable checkpoint before closing a live session. Enable **EXPORT_CHECKPOINT**, run the cell below and download the ZIP. Next time, attach the ZIP as a private Dataset along with the original project, set **RESUME_FROM** to the ZIP path, and run the same preset and engine. You can also attach a prior saved version's output and set **RESUME_FROM** to the directory holding the prior render profiles.

For a saved background version, set **APPROVE_RENDER** to **True**, choose a chunk size the session can finish, and use **Save Version → Save & Run All** with GPU enabled. You can choose **CHUNK_FRAMES = 180** for a one-pass run, or export a checkpoint at the end of a smaller batch. Download files from the resulting version's **Output** tab. Kaggle's live session storage can be lost on restart, so use the saved output or downloaded ZIP to carry work forward. [Kaggle notebook documentation](https://www.kaggle.com/docs/notebooks)
""",
    },
}


def build(name):
    spec = PLATFORMS[name]

    def cell(content, cell_type, identifier, hidden=False):
        metadata = {"id": identifier} if name == "colab" else {}
        if hidden:
            metadata["jupyter"] = {"source_hidden": True}
            if name == "colab":
                metadata["cellView"] = "form"
        data = {"cell_type": cell_type, "id": identifier, "metadata": metadata,
                "source": content.strip().splitlines(keepends=True)}
        if cell_type == "code":
            data.update(execution_count=None, outputs=[])
        return data

    helper = ("# @title Load the bundled renderer helpers\n" +
              (ROOT / "pipeline.py").read_text() +
              "\n\nWORKER_CODE = " + repr((ROOT / "blender_worker.py").read_text()))
    cells = [
        cell(f"# Lindon · GPU rendering in {spec['name']}\n\n" + INTRO + "\n" + spec["setup_help"],
             "markdown", "start"),
        cell(SOURCE_HELP, "markdown", "source-help"),
        cell(CONFIG + spec["config"], "code", "settings"),
        cell(helper, "code", "renderer", hidden=True),
        cell(spec["adapter"], "code", "storage", hidden=True),
        cell(SETUP, "code", "prepare"),
        cell(COMPARE, "markdown", "bench-help"),
        cell(BENCHMARK, "code", "benchmark"),
        cell(CHUNKS, "markdown", "chunk-help"),
        cell(RENDER, "code", "render"),
        cell(spec["finish"], "markdown", "export-help"),
        cell(EXPORT, "code", "export"),
    ]
    metadata = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                "language_info": {"name": "python"}}
    if name == "colab":
        metadata.update(accelerator="GPU", colab={"provenance": []})
    else:
        metadata["kaggle"] = {"accelerator": "gpu", "isGpuEnabled": True,
                              "isInternetEnabled": True, "language": "python", "sourceType": "notebook"}
    return json.dumps({"cells": cells, "metadata": metadata, "nbformat": 4, "nbformat_minor": 5},
                      indent=1, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    for platform_key in PLATFORMS:
        target = ROOT / f"lindon-{platform_key}-gpu.ipynb"
        content = build(platform_key)
        if options.check:
            if target.read_text() != content:
                raise SystemExit(f"{target.name} differs from its sources.")
        else:
            target.write_text(content)
