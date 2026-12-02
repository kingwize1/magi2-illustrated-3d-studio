import argparse
import array
import asyncio
import json
import math
import subprocess
import wave
from pathlib import Path

import edge_tts

SR = 48000

VOICE_PRESETS = {
    "older_baritone": {
        "voice": "en-US-ChristopherNeural",
        "rate": "+8%",
        "pitch": "-11Hz",
        "eq": (
            "highpass=f=65,equalizer=f=115:t=q:w=1.1:g=2.6,"
            "equalizer=f=220:t=q:w=1.2:g=1.4,equalizer=f=2700:t=q:w=1.3:g=1.6,"
            "acompressor=threshold=-18dB:ratio=2.4:attack=12:release=140:makeup=1.5"
        ),
    },
    "warm_narrator": {
        "voice": "en-US-AndrewNeural",
        "rate": "-4%",
        "pitch": "-2Hz",
        "eq": "highpass=f=75,equalizer=f=2800:t=q:w=1.4:g=1.8",
    },
    "passionate": {
        "voice": "en-US-GuyNeural",
        "rate": "-4%",
        "pitch": "-8Hz",
        "eq": (
            "highpass=f=70,equalizer=f=130:t=q:w=1.2:g=2.0,"
            "equalizer=f=2600:t=q:w=1.3:g=1.6,"
            "acompressor=threshold=-18dB:ratio=2.2:attack=12:release=140:makeup=1.3"
        ),
    },
    "warm_female": {
        "voice": "en-US-AvaMultilingualNeural",
        "rate": "-3%",
        "pitch": "-1Hz",
        "eq": "highpass=f=85,equalizer=f=3000:t=q:w=1.4:g=1.5",
    },
}

MOOD_CHORDS = {
    "opening": [38, 50, 57, 62, 65, 69],  # Dm9 warm reverent
    "awe":     [34, 46, 53, 57, 62, 65],  # Bbmaj7 expansive
    "tension": [31, 43, 50, 55, 58, 62],  # Gm9 warfare/drama
    "warning": [33, 45, 52, 55, 60, 64],  # Am7 vigilance
    "lift":    [41, 53, 57, 60, 64, 69],  # Fmaj9 uplifting turn
    "warmth":  [43, 55, 59, 62, 67, 71],  # Gmaj9 fellowship/healing
    "triumph": [38, 50, 57, 62, 66, 69],  # Dmaj9 radiant resolution
}


def note_freq(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def smoothstep(a: float, b: float, x: float) -> float:
    if x <= a:
        return 0.0
    if x >= b:
        return 1.0
    t = (x - a) / (b - a)
    return t * t * (3.0 - 2.0 * t)


def ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def resolve_voice_cfg(cfg: dict) -> dict:
    preset_name = cfg.get("voice_preset", "older_baritone")
    base = dict(VOICE_PRESETS.get(preset_name, VOICE_PRESETS["older_baritone"]))
    if cfg.get("voice"):
        base["voice"] = cfg["voice"]
    if cfg.get("voice_rate"):
        base["rate"] = cfg["voice_rate"]
    if cfg.get("voice_pitch"):
        base["pitch"] = cfg["voice_pitch"]
    return base


async def run_tts(project_dir: Path, cfg: dict):
    audio_dir = project_dir / "audio"
    work_dir = project_dir / "work"
    audio_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    vcfg = resolve_voice_cfg(cfg)
    caption_fixes = cfg.get("caption_fixes", {})
    lead_in = float(cfg.get("lead_in_s", 0.55))
    gap = float(cfg.get("scene_gap_s", 0.38))
    tail_out = float(cfg.get("tail_out_s", 1.65))
    aspect = cfg.get("aspect", "16:9")
    w, h = (1080, 1920) if aspect == "9:16" else (1920, 1080)

    cursor = lead_in
    timeline_scenes = []
    all_words = []
    scenes = cfg["scenes"]

    print(f"Synthesizing {len(scenes)} scenes with {vcfg['voice']} (rate={vcfg['rate']}, pitch={vcfg['pitch']})...")
    for idx, sc in enumerate(scenes):
        out_mp3 = audio_dir / f"{sc['id']}.mp3"
        comm = edge_tts.Communicate(
            sc["tts"],
            voice=vcfg["voice"],
            rate=vcfg["rate"],
            pitch=vcfg["pitch"],
            boundary="WordBoundary",
        )
        words = []
        with open(out_mp3, "wb") as f:
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    st_s = chunk["offset"] / 10_000_000.0
                    d_s = chunk["duration"] / 10_000_000.0
                    words.append({"word": chunk["text"], "start": round(st_s, 4), "end": round(st_s + d_s, 4)})
        dur = ffprobe_duration(out_mp3)
        print(f"  {sc['id']}: {dur:.2f}s, {len(words)} words")

        sc_start = round(cursor - (lead_in if idx == 0 else gap * 0.45), 4)
        speech_start = round(cursor, 4)
        speech_end = round(cursor + dur, 4)
        cursor = speech_end + gap
        sc_end = round(speech_end + (tail_out if idx == len(scenes) - 1 else gap * 0.55), 4)

        sc_words = []
        for wt in words:
            disp = caption_fixes.get(wt["word"], wt["word"])
            gw = {
                "scene": sc["id"],
                "word": disp,
                "start": round(speech_start + wt["start"], 4),
                "end": round(speech_start + wt["end"], 4),
            }
            sc_words.append(gw)
            all_words.append(gw)

        timeline_scenes.append(
            {
                **sc,
                "start": max(0.0, sc_start),
                "end": sc_end,
                "speech_start": speech_start,
                "speech_end": speech_end,
                "audio_dur": round(dur, 4),
                "words": sc_words,
            }
        )

    total_dur = round(timeline_scenes[-1]["end"], 4)
    timeline = {
        "total_duration": total_dur,
        "fps": 30,
        "width": w,
        "height": h,
        "aspect": aspect,
        "scenes": timeline_scenes,
        "words": all_words,
    }
    (work_dir / "timeline.json").write_text(json.dumps(timeline, indent=2), encoding="utf-8")
    print(f"TOTAL DURATION: {total_dur:.2f}s ({int(round(total_dur * 30))} frames @ 30fps)")
    print(f"Saved timeline -> {work_dir / 'timeline.json'}")


def synth_score(timeline: dict, out_wav: Path):
    total_dur = float(timeline["total_duration"])
    n_samples = int(math.ceil(total_dur * SR))
    scenes = timeline["scenes"]
    fallback_moods = ["opening", "awe", "tension", "warning", "lift", "warmth", "triumph"]

    chords = []
    for i, sc in enumerate(scenes):
        m = sc.get("mood") or fallback_moods[min(i, len(fallback_moods) - 1)]
        chords.append(MOOD_CHORDS.get(m, MOOD_CHORDS["opening"]))

    bell_events = []
    rumble_windows = []
    for i, sc in enumerate(scenes):
        st = sc["start"]
        mood = sc.get("mood") or fallback_moods[min(i, len(fallback_moods) - 1)]
        ch = chords[i]
        bell_events.append((st + 0.15, note_freq(ch[4] + 12), 0.15, 2.8))
        bell_events.append((st + 0.65, note_freq(ch[5] + 12), 0.10, 2.4))
        if mood in ("lift", "warmth", "triumph"):
            bell_events.append((st + 2.2, note_freq(ch[3] + 12), 0.09, 2.5))
            bell_events.append((st + 4.4, note_freq(ch[5] + 12), 0.10, 3.0))
        if mood in ("awe", "tension", "warning"):
            rumble_windows.append((sc["speech_start"] + 0.4, sc["speech_end"], 0.18))
        if i == len(scenes) - 1:
            bell_events.append((sc["speech_end"] + 0.10, note_freq(74), 0.16, 3.2))
            bell_events.append((sc["speech_end"] + 0.45, note_freq(78), 0.15, 3.2))
            bell_events.append((sc["speech_end"] + 0.80, note_freq(81), 0.18, 3.5))

    whooshes = [sc["start"] for sc in scenes[1:]]
    chord_freqs = [[note_freq(m) for m in ch] for ch in chords]

    left = array.array("h", [0] * n_samples)
    right = array.array("h", [0] * n_samples)
    BLOCK = 240
    rng_state = 123456789

    for b0 in range(0, n_samples, BLOCK):
        b1 = min(n_samples, b0 + BLOCK)
        t_mid = (b0 + b1) * 0.5 / SR

        weights = []
        for i, sc in enumerate(scenes):
            st, en = sc["start"], sc["end"]
            w_in = 1.0 if i == 0 else smoothstep(st - 0.7, st + 0.7, t_mid)
            w_out = 1.0 if i == len(scenes) - 1 else (1.0 - smoothstep(en - 0.7, en + 0.7, t_mid))
            w = w_in * w_out
            if w > 0.002:
                weights.append((i, w))

        env_glob = smoothstep(0.0, 1.1, t_mid) * (1.0 - smoothstep(total_dur - 1.5, total_dur, t_mid))
        in_speech = any((sc["speech_start"] - 0.12) <= t_mid <= (sc["speech_end"] + 0.15) for sc in scenes)
        duck = 0.68 if in_speech else 1.05

        rumble_amp = 0.0
        for r0, r1, ra in rumble_windows:
            if r0 <= t_mid <= r1:
                rumble_amp = max(rumble_amp, ra * smoothstep(r0, r0 + 0.6, t_mid) * (1.0 - smoothstep(r1 - 0.8, r1, t_mid)))

        active_bells = [b for b in bell_events if 0.0 <= (t_mid - b[0]) <= b[3]]
        whoosh_amp = 0.0
        for wt in whooshes:
            dt = abs(t_mid - wt)
            if dt < 0.65:
                whoosh_amp = max(whoosh_amp, 0.09 * math.exp(-((dt / 0.25) ** 2)))

        lp_noise = 0.0
        for idx in range(b0, b1):
            t = idx / SR
            lv = rv = 0.0
            breath = 0.88 + 0.12 * math.sin(2.0 * math.pi * 0.22 * t)
            for ci, w in weights:
                w_eff = w * breath
                for ni, f in enumerate(chord_freqs[ci]):
                    p_l = 2.0 * math.pi * f * 0.9982 * t + ni * 0.7
                    p_r = 2.0 * math.pi * f * 1.0018 * t + ni * 1.3
                    gain = 0.24 if ni == 0 else (0.14 if ni == 1 else 0.085)
                    lv += w_eff * gain * (math.sin(p_l) + 0.28 * math.sin(2.0 * p_l) + 0.08 * math.sin(3.0 * p_l))
                    rv += w_eff * gain * (math.sin(p_r) + 0.28 * math.sin(2.0 * p_r) + 0.08 * math.sin(3.0 * p_r))
            if rumble_amp > 0.001:
                sub = math.sin(2.0 * math.pi * 55.0 * t) + 0.5 * math.sin(2.0 * math.pi * 73.42 * t)
                lv += rumble_amp * 0.45 * sub
                rv += rumble_amp * 0.45 * sub
            for bt, bf, ba, bd in active_bells:
                dt = t - bt
                if dt >= 0.0:
                    att = min(1.0, dt / 0.025)
                    dec = math.exp(-dt * (3.2 / bd))
                    tone = math.sin(2.0 * math.pi * bf * dt) + 0.35 * math.sin(2.0 * math.pi * bf * 2.0 * dt) * math.exp(-dt * 2.0)
                    pan = 0.5 + 0.28 * math.sin(bf * 0.1)
                    lv += ba * att * dec * tone * (1.0 - pan * 0.5)
                    rv += ba * att * dec * tone * (0.5 + pan * 0.5)
            if whoosh_amp > 0.001:
                rng_state = (1103515245 * rng_state + 12345) & 0x7FFFFFFF
                wn = (rng_state / 0x3FFFFFFF) - 1.0
                lp_noise = lp_noise * 0.94 + wn * 0.06
                lv += whoosh_amp * lp_noise
                rv += whoosh_amp * lp_noise * 0.92
            sc_mul = env_glob * duck * 0.42
            left[idx] = int(max(-0.95, min(0.95, lv * sc_mul)) * 32767)
            right[idx] = int(max(-0.95, min(0.95, rv * sc_mul)) * 32767)

    interleaved = array.array("h", [0] * (n_samples * 2))
    interleaved[0::2] = left
    interleaved[1::2] = right
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(interleaved.tobytes())
    print(f"Synthesized score -> {out_wav} ({total_dur:.2f}s)")


def run_mix(project_dir: Path, cfg: dict):
    audio_dir = project_dir / "audio"
    work_dir = project_dir / "work"
    timeline = json.loads((work_dir / "timeline.json").read_text(encoding="utf-8"))
    vcfg = resolve_voice_cfg(cfg)

    score_wav = audio_dir / "score_raw.wav"
    synth_score(timeline, score_wav)

    scenes = timeline["scenes"]
    total_dur = float(timeline["total_duration"])
    music_vol = float(cfg.get("music_volume", 0.22))

    cmd = ["ffmpeg", "-y"]
    for sc in scenes:
        cmd += ["-i", str(audio_dir / f"{sc['id']}.mp3")]
    cmd += ["-i", str(score_wav)]

    n_sc = len(scenes)
    fc = []
    nar_labels = []
    for i, sc in enumerate(scenes):
        delay_ms = int(round(sc["speech_start"] * 1000))
        lbl = f"n{i}"
        fc.append(
            f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"{vcfg['eq']},adelay={delay_ms}|{delay_ms}[{lbl}]"
        )
        nar_labels.append(f"[{lbl}]")

    fc.append(f"{''.join(nar_labels)}amix=inputs={n_sc}:normalize=0:dropout_transition=0[nar_raw]")
    fc.append(f"[nar_raw]volume=1.18,apad=whole_dur={total_dur:.3f}[nar]")
    fc.append(f"[{n_sc}:a]lowpass=f=5200,volume={music_vol:.3f}[bed]")
    fc.append("[nar][bed]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=8[out]")

    out_mix = audio_dir / "final_mix.wav"
    cmd += [
        "-filter_complex",
        ";".join(fc),
        "-map",
        "[out]",
        "-t",
        f"{total_dur:.3f}",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(out_mix),
    ]
    subprocess.run(cmd, check=True)
    print(f"Mastered final mix -> {out_mix}")


def main():
    parser = argparse.ArgumentParser(description="Synthesize narration, cinematic score, and mastered mix from project.json.")
    parser.add_argument("project_dir", help="Project folder containing project.json")
    parser.add_argument("--tts-only", action="store_true", help="Only run Edge TTS + timeline alignment")
    parser.add_argument("--mix-only", action="store_true", help="Only run local score synthesis + FFmpeg mix")
    args = parser.parse_args()

    pdir = Path(args.project_dir)
    cfg = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
    if args.tts_only:
        asyncio.run(run_tts(pdir, cfg))
    elif args.mix_only:
        run_mix(pdir, cfg)
    else:
        asyncio.run(run_tts(pdir, cfg))
        run_mix(pdir, cfg)


if __name__ == "__main__":
    main()
