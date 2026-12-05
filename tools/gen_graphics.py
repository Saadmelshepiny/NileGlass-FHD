#!/usr/bin/env python3
"""Generate all PNG graphics for the NileGlass_FHD enigma2 skin.

Everything is drawn procedurally (supersampled 4x, then downscaled) so the
skin ships no third-party artwork.  PNGs are optimised and kept small so the
box decodes them fast.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1]
SS = 4  # supersampling factor

BLUE = (47, 156, 255)
BLUE_LIGHT = (108, 192, 255)
BLUE_DARK = (12, 79, 168)


def path(*p):
    full = os.path.join(OUT, *p)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    return full


def save(img, *p):
    img.save(path(*p), optimize=True)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


def vgrad(w, h, stops):
    """Vertical gradient. stops: list of (pos 0..1, (r,g,b,a))."""
    img = Image.new("RGBA", (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        for i in range(len(stops) - 1):
            p0, c0 = stops[i]
            p1, c1 = stops[i + 1]
            if p0 <= t <= p1:
                c = lerp(c0, c1, (t - p0) / max(1e-6, p1 - p0))
                break
        else:
            c = stops[-1][1]
        for x in range(w):
            px[x, y] = c
    return img


def hline(img, y, color, x0=0, x1=None):
    x1 = img.width if x1 is None else x1
    d = ImageDraw.Draw(img)
    d.line([(x0, y), (x1 - 1, y)], fill=color)


def mask_polygon(img, poly):
    """Keep only pixels inside polygon (antialiased via supersampling)."""
    w, h = img.size
    m = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(m).polygon([(x * SS, y * SS) for x, y in poly], fill=255)
    m = m.resize((w, h), Image.LANCZOS)
    a = img.getchannel("A")
    a = Image.composite(a, Image.new("L", (w, h), 0), m)
    img.putalpha(a)
    return img


# ---------------------------------------------------------------- infobar
BAR_TOP = (40, 44, 50, 199)     # ~78% opaque
BAR_BOT = (10, 12, 15, 219)     # ~86% opaque


def infobar():
    # top-left strip with slanted right edge (holds number + channel name + icons)
    w, h = 1090, 54
    img = vgrad(w, h, [(0, BAR_TOP), (1, BAR_BOT)])
    hline(img, 0, (255, 255, 255, 60))
    mask_polygon(img, [(0, 0), (w - 30, 0), (w, h), (0, h)])
    save(img, "ui", "ib_top_left.png")

    # top-right strip with slanted left edge
    w = 775
    img = vgrad(w, h, [(0, BAR_TOP), (1, BAR_BOT)])
    hline(img, 0, (255, 255, 255, 60))
    mask_polygon(img, [(30, 0), (w, 0), (w, h), (0, h)])
    save(img, "ui", "ib_top_right.png")

    # main bar 1890x170
    w, h = 1890, 170
    img = vgrad(w, h, [(0, (22, 25, 30, 205)), (0.5, (12, 14, 18, 222)), (1, (6, 7, 9, 232))])
    d = ImageDraw.Draw(img)
    d.line([(0, 0), (w, 0)], fill=(120, 170, 220, 110))
    d.line([(0, 1), (w, 1)], fill=(120, 170, 220, 40))
    # darker signal panel on the right
    panel = Image.new("RGBA", (w - 1380, h - 2), (0, 0, 0, 70))
    img.alpha_composite(panel, (1380, 1))
    d.line([(1380, 2), (1380, h - 2)], fill=(255, 255, 255, 26))
    # separator above the info line
    d.line([(280, 132), (1370, 132)], fill=(255, 255, 255, 18))
    save(img, "ui", "ib_main.png")

    # glow strip behind the channel name under the bar
    w, h = 900, 50
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    for y in range(h):
        for x in range(w):
            fx = 1 - abs((x - w / 2) / (w / 2)) ** 2
            fy = 1 - y / h
            px[x, y] = (0, 0, 0, int(150 * fx * fy))
    save(img, "ui", "ib_name_glow.png")

    # compact infobar bar (1890x120, no signal panel)
    w, h = 1890, 120
    img = vgrad(w, h, [(0, (22, 25, 30, 205)), (0.5, (12, 14, 18, 222)), (1, (6, 7, 9, 232))])
    d = ImageDraw.Draw(img)
    d.line([(0, 0), (w, 0)], fill=(120, 170, 220, 110))
    d.line([(0, 1), (w, 1)], fill=(120, 170, 220, 40))
    save(img, "ui", "ib_main_compact.png")

    # second infobar large panel (1890x700)
    w, h = 1890, 700
    img = vgrad(w, h, [(0, (22, 25, 30, 210)), (1, (6, 7, 9, 236))])
    d = ImageDraw.Draw(img)
    d.line([(0, 0), (w, 0)], fill=(120, 170, 220, 110))
    d.line([(0, h - 1), (w, h - 1)], fill=(255, 255, 255, 30))
    save(img, "ui", "sib_panel.png")


def picon_frame():
    w, h = 222, 134
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    bg = vgrad(w * SS, h * SS, [(0, (196, 201, 208, 255)), (0.36, (110, 115, 124, 255)),
                                (0.62, (42, 45, 51, 255)), (1, (18, 20, 23, 255))])
    # diagonal sheen
    sheen = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(sheen).polygon([(0, 0), (w * SS * 0.55, 0), (w * SS * 0.25, h * SS), (0, h * SS)], fill=40)
    sheen = sheen.filter(ImageFilter.GaussianBlur(30))
    white = Image.new("RGBA", (w * SS, h * SS), (255, 255, 255, 0))
    white.putalpha(sheen)
    bg.alpha_composite(white)
    big.alpha_composite(bg)
    d = ImageDraw.Draw(big)
    d.rectangle([0, 0, w * SS - 1, h * SS - 1], outline=(255, 255, 255, 110), width=SS)
    img = big.resize((w, h), Image.LANCZOS)
    save(img, "ui", "picon_bg.png")

    # sparkle overlay (drawn above the picon)
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    cx, cy = 150 * SS, 20 * SS
    glow = Image.new("L", (w * SS, h * SS), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([cx - 22 * SS, cy - 22 * SS, cx + 22 * SS, cy + 22 * SS], fill=120)
    glow = glow.filter(ImageFilter.GaussianBlur(14 * SS))
    lay = Image.new("RGBA", (w * SS, h * SS), (255, 255, 255, 0))
    lay.putalpha(glow)
    big.alpha_composite(lay)
    d = ImageDraw.Draw(big)
    for ln, wd in ((46, 2), (30, 2)):
        d.line([(cx - ln * SS, cy), (cx + ln * SS, cy)], fill=(255, 255, 255, 235), width=wd * SS // 2)
        d.line([(cx, cy - ln * SS // 2), (cx, cy + ln * SS // 2)], fill=(255, 255, 255, 235), width=wd * SS // 2)
    d.ellipse([cx - 4 * SS, cy - 4 * SS, cx + 4 * SS, cy + 4 * SS], fill=(255, 255, 255, 255))
    img = big.resize((w, h), Image.LANCZOS)
    save(img, "ui", "picon_gloss.png")


def bars():
    # event progress (glossy blue) 1060x6
    for name, w, h in (("progress", 1060, 6), ("progress_compact", 1620, 6), ("progress_sib", 1200, 8), ("progress_small", 400, 6), ("progress_mp", 1500, 8)):
        img = vgrad(w, h, [(0, BLUE_LIGHT + (255,)), (0.5, BLUE + (255,)), (1, BLUE_DARK + (255,))])
        save(img, "ui", name + ".png")
    # signal bar, segmented 220x16
    for name, w in (("signal", 220), ("signal_wide", 360)):
        h = 16
        img = vgrad(w, h, [(0, BLUE_LIGHT + (255,)), (0.45, BLUE + (255,)), (1, BLUE_DARK + (255,))])
        d = ImageDraw.Draw(img)
        seg = 56
        for x in range(seg - 4, w, seg):
            d.rectangle([x, 0, x + 3, h], fill=(0, 0, 0, 0))
        save(img, "ui", name + ".png")
        bg = Image.new("RGBA", (w, h), (255, 255, 255, 16))
        d = ImageDraw.Draw(bg)
        for x in range(seg - 4, w, seg):
            d.rectangle([x, 0, x + 3, h], fill=(0, 0, 0, 0))
        save(bg, "ui", name + "_bg.png")


def selection_bars():
    for name, w, h in (("sel_channel", 1100, 72), ("sel_menu", 680, 66), ("sel_list", 1200, 54),
                       ("sel_epg", 1100, 64), ("sel_wide", 1780, 54), ("sel_choice", 1000, 54), ("sel_panel", 1520, 90), ("sel_plugins", 1800, 100)):
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        px = img.load()
        for x in range(w):
            t = x / (w - 1)
            a = int(150 - 110 * t)
            for y in range(h):
                fy = 1 - abs((y - h / 2) / (h / 2)) * 0.25
                px[x, y] = (47, 156, 255, int(a * fy))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, 5, h - 1], fill=BLUE + (255,))
        d.line([(0, 0), (w, 0)], fill=(140, 200, 255, 90))
        d.line([(0, h - 1), (w, h - 1)], fill=(140, 200, 255, 60))
        save(img, "ui", name + ".png")


def text_icon(w, h, label, on, style):
    """Small status icons in the style of the reference infobar."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    from PIL import ImageFont
    fpath = os.environ.get("NG_FONT_BOLD")
    W, H = w * SS, h * SS
    dim = (255, 255, 255, 40)
    if style == "txt":
        border = (74, 163, 224, 255) if on else dim
        fill_top, fill_bot = ((45, 111, 158, 255), (18, 58, 87, 255)) if on else ((0, 0, 0, 0), (0, 0, 0, 0))
        g = vgrad(W, H, [(0, fill_top), (1, fill_bot)])
        big.alpha_composite(g)
        d.rectangle([0, 0, W - 1, H - 1], outline=border, width=2 * SS)
        c = (159, 212, 255, 255) if on else dim
        for i in range(3):
            y = H * (0.3 + i * 0.2)
            d.rectangle([W * 0.18, y - SS * 1.5, W * 0.82, y + SS * 1.5], fill=c)
    elif style == "sub":
        d.rectangle([0, 0, W - 1, H - 1], fill=(26, 28, 32, 255) if on else (0, 0, 0, 0),
                    outline=(214, 217, 221, 255) if on else dim, width=2 * SS)
        cols = [(226, 59, 59), (52, 179, 74), (240, 196, 25), (47, 111, 224)]
        r = 5.5 * SS
        for i, col in enumerate(cols):
            cx = W * (0.2 + i * 0.2)
            cy = H / 2 + (r * 0.6 if i % 2 else -r * 0.2)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(col + (255,)) if on else dim)
    elif style in ("box_red", "box_white"):
        if on:
            if style == "box_red":
                g = vgrad(W, H, [(0, (160, 20, 26, 150)), (1, (70, 0, 4, 150))])
                big.alpha_composite(g)
                outline, tc = (192, 39, 45, 255), (255, 58, 66, 255)
            else:
                g = vgrad(W, H, [(0, (70, 74, 80, 160)), (1, (20, 22, 26, 160))])
                big.alpha_composite(g)
                outline, tc = (214, 217, 221, 255), (240, 242, 245, 255)
        else:
            outline, tc = dim, dim
        d.rectangle([0, 0, W - 1, H - 1], outline=outline, width=2 * SS)
        font = ImageFont.truetype(fpath, int(H * 0.62))
        bb = d.textbbox((0, 0), label, font=font)
        d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], (H - (bb[3] - bb[1])) / 2 - bb[1]), label, font=font, fill=tc)
    elif style == "hd":
        c = (47, 156, 255, 255) if on else dim
        font = ImageFont.truetype(fpath, int(H * 0.62))
        bb = d.textbbox((0, 0), label, font=font)
        tw = bb[2] - bb[0]
        # slanted italic look via affine shear
        txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(txt).text(((W - tw) / 2 - bb[0], -bb[1] + H * 0.02), label, font=font, fill=c)
        txt = txt.transform(txt.size, Image.AFFINE, (1, 0.22, -H * 0.1, 0, 1, 0), Image.BICUBIC)
        big.alpha_composite(txt)
        d.rounded_rectangle([W * 0.12, H * 0.68, W * 0.88, H * 0.98], radius=3 * SS, fill=c)
        f2 = ImageFont.truetype(fpath, int(H * 0.24))
        bb = d.textbbox((0, 0), "TV", font=f2)
        d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], H * 0.83 - (bb[3] - bb[1]) / 2 - bb[1]), "TV",
               font=f2, fill=(255, 255, 255, 255) if on else (0, 0, 0, 0))
    elif style == "dolby":
        c = (240, 242, 245, 255) if on else (255, 255, 255, 34)
        # double-D mark + word
        r = H * 0.36
        cy = H / 2
        d.rectangle([SS * 2, cy - r, SS * 2 + r * 1.6, cy + r], outline=c, width=2 * SS)
        d.pieslice([SS * 2 - r * 0.2, cy - r * 0.75, SS * 2 + r * 1.2, cy + r * 0.75], 270, 90, fill=c)
        font = ImageFont.truetype(fpath, int(H * 0.5))
        d.text((SS * 2 + r * 1.9, cy - H * 0.3), label, font=font, fill=c)
    elif style == "rec":
        c = (255, 60, 60, 255) if on else dim
        r = H * 0.28
        d.ellipse([SS * 3, H / 2 - r, SS * 3 + 2 * r, H / 2 + r], fill=c)
        font = ImageFont.truetype(fpath, int(H * 0.55))
        d.text((SS * 3 + 2 * r + SS * 4, H / 2 - H * 0.33), label, font=font, fill=c)
    img = big.resize((w, h), Image.LANCZOS)
    return img


def status_icons():
    specs = [
        ("txt", 64, 40, "TXT", "box_white"),
        ("sub", 64, 40, "SUB", "box_white"),
        ("dolby", 120, 40, "DOLBY", "dolby"),
        ("wide", 64, 40, "16:9", "box_red"),
        ("hd", 64, 40, "HD", "hd"),
        ("uhd", 64, 40, "4K", "hd"),
        ("crypt", 56, 40, "CA", "box_white"),
        ("iptv", 76, 40, "IPTV", "box_white"),
        ("rec", 96, 40, "REC", "rec"),
    ]
    for name, w, h, label, style in specs:
        save(text_icon(w, h, label, True, style), "icons", "ib_%s_on.png" % name)
        save(text_icon(w, h, label, False, style), "icons", "ib_%s_off.png" % name)


def buttons():
    cols = {"red": (226, 40, 40), "green": (40, 170, 70), "yellow": (232, 186, 20), "blue": (32, 110, 230)}
    for name, c in cols.items():
        s = 30
        big = Image.new("RGBA", (s * SS, s * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        d.ellipse([SS, SS, (s - 1) * SS, (s - 1) * SS], outline=c + (255,), width=5 * SS)
        save(big.resize((s, s), Image.LANCZOS), "buttons", name + ".png")
        # wide pill used in menus/footers
        w, h = 220, 6
        img = vgrad(w, h, [(0, lerp(c, (255, 255, 255), 0.35) + (255,)), (1, lerp(c, (0, 0, 0), 0.3) + (255,))])
        save(img, "buttons", name + "_bar.png")


def pills():
    """Coloured button plates; the label is drawn centred on top by the skin."""
    cols = {"red": (200, 36, 40), "green": (32, 150, 64), "yellow": (214, 168, 12), "blue": (30, 96, 214)}
    for name, c in cols.items():
        for suffix, w, h in (("pill", 400, 50), ("pill_m", 330, 50), ("pill_s", 240, 50)):
            big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
            g = vgrad(w * SS, h * SS, [(0, lerp(c, (255, 255, 255), 0.28) + (235,)), (0.5, c + (235,)), (1, lerp(c, (0, 0, 0), 0.35) + (240,))])
            m = Image.new("L", (w * SS, h * SS), 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=10 * SS, fill=255)
            g.putalpha(Image.composite(g.getchannel("A"), Image.new("L", g.size, 0), m))
            big.alpha_composite(g)
            ImageDraw.Draw(big).rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=10 * SS, outline=lerp(c, (255, 255, 255), 0.5) + (150,), width=SS * 2)
            save(big.resize((w, h), Image.LANCZOS), "buttons", "%s_%s.png" % (name, suffix))


def weather_icons():
    s = 64

    def canvas():
        return Image.new("RGBA", (s * SS, s * SS), (0, 0, 0, 0))

    def sun(img, cx, cy, r):
        d = ImageDraw.Draw(img)
        for i in range(8):
            a = i * math.pi / 4
            d.line([(cx + math.cos(a) * r * 1.35, cy + math.sin(a) * r * 1.35),
                    (cx + math.cos(a) * r * 1.75, cy + math.sin(a) * r * 1.75)], fill=(246, 178, 27, 255), width=int(r * 0.22))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(246, 178, 27, 255))
        d.ellipse([cx - r * 0.7, cy - r * 0.7, cx + r * 0.7, cy + r * 0.7], fill=(255, 211, 77, 255))

    def moon(img, cx, cy, r):
        m = Image.new("L", img.size, 0)
        md = ImageDraw.Draw(m)
        md.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
        md.ellipse([cx - r * 0.35, cy - r * 1.15, cx + r * 1.5, cy + r * 0.6], fill=0)
        lay = Image.new("RGBA", img.size, (233, 230, 200, 255))
        lay.putalpha(m)
        img.alpha_composite(lay)

    def cloud(img, x, y, w, col=(233, 237, 242, 255), outline=(154, 166, 178, 255)):
        d = ImageDraw.Draw(img)
        h = w * 0.55
        parts = [(x + w * 0.05, y + h * 0.45, x + w * 0.45, y + h),
                 (x + w * 0.2, y + h * 0.05, x + w * 0.7, y + h * 0.95),
                 (x + w * 0.5, y + h * 0.3, x + w * 0.98, y + h)]
        for p in parts:
            d.ellipse([p[0] - SS, p[1] - SS, p[2] + SS, p[3] + SS], fill=outline)
        d.rectangle([x + w * 0.2, y + h * 0.6, x + w * 0.8, y + h + SS], fill=outline)
        for p in parts:
            d.ellipse(p, fill=col)
        d.rectangle([x + w * 0.22, y + h * 0.62, x + w * 0.78, y + h], fill=col)

    def drops(img, x, y, w, col, n=3, flake=False):
        d = ImageDraw.Draw(img)
        for i in range(n):
            cx = x + w * (0.2 + i * 0.3)
            if flake:
                r = 4 * SS
                d.ellipse([cx - r, y - r, cx + r, y + r], fill=col)
            else:
                d.line([(cx + 3 * SS, y - 5 * SS), (cx - 3 * SS, y + 6 * SS)], fill=col, width=4 * SS)

    S = s * SS
    icons = {}
    img = canvas(); sun(img, S / 2, S / 2, S * 0.2); icons["clear_day"] = img
    img = canvas(); moon(img, S / 2, S / 2, S * 0.28); icons["clear_night"] = img
    img = canvas(); sun(img, S * 0.38, S * 0.36, S * 0.16); cloud(img, S * 0.22, S * 0.42, S * 0.72); icons["partly_day"] = img
    img = canvas(); moon(img, S * 0.38, S * 0.34, S * 0.2); cloud(img, S * 0.22, S * 0.42, S * 0.72); icons["partly_night"] = img
    img = canvas(); cloud(img, S * 0.3, S * 0.18, S * 0.62, (170, 178, 188, 255), (110, 118, 128, 255)); cloud(img, S * 0.08, S * 0.36, S * 0.8); icons["cloudy"] = img
    img = canvas(); cloud(img, S * 0.1, S * 0.18, S * 0.8)
    d = ImageDraw.Draw(img)
    for i in range(3):
        y = S * (0.72 + i * 0.09)
        d.line([(S * 0.15, y), (S * 0.85, y)], fill=(200, 205, 212, 255), width=4 * SS)
    icons["fog"] = img
    img = canvas(); cloud(img, S * 0.1, S * 0.12, S * 0.8); drops(img, S * 0.15, S * 0.8, S * 0.7, (90, 170, 255, 255)); icons["rain"] = img
    img = canvas(); cloud(img, S * 0.1, S * 0.12, S * 0.8); drops(img, S * 0.15, S * 0.8, S * 0.7, (255, 255, 255, 255), flake=True); icons["snow"] = img
    img = canvas(); cloud(img, S * 0.1, S * 0.1, S * 0.8, (150, 158, 170, 255), (90, 96, 106, 255))
    d = ImageDraw.Draw(img)
    d.polygon([(S * 0.52, S * 0.56), (S * 0.38, S * 0.8), (S * 0.5, S * 0.8), (S * 0.42, S * 0.98), (S * 0.66, S * 0.7), (S * 0.53, S * 0.7), (S * 0.62, S * 0.56)], fill=(255, 210, 40, 255))
    icons["thunder"] = img
    img = canvas()
    d = ImageDraw.Draw(img)
    d.ellipse([S * 0.3, S * 0.3, S * 0.7, S * 0.7], outline=(160, 166, 175, 255), width=4 * SS)
    icons["na"] = img
    for name, im in icons.items():
        save(im.resize((s, s), Image.LANCZOS), "weather", name + ".png")


def line_icon(draw_fn, s=56, color=(220, 228, 236, 255)):
    big = Image.new("RGBA", (s * SS, s * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    draw_fn(d, s * SS, color, 3 * SS)
    return big.resize((s, s), Image.LANCZOS)


def menu_icons():
    def setup(d, S, c, w):
        cx = cy = S / 2
        for i in range(8):
            a = i * math.pi / 4
            d.line([(cx + math.cos(a) * S * 0.24, cy + math.sin(a) * S * 0.24), (cx + math.cos(a) * S * 0.38, cy + math.sin(a) * S * 0.38)], fill=c, width=int(w * 2.2))
        d.ellipse([cx - S * 0.27, cy - S * 0.27, cx + S * 0.27, cy + S * 0.27], outline=c, width=w)
        d.ellipse([cx - S * 0.1, cy - S * 0.1, cx + S * 0.1, cy + S * 0.1], outline=c, width=w)

    def apps(d, S, c, w):
        for gx in (0.18, 0.56):
            for gy in (0.18, 0.56):
                d.rounded_rectangle([S * gx, S * gy, S * (gx + 0.26), S * (gy + 0.26)], radius=S * 0.05, outline=c, width=w)

    def plugins(d, S, c, w):
        d.rounded_rectangle([S * 0.2, S * 0.3, S * 0.7, S * 0.8], radius=S * 0.05, outline=c, width=w)
        d.ellipse([S * 0.37, S * 0.12, S * 0.53, S * 0.3], outline=c, width=w)
        d.ellipse([S * 0.7, S * 0.47, S * 0.86, S * 0.63], outline=c, width=w)

    def timer(d, S, c, w):
        d.ellipse([S * 0.18, S * 0.22, S * 0.82, S * 0.86], outline=c, width=w)
        d.line([(S * 0.5, S * 0.54), (S * 0.5, S * 0.36)], fill=c, width=w)
        d.line([(S * 0.5, S * 0.54), (S * 0.63, S * 0.64)], fill=c, width=w)
        d.line([(S * 0.38, S * 0.12), (S * 0.62, S * 0.12)], fill=c, width=w)

    def backup(d, S, c, w):
        d.rounded_rectangle([S * 0.18, S * 0.2, S * 0.82, S * 0.8], radius=S * 0.06, outline=c, width=w)
        d.line([(S * 0.5, S * 0.32), (S * 0.5, S * 0.62)], fill=c, width=w)
        d.line([(S * 0.38, S * 0.5), (S * 0.5, S * 0.64), (S * 0.62, S * 0.5)], fill=c, width=w)

    def info(d, S, c, w):
        d.ellipse([S * 0.14, S * 0.14, S * 0.86, S * 0.86], outline=c, width=w)
        d.line([(S * 0.5, S * 0.44), (S * 0.5, S * 0.7)], fill=c, width=int(w * 1.3))
        d.ellipse([S * 0.46, S * 0.28, S * 0.54, S * 0.36], fill=c)

    def scart(d, S, c, w):
        d.rounded_rectangle([S * 0.12, S * 0.25, S * 0.88, S * 0.72], radius=S * 0.05, outline=c, width=w)
        d.line([(S * 0.36, S * 0.84), (S * 0.64, S * 0.84)], fill=c, width=w)

    def power(d, S, c, w):
        d.arc([S * 0.18, S * 0.2, S * 0.82, S * 0.84], 300, 240, fill=c, width=w)
        d.line([(S * 0.5, S * 0.12), (S * 0.5, S * 0.48)], fill=c, width=w)

    def default(d, S, c, w):
        d.rounded_rectangle([S * 0.2, S * 0.2, S * 0.8, S * 0.8], radius=S * 0.08, outline=c, width=w)
        d.line([(S * 0.36, S * 0.5), (S * 0.64, S * 0.5)], fill=c, width=w)

    for key, fn in (("setup", setup), ("blackhole_extra", apps), ("plugin_selection", plugins),
                    ("timermenu", timer), ("backupscreen", backup), ("information", info),
                    ("scart_switch", scart), ("shutdown", power), ("default", default)):
        save(line_icon(fn), "menu", key + ".png")


def epg_graphics():
    def block(fill_top, fill_bot, border=None, w=240, h=60):
        img = vgrad(w, h, [(0, fill_top), (1, fill_bot)])
        if border:
            ImageDraw.Draw(img).rectangle([0, 0, w - 1, h - 1], outline=border, width=2)
        return img
    dark = ((30, 34, 40, 210), (18, 20, 24, 225))
    now = ((40, 60, 84, 215), (24, 36, 52, 230))
    sel = ((70, 170, 255, 235), (14, 90, 190, 240))
    rec = ((150, 30, 36, 220), (90, 12, 18, 230))
    zap = ((40, 120, 70, 220), (20, 70, 40, 230))
    save(block(*dark), "epg", "OtherEvent.png")
    save(block(*now), "epg", "CurrentEvent.png")
    save(block(*sel), "epg", "SelectedEvent.png")
    save(block(*sel, border=(160, 210, 255, 255)), "epg", "SelectedCurrentEvent.png")
    save(block(*rec), "epg", "RecordEvent.png")
    save(block(*rec, border=(160, 210, 255, 255)), "epg", "SelectedRecordEvent.png")
    save(block(*zap), "epg", "ZapEvent.png")
    save(block(*zap, border=(160, 210, 255, 255)), "epg", "SelectedZapEvent.png")
    save(block((24, 27, 32, 225), (14, 16, 19, 235)), "epg", "OtherService.png")
    save(block((30, 70, 120, 230), (16, 40, 72, 240)), "epg", "CurrentService.png")
    for side, size in (("Top", (240, 1)), ("Bottom", (240, 1)), ("Left", (1, 60)), ("Right", (1, 60))):
        save(Image.new("RGBA", size, (0, 0, 0, 160)), "epg", "Border%s.png" % side)
        save(Image.new("RGBA", size, (160, 210, 255, 255)), "epg", "SelectedBorder%s.png" % side)
    for name, c in (("information", (180, 190, 200, 255)), ("SelectedInformation", (255, 255, 255, 255))):
        def ic(d, S, col, w, c=c):
            d.ellipse([S * 0.1, S * 0.1, S * 0.9, S * 0.9], outline=c, width=w)
            d.line([(S * 0.5, S * 0.45), (S * 0.5, S * 0.72)], fill=c, width=w)
            d.ellipse([S * 0.45, S * 0.26, S * 0.55, S * 0.36], fill=c)
        save(line_icon(ic, 20), "epg", name + ".png")
    # time line marker
    img = Image.new("RGBA", (3, 800), (255, 80, 80, 230))
    save(img, "epg", "timeline-now.png")
    img = Image.new("RGBA", (1, 800), (255, 255, 255, 40))
    save(img, "epg", "timeline.png")


def picon_default():
    w, h = 220, 132
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    S = SS
    c = (230, 236, 242, 220)
    d.rounded_rectangle([60 * S, 26 * S, 160 * S, 92 * S], radius=6 * S, outline=c, width=4 * S)
    d.line([(90 * S, 104 * S), (130 * S, 104 * S)], fill=c, width=4 * S)
    d.line([(96 * S, 18 * S), (110 * S, 26 * S), (124 * S, 18 * S)], fill=c, width=3 * S)
    save(big.resize((w, h), Image.LANCZOS), "picon_default.png")


def misc():
    # vertical scrollbar slider for lists
    save(vgrad(6, 100, [(0, BLUE_LIGHT + (255,)), (1, BLUE_DARK + (255,))]), "ui", "scroll_slider.png")
    # poster placeholder frame shadow
    w, h = 200, 300
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], outline=(255, 255, 255, 70), width=1)
    save(img, "ui", "poster_frame.png")
    # volume
    save(vgrad(500, 14, [(0, BLUE_LIGHT + (255,)), (0.5, BLUE + (255,)), (1, BLUE_DARK + (255,))]), "ui", "volume.png")
    # mute icon
    def mute(d, S, c, w):
        d.polygon([(S * 0.14, S * 0.38), (S * 0.3, S * 0.38), (S * 0.5, S * 0.2), (S * 0.5, S * 0.8), (S * 0.3, S * 0.62), (S * 0.14, S * 0.62)], outline=c, width=w)
        d.line([(S * 0.62, S * 0.36), (S * 0.86, S * 0.64)], fill=(255, 80, 80, 255), width=w)
        d.line([(S * 0.86, S * 0.36), (S * 0.62, S * 0.64)], fill=(255, 80, 80, 255), width=w)
    img = line_icon(mute, 64)
    bg = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    big = Image.new("RGBA", (96 * SS, 96 * SS), (0, 0, 0, 0))
    ImageDraw.Draw(big).ellipse([0, 0, 96 * SS - 1, 96 * SS - 1], fill=(10, 12, 15, 210), outline=(120, 170, 220, 160), width=2 * SS)
    bg = big.resize((96, 96), Image.LANCZOS)
    bg.alpha_composite(img, (16, 16))
    save(bg, "ui", "mute.png")


def windowstyle():
    # borderset for screens that come from the default skin (title bar + thin frame)
    top_h = 56
    save(vgrad(1, top_h, [(0, (34, 38, 44, 240)), (1, (16, 18, 22, 245))]), "ws", "top.png")
    tl = vgrad(4, top_h, [(0, (34, 38, 44, 240)), (1, (16, 18, 22, 245))])
    ImageDraw.Draw(tl).line([(0, 0), (0, top_h)], fill=(120, 170, 220, 120))
    save(tl, "ws", "topleft.png")
    save(tl.transpose(Image.FLIP_LEFT_RIGHT), "ws", "topright.png")
    side = Image.new("RGBA", (4, 1), (16, 18, 22, 245))
    ImageDraw.Draw(side).point((0, 0), fill=(120, 170, 220, 120))
    save(side, "ws", "left.png")
    save(side.transpose(Image.FLIP_LEFT_RIGHT), "ws", "right.png")
    bot = Image.new("RGBA", (1, 4), (16, 18, 22, 245))
    ImageDraw.Draw(bot).point((0, 3), fill=(120, 170, 220, 120))
    save(bot, "ws", "bottom.png")
    corner = Image.new("RGBA", (4, 4), (16, 18, 22, 245))
    save(corner, "ws", "bottomleft.png")
    save(corner, "ws", "bottomright.png")


def msgbox_icons():
    # order = MessageBox.TYPE_YESNO, TYPE_INFO, TYPE_WARNING, TYPE_ERROR, TYPE_MESSAGE
    specs = [("question", (47, 156, 255), "?"), ("info", (47, 156, 255), "i"), ("warning", (242, 201, 76), "!"),
             ("error", (255, 90, 90), "x"), ("message", (154, 163, 174), "i")]
    from PIL import ImageFont
    font = ImageFont.truetype(os.environ.get("NG_FONT_BOLD"), 36 * SS)
    for name, col, sym in specs:
        s = 53
        big = Image.new("RGBA", (s * SS, s * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        d.ellipse([2 * SS, 2 * SS, (s - 2) * SS, (s - 2) * SS], outline=col + (255,), width=3 * SS)
        bb = d.textbbox((0, 0), sym, font=font)
        d.text(((s * SS - (bb[2] - bb[0])) / 2 - bb[0], (s * SS - (bb[3] - bb[1])) / 2 - bb[1]), sym, font=font, fill=col + (255,))
        save(big.resize((s, s), Image.LANCZOS), "icons", "msg_%s.png" % name)


def stars():
    w, h = 200, 36
    for name, top, bot in (("stars", (255, 214, 90, 255), (232, 160, 20, 255)), ("stars_bg", (120, 126, 136, 150), (90, 96, 106, 150))):
        big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        m = Image.new("L", (w * SS, h * SS), 0)
        d = ImageDraw.Draw(m)
        r_out, r_in = h * SS * 0.48, h * SS * 0.2
        for i in range(5):
            cx, cy = (i * 40 + 20) * SS, h * SS / 2
            pts = []
            for k in range(10):
                a = -math.pi / 2 + k * math.pi / 5
                r = r_out if k % 2 == 0 else r_in
                pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
            d.polygon(pts, fill=255)
        g = vgrad(w * SS, h * SS, [(0, top), (1, bot)])
        g.putalpha(Image.composite(g.getchannel("A"), Image.new("L", g.size, 0), m))
        big.alpha_composite(g)
        save(big.resize((w, h), Image.LANCZOS), "ui", name + ".png")


def noposter_heat():
    from PIL import ImageFont
    w, h = 300, 450
    img = vgrad(w, h, [(0, (40, 44, 52, 235)), (1, (16, 18, 22, 240))])
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], outline=(255, 255, 255, 50), width=2)
    cx, cy = w // 2, 180
    for i, a in enumerate((90, 140, 190)):
        d.polygon([(cx - 60, cy - 20 + i * 22), (cx, cy - 50 + i * 22), (cx + 60, cy - 20 + i * 22), (cx, cy + 10 + i * 22)], outline=(150, 158, 170, a), width=3)
    f = ImageFont.truetype(os.environ["NG_FONT_ARABIC"], 34, layout_engine=ImageFont.Layout.RAQM)
    t = "لا يوجد بوستر"
    tw = d.textlength(t, font=f)
    d.text(((w - tw) / 2, 300), t, font=f, fill=(170, 178, 190, 255))
    save(img, "ui", "noposter.png")
    # time bar: green -> yellow -> red
    w, h = 1100, 10
    img = Image.new("RGBA", (w, h))
    px = img.load()
    stops = [(0, (60, 200, 90)), (0.5, (240, 200, 40)), (1, (230, 60, 50))]
    for x in range(w):
        t = x / (w - 1)
        for i in range(len(stops) - 1):
            if stops[i][0] <= t <= stops[i + 1][0]:
                c = lerp(stops[i][1], stops[i + 1][1], (t - stops[i][0]) / (stops[i + 1][0] - stops[i][0]))
        for y in range(h):
            k = 1.15 - 0.3 * y / (h - 1)
            px[x, y] = tuple(min(255, int(v * k)) for v in c) + (255,)
    save(img, "ui", "progress_heat.png")


def popup_icons():
    """Icons of the secondary popups (2.4): PVR state, lock, cam start, unhandled key."""
    from PIL import ImageFont
    fpath = os.environ.get("NG_FONT_BOLD")
    S = 64 * SS
    white = (240, 242, 245, 255)
    acc = BLUE + (255,)

    def canvas():
        return Image.new("RGBA", (S, S), (0, 0, 0, 0))

    def ring(d, col):
        d.ellipse([SS * 2, SS * 2, S - SS * 2, S - SS * 2], outline=col, width=3 * SS)

    def tri(d, x0, x1, col, flip=False):
        c = S / 2
        h = (x1 - x0) * 0.62
        pts = [(x0, c - h), (x1, c), (x0, c + h)] if not flip else [(x1, c - h), (x0, c), (x1, c + h)]
        d.polygon(pts, fill=col)

    def done(img, name):
        save(img.resize((64, 64), Image.LANCZOS), "icons", name)

    # 0 play, 1 pause, 2 end, 3 ff, 4 rew, 5 slow, 6 nothing
    for i, kind in enumerate(("play", "pause", "end", "ff", "rew", "slow", "none")):
        img = canvas(); d = ImageDraw.Draw(img)
        if kind != "none":
            ring(d, acc)
        if kind == "play":
            tri(d, S * 0.38, S * 0.72, white)
        elif kind == "pause":
            d.rectangle([S * 0.34, S * 0.3, S * 0.45, S * 0.7], fill=white)
            d.rectangle([S * 0.55, S * 0.3, S * 0.66, S * 0.7], fill=white)
        elif kind == "end":
            d.rectangle([S * 0.33, S * 0.33, S * 0.67, S * 0.67], fill=white)
        elif kind == "ff":
            tri(d, S * 0.26, S * 0.5, white); tri(d, S * 0.5, S * 0.74, white)
        elif kind == "rew":
            tri(d, S * 0.26, S * 0.5, white, True); tri(d, S * 0.5, S * 0.74, white, True)
        elif kind == "slow":
            d.rectangle([S * 0.3, S * 0.32, S * 0.38, S * 0.68], fill=white)
            tri(d, S * 0.44, S * 0.72, white)
        done(img, "pvr_%d.png" % i)

    # cam start: three spinner frames and a check mark
    for i in range(3):
        img = canvas(); d = ImageDraw.Draw(img)
        d.ellipse([SS * 4, SS * 4, S - SS * 4, S - SS * 4], outline=(255, 255, 255, 40), width=5 * SS)
        d.arc([SS * 4, SS * 4, S - SS * 4, S - SS * 4], i * 120 - 90, i * 120 + 30, fill=acc, width=5 * SS)
        done(img, "camstart_%d.png" % i)
    img = canvas(); d = ImageDraw.Draw(img)
    d.ellipse([SS * 4, SS * 4, S - SS * 4, S - SS * 4], outline=(60, 200, 90, 255), width=5 * SS)
    d.line([(S * 0.3, S * 0.52), (S * 0.45, S * 0.66), (S * 0.72, S * 0.36)], fill=(60, 200, 90, 255), width=6 * SS, joint="curve")
    done(img, "camstart_3.png")

    # lock state for the positioner
    for name, col in (("lock_on", (60, 200, 90, 255)), ("lock_off", (255, 255, 255, 50))):
        img = canvas(); d = ImageDraw.Draw(img)
        d.rounded_rectangle([S * 0.24, S * 0.46, S * 0.76, S * 0.86], radius=4 * SS, fill=col)
        d.arc([S * 0.32, S * 0.16, S * 0.68, S * 0.62], 180, 360, fill=col, width=5 * SS)
        d.line([(S * 0.32, S * 0.39), (S * 0.32, S * 0.48)], fill=col, width=5 * SS)
        d.line([(S * 0.68, S * 0.39), (S * 0.68, S * 0.48)], fill=col, width=5 * SS)
        done(img, name + ".png")

    # left / right chevrons (cam bar)
    for name, flip in (("arrow_left", True), ("arrow_right", False)):
        img = Image.new("RGBA", (40 * SS, 48 * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        pts = [(12 * SS, 8 * SS), (30 * SS, 24 * SS), (12 * SS, 40 * SS)]
        if flip:
            pts = [(40 * SS - x, y) for x, y in pts]
        d.line(pts, fill=acc, width=6 * SS, joint="curve")
        save(img.resize((40, 48), Image.LANCZOS), "icons", name + ".png")

    # unhandled key
    img = canvas(); d = ImageDraw.Draw(img)
    d.ellipse([SS * 2, SS * 2, S - SS * 2, S - SS * 2], fill=(20, 24, 30, 220), outline=(240, 196, 25, 255), width=3 * SS)
    font = ImageFont.truetype(fpath, int(S * 0.6))
    bb = d.textbbox((0, 0), "?", font=font)
    d.text(((S - (bb[2] - bb[0])) / 2 - bb[0], (S - (bb[3] - bb[1])) / 2 - bb[1]), "?", font=font, fill=(240, 196, 25, 255))
    done(img, "unhandled_key.png")


def film_shade():
    """film page: dark on the left (text) and at the bottom (cast), the backdrop shows on the right"""
    W, H = 480, 270
    img = Image.new("RGBA", (W, H))
    px = img.load()
    for y in range(H):
        for x in range(W):
            a = 235 - 170 * min(1, x / (W - 1) * 1.25)
            b = y / (H - 1)
            if b > 0.55:
                a = max(a, 65 + 175 * ((b - 0.55) / 0.45) ** 1.3)
            px[x, y] = (6, 7, 9, int(max(0, min(255, a))))
    save(img, "ui", "film_shade.png")


if __name__ == "__main__":
    film_shade()
    noposter_heat()
    stars()
    pills()
    msgbox_icons()
    windowstyle()
    infobar()
    picon_frame()
    bars()
    selection_bars()
    status_icons()
    popup_icons()
    buttons()
    weather_icons()
    menu_icons()
    epg_graphics()
    picon_default()
    misc()
    print("done")
