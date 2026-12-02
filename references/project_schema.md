# `project.json` Schema & Illustrated 3D Style Bible

## `project.json` Structure

Save at `<PROJECT_DIR>/project.json`:

```json
{
  "slug": "protect-the-temple-animation",
  "title": "Protect the Temple",
  "subtitle": "Mind, Body & Spirit",
  "kicker": "SABBATH TEACHING · FEAST OF DEDICATION",
  "speaker": "Elder Rawchaa",
  "organization": "Gathering of Christ Church (GOCC)",
  "speaker_bug": "ELDER RAWCHAA  ·  GATHERING OF CHRIST CHURCH",
  "subcredit": "Scripture Reading: Elder Lawya · Sabbath Teaching (Nov 28, 2026)",
  "youtube_url": "https://www.youtube.com/watch?v=RnvFXwgYNHk",
  "key_citations": ["1 Corinthians 3:16", "Hosea 4:6", "James 5:16", "Hebrews 10:24"],
  "aspect": "16:9",
  "captions": true,
  "crf": 20,
  "workers": 4,
  "output_name": "protect-the-temple-v1.mp4",
  "voice_preset": "older_baritone",
  "music_volume": 0.22,
  "caption_fixes": {
    "Rah-kah": "Rawchaa",
    "Rah-kah,": "Rawchaa,",
    "Rah-kah.": "Rawchaa."
  },
  "scenes": [
    {
      "id": "s01",
      "image": "scene_01.jpg",
      "mood": "opening",
      "tts": "In his Sabbath teaching for the Feast of Dedication, Elder Rah-kah of Gathering of Christ Church delivers an urgent charge.",
      "kicker": "SABBATH TEACHING · FEAST OF DEDICATION",
      "heading": "PROTECT THE TEMPLE",
      "sub": "Mind, Body & Spirit",
      "credit": "Delivered by Elder Rawchaa · Gathering of Christ Church (GOCC)"
    }
  ]
}
```

### Field Reference

- `voice_preset`:
  - `older_baritone` *(default)* — `en-US-ChristopherNeural` (`rate=+8%`, `pitch=-11Hz`) + warm low-end baritone vocal EQ & gentle cinema compression. Deep, seasoned, compelling storytelling voice.
  - `warm_narrator` — `en-US-AndrewNeural` (`rate=-4%`, `pitch=-2Hz`). Clean modern documentary voice.
  - `passionate` — `en-US-GuyNeural` (`rate=-4%`, `pitch=-8Hz`). Expressive, energetic storytelling voice.
  - `warm_female` — `en-US-AvaMultilingualNeural` (`rate=-3%`, `pitch=-1Hz`). Clear warm female narrator.
  - Optional overrides: `voice`, `voice_rate`, `voice_pitch`.
- `mood` *(per scene)*: Controls both the chord progression / harp arpeggios / sub-bass swells in `narrate_and_mix.py` and the subtle tension shake & golden aura pulse in `render_illustrated_3d.py`. Supported values: `opening`, `awe`, `tension`, `warning`, `lift`, `warmth`, `triumph`.
- `caption_fixes`: Maps phonetic TTS tokens (e.g., `"Rah-kah"`) back to exact official display spelling (`"Rawchaa"`) so spoken audio and captions both stay 100% accurate and word-synced.
- `aspect`: `"16:9"` (`1920x1080`, default) or `"9:16"` (`1080x1920` for Shorts/Reels/TikTok).
- `crf`: H.264 quality factor (`20` keeps ~65s 1080p right around ~45–52 MB for fast GitHub sharing while maintaining sharp painterly 3D detail).

---

## Illustrated 3D Style Bible (for `image-generator` Prompts)

Include this shared art-direction anchor in **every** scene prompt (varying only the scene subject & emotional lighting) so all 6–7 scenes look like stills from the same animated feature film:

> Stylized Illustrated 3D animated film still (blending sculptural Pixar/DreamWorks 3D volumetric depth with hand-painted Arcane/Spider-Verse gouache brushstroke textures and painterly rim lighting). Cohesive color palette of deep midnight indigo (`#0E172A`), warm burnished antique gold (`#E8B654`), amber candlelight, and warm ivory highlights. Dramatic volumetric god-rays, rich atmospheric depth of field, calm darker shaded space in the bottom 15% of the frame for captions. STRICTLY NO text, NO readable letters, NO words, NO logos, NO watermarks anywhere in the image.

Adapt the aspect ratio note (`16:9 widescreen` vs `9:16 vertical portrait`) to match `project.json`.

---

## Windows Environment & Sandbox Notes

- **Required local tools:** `python` (with `edge-tts` and `Pillow`), `ffmpeg`, `ffprobe`, `git`, and `gh` (`PATH` or `C:\Users\admin\.gemini\antigravity\scratch\gh-cli\bin\gh.exe`).
- **Network calls (`BypassSandbox: true` only when sandbox blocks):**
  1. `fetch_youtube.py` (connects to `youtube.com`)
  2. `narrate_and_mix.py --tts-only` (connects to `speech.platform.bing.com`)
  3. `publish_github.py --push` (connects to `github.com` / reads `gh` keyring)
- **Fully sandboxed (offline) steps:** `narrate_and_mix.py --mix-only`, `render_illustrated_3d.py preview`, `render_illustrated_3d.py final`, `qa_verify.py`, and `publish_github.py --prepare`.
