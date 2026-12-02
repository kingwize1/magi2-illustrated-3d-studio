import json
import re
import subprocess
import sys
from pathlib import Path


def main():
    if len(sys.argv) < 2:
        print("Usage: qa_verify.py <project_dir> [mp4_path]")
        sys.exit(2)

    pdir = Path(sys.argv[1])
    cfg = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
    out_name = cfg.get("output_name") or f"{cfg.get('slug', pdir.name)}-v1.mp4"
    mp4 = Path(sys.argv[2]) if len(sys.argv) > 2 else (pdir / "renders" / out_name)
    assert mp4.exists(), f"Missing MP4: {mp4}"

    aspect = cfg.get("aspect", "16:9")
    exp_w, exp_h = (1080, 1920) if aspect == "9:16" else (1920, 1080)

    size_mb = mp4.stat().st_size / (1024 * 1024)
    print(f"File: {mp4} ({size_mb:.2f} MB)")

    probe = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(mp4)],
            text=True,
        )
    )
    dur = float(probe["format"]["duration"])
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    av_diff = abs(float(v["duration"]) - float(a["duration"]))

    print(f"Video: {v['width']}x{v['height']} @ {v['r_frame_rate']} fps, {v['codec_name']} ({v['pix_fmt']}), dur={float(v['duration']):.2f}s")
    print(f"Audio: {a['codec_name']}, {a['sample_rate']} Hz, {a['channels']}ch, dur={float(a['duration']):.2f}s")
    print(f"Total duration: {dur:.2f}s | A/V diff: {av_diff:.3f}s")

    loud = subprocess.run(["ffmpeg", "-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    m_i = re.findall(r"I:\s+([-\d.]+)\s+LUFS", loud.stderr)
    m_tp = re.findall(r"Peak:\s+([-\d.]+)\s+dBFS", loud.stderr)
    print(f"Loudness: {m_i[-1] if m_i else 'unknown'} LUFS | True Peak: {m_tp[-1] if m_tp else 'unknown'} dBFS")

    blk = subprocess.run(["ffmpeg", "-i", str(mp4), "-vf", "blackdetect=d=0.5:pix_th=0.08", "-an", "-f", "null", "-"], capture_output=True, text=True)
    black_hits = [ln for ln in blk.stderr.splitlines() if "black_start" in ln]
    print(f"Black segments (>0.5s): {len(black_hits)}")

    assert v["width"] == exp_w and v["height"] == exp_h, f"Expected {exp_w}x{exp_h}, got {v['width']}x{v['height']}"
    assert av_diff < 0.25, f"A/V drift too high: {av_diff:.3f}s"
    assert len(black_hits) == 0, f"Detected black segments: {black_hits}"
    print("ALL QA CHECKS PASSED!")


if __name__ == "__main__":
    main()
