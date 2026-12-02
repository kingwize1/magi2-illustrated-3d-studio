import json
import math
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

FPS = 30
TRANSITION_DUR = 0.85
FONTS_DIR = Path(r"C:\Windows\Fonts")

DEFAULT_CAMERA_PLANS = [
    (1.04, 1.15, 0.47, 0.53, 0.50, 0.48, 0.004),
    (1.04, 1.16, 0.51, 0.50, 0.54, 0.44, 0.004),
    (1.04, 1.15, 0.49, 0.51, 0.51, 0.49, 0.006),
    (1.04, 1.17, 0.50, 0.50, 0.54, 0.46, 0.005),
    (1.05, 1.15, 0.53, 0.47, 0.55, 0.45, 0.004),
    (1.05, 1.14, 0.46, 0.54, 0.50, 0.49, 0.003),
    (1.16, 1.04, 0.50, 0.50, 0.52, 0.48, 0.003),
]


def load_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    p = FONTS_DIR / name
    if p.exists():
        return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(a: float, b: float, x: float) -> float:
    t = clamp((x - a) / max(1e-6, (b - a)), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_sine(t: float) -> float:
    t = clamp(t)
    return 0.5 - 0.5 * math.cos(math.pi * t)


def load_scenes_hi_res(project_dir: Path, scenes: list, w: int, h: int):
    imgs = []
    # 1.17x oversample for silky subpixel zooms
    tw = int(round(w * 1.1667))
    th = int(round(h * 1.1667))
    want_ratio = w / h
    assets_dir = project_dir / "assets"

    for i, sc in enumerate(scenes):
        img_rel = sc.get("image") or f"scene_{i + 1:02d}.jpg"
        p = Path(img_rel) if Path(img_rel).is_absolute() else (assets_dir / img_rel)
        if not p.exists():
            alt = p.with_suffix(".png")
            if alt.exists():
                p = alt
        im = Image.open(p).convert("RGB")
        iw, ih = im.size
        cur_ratio = iw / ih
        if abs(cur_ratio - want_ratio) > 0.005:
            if cur_ratio > want_ratio:
                nw = int(round(ih * want_ratio))
                x0 = (iw - nw) // 2
                im = im.crop((x0, 0, x0 + nw, ih))
            else:
                nh = int(round(iw / want_ratio))
                y0 = (ih - nh) // 2
                im = im.crop((0, y0, iw, y0 + nh))
        im = im.resize((tw, th), Image.Resampling.LANCZOS)
        im = ImageEnhance.Contrast(im).enhance(1.04)
        im = ImageEnhance.Color(im).enhance(1.05)
        imgs.append(im)
    return imgs


def render_camera_frame(src_im: Image.Image, plan: tuple, prog: float, t: float, w: int, h: int, shake: float = 0.0) -> Image.Image:
    s0, s1, cx0, cx1, cy0, cy1, sway = plan
    ep = ease_in_out_sine(prog)
    scale = s0 + (s1 - s0) * ep
    cx = cx0 + (cx1 - cx0) * ep + math.sin(t * 0.72) * sway
    cy = cy0 + (cy1 - cy0) * ep + math.cos(t * 0.54) * (sway * 0.7)
    if shake > 0.0:
        cx += math.sin(t * 23.0) * shake
        cy += math.cos(t * 19.0) * (shake * 0.7)

    sw, sh = src_im.size
    crop_w = sw / scale
    crop_h = sh / scale
    x0 = clamp(cx * sw - crop_w * 0.5, 0.0, sw - crop_w)
    y0 = clamp(cy * sh - crop_h * 0.5, 0.0, sh - crop_h)
    return src_im.resize((w, h), Image.Resampling.BILINEAR, box=(x0, y0, x0 + crop_w, y0 + crop_h))


def build_vignette_overlay(w: int, h: int) -> Image.Image:
    vw, vh = w // 4, h // 4
    ov = Image.new("RGBA", (vw, vh), (0, 0, 0, 0))
    px = ov.load()
    for y in range(vh):
        ny = (y / (vh - 1)) * 2.0 - 1.0
        bot = smoothstep(0.66, 1.0, y / (vh - 1)) * 125.0
        top = (1.0 - smoothstep(0.0, 0.16, y / (vh - 1))) * 48.0
        for x in range(vw):
            nx = (x / (vw - 1)) * 2.0 - 1.0
            r2 = nx * nx * 0.85 + ny * ny
            vig = smoothstep(0.55, 1.65, r2) * 115.0
            a = int(clamp(vig + bot + top, 0, 175))
            px[x, y] = (8, 13, 26, a)
    return ov.resize((w, h), Image.Resampling.BILINEAR)


def build_glow_sprite(size: int, color: tuple, core_boost: float = 0.85) -> Image.Image:
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = im.load()
    half = (size - 1) * 0.5
    r, g, b = color
    for y in range(size):
        dy = (y - half) / half
        for x in range(size):
            dx = (x - half) / half
            d = math.sqrt(dx * dx + dy * dy)
            if d < 1.0:
                fall = (1.0 - d) ** 2.6
                core = math.exp(-d * d * 9.0) * core_boost
                a = int(clamp((fall * 0.65 + core) * 255.0, 0, 255))
                cr = int(min(255, r + (255 - r) * core))
                cg = int(min(255, g + (255 - g) * core))
                cb = int(min(255, b + (255 - b) * core))
                px[x, y] = (cr, cg, cb, a)
    return im


def build_godray_sprite(w: int, h: int) -> Image.Image:
    rw, rh = w // 2, h // 2
    im = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    beams = [
        ([(int(rw * 0.16), -20), (int(rw * 0.32), -20), (int(rw * 0.56), rh + 20), (int(rw * 0.33), rh + 20)], (255, 224, 148, 28)),
        ([(int(rw * 0.44), -20), (int(rw * 0.58), -20), (int(rw * 0.80), rh + 20), (int(rw * 0.60), rh + 20)], (255, 218, 135, 22)),
        ([(int(rw * 0.68), -20), (int(rw * 0.79), -20), (int(rw * 1.00), rh + 20), (int(rw * 0.83), rh + 20)], (255, 232, 170, 18)),
    ]
    for poly, col in beams:
        draw.polygon(poly, fill=col)
    im = im.filter(ImageFilter.GaussianBlur(radius=26))
    return im.resize((w, h), Image.Resampling.BILINEAR)


def build_grain_tiles(w: int, h: int, n: int = 3):
    tiles = []
    gw, gh = w // 4, h // 4
    for k in range(n):
        im = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
        px = im.load()
        seed = (k + 1) * 918273
        for y in range(gh):
            for x in range(gw):
                seed = (1103515245 * seed + 12345) & 0x7FFFFFFF
                v = (seed >> 16) & 0xFF
                if v > 205:
                    px[x, y] = (255, 240, 210, 12)
                elif v < 45:
                    px[x, y] = (12, 18, 35, 13)
        tiles.append(im.resize((w, h), Image.Resampling.BILINEAR))
    return tiles


def init_particles(count: int = 56):
    pts = []
    s = 424242

    def rnd():
        nonlocal s
        s = (1103515245 * s + 12345) & 0x7FFFFFFF
        return s / 0x7FFFFFFF

    for i in range(count):
        pts.append(
            {
                "x0": rnd() * 2.0 - 1.0,
                "y0": rnd() * 2.0 - 1.0,
                "z0": 0.28 + rnd() * 0.72,
                "vy": -(0.022 + rnd() * 0.048),
                "vx": (rnd() - 0.5) * 0.025,
                "vz": (rnd() - 0.5) * 0.015,
                "phase": rnd() * math.tau,
                "twinkle": 1.1 + rnd() * 2.2,
                "kind": "gold" if i < int(count * 0.82) else "ivory",
            }
        )
    return pts


def draw_particles(canvas: Image.Image, particles: list, t: float, sprites: dict, w: int, h: int, intensity: float = 1.0):
    for p in particles:
        z = ((p["z0"] + p["vz"] * t - 0.25) % 0.75) + 0.25
        x = ((p["x0"] + p["vx"] * t + 0.03 * math.sin(t * 0.8 + p["phase"]) + 1.1) % 2.2) - 1.1
        y = ((p["y0"] + p["vy"] * t + 1.1) % 2.2) - 1.1
        persp = 0.52 / z
        sx = int(w * 0.5 + x * w * 0.52 * persp)
        sy = int(h * 0.48 + y * h * 0.52 * persp)
        if sx < -40 or sx > w + 40 or sy < -40 or sy > h - 90:
            continue
        tw = 0.45 + 0.55 * math.sin(t * p["twinkle"] + p["phase"])
        alpha_f = clamp(tw * (1.15 - z * 0.65) * intensity, 0.0, 1.0)
        if alpha_f < 0.16:
            continue
        bucket = 36 if persp > 1.25 else (24 if persp > 0.88 else (16 if persp > 0.64 else 10))
        ab = 3 if alpha_f > 0.78 else (2 if alpha_f > 0.52 else (1 if alpha_f > 0.30 else 0))
        sp = sprites[(p["kind"], bucket, ab)]
        hw = bucket // 2
        canvas.alpha_composite(sp, (sx - hw, sy - hw))


def build_caption_phrases(scenes: list, max_chars: int = 36):
    phrases = []
    for sc in scenes:
        words = sc["words"]
        if not words:
            continue
        cur = []
        cur_len = 0
        for wd in words:
            txt = wd["word"]
            add_len = len(txt) + (1 if cur else 0)
            if cur and (len(cur) >= 6 or cur_len + add_len > max_chars):
                phrases.append(cur)
                cur = [wd]
                cur_len = len(txt)
            else:
                cur.append(wd)
                cur_len += add_len
                if txt.endswith((".", "!", "?", ":", ";")) and len(cur) >= 3:
                    phrases.append(cur)
                    cur = []
                    cur_len = 0
        if cur:
            if len(cur) == 1 and phrases and phrases[-1][0]["scene"] == sc["id"] and len(phrases[-1]) <= 6:
                phrases[-1].extend(cur)
            else:
                phrases.append(cur)

    out = []
    for i, ph in enumerate(phrases):
        st = ph[0]["start"] - 0.05
        en = ph[-1]["end"] + 0.18
        if i + 1 < len(phrases) and phrases[i + 1][0]["scene"] == ph[0]["scene"]:
            en = min(en, phrases[i + 1][0]["start"] - 0.02)
        out.append({"start": st, "end": en, "words": ph, "scene": ph[0]["scene"]})
    return out


def tracked_text_width(draw: ImageDraw.ImageDraw, text: str, font, tracking: int = 3) -> float:
    widths = [draw.textlength(ch, font=font) for ch in text]
    return sum(widths) + tracking * max(0, len(text) - 1)


def draw_tracked_text(draw: ImageDraw.ImageDraw, xy: tuple, text: str, font, fill, tracking: int = 3, anchor: str = "lt"):
    widths = [draw.textlength(ch, font=font) for ch in text]
    total_w = sum(widths) + tracking * max(0, len(text) - 1)
    x, y = xy
    if anchor.startswith("m"):
        x -= total_w * 0.5
    elif anchor.startswith("r"):
        x -= total_w
    cx = x
    for ch, cw in zip(text, widths):
        draw.text((cx, y), ch, font=font, fill=fill)
        cx += cw + tracking


def draw_text_shadow(draw: ImageDraw.ImageDraw, xy: tuple, text: str, font, fill, shadow=(6, 10, 20, 210), offset=(0, 3), anchor="lt"):
    draw.text((xy[0] + offset[0], xy[1] + offset[1]), text, font=font, fill=shadow, anchor=anchor)
    draw.text(xy, text, font=font, fill=fill, anchor=anchor)


def make_fonts(is_vertical: bool):
    s = 0.84 if is_vertical else 1.0
    return {
        "hero": load_font("georgiab.ttf", int(76 * s)),
        "end": load_font("georgiab.ttf", int(64 * s)),
        "head": load_font("georgiab.ttf", int(34 * s)),
        "sub_lg": load_font("georgiai.ttf", int(33 * s)),
        "sub_md": load_font("georgiai.ttf", int(27 * s)),
        "kicker": load_font("segoeuib.ttf", int(19 * s)),
        "credit": load_font("segoeuib.ttf", int(24 * s)),
        "sub": load_font("segoeui.ttf", int(21 * s)),
        "bug": load_font("segoeuib.ttf", int(17 * s)),
        "small": load_font("segoeui.ttf", int(18 * s)),
        "caption": load_font("segoeuib.ttf", int(42 if is_vertical else 40)),
    }


def draw_opening_titles(overlay: Image.Image, sc: dict, t: float, w: int, h: int, fonts: dict):
    lt = t - sc["start"]
    dur = sc["end"] - sc["start"]
    fade_in = ease_out_cubic(lt / 0.85)
    fade_out = 1.0 - smoothstep(dur - 0.85, dur - 0.10, lt)
    a_master = clamp(fade_in * fade_out)
    if a_master <= 0.01:
        return

    draw = ImageDraw.Draw(overlay)
    slide_y = int((1.0 - ease_out_cubic(lt / 0.95)) * 22)
    is_vert = h > w

    w_title = draw.textlength(sc["heading"], font=fonts["hero"])
    cred_txt = sc.get("credit", "")
    w_cred = (draw.textlength(cred_txt, font=fonts["credit"]) + 56) if cred_txt else 0
    max_w = w - 120
    card_w = int(min(max_w, max(w_title + 72, w_cred + 54, 760 if is_vert else 960)))

    cx = (w - card_w) // 2 + 24 if is_vert else 92
    cy = 120 + slide_y if is_vert else 96 + slide_y
    card_h = 314 if cred_txt else 242

    draw.rounded_rectangle(
        [cx - 28, cy - 26, cx - 28 + card_w, cy - 26 + card_h],
        radius=20,
        fill=(10, 16, 32, int(172 * a_master)),
        outline=(235, 188, 92, int(128 * a_master)),
        width=2,
    )
    bar_h = int((card_h - 32) * ease_out_cubic((lt - 0.05) / 0.75))
    draw.rounded_rectangle([cx - 10, cy - 8, cx - 4, cy - 8 + bar_h], radius=3, fill=(242, 198, 98, int(245 * a_master)))

    draw_tracked_text(draw, (cx + 16, cy), sc.get("kicker", ""), fonts["kicker"], (244, 202, 106, int(248 * a_master)), tracking=3)

    a_title = clamp(ease_out_cubic((lt - 0.12) / 0.80) * fade_out)
    draw_text_shadow(draw, (cx + 14, cy + 38), sc["heading"], fonts["hero"], (255, 250, 238, int(255 * a_title)), shadow=(6, 9, 18, int(220 * a_title)), offset=(0, 4))

    rule_w = int((card_w - 76) * ease_out_cubic((lt - 0.25) / 0.85))
    if rule_w > 4:
        draw.rectangle([cx + 16, cy + 132, cx + 16 + rule_w, cy + 135], fill=(238, 190, 92, int(235 * a_master)))

    a_sub = clamp(ease_out_cubic((lt - 0.30) / 0.75) * fade_out)
    draw_text_shadow(draw, (cx + 16, cy + 150), sc.get("sub", ""), fonts["sub_lg"], (245, 212, 132, int(252 * a_sub)), shadow=(6, 9, 18, int(200 * a_sub)), offset=(0, 2))

    if cred_txt:
        a_cred = clamp(ease_out_cubic((lt - 0.55) / 0.80) * fade_out)
        if a_cred > 0.01:
            cred_r = int(min(cx - 28 + card_w - 22, cx + 14 + w_cred))
            draw.rounded_rectangle([cx + 14, cy + 212, cred_r, cy + 268], radius=12, fill=(22, 33, 60, int(212 * a_cred)), outline=(240, 196, 102, int(175 * a_cred)), width=1)
            draw_text_shadow(draw, (cx + 34, cy + 225), cred_txt, fonts["credit"], (255, 248, 228, int(255 * a_cred)), shadow=(4, 7, 15, int(190 * a_cred)), offset=(0, 2))


def draw_scene_plaque(overlay: Image.Image, sc: dict, t: float, w: int, h: int, fonts: dict, speaker_bug: str):
    lt = t - sc["start"]
    dur = sc["end"] - sc["start"]
    fade_in = ease_out_cubic((lt - 0.20) / 0.75)
    fade_out = 1.0 - smoothstep(dur - 0.75, dur - 0.10, lt)
    a = clamp(fade_in * fade_out)

    draw = ImageDraw.Draw(overlay)
    if speaker_bug:
        bug_a = int(205 * clamp(smoothstep(0.0, 0.5, lt) * (1.0 - smoothstep(dur - 0.5, dur, lt)) * 0.4 + 0.6))
        tw_bug = tracked_text_width(draw, speaker_bug, fonts["bug"], tracking=1)
        bw = int(tw_bug + 48)
        bx1 = w - 56
        by0 = 46 if w > h else 196
        draw.rounded_rectangle([bx1 - bw, by0, bx1, by0 + 42], radius=10, fill=(10, 16, 32, int(158 * (bug_a / 205.0))), outline=(235, 188, 92, int(120 * (bug_a / 205.0))), width=1)
        draw_tracked_text(draw, (bx1 - 24, by0 + 11), speaker_bug, fonts["bug"], (246, 224, 174, bug_a), tracking=1, anchor="rt")

    if a <= 0.01:
        return

    slide_x = int((1.0 - ease_out_cubic((lt - 0.20) / 0.80)) * -24)
    px = (56 if h > w else 68) + slide_x
    py = 52

    w_head = draw.textlength(sc.get("heading", ""), font=fonts["head"])
    w_sub = draw.textlength(sc.get("sub", ""), font=fonts["sub"])
    w_kick = tracked_text_width(draw, sc.get("kicker", ""), fonts["kicker"], tracking=3)
    box_w = int(min(w - 112, max(w_head, w_sub, w_kick) + 74))
    box_h = 132

    draw.rounded_rectangle([px, py, px + box_w, py + box_h], radius=14, fill=(10, 16, 32, int(182 * a)), outline=(236, 190, 94, int(138 * a)), width=1)
    bar_h = int((box_h - 28) * ease_out_cubic((lt - 0.22) / 0.70))
    draw.rounded_rectangle([px + 14, py + 14, px + 19, py + 14 + bar_h], radius=3, fill=(244, 199, 98, int(245 * a)))

    draw_tracked_text(draw, (px + 34, py + 16), sc.get("kicker", ""), fonts["kicker"], (244, 200, 102, int(248 * a)), tracking=3)
    draw_text_shadow(draw, (px + 34, py + 45), sc.get("heading", ""), fonts["head"], (255, 250, 240, int(255 * a)), shadow=(5, 8, 16, int(210 * a)), offset=(0, 2))
    draw_text_shadow(draw, (px + 34, py + 91), sc.get("sub", ""), fonts["sub"], (216, 224, 240, int(240 * a)), shadow=(5, 8, 16, int(180 * a)), offset=(0, 1))


def draw_closing_card(overlay: Image.Image, sc: dict, t: float, w: int, h: int, fonts: dict):
    lt = t - sc["start"]
    dur = sc["end"] - sc["start"]
    fade_in = ease_out_cubic((lt - 0.35) / 0.90)
    fade_out = 1.0 - smoothstep(dur - 0.45, dur, lt)
    a = clamp(fade_in * fade_out)
    if a <= 0.01:
        return

    draw = ImageDraw.Draw(overlay)
    slide_y = int((1.0 - ease_out_cubic((lt - 0.35) / 0.95)) * 16)
    cx = w // 2
    top_y = (90 if h > w else 42) + slide_y

    card_w = min(w - 96, 1040)
    card_h = 286
    draw.rounded_rectangle([cx - card_w // 2, top_y, cx + card_w // 2, top_y + card_h], radius=20, fill=(10, 16, 32, int(174 * a)), outline=(240, 196, 102, int(152 * a)), width=2)

    draw_tracked_text(draw, (cx, top_y + 18), sc.get("kicker", ""), fonts["kicker"], (246, 204, 108, int(250 * a)), tracking=4, anchor="mt")
    draw_text_shadow(draw, (cx, top_y + 48), sc.get("heading", ""), fonts["end"], (255, 250, 238, int(255 * a)), shadow=(6, 9, 18, int(225 * a)), offset=(0, 3), anchor="mt")

    rw = int(min(card_w * 0.42, 420) * ease_out_cubic((lt - 0.55) / 0.85))
    if rw > 4:
        draw.rectangle([cx - rw, top_y + 126, cx + rw, top_y + 129], fill=(242, 196, 98, int(235 * a)))

    draw_text_shadow(draw, (cx, top_y + 140), sc.get("sub", ""), fonts["sub_md"], (246, 218, 146, int(252 * a)), shadow=(6, 9, 18, int(200 * a)), offset=(0, 2), anchor="mt")

    cred = sc.get("credit", "")
    a_c = clamp(ease_out_cubic((lt - 0.85) / 0.85) * fade_out)
    if cred and a_c > 0.01:
        half_c = min(card_w // 2 - 28, 460)
        draw.rounded_rectangle([cx - half_c, top_y + 186, cx + half_c, top_y + 236], radius=12, fill=(24, 35, 64, int(218 * a_c)), outline=(242, 198, 102, int(188 * a_c)), width=1)
        draw_text_shadow(draw, (cx, top_y + 196), cred, fonts["credit"], (255, 249, 232, int(255 * a_c)), shadow=(4, 7, 15, int(190 * a_c)), offset=(0, 1), anchor="mt")
        if sc.get("subcredit"):
            draw_text_shadow(draw, (cx, top_y + 248), sc["subcredit"], fonts["small"], (212, 222, 238, int(238 * a_c)), shadow=(4, 7, 15, int(180 * a_c)), offset=(0, 1), anchor="mt")


def draw_captions(overlay: Image.Image, phrases: list, t: float, w: int, h: int, font):
    active = None
    for ph in phrases:
        if ph["start"] <= t <= ph["end"]:
            active = ph
            break
    if not active:
        return

    draw = ImageDraw.Draw(overlay)
    words = active["words"]
    space_w = draw.textlength(" ", font=font)
    word_widths = [draw.textlength(wd["word"], font=font) for wd in words]
    total_w = sum(word_widths) + space_w * max(0, len(words) - 1)

    pad_x = 32
    box_h = 68
    cy = 1520 if h > w else 964
    x0 = int(w * 0.5 - total_w * 0.5 - pad_x)
    x1 = int(w * 0.5 + total_w * 0.5 + pad_x)
    y0 = int(cy - box_h * 0.5)
    y1 = int(cy + box_h * 0.5)

    fade = smoothstep(active["start"], active["start"] + 0.08, t) * (1.0 - smoothstep(active["end"] - 0.08, active["end"], t))
    a = clamp(fade)
    if a <= 0.02:
        return

    draw.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=(9, 13, 25, int(218 * a)), outline=(236, 188, 90, int(115 * a)), width=1)
    cx = w * 0.5 - total_w * 0.5
    ty = cy - 23
    for wd, ww in zip(words, word_widths):
        is_now = (wd["start"] - 0.04) <= t <= (wd["end"] + 0.06)
        is_past = t > (wd["end"] + 0.06)
        col = (248, 208, 110, int(255 * a)) if is_now else ((255, 252, 244, int(250 * a)) if is_past else (224, 232, 245, int(230 * a)))
        draw.text((cx, ty + 2), wd["word"], font=font, fill=(0, 0, 0, int(200 * a)))
        draw.text((cx, ty), wd["word"], font=font, fill=col)
        cx += ww + space_w


def main():
    if len(sys.argv) < 2:
        print("Usage: render_illustrated_3d.py <project_dir> [preview|final|chunk ...]")
        sys.exit(2)

    project_dir = Path(sys.argv[1])
    mode = sys.argv[2] if len(sys.argv) > 2 else "final"

    cfg = json.loads((project_dir / "project.json").read_text(encoding="utf-8"))
    work_dir = project_dir / "work"
    audio_dir = project_dir / "audio"
    renders_dir = project_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)

    timeline = json.loads((work_dir / "timeline.json").read_text(encoding="utf-8"))
    scenes = timeline["scenes"]
    w = int(timeline.get("width", 1920))
    h = int(timeline.get("height", 1080))
    total_dur = float(timeline["total_duration"])
    total_frames = int(math.ceil(total_dur * FPS))
    captions_on = bool(cfg.get("captions", True))
    speaker_bug = cfg.get("speaker_bug", "")
    crf = str(cfg.get("crf", 20))
    out_name = cfg.get("output_name") or f"{cfg.get('slug', project_dir.name)}-v1.mp4"
    fonts = make_fonts(h > w)

    t0 = time.time()
    print(f"Loading {len(scenes)} Illustrated 3D scenes ({w}x{h}) & pre-baking sprites...")
    scene_imgs = load_scenes_hi_res(project_dir, scenes, w, h)
    vignette = build_vignette_overlay(w, h)
    godrays = build_godray_sprite(w, h)
    grain_tiles = build_grain_tiles(w, h, 3)
    particles = init_particles(56)
    phrases = build_caption_phrases(scenes, max_chars=24 if h > w else 36)

    sprites = {}
    for kind, col in [("gold", (248, 206, 108)), ("ivory", (255, 246, 224))]:
        for sz in (10, 16, 24, 36):
            base_sp = build_glow_sprite(sz, col)
            r, g, b, a = base_sp.split()
            for ab, mult in enumerate((0.28, 0.52, 0.78, 1.0)):
                sprites[(kind, sz, ab)] = Image.merge("RGBA", (r, g, b, a.point(lambda v, m=mult: int(v * m))))

    base_aura = build_glow_sprite(420, (255, 212, 115), core_boost=0.35)
    ar, ag, ab_c, aa = base_aura.split()
    gold_auras = [Image.merge("RGBA", (ar, ag, ab_c, aa.point(lambda v, m=mult: int(v * m)))) for mult in (0.12, 0.17, 0.22, 0.27, 0.32, 0.37)]
    gold_veil = Image.new("RGB", (w, h), (255, 225, 155))
    dark_bg = Image.new("RGB", (w, h), (8, 12, 24))

    cam_plans = [tuple(sc["camera"]) if sc.get("camera") else DEFAULT_CAMERA_PLANS[i % len(DEFAULT_CAMERA_PLANS)] for i, sc in enumerate(scenes)]
    print(f"Assets ready in {time.time() - t0:.1f}s.")

    def render_single_frame(fi: int) -> Image.Image:
        t = fi / FPS
        sc_idx = len(scenes) - 1
        for i, sc in enumerate(scenes):
            if t < sc["end"] or i == len(scenes) - 1:
                sc_idx = i
                break

        sc = scenes[sc_idx]
        sc_dur = max(0.1, sc["end"] - sc["start"])
        prog = clamp((t - sc["start"]) / sc_dur)
        shake = 0.0018 if sc.get("mood") == "tension" else 0.0
        base = render_camera_frame(scene_imgs[sc_idx], cam_plans[sc_idx], prog, t, w, h, shake=shake)

        trans_glow = 0.0
        if sc_idx < len(scenes) - 1:
            rem = sc["end"] - t
            if rem < TRANSITION_DUR * 0.5:
                nxt = scenes[sc_idx + 1]
                nxt_prog = clamp((t - nxt["start"]) / max(0.1, nxt["end"] - nxt["start"]))
                nxt_img = render_camera_frame(scene_imgs[sc_idx + 1], cam_plans[sc_idx + 1], nxt_prog, t, w, h)
                blend = smoothstep(sc["end"] - TRANSITION_DUR * 0.5, sc["end"] + TRANSITION_DUR * 0.5, t)
                base = Image.blend(base, nxt_img, blend)
                trans_glow = math.sin(blend * math.pi) * 0.14
        if sc_idx > 0:
            since = t - sc["start"]
            if since < TRANSITION_DUR * 0.5:
                prv = scenes[sc_idx - 1]
                prv_prog = clamp((t - prv["start"]) / max(0.1, prv["end"] - prv["start"]))
                prv_img = render_camera_frame(scene_imgs[sc_idx - 1], cam_plans[sc_idx - 1], prv_prog, t, w, h)
                blend = smoothstep(sc["start"] - TRANSITION_DUR * 0.5, sc["start"] + TRANSITION_DUR * 0.5, t)
                base = Image.blend(prv_img, base, blend)
                trans_glow = max(trans_glow, math.sin(blend * math.pi) * 0.14)

        if trans_glow > 0.005:
            base = Image.blend(base, gold_veil, trans_glow)

        if t < 0.75:
            base = Image.blend(dark_bg, base, smoothstep(0.0, 0.75, t))
        elif t > total_dur - 0.85:
            base = Image.blend(base, dark_bg, smoothstep(total_dur - 0.85, total_dur, t))

        frame = base.convert("RGBA")
        frame.alpha_composite(godrays, (int(math.sin(t * 0.35) * 65), int(math.cos(t * 0.28) * 18)))

        if sc.get("mood") in ("awe", "tension", "warning", "triumph"):
            ai = int(round((0.5 + 0.5 * math.sin(t * 2.1)) * (len(gold_auras) - 1)))
            frame.alpha_composite(gold_auras[ai], (w // 2 - 210, h // 2 - 260))

        draw_particles(frame, particles, t, sprites, w, h, intensity=1.10 if sc.get("mood") != "tension" else 0.85)
        frame.alpha_composite(vignette)
        frame.alpha_composite(grain_tiles[(fi // 3) % 3])

        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        if sc_idx == 0:
            draw_opening_titles(overlay, sc, t, w, h, fonts)
        elif sc_idx == len(scenes) - 1:
            draw_closing_card(overlay, sc, t, w, h, fonts)
        else:
            draw_scene_plaque(overlay, sc, t, w, h, fonts, speaker_bug)

        if captions_on:
            draw_captions(overlay, phrases, t, w, h, fonts["caption"])
        frame.alpha_composite(overlay)
        return frame.convert("RGB")

    if mode == "preview":
        sample_times = []
        for sc in scenes:
            d = sc["end"] - sc["start"]
            sample_times.append(sc["start"] + d * 0.25)
            sample_times.append(sc["start"] + d * 0.75)
        tw, th = (270, 480) if h > w else (480, 270)
        thumbs = []
        for idx, st in enumerate(sample_times):
            fi = min(total_frames - 1, max(0, int(round(st * FPS))))
            im = render_single_frame(fi)
            if idx in (0, 2, len(sample_times) - 1):
                im.save(work_dir / f"preview_key_{idx}.jpg", quality=92)
            thumbs.append(im.resize((tw, th), Image.Resampling.LANCZOS))

        cols = 2
        rows = math.ceil(len(thumbs) / cols)
        sheet = Image.new("RGB", (cols * tw, rows * th), (10, 14, 24))
        for idx, thumb in enumerate(thumbs):
            r, c = divmod(idx, cols)
            sheet.paste(thumb, (c * tw, r * th))
        out_sheet = work_dir / "preview_contact.jpg"
        sheet.save(out_sheet, quality=90)
        print(f"Saved preview contact sheet -> {out_sheet} in {time.time() - t0:.1f}s")
        return

    if mode == "chunk":
        c_idx, f_start, f_end = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
        chunk_mp4 = work_dir / f"chunk_{c_idx}.mp4"
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "medium", "-crf", crf,
            "-pix_fmt", "yuv420p", "-g", "60", str(chunk_mp4),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        t_c = time.time()
        n_c = f_end - f_start
        try:
            for k, fi in enumerate(range(f_start, f_end)):
                proc.stdin.write(render_single_frame(fi).tobytes())
                if (k + 1) % 150 == 0 or k == n_c - 1:
                    el = time.time() - t_c
                    print(f"  [chunk {c_idx}] {k + 1}/{n_c} ({(k + 1) * 100 / n_c:.0f}%) — {(k + 1) / max(0.01, el):.1f} fps", flush=True)
        finally:
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError(f"Chunk {c_idx} FFmpeg failed")
        print(f"[chunk {c_idx}] DONE in {time.time() - t_c:.1f}s", flush=True)
        return

    # Parallel 4-worker final render
    n_workers = int(cfg.get("workers", 4))
    chunk_size = math.ceil(total_frames / n_workers)
    procs, chunk_files = [], []
    t_render = time.time()
    print(f"Launching {n_workers} workers for {total_frames} frames ({total_dur:.2f}s @ {FPS}fps)...", flush=True)
    for ci in range(n_workers):
        fs = ci * chunk_size
        fe = min(total_frames, fs + chunk_size)
        if fs >= fe:
            continue
        chunk_files.append(work_dir / f"chunk_{ci}.mp4")
        procs.append(subprocess.Popen([sys.executable, str(Path(__file__)), str(project_dir), "chunk", str(ci), str(fs), str(fe)]))

    for p in procs:
        if p.wait() != 0:
            raise RuntimeError("Render worker failed")

    concat_list = work_dir / "concat_chunks.txt"
    concat_list.write_text("\n".join(f"file '{cf.as_posix()}'" for cf in chunk_files), encoding="utf-8")

    out_mp4 = renders_dir / out_name
    mix_wav = audio_dir / "final_mix.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-i", str(mix_wav), "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", "-shortest", str(out_mp4),
        ],
        check=True,
    )
    for cf in chunk_files:
        cf.unlink(missing_ok=True)
    print(f"DONE! Rendered {out_mp4} in {time.time() - t_render:.1f}s", flush=True)


if __name__ == "__main__":
    main()
