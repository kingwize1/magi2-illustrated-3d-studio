# MAGI-2 Preview Workspace Studio (Open Source)

An open-source (MIT) Sand.ai-aligned video generation workspace & Antigravity skill incorporating **[`sand-ai/MAGI-2-preview`](https://huggingface.co/sand-ai/MAGI-2-preview)** (114B MagiMoE / 6B active unified audio-video model) alongside a YouTube-to-Illustrated-3D animation pipeline, pre-choice cinematic prompts, pre-video studio settings, and one-click 1080p MP4 downloads.

- **Live Standalone Workspace Page (GitHub Pages):** https://kingwize1.github.io/magi2-illustrated-3d-studio/
- **Model Reference:** [huggingface.co/sand-ai/MAGI-2-preview](https://huggingface.co/sand-ai/MAGI-2-preview)
- **License:** MIT ([LICENSE](./LICENSE))

## Features

1. **Sand.ai MAGI-2 Preview Pre-Video Workspace Settings:**
   - **Modes:** Text-to-Video (`T2V`), Image + Text-to-Video (`I2V` first-frame anchor via `--image`), and **YouTube -> Illustrated 3D** intake.
   - **Quality Tiers & Configs:** `1080p Refiner (2-Stage)` (`configs/magi2_refiner.json`: 512p -> 1088x1920 -> exact rescale) or `512p Fast Preview` (`configs/magi2_preview.json`).
   - **Aspect Ratios & Delivery Sizes:** `16:9` (`1920x1080`), `9:16` (`1080x1920`), `1:1` (`1080x1080`), `21:9` (`2560x1080`), `4:3` (`1440x1080`).
   - **Sampler & Audio Controls:** Preview steps (`--num-inference-steps`), Refiner steps (`--refiner-num-inference-steps`), Seed (`--seed`), Deterministic MoE (`--deterministic`), Synchronized Native Audio (`stable-audio-open-1.0`), and Sand.ai 10-second structured JSON caption formatting.
   - **VRAM Offload Controls:** `MAGI2_TEXT_ENC_OFFLOAD_MODE`, `MAGI2_PREVIEW_OFFLOAD_MODE`, `MAGI2_REFINER_OFFLOAD_MODE`, `MAGI2_VAE_OFFLOAD_MODE` (`cpu` | `roundtrip` | `gpu`), plus `MAGI2_CKPT_ROOT`.
2. **8 Pre-Choice Cinematic Prompts:**
   - *Sacred Sanctuary Illumination*, *Inner Temple — Mind & Spirit*, *Storm vs. Shield of Joy*, *Alpine Dawn Mountain Temple*, *Cyber-Noir Rain Tracking*, *Documentary Keynote Tribute*, *Painterly Lantern Village*, and *Bioluminescent Deep-Sea*.
3. **Flexible Backend Execution (`scripts/magi2_inference.py`):**
   - **Remote HTTP / HF Endpoint:** Connect any remote MAGI-2 inference endpoint (`MAGI2_ENDPOINT_URL` + `MAGI2_API_KEY`).
   - **Local Multi-GPU CUDA Cluster:** Invokes official `torchrun --nproc_per_node=<N> inference/pipeline/entry.py` when `MAGI2_REPO_DIR` and `MAGI2_CKPT_ROOT` are configured.
   - **Zero-GPU Workstation Mode:** Exports exact `magi2_samples.json`, `magi2_prompt_enhanced.json`, and `run_magi2.sh` bundles AND runs local Illustrated 3D renders with narration, score, captions, and QA.
4. **Rendered Video Library & One-Click Downloads:**
   - Stream rendered MP4s in-browser and download full 1080p MP4s directly.

## Run Locally

```powershell
pip install edge-tts pillow
python studio/server.py 8787
```

Then open **http://127.0.0.1:8787** in your browser.
