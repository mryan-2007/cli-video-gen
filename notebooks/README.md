# GPU render on Android

Use [Google Colab](lindon-colab-gpu.ipynb) for Google Drive checkpoints or [Kaggle Notebooks](lindon-kaggle-gpu.ipynb) for GPU sessions and downloadable checkpoints. Both notebooks install Blender 4.5.17 LTS and provide FFmpeg themselves. They render the six-second shot from the existing editable Blender project. Free GPU access depends on the platform's availability and account limits. [Colab FAQ](https://research.google.com/colaboratory/faq.html) · [Kaggle Notebooks](https://www.kaggle.com/docs/notebooks)

## From an Android phone

1. Download one of the notebooks and the [Blender Actions artifact ZIP](https://github.com/mryan-2007/cli-video-gen/actions/runs/49534551829). The ZIP contains the packed `lindon-ceremony.blend`. You can also use your existing packed Blender file or a ZIP with the project and its linked files. In Chrome, try **Desktop site** if the notebook menus are collapsed.
2. **Colab:** Open the [Colab website](https://colab.research.google.com/), choose **File → Upload notebook**, then **Runtime → Change runtime type → GPU**. Keep **USE_DRIVE** enabled and run the setup cells. Pick the ZIP when prompted. If you keep the ZIP in Drive, set **SOURCE_PATH** to its mounted path, for example `/content/drive/MyDrive/lindon-project.zip`.
3. **Kaggle:** Open [Kaggle Notebooks](https://www.kaggle.com/code), create a notebook, and use **File → Import Notebook**. Enable an NVIDIA GPU and Internet in the notebook settings. Use **Add Input** to attach a private Dataset containing the ZIP or Blender file. Set **SOURCE_PATH** to the exact file path if several projects are attached.
4. Run the benchmark. Start with **draft** for 360 × 640, or choose **preview** for 720 × 1280 or **final** for 1080 × 1920. Check the three side-by-side stills and the timing table. Choose **cycles** for the existing look. Choose **eevee** if its GPU benchmark succeeded and you prefer the result.
5. Set **APPROVE_RENDER** to **True** and run the render cell. Repeat until the counter reaches **180/180**. Run the final cell to encode and validate **blender-animation-test.mp4** at 30 FPS.

To fetch the project directly from GitHub, choose **github_artifact** and enter the repository and artifact ID. The notebook defaults to the verified draft artifact. Store a fine-grained token with **Actions read** for this single repository in the notebook's Secrets as **GITHUB_TOKEN** and grant the notebook access. You can choose **github_zip** for a public GitHub ZIP that includes the saved Blender file. An expired Actions artifact can be replaced with the ZIP or Blender file you already downloaded. [GitHub artifact downloads](https://docs.github.com/en/rest/actions/artifacts#download-an-artifact)

## Download and resume

- **Colab:** Download the MP4 from **Google Drive → My Drive → LindonGPU → your render profile**, or enable **DOWNLOAD_NOW**. Reconnect to a GPU and run setup, the benchmark and the render cell again to continue from Drive. Keep the project, engine, preset and sample settings the same.
- **Kaggle:** Download the MP4 from the notebook's **Output** file browser or a saved version's **Output** tab. Before closing a live session, enable **EXPORT_CHECKPOINT**, run the final cell and download the ZIP. Next time attach the checkpoint ZIP as a private Dataset and set **RESUME_FROM** to its input path. A saved version's output can also be attached as an input directory. **Save & Run All** starts a separate session, so set **APPROVE_RENDER** and the desired chunk size before saving a background version. [Kaggle saved versions](https://www.kaggle.com/docs/notebooks)

Each chunk keeps Blender open for consecutive work and saves each valid PNG as it finishes. Checkpoints are portable between Colab and Kaggle. The profile tracks the Blender release, project and linked-file hashes, resolution, engine and render settings. FFmpeg assembles the MP4 after all 180 numbered frames are available.

## Reading the benchmark

At the chosen resolution, the benchmark renders frames 029, 124 and 174 for each available candidate. It compares OptiX and CUDA by default and reports the warm mean after the first frame. It uses all compatible NVIDIA Cycles devices and keeps the original cel materials, animation and light settings. GPU denoising is enabled for the Cycles preset. If it causes a driver or memory error, disable **GPU_DENOISE** and benchmark that profile. Enable **COMPARE_CPU** only when a same-runtime CPU reference is useful. The original artifact supplies archived CPU timings at matching dimensions. [Cycles GPU rendering](https://docs.blender.org/manual/en/4.5/render/cycles/gpu_rendering.html)

Eevee needs an NVIDIA graphics context in addition to the compute GPU. The benchmark checks the actual Blender graphics device and skips the Eevee comparison when that context is unavailable. Review face and hair edges, shadow contact, metallic reflections and the water before choosing Eevee. These features can differ with its raster lighting and screen-space tracing. [Blender headless OpenGL](https://projects.blender.org/blender/blender/commit/3195a381200eb98e6add8b0504f701318186946d) · [Eevee shader limitations](https://docs.blender.org/manual/en/4.5/render/eevee/limitations/nodes_support.html)

Maintainers can regenerate the notebooks with `python3 notebooks/build_notebooks.py`. The notebook files include the renderer code and can be uploaded on their own.
