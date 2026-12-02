---
name: youtube-illustrated-3d-video
description: >-
  Turn any YouTube video or livestream URL into a ~1-minute Illustrated 3D cinematic
  animation with faithful message distillation, prominent speaker attribution, custom
  phonetic name pronunciation, deep neural narration, original cinematic score,
  word-synced captions, visual QA, and optional one-command GitHub Pages + Release sharing.
  Use when the user asks to turn a YouTube link into an Illustrated 3D animated video,
  asks to open the YouTube animation intake text box, or pastes a YouTube URL to create
  a short cinematic animated summary keeping focus on the speaker and actual message.
---

# YouTube -> Illustrated 3D Cinematic Animation Skill

Transforms any YouTube video or livestream into a broadcast-ready `~60-70s` **Illustrated 3D** cinematic animation (`1920x1080` `16:9` or `1080x1920` `9:16`, `30 fps`, H.264 + AAC 48 kHz mastered to `-14 LUFS`), faithfully anchored to the actual spoken message and clearly crediting the speaker throughout.

Skill root: `C:\Users\admin\.gemini\config\skills\youtube-illustrated-3d-video`

## Step 0: Interactive Text-Box Intake & Open-Source Web Studio

Whenever the user triggers this skill **without yet providing a YouTube URL** (or asks for the YouTube input box / UI / download gallery):

1. **Inline Antigravity Text-Box Widget (instant, zero setup):**
   - Copy [resources/intake_widget.html](./resources/intake_widget.html) into the active conversation's artifact directory as `youtube_animation_intake.html` using `write_file` with `ArtifactMetadata: { UserFacing: true, RequestFeedback: false, Summary: "Interactive YouTube-to-Illustrated-3D animation intake form" }`.
   - Embed it inline in your response using `<agent-embed src="file:///<artifact_dir>/youtube_animation_intake.html"></agent-embed>` so the user immediately gets a live text-box form to paste a YouTube link, optional speaker pronunciation (e.g. `Rawchaa -> Rah-kah`), narrator voice preset, aspect ratio, and GitHub publish toggle.
2. **Standalone Open-Source MAGI-2 & Illustrated 3D Web Studio (Sand.ai-aligned UI + pre-choice cinematic prompts + one-click MP4 downloads):**
   - Incorporates [scripts/magi2_inference.py](./scripts/magi2_inference.py) (`sand-ai/MAGI-2-preview` — 114B MagiMoE / 6B active, T2V & I2V, 10s @ 25fps, `configs/magi2_refiner.json` 1080p 2-stage or `configs/magi2_preview.json` 512p, `stable-audio-open-1.0` synchronized audio, `MAGI2_*_OFFLOAD_MODE` VRAM controls, local `torchrun` cluster runner, remote HTTP/HF endpoint runner, and downloadable `magi2_samples.json` + `run_magi2.sh` bundles).
   - Includes **8 pre-choice cinematic director prompts** and **Sand.ai MAGI-2 pre-video workspace settings**.
   - Launch locally (on Windows, start with `BypassSandbox: true` and `IsDaemon: true` so the user's browser can reach `127.0.0.1:8787`):
     ```powershell
     python C:\Users\admin\.gemini\config\skills\youtube-illustrated-3d-video\studio\server.py 8787
     ```
3. Wait for the user to submit their YouTube URL / prompt block before fetching or rendering.

If the user **already provided a YouTube URL** in their message, skip the intake form and proceed directly to Step 1 (using defaults for any unspecified options: `Illustrated 3D`, `16:9`, `older_baritone` narrator, captions on, faithful speaker attribution).

## Step 1: Extract Metadata & Full Transcript

Create a clean project directory under `C:\Users\admin\.gemini\antigravity\scratch\<slug>` (with `assets/`, `audio/`, `renders/`, `work/`).

Run [scripts/fetch_youtube.py](./scripts/fetch_youtube.py):
```powershell
python C:\Users\admin\.gemini\config\skills\youtube-illustrated-3d-video\scripts\fetch_youtube.py "<YOUTUBE_URL>" --out "<PROJECT_DIR>\work"
```
> **Windows sandbox note:** Try sandboxed first; if YouTube network access is blocked, re-run this single fetch command with `BypassSandbox: true`.

Inspect `<PROJECT_DIR>\work\video_meta.json`, `summary_brief.txt`, and key sections of `transcript.txt` to verify:
- **Exact speaker name(s) & organization/channel** (never guess from channel disclaimers alone—verify in transcript!).
- **Actual core message, key quotes, chapters, and scriptures/citations** so every scene stays strictly on the real message.

## Step 2: Author `project.json` (7-Act ~60–69s Storyboard)

Write `<PROJECT_DIR>\project.json` following [references/project_schema.md](./references/project_schema.md):
- **Word budget:** `145–170` total spoken words across `6–7` scenes (`~20–26` words per scene) for a `60–70s` runtime.
- **Speaker attribution:** Credit the speaker naturally in opening & closing narration (and mid-teaching where natural), on the opening hero title card, via the top-right speaker bug across middle scenes, and on the closing attribution end-card.
- **Phonetic pronunciation:** If the user specifies how to pronounce a name (e.g., `Elder Ra-Cka`), put the phonetic spelling (`Elder Rah-kah`) in each scene's `tts` field and add `"Rah-kah": "Rawchaa"` to `caption_fixes` so audio pronounces cleanly while captions and cards show the official spelling.

## Step 3: Generate Cohesive Illustrated 3D Scene Artworks

Launch the `image-generator` subagent in parallel for each scene (`scene_01` .. `scene_0N`) using the unified **Illustrated 3D Style Bible** in [references/project_schema.md](./references/project_schema.md):
- Sculptural 3D Pixar/DreamWorks depth + Arcane/Spider-Verse painterly gouache brushstrokes + volumetric god-rays.
- Consistent color palette across all scenes, calm darker bottom 15% margin for captions, and **strictly NO baked-in text, letters, logos, or watermarks**.
- Copy generated images to `<PROJECT_DIR>\assets\scene_01.jpg` .. `scene_0N.jpg` and visually inspect a contact sheet before rendering.

## Step 4: Narrate, Audition Pronunciation, & Master Score

Run [scripts/narrate_and_mix.py](./scripts/narrate_and_mix.py):
```powershell
# 1. Synthesize neural narration + word timestamps (requires network for edge-tts)
python C:\Users\admin\.gemini\config\skills\youtube-illustrated-3d-video\scripts\narrate_and_mix.py "<PROJECT_DIR>" --tts-only

# 2. (Recommended when custom pronunciations are used) Listen to audio/s01.mp3 & audio/s07.mp3 via read_file to verify voice tone and pronunciation!

# 3. Synthesize mood-matched cinematic score & master final mix (-14 LUFS) locally (runs in sandbox)
python C:\Users\admin\.gemini\config\skills\youtube-illustrated-3d-video\scripts\narrate_and_mix.py "<PROJECT_DIR>" --mix-only
```

## Step 5: Pre-Flight Visual QA & Final 1080p Render

Run [scripts/render_illustrated_3d.py](./scripts/render_illustrated_3d.py):
```powershell
# Fast 14-frame pre-flight QA sheet (~8s)
python C:\Users\admin\.gemini\config\skills\youtube-illustrated-3d-video\scripts\render_illustrated_3d.py "<PROJECT_DIR>" preview
```
Visually inspect `<PROJECT_DIR>\work\preview_contact.jpg` (and key full-res frames) with `read_file` to verify zero text overflow, clean margins above captions, clear speaker attribution, and zero art overlap.

Then render the final parallel 1080p 30 fps MP4 and run automated QA:
```powershell
python C:\Users\admin\.gemini\config\skills\youtube-illustrated-3d-video\scripts\render_illustrated_3d.py "<PROJECT_DIR>" final
python C:\Users\admin\.gemini\config\skills\youtube-illustrated-3d-video\scripts\qa_verify.py "<PROJECT_DIR>"
```

Verify QA passes: exact dimensions (`1920x1080` or `1080x1920`), `30 fps`, A/V sync `< 0.25s`, loudness `-15 to -13 LUFS`, true peak `<= -1.0 dBFS`, and `0` black segments `> 0.5s`.

## Step 6: Optional GitHub Publish (Shareable Watch Page + Release CDN)

When requested (or enabled in intake):
```powershell
# 1. Prepare index.html, README.md, .gitignore, and local git commit (runs in sandbox)
python C:\Users\admin\.gemini\config\skills\youtube-illustrated-3d-video\scripts\publish_github.py "<PROJECT_DIR>" --prepare

# 2. Push to GitHub, enable GitHub Pages, and create Release with MP4 CDN asset (needs network / BypassSandbox: true)
python C:\Users\admin\.gemini\config\skills\youtube-illustrated-3d-video\scripts\publish_github.py "<PROJECT_DIR>" --push
```

Deliver the final local MP4 link, QA summary, and (if published) the live GitHub Pages watch link + Release CDN download URL.
