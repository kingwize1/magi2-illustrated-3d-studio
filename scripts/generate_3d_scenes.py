import argparse
import json
import math
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter


MOOD_PALETTES = {
    "opening": ((12, 18, 36), (36, 48, 82), (242, 192, 92)),
    "awe":     ((10, 16, 40), (28, 52, 96), (250, 210, 118)),
    "tension": ((12, 12, 26), (44, 30, 62), (236, 174, 78)),
    "warning": ((14, 15, 28), (52, 34, 48), (245, 182, 86)),
    "lift":    ((16, 28, 56), (56, 88, 134), (255, 224, 140)),
    "warmth":  ((24, 24, 42), (78, 58, 52), (252, 210, 122)),
    "triumph": ((14, 24, 52), (62, 82, 124), (255, 226, 145)),
}


def clamp(v, lo=0, hi=255):
    return max(lo, min(hi, int(v)))


def try_fetch_yt_thumbnail(video_id: str, out_path: Path):
    if not video_id:
        return None
    for q in ("maxresdefault.jpg", "sddefault.jpg", "hqdefault.jpg"):
        try:
            url = f"https://i.ytimg.com/vi/{video_id}/{q}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                raw = r.read()
                if len(raw) > 5000:
                    out_path.write_bytes(raw)
                    return Image.open(out_path).convert("RGB")
        except Exception:
            continue
    return None


def draw_3d_perspective_sanctuary(im: Image.Image, mood: str, idx: int, accent: tuple):
    """Draw stylized Illustrated 3D architectural depth (columns, arches, glowing temple geometry, rays)."""
    w, h = im.size
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    ar, ag, ab = accent
    cx, cy = w * 0.5, h * 0.48

    # Radial volumetric sanctuary glow
    for r_frac, alpha in [(0.52, 26), (0.36, 38), (0.22, 54), (0.11, 72)]:
        rad = int(min(w, h) * r_frac)
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(ar, ag, ab, alpha))

    # Diagonal golden volumetric god-rays
    for k in range(3):
        x_top = int(w * (0.22 + k * 0.24 + (idx % 2) * 0.05))
        d.polygon(
            [(x_top, 0), (x_top + int(w * 0.11), 0), (x_top + int(w * 0.24), h), (x_top + int(w * 0.04), h)],
            fill=(ar, ag, ab, 24),
        )

    # Perspective 3D classical colonnade / temple arches framing the hero space
    for side in (-1, 1):
        for depth_i in range(3):
            scale = 1.0 - depth_i * 0.22
            px = int(cx + side * w * (0.42 - depth_i * 0.10))
            col_w = int(w * 0.042 * scale)
            top_y = int(h * (0.06 + depth_i * 0.07))
            bot_y = int(h * (0.94 - depth_i * 0.06))
            shade = 22 + depth_i * 10
            # Column body
            d.rectangle([px - col_w // 2, top_y, px + col_w // 2, bot_y], fill=(shade, shade + 6, shade + 18, 195))
            # Warm golden rim light facing center
            rim_x = px - col_w // 2 if side == 1 else px + col_w // 2 - 4
            d.rectangle([rim_x, top_y, rim_x + 4, bot_y], fill=(ar, ag, ab, int(170 * scale)))
            # Capital & base pedestal
            cap_w = int(col_w * 1.45)
            d.rectangle([px - cap_w // 2, top_y - 12, px + cap_w // 2, top_y + 10], fill=(shade + 12, shade + 16, shade + 28, 215))
            d.rectangle([px - cap_w // 2, bot_y - 14, px + cap_w // 2, bot_y + 12], fill=(shade + 8, shade + 12, shade + 24, 215))

    # Central 3D focal architectural emblem tailored to scene mood
    if mood in ("awe", "tension"):
        # Shimmering 3D golden dome / protective sphere
        rad = int(min(w, h) * 0.27)
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(ar, ag, ab, 32), outline=(ar, ag, ab, 185), width=4)
        for ring in (0.78, 0.56):
            rr = int(rad * ring)
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(255, 240, 200, 110), width=2)
    else:
        # Illuminated classical temple pediment & sanctuary doorway
        tw = int(w * 0.28)
        th = int(h * 0.24)
        base_y = int(cy + th * 0.55)
        d.polygon([(cx - tw // 2, base_y - th), (cx, base_y - int(th * 1.48)), (cx + tw // 2, base_y - th)], fill=(ar, ag, ab, 58), outline=(ar, ag, ab, 190))
        d.rectangle([cx - tw // 2 + 18, base_y - th, cx + tw // 2 - 18, base_y], fill=(24, 32, 54, 145), outline=(ar, ag, ab, 155), width=3)
        # Inner sanctuary glow arch
        aw, ah = int(tw * 0.26), int(th * 0.72)
        d.rounded_rectangle([cx - aw // 2, base_y - ah, cx + aw // 2, base_y], radius=aw // 2, fill=(ar, ag, ab, 125), outline=(255, 244, 212, 210), width=3)

    # Painterly horizon mist & calm shadowed lower 15% caption band
    for y in range(int(h * 0.78), h):
        frac = (y - h * 0.78) / max(1, h * 0.22)
        d.line([(0, y), (w, y)], fill=(8, 12, 24, clamp(frac * 185)))

    ov = ov.filter(ImageFilter.GaussianBlur(radius=1.2))
    out = im.convert("RGBA")
    out.alpha_composite(ov)
    return out.convert("RGB")


def render_illustrated_scene(w: int, h: int, mood: str, idx: int, thumb: Image.Image = None) -> Image.Image:
    c_top, c_mid, accent = MOOD_PALETTES.get(mood, MOOD_PALETTES["opening"])
    # Fast painterly sky/atmosphere gradient
    gw, gh = w // 4, h // 4
    grad = Image.new("RGB", (gw, gh))
    px = grad.load()
    for y in range(gh):
        fy = y / max(1, gh - 1)
        for x in range(gw):
            fx = x / max(1, gw - 1)
            wave = 0.08 * math.sin(fx * 5.0 + idx * 1.1) * math.cos(fy * 4.0)
            t = max(0.0, min(1.0, fy + wave))
            r = clamp(c_top[0] * (1 - t) + c_mid[0] * t)
            g = clamp(c_top[1] * (1 - t) + c_mid[1] * t)
            b = clamp(c_top[2] * (1 - t) + c_mid[2] * t)
            px[x, y] = (r, g, b)
    base = grad.resize((w, h), Image.Resampling.BILINEAR)

    # Subtle stylized blend of the YouTube video's actual thumbnail if available (for Scene 1 & subtle visual grounding)
    if thumb is not None:
        tw, th = thumb.size
        want = w / h
        cur = tw / th
        if cur > want:
            nw = int(round(th * want))
            x0 = (tw - nw) // 2
            t_crop = thumb.crop((x0, 0, x0 + nw, th))
        else:
            nh = int(round(tw / want))
            y0 = (th - nh) // 2
            t_crop = thumb.crop((0, y0, tw, y0 + nh))
        t_img = t_crop.resize((w, h), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(radius=6 if idx > 0 else 2.5))
        t_img = ImageEnhance.Color(t_img).enhance(0.85)
        t_img = ImageEnhance.Brightness(t_img).enhance(0.68)
        blend_w = 0.42 if idx == 0 else 0.18
        base = Image.blend(base, t_img, blend_w)

    return draw_3d_perspective_sanctuary(base, mood, idx, accent)


def ensure_project_scenes(project_dir: Path):
    cfg = json.loads((project_dir / "project.json").read_text(encoding="utf-8"))
    assets_dir = project_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    aspect = cfg.get("aspect", "16:9")
    w, h = (1080, 1920) if aspect == "9:16" else (1920, 1080)

    # Fetch video thumbnail if videoId available
    vid_id = ""
    vm = project_dir / "work" / "video_meta.json"
    if vm.exists():
        try:
            vid_id = json.loads(vm.read_text(encoding="utf-8")).get("videoId", "")
        except Exception:
            pass
    thumb = try_fetch_yt_thumbnail(vid_id, project_dir / "work" / "yt_thumb.jpg") if vid_id else None

    created = 0
    for idx, sc in enumerate(cfg.get("scenes", [])):
        img_name = sc.get("image") or f"scene_{idx + 1:02d}.jpg"
        dst = assets_dir / img_name
        if dst.exists() or dst.with_suffix(".png").exists():
            continue
        mood = sc.get("mood", "opening")
        im = render_illustrated_scene(w, h, mood, idx, thumb=thumb)
        im.save(dst, quality=92)
        created += 1
        print(f"Generated Illustrated 3D backdrop -> {dst}")
    print(f"Scene check complete ({created} generated, {len(cfg.get('scenes', []))} total).")


def main():
    parser = argparse.ArgumentParser(description="Ensure Illustrated 3D scene images exist for every scene in project.json.")
    parser.add_argument("project_dir", help="Project directory containing project.json")
    args = parser.parse_args()
    ensure_project_scenes(Path(args.project_dir))


if __name__ == "__main__":
    main()
