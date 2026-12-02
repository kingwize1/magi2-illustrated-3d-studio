import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

MODEL_ID = "sand-ai/MAGI-2-preview"
HF_MODEL_URL = "https://huggingface.co/sand-ai/MAGI-2-preview"

ASPECT_DIMENSIONS = {
    "16:9": (1920, 1080),
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
    "21:9": (2560, 1080),
    "4:3": (1440, 1080),
}

CINEMATIC_PROMPT_PRESETS = [
    {
        "id": "sacred-sanctuary",
        "name": "Sacred Sanctuary Illumination",
        "category": "Illustrated 3D · Spiritual",
        "mode": "i2v",
        "aspect": "16:9",
        "tier": "1080p_refiner",
        "camera": "Slow majestic dolly-in with gentle golden volumetric pan",
        "lighting": "Warm amber candlelight & diagonal cathedral god-rays on deep midnight indigo",
        "audio_cue": "Warm resonant cello swell, soft distant sanctuary ambience, gentle wooden scroll rustle",
        "prompt": (
            "Stylized Illustrated 3D cinema, blending sculptural Pixar volumetric depth with Arcane gouache brushstrokes. "
            "Inside a grand carved limestone sanctuary at twilight, warm golden shafts of sunlight sweep across towering arches "
            "toward an illuminated parchment scroll on a carved lectern as glowing golden dust motes drift upward. "
            "[0s-3s] Wide establishing dolly-in down the candlelit aisle. "
            "[3s-7s] Camera glides smoothly upward as golden sunbeams brighten across the open scroll and flickering menorah flames. "
            "[7s-10s] Subtle heroic push-in with floating amber embers drifting past the lens in shallow depth of field."
        ),
    },
    {
        "id": "inner-temple-mind",
        "name": "Inner Temple — Mind, Body & Spirit",
        "category": "Illustrated 3D · Symbolic",
        "mode": "t2v",
        "aspect": "16:9",
        "tier": "1080p_refiner",
        "camera": "Slow vertical crane rise with serene orbital drift",
        "lighting": "Celestial golden beam descending through sapphire cosmic dusk",
        "audio_cue": "Deep cinematic sub-pad resolving into shimmering harp arpeggios and ethereal choir harmonics",
        "prompt": (
            "Stylized Illustrated 3D portrait in three-quarter profile with painterly bronze-and-sapphire brushstrokes. "
            "Within the translucent luminous crown of the mind glows a miniature classical golden temple sanctuary, "
            "connected by flowing filaments of radiant spirit-light descending from heaven above. "
            "[0s-4s] Slow orbital glide around the serene silhouette as golden light threads awaken. "
            "[4s-8s] Camera rises smoothly toward the glowing temple crown as warm volumetric rays expand outward. "
            "[8s-10s] Peaceful luminous hold with drifting starlight embers."
        ),
    },
    {
        "id": "shield-of-joy",
        "name": "Storm vs. Shield of Joy",
        "category": "Illustrated 3D · Dramatic",
        "mode": "t2v",
        "aspect": "16:9",
        "tier": "1080p_refiner",
        "camera": "Tense steadycam push-in with subtle handheld micro-motion",
        "lighting": "Radiant golden hearth dome resisting cold midnight-indigo shadow storm",
        "audio_cue": "Low dramatic wind rumble colliding with a crystalline golden harmonic hum that swells in triumph",
        "prompt": (
            "Stylized Illustrated 3D spiritual-warfare scene. At center, a warm lantern-lit stone courtyard cradles a bright "
            "golden orb of innocent joy inside a shimmering translucent dome of protective gold light. "
            "[0s-3s] Swirling midnight-indigo storm clouds and jagged shadow tendrils surge in from the outer frame. "
            "[3s-7s] The dark mist collides with the golden shield, rippling across the luminous barrier and dissolving into harmless embers. "
            "[7s-10s] The inner golden light flares brighter, pushing back the gloom as the camera glides confidently inward."
        ),
    },
    {
        "id": "alpine-dawn-temple",
        "name": "Alpine Dawn — Crowned Mountain Temple",
        "category": "IMAX Aerial · Epic Finale",
        "mode": "t2v",
        "aspect": "21:9",
        "tier": "1080p_refiner",
        "camera": "Sweeping reverse aerial crane pull-back above clearing cloud sea",
        "lighting": "Golden-hour dawn shaft piercing painted sapphire-and-amber clouds",
        "audio_cue": "Majestic sweeping orchestral strings, soft high-altitude mountain breeze, distant wingbeats",
        "prompt": (
            "Epic Illustrated 3D wide cinema vista. A radiant golden limestone temple crowns a high mountain ridge above "
            "a soft rolling sea of clearing twilight clouds. "
            "[0s-3s] Close aerial skim past glowing temple colonnades bathed in warm sanctuary light. "
            "[3s-7s] Grand sweeping pull-back revealing the full mountain sanctuary as a towering golden dawn sunbeam breaks through painted clouds. "
            "[7s-10s] Distant birds glide across the sunlit horizon as golden embers rise into the calm sky."
        ),
    },
    {
        "id": "cyber-noir-rain",
        "name": "Cyber-Noir Rain Tracking Shot",
        "category": "Anamorphic 35mm · Sci-Fi",
        "mode": "t2v",
        "aspect": "21:9",
        "tier": "1080p_refiner",
        "camera": "Low-angle anamorphic steadycam tracking shot with shallow bokeh",
        "lighting": "Cyan-and-amber neon reflections rippling across rain-slicked dark asphalt",
        "audio_cue": "Steady rain patter on pavement, distant city hum, rhythmic deep analog synth bass pulse",
        "prompt": (
            "Cinematic anamorphic 35mm film aesthetic with subtle halation and wet atmospheric depth. "
            "A lone silhouette in a weathered trench coat walks down a rain-soaked neon alley shimmering with amber and teal reflections. "
            "[0s-4s] Low tracking shot gliding over puddles as raindrops create crisp concentric ripples. "
            "[4s-7s] Camera arcs around the traveler as volumetric steam rises from street grates illuminated by warm streetlamps. "
            "[7s-10s] Rack focus onto the glowing skyline towering through drifting rain mist."
        ),
    },
    {
        "id": "documentary-keynote",
        "name": "Documentary Keynote Tribute",
        "category": "Editorial Cinema · Tribute",
        "mode": "i2v",
        "aspect": "16:9",
        "tier": "1080p_refiner",
        "camera": "Dignified slow push-in with subtle 24fps filmic drift",
        "lighting": "Warm Rembrandt chiaroscuro key light with soft amber rim separation",
        "audio_cue": "Quiet reverent hall ambience, warm acoustic piano resonance, subtle page turn",
        "prompt": (
            "Prestige documentary cinema with warm painterly color grading and natural film grain. "
            "A sunlit heritage auditorium filled with quiet anticipation; warm diagonal afternoon sunbeams illuminate "
            "an engraved wooden podium and open leather-bound book as dust motes float slowly in the air. "
            "[0s-4s] Slow deliberate dolly across carved oak pews toward the lit stage. "
            "[4s-8s] Gentle upward tilt into golden window shafts glowing through stained-glass clerestory arches. "
            "[8s-10s] Calm composed frame with rich warm highlights ready for title attribution."
        ),
    },
    {
        "id": "storybook-lantern-village",
        "name": "Painterly Storybook Lantern Village",
        "category": "Arcane / Spider-Verse · 3D",
        "mode": "t2v",
        "aspect": "9:16",
        "tier": "1080p_refiner",
        "camera": "Vertical crane glide ascending above glowing rooftop lanterns",
        "lighting": "Tactile gouache twilight cobalt sky with glowing honey-gold lanterns",
        "audio_cue": "Gentle wooden wind chimes, crackling cozy hearth fires, soft acoustic pluck melody",
        "prompt": (
            "Hand-painted Illustrated 3D storybook animation with visible dry-brush gouache texture and sculptural depth. "
            "A hillside stone village awakens at dusk as dozens of warm golden paper lanterns float gently into the twilight indigo sky. "
            "[0s-3s] Camera weaves down a cobblestone lane glowing with warm doorway light. "
            "[3s-7s] Graceful upward crane follow as glowing lanterns drift skyward past terracotta roofs. "
            "[7s-10s] Wide vertical reveal of the constellation of rising lanterns reflecting on a tranquil bay below."
        ),
    },
    {
        "id": "oceanic-bioluminescence",
        "name": "Bioluminescent Deep-Sea Odyssey",
        "category": "Nature Cinema · 3D",
        "mode": "t2v",
        "aspect": "16:9",
        "tier": "1080p_refiner",
        "camera": "Fluid underwater weightless glide tracking graceful motion",
        "lighting": "Electric cyan bioluminescent trails in deep velvety abyssal blue",
        "audio_cue": "Deep soothing underwater hydrophone resonance, distant whale-song harmonics, gentle bubble shimmer",
        "prompt": (
            "Ultra-cinematic stylized 3D underwater cinematography. Two graceful giant manta rays glide effortlessly "
            "through clouds of glowing turquoise bioluminescent plankton in the deep midnight ocean. "
            "[0s-4s] Weightless tracking glide beside a sweeping wingtip igniting swirls of electric blue particles. "
            "[4s-8s] Camera pitches upward as faint silver moonlight beams pierce the ocean surface far above. "
            "[8s-10s] Wide poetic silhouette of the mantas vanishing into luminous golden-blue currents."
        ),
    },
]


def detect_environment() -> dict:
    """Inspect local CUDA/PyTorch/MAGI-2 checkpoint and remote endpoint readiness."""
    has_nvidia = shutil.which("nvidia-smi") is not None
    has_torchrun = shutil.which("torchrun") is not None
    gpu_info = ""
    gpu_count = 0
    if has_nvidia:
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                text=True,
                timeout=4,
            ).strip()
            lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
            gpu_count = len(lines)
            gpu_info = "; ".join(lines)
        except Exception:
            pass

    magi2_repo = os.environ.get("MAGI2_REPO_DIR", "")
    ckpt_root = os.environ.get("MAGI2_CKPT_ROOT", "")
    endpoint_url = os.environ.get("MAGI2_ENDPOINT_URL", "")
    has_local_repo = bool(magi2_repo and (Path(magi2_repo) / "inference" / "pipeline" / "entry.py").exists())
    has_local_ckpt = bool(ckpt_root and (Path(ckpt_root) / "preview").exists())

    recommended = "illustrated_3d_local"
    if endpoint_url:
        recommended = "magi2_remote_endpoint"
    elif has_nvidia and has_torchrun and has_local_repo and has_local_ckpt:
        recommended = "magi2_local_torchrun"

    return {
        "model_id": MODEL_ID,
        "hf_url": HF_MODEL_URL,
        "architecture": "MagiMoE 114B total / 6B active per token · Unified Audio-Video (10s @ 25fps)",
        "has_nvidia_gpu": has_nvidia,
        "gpu_count": gpu_count,
        "gpu_info": gpu_info or "No local NVIDIA GPU detected (remote MAGI-2 endpoint or local Illustrated 3D CPU compositor available)",
        "has_torchrun": has_torchrun,
        "magi2_repo_configured": has_local_repo,
        "magi2_ckpt_configured": has_local_ckpt,
        "remote_endpoint_configured": bool(endpoint_url),
        "recommended_backend": recommended,
    }


def build_structured_magi2_caption(raw_prompt: str, settings: dict) -> dict:
    """Build Sand.ai MAGI-2 style structured 10-second audio-video director caption JSON."""
    camera = settings.get("camera_motion", "Smooth cinematic dolly with gentle parallax")
    lighting = settings.get("lighting_style", "Dramatic volumetric golden god-rays and deep twilight contrast")
    audio_cue = settings.get("audio_cue", "Atmospheric cinematic ambient score with subtle environmental foley")
    style = settings.get("visual_style", "Illustrated 3D")
    gen_audio = bool(settings.get("generate_audio", True))

    return {
        "model": MODEL_ID,
        "duration_seconds": 10,
        "fps": 25,
        "mode": settings.get("mode", "t2v"),
        "visual_style": style,
        "camera_direction": camera,
        "lighting_and_palette": lighting,
        "synchronized_audio": {
            "enabled": gen_audio,
            "audio_vae": "stable-audio-open-1.0",
            "cue": audio_cue if gen_audio else "silent",
        },
        "timeline_segments": [
            {"range": "0.0s-3.3s", "beat": "Establish composition, lighting atmosphere, and initial camera momentum."},
            {"range": "3.3s-6.8s", "beat": "Primary visual transformation, hero focus movement, and environmental motion."},
            {"range": "6.8s-10.0s", "beat": "Cinematic peak framing, volumetric bloom settle, and clean end-beat hold."},
        ],
        "prompt": raw_prompt.strip(),
    }


def build_magi2_command(settings: dict, prompt_file: Path, out_dir: Path, image_path: Path = None) -> tuple:
    """Construct exact Sand.ai MAGI-2-preview torchrun invocation & environment variables."""
    tier = settings.get("tier", "1080p_refiner")
    config_rel = "configs/magi2_refiner.json" if tier == "1080p_refiner" else "configs/magi2_preview.json"
    aspect = settings.get("aspect", "16:9")
    out_w, out_h = ASPECT_DIMENSIONS.get(aspect, (1920, 1080))
    if tier == "512p_preview":
        out_w, out_h = (896, 512) if out_w >= out_h else (512, 896)

    nproc = int(settings.get("nproc_per_node", 8))
    seed = int(settings.get("seed", 42))
    steps = int(settings.get("num_inference_steps", 32))
    refiner_steps = int(settings.get("refiner_num_inference_steps", 16))
    deterministic = bool(settings.get("deterministic", False))

    repo_dir = settings.get("magi2_repo_dir") or os.environ.get("MAGI2_REPO_DIR") or "$MAGI2_REPO_DIR"
    entry_py = f"{repo_dir}/inference/pipeline/entry.py" if repo_dir != "$MAGI2_REPO_DIR" else "inference/pipeline/entry.py"

    cmd = [
        "torchrun",
        f"--nproc_per_node={nproc}",
        entry_py,
        "--prompt-file",
        str(prompt_file),
        "--config",
        config_rel,
        "--output",
        str(out_dir),
        "--seed",
        str(seed),
        "--output-width",
        str(out_w),
        "--output-height",
        str(out_h),
        "--num-inference-steps",
        str(steps),
    ]
    if tier == "1080p_refiner":
        cmd += ["--refiner-num-inference-steps", str(refiner_steps)]
    if image_path:
        cmd += ["--image", str(image_path)]
    if deterministic:
        cmd.append("--deterministic")

    env_vars = {
        "MAGI2_CKPT_ROOT": settings.get("ckpt_root") or os.environ.get("MAGI2_CKPT_ROOT", "./ckpt"),
        "MAGI2_TEXT_ENC_OFFLOAD_MODE": settings.get("text_enc_offload", "cpu"),
        "MAGI2_PREVIEW_OFFLOAD_MODE": settings.get("preview_offload", "roundtrip"),
        "MAGI2_REFINER_OFFLOAD_MODE": settings.get("refiner_offload", "roundtrip"),
        "MAGI2_VAE_OFFLOAD_MODE": settings.get("vae_offload", "gpu"),
        "MAGI2_DETERMINISTIC": "1" if deterministic else "0",
    }
    if settings.get("save_latent_path"):
        env_vars["MAGI2_SAVE_LATENT_PATH"] = settings["save_latent_path"]
    return cmd, env_vars


def export_magi2_bundle(work_dir: Path, raw_prompt: str, settings: dict, image_path: Path = None) -> dict:
    """Write ready-to-run Sand.ai MAGI-2-preview artifacts: structured prompt, samples.json, and run_magi2.sh."""
    work_dir.mkdir(parents=True, exist_ok=True)
    structured = build_structured_magi2_caption(raw_prompt, settings)

    use_structured = bool(settings.get("use_structured_caption", True))
    prompt_file = work_dir / ("magi2_prompt_enhanced.json" if use_structured else "magi2_prompt.txt")
    if use_structured:
        prompt_file.write_text(json.dumps(structured, indent=2), encoding="utf-8")
    else:
        prompt_file.write_text(raw_prompt.strip(), encoding="utf-8")

    sample_entry = {"prompt_file": prompt_file.name}
    if image_path:
        sample_entry["image"] = str(image_path)
    samples_file = work_dir / "magi2_samples.json"
    samples_file.write_text(json.dumps([sample_entry], indent=2), encoding="utf-8")

    out_dir = work_dir.parent / "renders"
    cmd, env_vars = build_magi2_command(settings, prompt_file, out_dir, image_path)

    shell_lines = [
        "#!/usr/bin/env bash",
        "# Generated by MAGI-2 Preview Illustrated 3D Studio",
        f"# Model: {HF_MODEL_URL}",
        "set -euo pipefail",
        "",
    ]
    for k, v in env_vars.items():
        shell_lines.append(f'export {k}="{v}"')
    shell_lines.append("")
    shell_lines.append(" ".join(f'"{c}"' if " " in c else c for c in cmd))
    run_sh = work_dir / "run_magi2.sh"
    run_sh.write_text("\n".join(shell_lines) + "\n", encoding="utf-8")

    manifest = {
        "model": MODEL_ID,
        "hf_url": HF_MODEL_URL,
        "settings": settings,
        "prompt_file": str(prompt_file),
        "samples_file": str(samples_file),
        "run_script": str(run_sh),
        "command": cmd,
        "env": env_vars,
        "structured_caption": structured,
    }
    manifest_file = work_dir / "magi2_manifest.json"
    manifest_file.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def run_remote_magi2_endpoint(endpoint_url: str, api_key: str, raw_prompt: str, settings: dict, out_mp4: Path, image_path: Path = None):
    """Call a remote Sand.ai / Hugging Face / compatible MAGI-2-preview HTTP inference endpoint and save MP4."""
    aspect = settings.get("aspect", "16:9")
    out_w, out_h = ASPECT_DIMENSIONS.get(aspect, (1920, 1080))
    payload = {
        "model": MODEL_ID,
        "prompt": raw_prompt.strip(),
        "structured_caption": build_structured_magi2_caption(raw_prompt, settings) if settings.get("use_structured_caption", True) else None,
        "mode": settings.get("mode", "t2v"),
        "duration": 10,
        "fps": 25,
        "aspect_ratio": aspect,
        "output_width": out_w,
        "output_height": out_h,
        "tier": settings.get("tier", "1080p_refiner"),
        "num_inference_steps": int(settings.get("num_inference_steps", 32)),
        "refiner_num_inference_steps": int(settings.get("refiner_num_inference_steps", 16)),
        "seed": int(settings.get("seed", 42)),
        "generate_audio": bool(settings.get("generate_audio", True)),
        "deterministic": bool(settings.get("deterministic", False)),
    }
    if image_path and image_path.exists():
        b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        payload["image_base64"] = b64

    headers = {"Content-Type": "application/json", "Accept": "application/json, video/mp4"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(endpoint_url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=600) as resp:
        ctype = resp.headers.get("Content-Type", "")
        raw = resp.read()
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        if "video/" in ctype or raw[:4] == b"\x00\x00\x00\x18" or b"ftyp" in raw[:32]:
            out_mp4.write_bytes(raw)
            return str(out_mp4)
        j = json.loads(raw.decode("utf-8", errors="replace"))
        video_url = j.get("video_url") or j.get("output_url") or (j.get("data", [{}])[0].get("url") if isinstance(j.get("data"), list) else None)
        if video_url:
            with urllib.request.urlopen(video_url, timeout=300) as vresp:
                out_mp4.write_bytes(vresp.read())
            return str(out_mp4)
        if j.get("video_base64"):
            out_mp4.write_bytes(base64.b64decode(j["video_base64"]))
            return str(out_mp4)
        raise RuntimeError(f"Endpoint responded without MP4 payload or video_url: {str(j)[:300]}")


def run_magi2_inference(project_dir: Path, raw_prompt: str, settings: dict, image_path: Path = None) -> dict:
    """Execute MAGI-2-preview via selected backend (remote endpoint, local torchrun cluster, or manifest export)."""
    work_dir = project_dir / "work"
    renders_dir = project_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)
    manifest = export_magi2_bundle(work_dir, raw_prompt, settings, image_path)

    backend = settings.get("backend", "auto")
    env_info = detect_environment()
    if backend == "auto":
        backend = env_info["recommended_backend"]

    out_name = settings.get("output_name") or f"{project_dir.name}-magi2.mp4"
    out_mp4 = renders_dir / out_name

    if backend == "magi2_remote_endpoint":
        ep = settings.get("endpoint_url") or os.environ.get("MAGI2_ENDPOINT_URL", "")
        key = settings.get("api_key") or os.environ.get("MAGI2_API_KEY", "")
        if not ep:
            raise RuntimeError("MAGI-2 remote endpoint backend selected, but no endpoint_url / MAGI2_ENDPOINT_URL was provided.")
        saved = run_remote_magi2_endpoint(ep, key, raw_prompt, settings, out_mp4, image_path)
        return {"backend": backend, "status": "rendered", "output_mp4": saved, "manifest": manifest}

    if backend == "magi2_local_torchrun":
        repo_dir = Path(settings.get("magi2_repo_dir") or os.environ.get("MAGI2_REPO_DIR", ""))
        entry_py = repo_dir / "inference" / "pipeline" / "entry.py"
        if not entry_py.exists():
            raise RuntimeError(
                f"Local MAGI-2 inference repository not found at '{repo_dir}'. "
                f"Clone {HF_MODEL_URL} and set MAGI2_REPO_DIR + MAGI2_CKPT_ROOT, or use a Remote MAGI-2 Endpoint."
            )
        run_env = os.environ.copy()
        run_env.update(manifest["env"])
        subprocess.run(manifest["command"], cwd=str(repo_dir), env=run_env, check=True)
        # Locate newest generated mp4 in renders_dir
        mp4s = sorted(renders_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
        return {"backend": backend, "status": "rendered", "output_mp4": str(mp4s[0]) if mp4s else "", "manifest": manifest}

    # Export-only / local CPU workstation mode: bundle is ready for GPU cluster OR local Illustrated 3D pipeline
    return {
        "backend": backend,
        "status": "bundle_ready",
        "output_mp4": "",
        "manifest": manifest,
        "note": (
            "Exported exact sand-ai/MAGI-2-preview structured caption, magi2_samples.json, and run_magi2.sh. "
            "Connect a MAGI-2 Remote Endpoint or run run_magi2.sh on an 8xGPU cluster, or render locally via Illustrated 3D."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description="sand-ai/MAGI-2-preview video inference adapter & workspace bundle exporter.")
    parser.add_argument("--status", action="store_true", help="Print local GPU / MAGI-2 backend readiness JSON")
    parser.add_argument("--presets", action="store_true", help="Print pre-choice cinematic prompts JSON")
    parser.add_argument("--project-dir", help="Target project directory")
    parser.add_argument("--prompt", help="Raw or director-style prompt")
    parser.add_argument("--settings-json", help="Path to JSON file with MAGI-2 workspace settings")
    parser.add_argument("--image", help="Optional first-frame still path for I2V")
    args = parser.parse_args()

    if args.status:
        print(json.dumps(detect_environment(), indent=2))
        return
    if args.presets:
        print(json.dumps(CINEMATIC_PROMPT_PRESETS, indent=2))
        return
    if not args.project_dir or not args.prompt:
        parser.error("--project-dir and --prompt are required unless using --status or --presets")

    settings = json.loads(Path(args.settings_json).read_text(encoding="utf-8")) if args.settings_json else {}
    img = Path(args.image) if args.image else None
    res = run_magi2_inference(Path(args.project_dir), args.prompt, settings, img)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
