import http.server
import json
import mimetypes
import os
import re
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
STUDIO_DIR = Path(__file__).resolve().parent
PROJECTS_ROOT = Path(os.environ.get("YT3D_PROJECTS_DIR", r"C:\Users\admin\.gemini\antigravity\scratch"))

sys.path.insert(0, str(SCRIPTS_DIR))
import magi2_inference as magi2  # noqa: E402

JOBS = {}
JOBS_LOCK = threading.Lock()


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return s[:48] or f"magi2-video-{uuid.uuid4().hex[:6]}"


def safe_resolve(base: Path, *parts: str) -> Path:
    target = (base.joinpath(*parts)).resolve()
    base_res = base.resolve()
    if base_res != target and base_res not in target.parents:
        raise ValueError("Invalid path traversal")
    return target


def list_library_videos():
    """Discover all rendered MP4 videos across projects in PROJECTS_ROOT."""
    items = []
    if not PROJECTS_ROOT.exists():
        return items
    for proj in sorted(PROJECTS_ROOT.iterdir()):
        if not proj.is_dir():
            continue
        renders_dir = proj / "renders"
        if not renders_dir.is_dir():
            continue
        meta = {}
        pj = proj / "project.json"
        if pj.exists():
            try:
                meta = json.loads(pj.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        poster_rel = None
        for cand in ("assets/scene_01.jpg", "assets/scene_01.png", "work/preview_key_0.jpg"):
            if (proj / cand).exists():
                poster_rel = f"/api/asset/{urllib.parse.quote(proj.name)}/{cand}"
                break
        for mp4 in sorted(renders_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
            st = mp4.stat()
            items.append(
                {
                    "project": proj.name,
                    "filename": mp4.name,
                    "title": meta.get("title") or proj.name.replace("-", " ").title(),
                    "subtitle": meta.get("subtitle", ""),
                    "speaker": meta.get("speaker", ""),
                    "organization": meta.get("organization", ""),
                    "youtube_url": meta.get("youtube_url", ""),
                    "aspect": meta.get("aspect", "16:9"),
                    "model": meta.get("magi2_settings", {}).get("model", "Illustrated 3D / MAGI-2"),
                    "size_mb": round(st.st_size / (1024 * 1024), 2),
                    "updated_at": int(st.st_mtime),
                    "poster_url": poster_rel,
                    "stream_url": f"/api/video/{urllib.parse.quote(proj.name)}/{urllib.parse.quote(mp4.name)}",
                    "download_url": f"/api/download/{urllib.parse.quote(proj.name)}/{urllib.parse.quote(mp4.name)}",
                    "has_project_json": pj.exists(),
                }
            )
    items.sort(key=lambda x: x["updated_at"], reverse=True)
    return items


def build_starter_scenes_from_meta(meta: dict, speaker: str, org: str, pronounce: str, aspect: str, voice_preset: str, captions: bool, notes: str, magi2_settings: dict):
    title = meta.get("title", "Untitled Teaching").split("|")[0].strip()
    channel = org or meta.get("author", "")
    spk = speaker or channel or "Featured Speaker"
    tts_spk = pronounce.strip() if pronounce.strip() else spk

    desc = meta.get("shortDescription", "")
    chap_lines = []
    for ln in desc.splitlines():
        m = re.match(r"^\s*\d{1,2}:\d{2}(?::\d{2})?\s+(.+)$", ln.strip())
        if m:
            chap_lines.append(m.group(1).strip())

    mids = chap_lines[1:6] if len(chap_lines) >= 6 else chap_lines[:5]
    while len(mids) < 5:
        mids.append(f"Core Insight {len(mids) + 1}")

    moods = ["awe", "tension", "warning", "lift", "warmth"]
    scenes = [
        {
            "id": "s01",
            "image": "scene_01.jpg",
            "mood": "opening",
            "tts": f"In {title}, {tts_spk} delivers an important message worth hearing closely.",
            "kicker": "FEATURED MESSAGE",
            "heading": title.upper()[:42],
            "sub": channel or "Illustrated 3D Feature",
            "credit": f"Delivered by {spk}" + (f" · {channel}" if channel and channel != spk else ""),
        }
    ]
    for idx, beat in enumerate(mids):
        scenes.append(
            {
                "id": f"s0{idx + 2}",
                "image": f"scene_0{idx + 2}.jpg",
                "mood": moods[idx],
                "tts": f"{beat}. Stay grounded in the core truth of this teaching.",
                "kicker": f"PART {idx + 1}",
                "heading": beat.upper()[:44],
                "sub": notes[:64] if idx == 0 and notes else f"From {title}",
                "credit": "",
            }
        )
    scenes.append(
        {
            "id": "s07",
            "image": "scene_07.jpg",
            "mood": "triumph",
            "tts": f"Carry this message forward. {title}, delivered by {tts_spk}.",
            "kicker": title.upper()[:42],
            "heading": "REMEMBER THE MESSAGE",
            "sub": f"Delivered by {spk}",
            "credit": f"Message by {spk}" + (f" · {channel}" if channel and channel != spk else ""),
            "subcredit": meta.get("publishDate", "")[:10],
        }
    )

    caption_fixes = {}
    if pronounce.strip() and spk and pronounce.strip() != spk:
        for p_tok, d_tok in zip(pronounce.strip().split(), spk.split()):
            if p_tok != d_tok:
                caption_fixes[p_tok] = d_tok
                caption_fixes[p_tok + ","] = d_tok + ","
                caption_fixes[p_tok + "."] = d_tok + "."

    slug = slugify(title)
    return {
        "slug": slug,
        "title": title,
        "subtitle": "Illustrated 3D · MAGI-2 Preview Workspace",
        "kicker": "ILLUSTRATED 3D FEATURE",
        "speaker": spk,
        "organization": channel,
        "speaker_bug": f"{spk.upper()}  ·  {channel.upper()}" if channel and channel != spk else spk.upper(),
        "subcredit": meta.get("publishDate", "")[:10],
        "youtube_url": meta.get("url", ""),
        "key_citations": [],
        "aspect": aspect,
        "captions": captions,
        "crf": 20,
        "workers": 4,
        "output_name": f"{slug}-v1.mp4",
        "voice_preset": voice_preset,
        "music_volume": 0.22,
        "caption_fixes": caption_fixes,
        "notes": notes,
        "magi2_settings": magi2_settings,
        "scenes": scenes,
    }


def append_log(job_id: str, line: str):
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id]["logs"].append(line)


def set_job(job_id: str, **kwargs):
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(kwargs)


def run_step(job_id: str, cmd: list):
    append_log(job_id, f"$ {' '.join(cmd)}")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    for ln in proc.stdout:
        append_log(job_id, ln.rstrip())
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"Step exited with code {ret}: {cmd[0]}")


def job_worker(job_id: str, action: str, payload: dict):
    try:
        if action == "magi2_generate":
            prompt = (payload.get("prompt") or "").strip()
            if not prompt:
                raise ValueError("Prompt is required for MAGI-2 generation.")
            settings = payload.get("magi2_settings") or {}
            title = payload.get("title") or payload.get("preset_name") or "magi2-clip"
            slug = f"{slugify(title)}-{uuid.uuid4().hex[:4]}"
            pdir = PROJECTS_ROOT / slug
            for sub in ("assets", "audio", "renders", "work"):
                (pdir / sub).mkdir(parents=True, exist_ok=True)

            set_job(job_id, status="running", stage="Preparing sand-ai/MAGI-2-preview inference manifest...", project=slug)
            append_log(job_id, f"Model: {magi2.MODEL_ID} ({magi2.HF_MODEL_URL})")
            append_log(job_id, f"Backend: {settings.get('backend', 'auto')} | Tier: {settings.get('tier', '1080p_refiner')} | Aspect: {settings.get('aspect', '16:9')}")

            img_path = None
            if payload.get("first_frame_path"):
                cand = Path(payload["first_frame_path"])
                if cand.exists():
                    img_path = cand

            result = magi2.run_magi2_inference(pdir, prompt, settings, img_path)
            manifest = result["manifest"]
            append_log(job_id, f"Wrote structured caption: {manifest['prompt_file']}")
            append_log(job_id, f"Wrote batch samples: {manifest['samples_file']}")
            append_log(job_id, f"Wrote cluster script: {manifest['run_script']}")

            # Save project.json so library tracks metadata
            (pdir / "project.json").write_text(
                json.dumps(
                    {
                        "slug": slug,
                        "title": title,
                        "subtitle": f"MAGI-2 Preview ({settings.get('tier', '1080p_refiner')})",
                        "speaker": payload.get("speaker", ""),
                        "aspect": settings.get("aspect", "16:9"),
                        "magi2_settings": settings,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

            out_mp4 = result.get("output_mp4")
            if out_mp4 and Path(out_mp4).exists():
                mp4_name = Path(out_mp4).name
                append_log(job_id, f"MAGI-2 rendered MP4 -> {out_mp4}")
                set_job(
                    job_id,
                    status="done",
                    stage="MAGI-2 video rendered — ready to watch & download!",
                    project=slug,
                    download_url=f"/api/download/{urllib.parse.quote(slug)}/{urllib.parse.quote(mp4_name)}",
                    stream_url=f"/api/video/{urllib.parse.quote(slug)}/{urllib.parse.quote(mp4_name)}",
                    manifest=manifest,
                )
            else:
                append_log(job_id, result.get("note", "MAGI-2 bundle exported."))
                set_job(
                    job_id,
                    status="done",
                    stage="MAGI-2 Preview bundle exported (ready for GPU cluster or remote endpoint)!",
                    project=slug,
                    project_dir=str(pdir),
                    manifest=manifest,
                    bundle_downloads={
                        "samples": f"/api/asset/{urllib.parse.quote(slug)}/work/magi2_samples.json",
                        "run_sh": f"/api/asset/{urllib.parse.quote(slug)}/work/run_magi2.sh",
                        "manifest": f"/api/asset/{urllib.parse.quote(slug)}/work/magi2_manifest.json",
                    },
                )
            return

        if action == "render_existing":
            pdir = safe_resolve(PROJECTS_ROOT, payload["project"])
            set_job(job_id, status="running", stage="Narrating & mastering score...", project=pdir.name)
            run_step(job_id, [sys.executable, "-B", str(SCRIPTS_DIR / "narrate_and_mix.py"), str(pdir)])
            set_job(job_id, stage="Rendering 1080p Illustrated 3D MP4...")
            run_step(job_id, [sys.executable, "-B", str(SCRIPTS_DIR / "render_illustrated_3d.py"), str(pdir), "final"])
            set_job(job_id, stage="Running QA verification...")
            run_step(job_id, [sys.executable, "-B", str(SCRIPTS_DIR / "qa_verify.py"), str(pdir)])
            cfg = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
            out_name = cfg.get("output_name") or f"{cfg.get('slug', pdir.name)}-v1.mp4"
            set_job(
                job_id,
                status="done",
                stage="Complete — ready to watch & download!",
                download_url=f"/api/download/{urllib.parse.quote(pdir.name)}/{urllib.parse.quote(out_name)}",
                stream_url=f"/api/video/{urllib.parse.quote(pdir.name)}/{urllib.parse.quote(out_name)}",
            )
            return

        # YouTube -> 3D Video (full end-to-end automated pipeline OR stage-only)
        url = payload["youtube_url"].strip()
        speaker = payload.get("speaker", "").strip()
        pronounce = payload.get("pronounce", "").strip()
        org = payload.get("organization", "").strip()
        voice = payload.get("voice_preset", "older_baritone")
        aspect = payload.get("aspect", "16:9")
        captions = bool(payload.get("captions", True))
        notes = payload.get("notes", "").strip()
        magi2_settings = payload.get("magi2_settings") or {}
        cinematic_prompt = (payload.get("prompt") or "").strip()
        auto_render = bool(payload.get("auto_render", action == "youtube_generate_3d"))

        tmp_slug = f"yt-{uuid.uuid4().hex[:6]}"
        tmp_dir = PROJECTS_ROOT / tmp_slug
        work_dir = tmp_dir / "work"
        work_dir.mkdir(parents=True, exist_ok=True)

        set_job(job_id, status="running", stage="1/5 Fetching YouTube metadata & transcript...")
        run_step(job_id, [sys.executable, "-B", str(SCRIPTS_DIR / "fetch_youtube.py"), url, "--out", str(work_dir)])

        meta = json.loads((work_dir / "video_meta.json").read_text(encoding="utf-8"))
        cfg = build_starter_scenes_from_meta(meta, speaker, org, pronounce, aspect, voice, captions, notes, magi2_settings)
        final_slug = cfg["slug"]
        final_dir = PROJECTS_ROOT / final_slug
        if final_dir.exists() and final_dir != tmp_dir:
            final_slug = f"{final_slug}-{uuid.uuid4().hex[:4]}"
            cfg["slug"] = final_slug
            cfg["output_name"] = f"{final_slug}-v1.mp4"
            final_dir = PROJECTS_ROOT / final_slug

        tmp_dir.rename(final_dir)
        for sub in ("assets", "audio", "renders", "work"):
            (final_dir / sub).mkdir(parents=True, exist_ok=True)
        (final_dir / "project.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        manifest = magi2.export_magi2_bundle(
            final_dir / "work",
            cinematic_prompt or f"Illustrated 3D cinematic adaptation of {cfg['title']} by {cfg['speaker']}.",
            magi2_settings,
        )
        append_log(job_id, f"Created project folder: {final_dir}")
        append_log(job_id, f"Exported MAGI-2 workspace bundle: {manifest['run_script']}")

        if auto_render:
            set_job(job_id, stage="2/5 Building Illustrated 3D scene visuals...", project=final_slug)
            run_step(job_id, [sys.executable, "-B", str(SCRIPTS_DIR / "generate_3d_scenes.py"), str(final_dir)])

            set_job(job_id, stage="3/5 Synthesizing voiceover, word captions & cinematic score...")
            run_step(job_id, [sys.executable, "-B", str(SCRIPTS_DIR / "narrate_and_mix.py"), str(final_dir)])

            set_job(job_id, stage="4/5 Rendering 1080p 30fps Illustrated 3D MP4...")
            run_step(job_id, [sys.executable, "-B", str(SCRIPTS_DIR / "render_illustrated_3d.py"), str(final_dir), "final"])

            set_job(job_id, stage="5/5 Running automated audio/video QA...")
            run_step(job_id, [sys.executable, "-B", str(SCRIPTS_DIR / "qa_verify.py"), str(final_dir)])

            out_name = cfg["output_name"]
            set_job(
                job_id,
                status="done",
                stage="3D Video generated from YouTube link — ready to watch & download!",
                project=final_slug,
                project_dir=str(final_dir),
                download_url=f"/api/download/{urllib.parse.quote(final_slug)}/{urllib.parse.quote(out_name)}",
                stream_url=f"/api/video/{urllib.parse.quote(final_slug)}/{urllib.parse.quote(out_name)}",
                manifest=manifest,
            )
            return

        prompt_lines = [
            "Run the youtube-illustrated-3d-video skill to finish this prepared MAGI-2 workspace project:",
            f"- Project Folder: {final_dir}",
            f"- YouTube URL: {url}",
            f"- Video Engine: sand-ai/MAGI-2-preview ({magi2_settings.get('tier', '1080p_refiner')}, {aspect})",
            f"- Voice Preset: {voice}",
            f"- Captions: {'on' if captions else 'off'}",
        ]
        if speaker:
            prompt_lines.append(f"- Speaker Credit: {speaker}")
        if pronounce:
            prompt_lines.append(f"- Pronounce Speaker Name As: {pronounce}")
        if cinematic_prompt:
            prompt_lines.append(f"- Cinematic Prompt Direction: {cinematic_prompt[:240]}")
        if notes:
            prompt_lines.append(f"- Focus Notes: {notes}")

        set_job(
            job_id,
            status="done",
            stage="YouTube transcript & MAGI-2 workspace staged!",
            project=final_slug,
            project_dir=str(final_dir),
            agent_prompt="\n".join(prompt_lines),
            manifest=manifest,
        )
    except Exception as e:
        append_log(job_id, f"ERROR: {e}")
        set_job(job_id, status="error", stage=str(e))


class StudioHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, obj, code=200):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def serve_file_with_range(self, file_path: Path, as_attachment: bool = False):
        if not file_path.exists() or not file_path.is_file():
            self.send_error(404, "File not found")
            return
        size = file_path.stat().st_size
        ctype, _ = mimetypes.guess_type(str(file_path))
        ctype = ctype or "application/octet-stream"

        range_hdr = self.headers.get("Range")
        if range_hdr and not as_attachment:
            m = re.match(r"bytes=(\d+)-(\d*)", range_hdr)
            if m:
                start = int(m.group(1))
                end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
                length = end - start + 1
                self.send_response(206)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(length))
                self.end_headers()
                with open(file_path, "rb") as f:
                    f.seek(start)
                    rem = length
                    while rem > 0:
                        chunk = f.read(min(65536, rem))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        rem -= len(chunk)
                return

        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(size))
        if as_attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{file_path.name}"')
        self.end_headers()
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            self.serve_file_with_range(STUDIO_DIR / "index.html")
            return
        if path == "/api/health":
            self.send_json({"ok": True, "projects_root": str(PROJECTS_ROOT), "magi2_model": magi2.MODEL_ID})
            return
        if path == "/api/magi2/status":
            self.send_json(magi2.detect_environment())
            return
        if path == "/api/magi2/presets":
            self.send_json({"model": magi2.MODEL_ID, "presets": magi2.CINEMATIC_PROMPT_PRESETS})
            return
        if path == "/api/library":
            self.send_json({"videos": list_library_videos(), "projects_root": str(PROJECTS_ROOT)})
            return
        if path.startswith("/api/jobs/"):
            jid = path.split("/api/jobs/", 1)[1]
            with JOBS_LOCK:
                job = JOBS.get(jid)
            self.send_json(job if job else {"error": "Job not found"}, 200 if job else 404)
            return
        if path.startswith("/api/video/") or path.startswith("/api/download/"):
            is_dl = path.startswith("/api/download/")
            rest = path.split("/api/download/" if is_dl else "/api/video/", 1)[1]
            parts = [urllib.parse.unquote(p) for p in rest.split("/") if p]
            if len(parts) != 2:
                self.send_error(400)
                return
            try:
                fp = safe_resolve(PROJECTS_ROOT, parts[0], "renders", parts[1])
                self.serve_file_with_range(fp, as_attachment=is_dl)
            except ValueError:
                self.send_error(403)
            return
        if path.startswith("/api/asset/"):
            rest = path.split("/api/asset/", 1)[1]
            parts = [urllib.parse.unquote(p) for p in rest.split("/") if p]
            if len(parts) < 2:
                self.send_error(400)
                return
            try:
                fp = safe_resolve(PROJECTS_ROOT, *parts)
                self.serve_file_with_range(fp, as_attachment=fp.suffix in (".sh", ".json"))
            except ValueError:
                self.send_error(403)
            return
        self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8", errors="replace") if length else "{}"
        try:
            payload = json.loads(body)
        except Exception:
            self.send_json({"error": "Invalid JSON"}, 400)
            return

        action_map = {
            "/api/intake": "youtube_intake",
            "/api/youtube/generate": "youtube_generate_3d",
            "/api/render": "render_existing",
            "/api/magi2/generate": "magi2_generate",
        }
        action = action_map.get(parsed.path)
        if not action:
            self.send_json({"error": "Unknown endpoint"}, 404)
            return

        jid = uuid.uuid4().hex[:10]
        with JOBS_LOCK:
            JOBS[jid] = {"id": jid, "action": action, "status": "queued", "stage": "Starting...", "logs": [], "created_at": int(time.time())}
        threading.Thread(target=job_worker, args=(jid, action, payload), daemon=True).start()
        self.send_json({"job_id": jid}, 202)


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
    server = ThreadingHTTPServer(("127.0.0.1", port), StudioHandler)
    print(f"MAGI-2 Preview + Illustrated 3D Studio running at http://127.0.0.1:{port}", flush=True)
    print(f"Model Backend: {magi2.MODEL_ID} | Library: {PROJECTS_ROOT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
