"""Render Week 2 locally: uv run --with pillow --with 'fonttools[woff]' python instagram/stories/render-week-02.py."""

import base64
import re
from functools import cache
from io import BytesIO
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
CAROUSEL = ROOT.parent / "carousels/W01-D01-IG-C/slides"
FONT_SOURCE = ROOT.parent / "reels/W01-D01-IG-R/scene.html"
SIZE = (1080, 1920)
SAFE = (88, 264, 992, 1536)
SHEET_SIZE = (1440, 1006)
WARM, PAPER, DARK = "#f7f5ef", "#fafaf8", "#20211e"
INK, RED, MUTED = "#1a1a18", "#bf2e1a", "#5c5a54"
RULE, PEACH, SHEET, CORAL = "#e8e6df", "#f2e5dc", "#eae7df", "#f3a28e"
DISPLAY, BODY = "Plus Jakarta Sans", "Inter"
STICKER_AREA = {
    "Poll": (186, 972, 894, 1350),
    "Question": (186, 972, 894, 1350),
    "Link": (230, 1072, 850, 1260),
}
TOPICS = (
    "Scope creep", "Revision rounds", "Quote assumptions", "Rush requests",
    "Retainer billing", "Handoff formats", "The verbal yes",
)
HIGHLIGHTS = (
    "the favors add up.", "fourth round", "copywriting is included", "pull in delivery",
    "billing in arrears", "editable files", "different price.",
)


@cache
def face(family):
    css = FONT_SOURCE.read_text(encoding="utf-8")
    blocks = re.findall(r"@font-face\s*\{([^}]+)\}", css)
    block = next(part for part in blocks if f"'{family}'" in part and "U+0000-00FF" in part)
    data = re.search(r"base64,([^)]*)", block)[1]
    result = BytesIO()
    with TTFont(BytesIO(base64.b64decode(data))) as source:
        source.flavor = None
        source.save(result)
    return result.getvalue()


@cache
def font(size, weight, family):
    result = ImageFont.truetype(BytesIO(face(family)), size)
    result.set_variation_by_axes([weight])
    return result


@cache
def rupee_font(size, weight):
    for name in ("DejaVuSans-Bold.ttf" if weight >= 650 else "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Arial.ttf"):
        try:
            candidate = ImageFont.truetype(name, size)
        except OSError:
            continue
        glyph = candidate.getmask("₹")
        if glyph.getbbox() and bytes(glyph) != bytes(candidate.getmask("\U0010ffff")):
            return candidate
    raise RuntimeError("Install a local font with the rupee sign (such as DejaVu Sans).")


def runs(value, size, weight, family, color=INK, emphasis=(), accent=RED):
    edges = [0, *(edge for span in emphasis for edge in span), len(value)]
    parts = [value[start:end] for start, end in zip(edges, edges[1:])]
    for i, part in enumerate(parts):
        for item in re.split("(₹)", part):
            if item:
                use_font = rupee_font(size, weight) if item == "₹" else font(size, weight, family)
                yield item, use_font, accent if i % 2 else color


def text(draw, x, baseline, value, size, weight=500, family=BODY, color=INK,
         align="left", emphasis=(), accent=RED, width=None):
    parts = list(runs(value, size, weight, family, color, emphasis, accent))
    advance = sum(use_font.getlength(item) for item, use_font, _ in parts)
    if width is not None and advance > width:
        raise ValueError(f"Text does not fit {width}px: {value}")
    x -= advance / 2 if align == "center" else advance if align == "right" else 0
    for item, use_font, ink in parts:
        draw.text((x, baseline), item, font=use_font, fill=ink, anchor="ls")
        x += use_font.getlength(item)


def wrap(value, size, weight, family, width):
    lines = []
    line = ""
    for word in value.split():
        candidate = f"{line} {word}".strip()
        if line and sum(f.getlength(item) for item, f, _ in runs(candidate, size, weight, family)) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    return [*lines, line]


def paragraph(draw, x, top, value, width, size, weight=500, family=BODY, color=INK,
              emphasis=(), accent=RED, line_height=None, align="left"):
    step = line_height or round(size * 1.27)
    lines = wrap(value, size, weight, family, width)
    marked = "|".join(re.escape(phrase) for phrase in emphasis)
    spans = [match.span() for match in re.finditer(marked, value)] if marked else []
    offset = 0
    for i, line in enumerate(lines):
        start = value.index(line, offset)
        offset = start + len(line)
        highlights = [(max(left, start) - start, min(right, offset) - start)
                      for left, right in spans if right > start and left < offset]
        text(draw, x, top + size + i * step, line, size, weight, family, color, align, highlights, accent, width)
    return top + step * len(lines)


def pill(draw, x, top, value, fill=PEACH, color=RED):
    width = sum(f.getlength(item) for item, f, _ in runs(value, 24, 700, BODY))
    draw.rounded_rectangle((x, top, x + width + 34, top + 44), 10, fill)
    text(draw, x + 17, top + 30, value, 24, 700, color=color)


@cache
def logo(variant):
    name, bounds = ("contact-sheet.png", (1277, 66, 1400, 95)) if variant == "sheet" else (
        f"slide-0{variant}.png", (88, 64, 252, 103),
    )
    with Image.open(CAROUSEL / name) as source:
        return source.convert("RGB").crop(bounds)


def chrome(canvas, day, index, total, variant):
    draw = ImageDraw.Draw(canvas)
    muted, rule = ("#d5d3c9", "#41433c") if variant == 6 else (MUTED, RULE)
    canvas.paste(logo(variant), (88, 275))
    text(draw, 991, 307, f"Proposals and scope  ·  {day:02}", 25, 600, color=muted, align="right")
    draw.line((88, 342, 991, 342), rule, 2)
    draw.line((88, 1458, 991, 1458), rule, 2)
    text(draw, 89, 1504, "@omako.app", 25, 600, color=muted)
    text(draw, 991, 1504, f"{index:02} / {total:02}", 25, 600, color=muted, align="right")
    for i in range(total):
        x = 540 - (total * 29 - 7) // 2 + i * 29
        color = (CORAL if variant == 6 else RED) if i + 1 == index else rule
        draw.rounded_rectangle((x, 1491, x + 21, 1496), 3, color)
    return draw


def kicker(draw, value, color=RED):
    draw.line((88, 444, 120, 444), color, 3)
    text(draw, 133, 452, value.upper(), 26, 750, color=color)


def card(draw, box, fill="#ffffff"):
    draw.rounded_rectangle(box, 25, fill=fill, outline=RULE, width=2)


def row(draw, x, top, label, value, width, emphasis=(), color=MUTED):
    text(draw, x, top + 23, label, 26, 700, color=color)
    return paragraph(draw, x, top + 34, value, width, 35, 600, emphasis=emphasis)


def compact_rows(draw, top, rows, accents=(), colored=()):
    for i, (label, value) in enumerate(rows):
        if i:
            draw.line((120, top - 14, 960, top - 14), RULE, 2)
        emphasis = (accents[i],) if i < len(accents) and accents[i] else ()
        top = row(draw, 120, top, label, value, 838, emphasis, RED if i in colored else MUTED) + 32


def worked_example(draw, day, body):
    sample = re.search(r"^\*\*(Illustrative fictional example)\*\* · (.+)$", body, re.M)
    name, city, project = sample[2].split(" · ", 2)
    bullets = re.findall(r"^- (.+)$", body, re.M)
    kicker(draw, "Worked example")
    text(draw, 90, 536, f"{name} · {city}", 57, 800, DISPLAY, width=900)
    text(draw, 90, 602, project, 37, color=MUTED, width=900)
    pill(draw, 89, 635, sample[1], fill="#eeeadf", color=INK)
    top = 751

    if day == 1:
        quote = bullets[0]
        draw.polygon(((121, 1028), (121, 1125), (196, 1089)), fill=PEACH)
        card(draw, (88, top, 959, 1098), PEACH)
        paragraph(draw, 126, top + 34, quote, 791, 43, 650,
                  emphasis=("Story layout", "keep the pack", "add the layout", "₹2,000."))
        return

    if day == 5:
        card(draw, (88, top, 991, top + 121), "#f3f0e8")
        row(draw, 120, top + 17, "Work covered", bullets[0], 838)
        y = top + 141
        for bullet in bullets[1:]:
            label, value = bullet.split(": ", 1)
            height = max(130, 66 + round(35 * 1.27) * len(wrap(value, 35, 600, BODY, 748)))
            card(draw, (88, y, 991, y + height))
            draw.line((123, y + 57, 181, y + 57), RED, 2)
            for x in (123, 181):
                draw.ellipse((x - 5, y + 52, x + 5, y + 62), fill=RED)
            row(draw, 209, y + 16, label, value, 748, color=RED)
            y += height + 17
        return

    rows = [bullet.split(": ", 1) for bullet in bullets]
    if day == 6:
        for i, (label, value) in enumerate(rows[:2]):
            y = top + i * 147
            card(draw, (88, y, 991, y + 130))
            draw.rounded_rectangle((119, y + 24, 185, y + 90), 13, PEACH)
            draw.rectangle((139, y + 37, 165, y + 77), outline=RED, width=2)
            draw.line((145, y + 55, 159, y + 55), RED, 2)
            draw.line((145, y + 62, 159, y + 62), RED, 2)
            row(draw, 209, y + 17, label, value, 748, ("no editable files",))
        row(draw, 121, top + 313, *rows[2], 838)
        return

    bottom = {2: 1230, 3: 1135, 4: 1135, 7: 1267}[day]
    card(draw, (88, top, 991, bottom))
    row_top = top + 25
    if day == 7:
        pill(draw, 120, row_top, f"{rows[0][1].split()[0]} · {project.split()[0]}")
        row_top += 73
    accents = {2: ("", "", "quoted separately", "quote ₹3,000"), 3: ("no writing included",),
               4: ("", "homepage only"), 7: ("", "accept v2 at ₹48,000")}[day]
    compact_rows(draw, row_top, rows, accents, colored=(0, 2, 3) if day == 2 else ())


def render_frame(day, index, total, body, metadata, sticker):
    variant = (1, 2, 6)[index - 1]
    background = (WARM, PAPER, DARK)[index - 1]
    canvas = Image.new("RGB", SIZE, background)
    draw = chrome(canvas, day, index, total, variant)
    if index == 2:
        worked_example(draw, day, body)
    else:
        is_hook = index == 1
        kicker(draw, TOPICS[day - 1] if is_hook else "Put it into practice", RED if is_hook else CORAL)
        emphasis = (HIGHLIGHTS[day - 1],) if is_hook else ()
        end = paragraph(draw, 91, 498, metadata["On-screen copy"], 892, 77 if is_hook else 68,
                        800, DISPLAY, INK if is_hook else PAPER, emphasis)
        if sticker and end > STICKER_AREA[sticker][1] - 32:
            raise ValueError(f"Story copy crowds the sticker: day {day}, frame {index}")
    return canvas, background


def verify_upload(path, background, sticker):
    with Image.open(path) as upload:
        if upload.format != "PNG" or upload.size != SIZE:
            raise ValueError(f"Expected a 1080×1920 PNG: {path}")
        diff = ImageChops.difference(upload, Image.new("RGB", SIZE, background))
    bounds = diff.getbbox()
    if not bounds or not (SAFE[0] <= bounds[0] < bounds[2] <= SAFE[2] and SAFE[1] <= bounds[1] < bounds[3] <= SAFE[3]):
        raise ValueError(f"Outside the Story safe area: {path}: {bounds}")
    if sticker and diff.crop(STICKER_AREA[sticker]).getbbox():
        raise ValueError(f"Native sticker zone is not blank: {path}")


def sticker_guide(canvas, kind, metadata, dark):
    draw = ImageDraw.Draw(canvas)
    x1, y1, x2, y2 = STICKER_AREA[kind]
    color = CORAL if dark else "#8f594b"
    for y in (y1, y2):
        for x in range(x1, x2, 20):
            draw.line((x, y, min(x + 10, x2), y), color, 3)
    for x in (x1, x2):
        for y in range(y1, y2, 20):
            draw.line((x, y, x, min(y + 10, y2)), color, 3)
    text(draw, 540, y1 + 56, f"{kind.upper()} STICKER", 28, 750, color=color, align="center")
    end = paragraph(draw, 540, y1 + 76, metadata[f"{kind} sticker"], x2 - x1 - 70, 41,
                    650, color=color, align="center")
    if kind == "Poll":
        end = paragraph(draw, 540, end + 18, metadata["Options"], x2 - x1 - 70, 32,
                        color=color, align="center")
    if end > y2 - 18:
        raise ValueError(f"Sticker copy does not fit inside {kind} guide")


def render_day(day):
    folder = ROOT / f"W02-D{day:02}-IG-ST"
    source = (folder / "stories.md").read_text(encoding="utf-8").split("## Claims & guardrails check")[0]
    title = source.splitlines()[0].removeprefix("# ")
    parts = re.split(r"^### Frame (\d+) — (.+)\n", source, flags=re.M)[1:]
    total = int(re.search(r"\*\*Frame count:\*\* (\d+)", source)[1])
    if len(parts) != 3 * total or parts[::3] != [str(i) for i in range(1, total + 1)]:
        raise ValueError(f"Frame count or order does not match {folder.name}")

    output = folder / "renders"
    output.mkdir(exist_ok=True)
    sheet = Image.new("RGB", SHEET_SIZE, SHEET)
    draw = ImageDraw.Draw(sheet)
    text(draw, 40, 54, f"WEEK 02 / DAY {day:02} · STORY CONTACT SHEET", 21, 750, color=RED)
    text(draw, 40, 105, title, 40, 800, DISPLAY, width=1210)
    sheet.paste(logo("sheet"), (1277, 72))
    stickers = 0
    link_asset = None
    for number, label, body in zip(parts[::3], parts[1::3], parts[2::3]):
        index = int(number)
        metadata = dict(re.findall(r"^\*\*([^*\n]+):\*\* (.+)$", body, re.M))
        sticker = next((kind for kind in STICKER_AREA if f"{kind} sticker" in metadata), None)
        canvas, background = render_frame(day, index, total, body, metadata, sticker)
        path = output / f"frame-{index:02}.png"
        canvas.save(path, optimize=True)
        verify_upload(path, background, sticker)
        if sticker:
            stickers += 1
            sticker_guide(canvas, sticker, metadata, index == 3)
        if sticker == "Link":
            link_asset = re.search(r"`([^`]+)`", metadata["Destination"])[1]
        x = (1440 - (total * 423 + (total - 1) * 28)) // 2 + (index - 1) * 451
        draw.rectangle((x - 1, 139, x + 423, 892), outline="#d8d2c7")
        sheet.paste(canvas.resize((423, 752), Image.Resampling.LANCZOS), (x, 140))
        text(draw, x, 932, f"{index:02}  ·  {label}", 24, 650, color=MUTED, width=423)
    text(draw, 40, 978, "Dashed guides mark native sticker positions. They are not on the upload PNGs.",
         19, 600, color=MUTED)
    if link_asset:
        text(draw, 1400, 978, f"Hold until the live {link_asset} link is verified.", 19, 650, color=RED, align="right")
    sheet_path = output / "contact-sheet.png"
    sheet.save(sheet_path, optimize=True)
    with Image.open(sheet_path) as preview:
        if preview.format != "PNG" or preview.size != SHEET_SIZE:
            raise ValueError(f"Unexpected contact sheet format or size: {sheet_path}")
        preview.verify()
    print(f"{folder.name}: {total} safe 1080x1920 upload PNGs, {stickers} blank sticker zones, 1 contact sheet")
    return total, stickers


def main():
    results = [render_day(day) for day in range(1, 8)]
    counts = (sum(total for total, _ in results), sum(stickers for _, stickers in results), len(results))
    if counts != (17, 10, 7):
        raise ValueError(f"Expected 17 frames, 10 sticker zones, and 7 contact sheets; got {counts}")
    print("Verified 17 upload PNGs at 1080x1920 within the safe area, 10 blank sticker zones, and 7 contact sheets.")


if __name__ == "__main__":
    main()
