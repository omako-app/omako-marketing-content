"""Run: uv run --with pillow --with 'fonttools[woff]' python instagram/stories/render-week-07.py."""

import base64
import re
from dataclasses import dataclass
from functools import cache
from io import BytesIO
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
CAROUSEL = ROOT.parent / "carousels/W01-D01-IG-C/slides"
FONT_SOURCE = ROOT.parent / "reels/W01-D01-IG-R/scene.html"
SIZE = (1080, 1920)
SHEET_SIZE = (1440, 1080)
SAFE = (88, 264, 992, 1536)
WARM, PAPER, DARK = "#f7f5ef", "#fafaf8", "#20211e"
INK, RED, MUTED = "#1a1a18", "#bf2e1a", "#5c5a54"
RULE, PEACH, SHEET, CORAL = "#e8e6df", "#f2e5dc", "#eae7df", "#f3a28e"
DISPLAY, BODY = "Plus Jakarta Sans", "Inter"
STICKER_AREAS = {
    "Poll": (186, 1010, 894, 1370),
    "Question box": (186, 990, 894, 1370),
    "Link sticker": (188, 1080, 892, 1300),
}
TOPICS = ("Logo project scope", "First portal visit", "Concept approval", "Scope change",
          "Split design invoice", "Client review", "Project handover")


@dataclass(frozen=True)
class StoryFrame:
    copy: tuple[str, ...]
    sticker: str | None
    prompt: str = ""
    detail: str = ""


def read_story(folder):
    source = (folder / "STORY.md").read_text(encoding="utf-8")
    title = source.split("\n", 1)[0]
    count = re.search(r"^- \*\*Frame Count:\*\* (\d+)$", source, re.M)
    parts = re.split(r"^## Frame (\d+)[ \t]*\n", source, flags=re.M)[1:]
    if not title.startswith("# ") or not count or not parts or parts[::2] != [
        str(i) for i in range(1, int(count[1]) + 1)
    ]:
        raise ValueError(f"Invalid title, frame count or frame order: {folder.name}")

    frames = []
    for number, body in zip(parts[::2], parts[1::2], strict=True):
        copy = tuple(line.rstrip("\\").strip() for line in re.findall(r"^> (.*)$", body, re.M))
        sticker = re.search(r"^\*\*Interactive Sticker:\*\* (.+)$", body, re.M)
        if not copy or not all(copy) or not sticker:
            raise ValueError(f"Missing copy or sticker direction: {folder.name}, frame {number}")
        if sticker[1].split(" —", 1)[0] == "None":
            if not copy[0].startswith("Fictional example · "):
                raise ValueError(f"Missing fiction label: {folder.name}, frame {number}")
            frames.append(StoryFrame(copy, None))
            continue
        match = re.fullmatch(r'([^:]+): “(.+?)”(?: — (.+))?', sticker[1])
        if not match or match[1] not in STICKER_AREAS or (match[1] != "Question box" and not match[3]):
            raise ValueError(f"Invalid sticker direction: {folder.name}, frame {number}")
        frames.append(StoryFrame(copy, match[1], match[2], match[3] or ""))
    return title.removeprefix("# "), frames


@cache
def face(family, extended):
    css = FONT_SOURCE.read_text(encoding="utf-8")
    subset = "U+0100-02BA" if extended else "U+0000-00FF"
    blocks = re.findall(r"@font-face\s*\{([^}]+)\}", css)
    block = next(part for part in blocks if f"'{family}'" in part and subset in part)
    data = re.search(r"base64,([^)]*)", block)[1]
    result = BytesIO()
    with TTFont(BytesIO(base64.b64decode(data))) as source:
        cmap = frozenset(source.getBestCmap())
        source.flavor = None
        source.save(result)
    return result.getvalue(), cmap


@cache
def font(size, weight, family, extended):
    data, _ = face(family, extended)
    result = ImageFont.truetype(BytesIO(data), size, layout_engine=ImageFont.Layout.BASIC)
    result.set_variation_by_axes([weight])
    return result


def runs(value, size, weight, family):
    for item in re.split("(₹)", value):
        if item:
            extended = item == "₹"
            _, cmap = face(family, extended)
            for char in item:
                if ord(char) not in cmap:
                    raise ValueError(f"Missing {family} glyph U+{ord(char):04X}")
            yield item, font(size, weight, family, extended)


def width(value, size, weight, family):
    return sum(use_font.getlength(item) for item, use_font in runs(value, size, weight, family))


def text(draw, x, baseline, value, size, weight=500, family=BODY, color=INK, align="left"):
    advance = width(value, size, weight, family)
    x -= advance / 2 if align == "center" else advance if align == "right" else 0
    for item, use_font in runs(value, size, weight, family):
        draw.text((x, baseline), item, font=use_font, fill=color, anchor="ls")
        x += use_font.getlength(item)


@cache
def wrap(value, max_width, size, weight, family):
    lines = []
    line = ""
    for word in value.split():
        if width(word, size, weight, family) > max_width:
            raise ValueError(f"Text does not fit {max_width}px: {ascii(word)}")
        candidate = f"{line} {word}" if line else word
        if width(candidate, size, weight, family) > max_width:
            lines.append(line)
            line = word
        else:
            line = candidate
    if lines and " " not in line and " " in lines[-1]:
        previous, last_word = lines[-1].rsplit(" ", 1)
        tail = f"{last_word} {line}"
        if width(tail, size, weight, family) <= max_width:
            lines[-1], line = previous, tail
    return [*lines, line]


def paragraph(draw, x, top, value, max_width, size, weight=500, family=BODY, color=INK,
              align="left"):
    for line in wrap(value, max_width, size, weight, family):
        text(draw, x, top + size, line, size, weight, family, color, align)
        top += round(size * 1.25)
    return top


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
    text(draw, 990, 307, f"Client workflows  ·  {day:02}", 25, 600, color=muted, align="right")
    draw.line((88, 342, 991, 342), rule, 2)
    draw.line((88, 1458, 991, 1458), rule, 2)
    text(draw, 89, 1504, "@omako.app", 25, 600, color=muted)
    text(draw, 990, 1504, f"{index:02} / {total:02}", 25, 600, color=muted, align="right")
    for i in range(total):
        x = 540 - (total * 29 - 7) // 2 + i * 29
        accent = CORAL if variant == 6 else RED
        draw.rounded_rectangle((x, 1491, x + 21, 1496), 3, accent if i + 1 == index else rule)
    return draw


def kicker(draw, value, color=RED):
    draw.line((88, 425, 120, 425), color, 3)
    text(draw, 133, 433, value.upper(), 25, 750, color=color)


def card(draw, x, top, right, height, fill="#ffffff"):
    draw.rounded_rectangle((x, top, right, top + height), 22, fill=fill, outline=RULE, width=2)


def chip(draw, x, top, label, fill=PEACH, color=RED):
    right = x + round(width(label, 25, 700, BODY)) + 32
    draw.rounded_rectangle((x, top, right, top + 42), 10, fill=fill)
    text(draw, x + 16, top + 30, label, 25, 700, color=color)


def hook_cue(draw, day, top):
    cues = {
        1: ("Proposal", "Concepts", "Revision rounds"),
        2: ("Client invite", "Email", "Proposal"),
        3: ("Concept versions", "A-v1", "B-v2"),
        4: ("Design scope", "Logo files", "Social layouts"),
        5: ("One invoice", "Payment 1", "Payment 2"),
        6: ("Forwarded update", "Approval", "Next action"),
        7: ("Handover", "v3", "v4"),
    }
    title, left, right = cues[day]
    card(draw, 88, top, 991, 128)
    text(draw, 121, top + 44, title, 28, 750)
    chip(draw, 121, top + 63, left, WARM, MUTED)
    chip(draw, 456, top + 63, right)
    x, y = 869, top + 24
    draw.rounded_rectangle((x, y, x + 81, y + 80), 14, fill=WARM)
    if day == 2:
        draw.rounded_rectangle((x + 14, y + 22, x + 67, y + 59), 5, outline=RED, width=3)
        draw.line((x + 16, y + 24, x + 40, y + 43, x + 65, y + 24), fill=RED, width=3)
    elif day in (3, 4):
        shape = draw.ellipse if day == 3 else draw.rounded_rectangle
        shape((x + 15, y + 23, x + 46, y + 54), fill=PEACH, outline=RED, width=2)
        draw.rectangle((x + 38, y + 31, x + 65, y + 58), outline=RED, width=2)
    elif day == 6:
        draw.line((x + 24, y + 58, x + 24, y + 36, x + 59, y + 36), fill=RED, width=3)
        draw.line((x + 48, y + 24, x + 60, y + 36, x + 48, y + 48), fill=RED, width=3)
    else:
        draw.rounded_rectangle((x + 23, y + 15, x + 57, y + 66), 5, outline=RED, width=2)
        for offset in (28, 39, 50):
            draw.line((x + 30, y + offset, x + 50, y + offset), fill=RED, width=2)
    return top + 128


def example_card(draw, x, right, top, label, value, highlight=False):
    value_width = right - x - 64
    size = 36
    lines = wrap(value, value_width, size, 750, DISPLAY)
    height = max(119, 63 + len(lines) * 45 + 24)
    card(draw, x, top, right, height, PEACH if highlight else "#ffffff")
    text(draw, x + 32, top + 43, label, 25, 700, color=RED if highlight else MUTED)
    paragraph(draw, x + 32, top + 62, value, value_width, size, 750, DISPLAY)
    return top + height + 16


def steps(draw, top, values):
    for index, value in enumerate(values, start=1):
        value = value[0].upper() + value[1:]
        card(draw, 88, top, 991, 85)
        chip(draw, 118, top + 21, f"{index:02}")
        if width(value, 35, 700, DISPLAY) > 751:
            raise ValueError(f"Example step too wide: {ascii(value)}")
        text(draw, 208, top + 55, value, 35, 700, DISPLAY)
        top += 100
    return top


def worked_example(draw, day, copy):
    label, title = copy[0].split(" · ", 1)
    kicker(draw, label)
    top = paragraph(draw, 94, 463, title, 890, 59, 800, DISPLAY) + 37
    items = copy[1:]
    if day == 1:
        terms = [term for item in items for term in item.split(" · ")]
        cards = list(zip(("Scope", "Selection", "Revisions", "Handoff"), terms, strict=True))
        for i in range(0, len(cards), 2):
            top = max(example_card(draw, 88, 526, top, *cards[i]),
                      example_card(draw, 553, 991, top, *cards[i + 1]))
    elif day in (2, 5):
        sequence = items[0].rstrip(".").split(" → ")
        top = steps(draw, top, sequence)
        for item in items[1:]:
            top = example_card(draw, 88, 991, top + 8, *item.rstrip(".").split(": ", 1), True)
    else:
        for index, item in enumerate(items):
            label, value = item.rstrip(".").split(": ", 1)
            if day == 7 and index == 0:
                before, after = value.split(" → ", 1)
                value = f"{before}, then {after}"
            top = example_card(draw, 88, 991, top, label, value, day in (3, 4, 7) and index == 1)
    if top > 1400:
        raise ValueError(f"Example crowds footer: day {day}")


def render_frame(day, index, total, frame):
    variant = (1, 2, 6)[index - 1]
    background = (WARM, PAPER, DARK)[index - 1]
    canvas = Image.new("RGB", SIZE, background)
    draw = chrome(canvas, day, index, total, variant)
    if not frame.sticker:
        worked_example(draw, day, frame.copy)
        return canvas, background

    hook = index == 1
    kicker(draw, TOPICS[day - 1] if hook else "Put it into practice", RED if hook else CORAL)
    top = 463
    for i, line in enumerate(frame.copy):
        size = 59 if hook and i == 0 else 50 if hook or frame.sticker == "Link sticker" else 62
        color = (INK if i == 0 else RED) if hook else PAPER
        if hook and day == 1 and i == 0:
            size = 65
        split_sentences = frame.sticker == "Link sticker" or (hook and day == 3 and i == 0)
        chunks = re.split(r"(?<=\.) ", line, maxsplit=1) if split_sentences else [line]
        for chunk in chunks:
            top = paragraph(draw, 94, top, chunk, 890, size, 800, DISPLAY, color)
            if frame.sticker == "Link sticker":
                top += 14
        if frame.sticker != "Link sticker":
            top += 14
    if hook:
        top = hook_cue(draw, day, top + 16)
    elif day == 5:
        top = paragraph(draw, 94, top + 12, "Milestone approval creates a draft invoice.",
                        890, 32, 650, color=CORAL)
    if top > STICKER_AREAS[frame.sticker][1] - 28:
        raise ValueError(f"Story content crowds the sticker: day {day}, frame {index}")
    return canvas, background


def verify_upload(path, background, sticker):
    with Image.open(path) as upload:
        if upload.format != "PNG" or upload.size != SIZE:
            raise ValueError(f"Expected a 1080x1920 PNG: {path.name}")
        diff = ImageChops.difference(upload, Image.new("RGB", SIZE, background))
    bounds = diff.getbbox()
    if not bounds or not (
        SAFE[0] <= bounds[0] < bounds[2] <= SAFE[2]
        and SAFE[1] <= bounds[1] < bounds[3] <= SAFE[3]
    ):
        raise ValueError(f"Outside the Story safe area: {path.name}: {bounds}")
    if sticker and diff.crop(STICKER_AREAS[sticker]).getbbox():
        raise ValueError(f"Native sticker zone is not blank: {path.name}")


def sticker_guide(canvas, frame, dark):
    draw = ImageDraw.Draw(canvas)
    x1, y1, x2, y2 = STICKER_AREAS[frame.sticker]
    color = CORAL if dark else "#8f594b"
    for y in (y1, y2):
        for x in range(x1, x2, 20):
            draw.line((x, y, min(x + 10, x2), y), color, 3)
    for x in (x1, x2):
        for y in range(y1, y2, 20):
            draw.line((x, y, x, min(y + 10, y2)), color, 3)
    heading = "POLL STICKER" if frame.sticker == "Poll" else frame.sticker.upper()
    text(draw, 540, y1 + 55, heading, 28, 750, color=color, align="center")
    end = paragraph(draw, 540, y1 + 78, frame.prompt, x2 - x1 - 72, 38, 650,
                    color=color, align="center")
    if frame.sticker == "Poll":
        for option in frame.detail.split(" / "):
            end = paragraph(draw, 540, end + 12, option, x2 - x1 - 72, 31, 600,
                            color=color, align="center")
    if end > y2 - 18:
        raise ValueError(f"Sticker copy does not fit inside {frame.sticker} guide")


def render_day(day):
    folder = ROOT / f"W07-D{day:02}-IG-ST"
    title, frames = read_story(folder)
    output = folder / "renders"
    output.mkdir(exist_ok=True)
    sheet = Image.new("RGB", SHEET_SIZE, SHEET)
    draw = ImageDraw.Draw(sheet)
    text(draw, 40, 53, f"WEEK 07 / DAY {day:02} · STORY CONTACT SHEET", 21, 750, color=RED)
    if paragraph(draw, 40, 65, title, 1190, 37, 800, DISPLAY) > 158:
        raise ValueError(f"Contact sheet title crowds thumbnails: {folder.name}")
    sheet.paste(logo("sheet"), (1277, 72))
    total = len(frames)
    stickers = 0
    link_asset = None
    for index, frame in enumerate(frames, start=1):
        canvas, background = render_frame(day, index, total, frame)
        path = output / f"frame-{index:02}.png"
        canvas.save(path, optimize=True)
        verify_upload(path, background, frame.sticker)
        if frame.sticker:
            stickers += 1
            sticker_guide(canvas, frame, index == 3)
        if frame.sticker == "Link sticker":
            link_asset = frame.detail.split(";", 1)[0]
        x = (1440 - (total * 423 + (total - 1) * 28)) // 2 + (index - 1) * 451
        draw.rectangle((x - 1, 173, x + 423, 926), outline="#d8d2c7")
        sheet.paste(canvas.resize((423, 752), Image.Resampling.LANCZOS), (x, 174))
        label = ("Client check-in", "Fictional example", "Put it into practice")[index - 1]
        text(draw, x, 965, f"{index:02}  ·  {label}", 24, 650, color=MUTED)
    text(draw, 40, 1021, "Dashed guides mark native sticker positions. They are not on the upload PNGs.",
         19, 600, color=MUTED)
    if link_asset:
        text(draw, 40, 1050, f"Verify the public link destination for {link_asset} before scheduling.",
             19, 650, color=RED)
    sheet_path = output / "contact-sheet.png"
    sheet.save(sheet_path, optimize=True)
    with Image.open(sheet_path) as preview:
        if preview.format != "PNG" or preview.size != SHEET_SIZE:
            raise ValueError(f"Unexpected contact sheet format or size: {folder.name}")
        preview.verify()
    print(f"{folder.name}: {total} safe 1080x1920 PNGs, {stickers} blank sticker zones, 1 contact sheet")
    return total, stickers


def main():
    results = [render_day(day) for day in range(1, 8)]
    counts = (sum(total for total, _ in results), sum(stickers for _, stickers in results), len(results))
    if counts != (17, 10, 7):
        raise ValueError(f"Expected 17 frames, 10 sticker zones, and 7 contact sheets; got {counts}")
    print("Verified 17 upload PNGs at 1080x1920 within the safe area, 10 blank sticker zones, and 7 contact sheets.")


if __name__ == "__main__":
    main()
