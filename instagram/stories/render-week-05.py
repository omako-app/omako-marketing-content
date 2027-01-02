"""Render with uv run --with pillow --with 'fonttools[woff]' python instagram/stories/render-week-05.py."""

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
SAFE = (88, 264, 992, 1536)
SHEET_SIZE = (1440, 1080)
WARM, PAPER, DARK = "#f7f5ef", "#fafaf8", "#20211e"
INK, RED, MUTED = "#1a1a18", "#bf2e1a", "#5c5a54"
RULE, PEACH, SHEET, CORAL = "#e8e6df", "#f2e5dc", "#eae7df", "#f3a28e"
DISPLAY, BODY = "Plus Jakarta Sans", "Inter"
STICKER_AREA = {
    "Poll": (186, 985, 894, 1350),
    "Question box": (186, 985, 894, 1350),
    "Link sticker": (188, 1040, 892, 1270),
}
TOPICS = ("Review points", "Project access", "Client delays", "Approval records",
          "File versions", "Fixed-fee work", "Progress updates")
CUES = (
    ("Project start", "Final deadline"),
    ("New reviewer", "One project"),
    ("Waiting on client", "Slot unconfirmed"),
    ("Phone: approved", "Milestone: pending"),
    ("Earlier deck", "Latest deck"),
    ("Waiting for sign-off", "Extra revision"),
    ("Design approved", "Next step?"),
)


@dataclass(frozen=True)
class StoryFrame:
    copy: tuple[str, ...]
    sticker: str | None
    prompt: str = ""
    detail: str = ""


def read_story(folder):
    source = (folder / "STORY.md").read_text(encoding="utf-8")
    title = source.splitlines()[0].removeprefix("# ")
    count = re.search(r"^- \*\*Frame Count:\*\* (\d+)$", source, re.M)
    parts = re.split(r"^## Frame (\d+)\s*\n", source, flags=re.M)[1:]
    if count is None or parts[::2] != [str(i) for i in range(1, int(count[1]) + 1)]:
        raise ValueError(f"Frame count or order does not match {folder.name}")

    frames = []
    for number, body in zip(parts[::2], parts[1::2]):
        copy = tuple(line.rstrip("\\").strip() for line in re.findall(r"^> (.+)$", body, re.M))
        sticker = re.search(r"^\*\*Interactive Sticker:\*\* (.+)$", body, re.M)
        if not copy or not all(copy) or sticker is None:
            raise ValueError(f"Missing copy or sticker direction: {folder.name}, frame {number}")
        if sticker[1].split(" —", 1)[0] == "None":
            if not copy[0].startswith("Fictional example · "):
                raise ValueError(f"Missing fiction label: {folder.name}, frame {number}")
            frames.append(StoryFrame(copy, None))
            continue
        match = re.fullmatch(r"(Poll|Question box|Link sticker): “(.+?)”( — (.+))?", sticker[1])
        if match is None or (match[1] != "Question box" and not match[4]):
            raise ValueError(f"Invalid sticker direction: {folder.name}, frame {number}")
        frames.append(StoryFrame(copy, match[1], match[2], match[4] or ""))
    return title, frames


@cache
def face(family, extended):
    css = FONT_SOURCE.read_text(encoding="utf-8")
    blocks = re.findall(r"@font-face\s*\{([^}]+)\}", css)
    subset = "U+0100-02BA" if extended else "U+0000-00FF"
    block = next(part for part in blocks if f"'{family}'" in part and subset in part)
    data = re.search(r"base64,([^)]*)", block)[1]
    result = BytesIO()
    with TTFont(BytesIO(base64.b64decode(data))) as source:
        cmap = source.getBestCmap()
        source.flavor = None
        source.save(result)
    return result.getvalue(), frozenset(cmap)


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
    return sum(f.getlength(item) for item, f in runs(value, size, weight, family))


def text(draw, x, baseline, value, size, weight=500, family=BODY, color=INK, align="left"):
    advance = width(value, size, weight, family)
    x -= advance / 2 if align == "center" else advance if align == "right" else 0
    for item, use_font in runs(value, size, weight, family):
        draw.text((x, baseline), item, font=use_font, fill=color, anchor="ls")
        x += use_font.getlength(item)


def wrap(value, max_width, size, weight, family):
    lines = []
    line = ""
    for word in value.split():
        candidate = f"{line} {word}".strip()
        if width(candidate, size, weight, family) > max_width:
            if not line or width(word, size, weight, family) > max_width:
                raise ValueError(f"Text does not fit {max_width}px: {ascii(word)}")
            lines.append(line)
            line = word
        else:
            line = candidate
    if lines and len(line) < 8 and " " not in line:
        previous, last_word = lines[-1].rsplit(" ", 1) if " " in lines[-1] else ("", lines[-1])
        tail = f"{last_word} {line}"
        if previous and width(tail, size, weight, family) <= max_width:
            lines[-1], line = previous, tail
    return [*lines, line]


def paragraph(draw, x, top, value, max_width, size, weight=500, family=BODY, color=INK,
              align="left", underline=""):
    step = round(size * 1.25)
    for line in wrap(value, max_width, size, weight, family):
        baseline = top + size
        text(draw, x, baseline, line, size, weight, family, color, align)
        if underline and underline in line:
            start = x + width(line.split(underline)[0], size, weight, family)
            end = start + width(underline, size, weight, family)
            draw.line((start, baseline + 6, end, baseline + 6), RED, 2)
        top += step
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
    dark = variant == 6
    muted, rule = ("#d5d3c9", "#41433c") if dark else (MUTED, RULE)
    canvas.paste(logo(variant), (88, 275))
    text(draw, 991, 307, f"Projects and milestones  ·  {day:02}", 25, 600, color=muted, align="right")
    draw.line((88, 342, 991, 342), rule, 2)
    draw.line((88, 1458, 991, 1458), rule, 2)
    text(draw, 89, 1504, "@omako.app", 25, 600, color=muted)
    text(draw, 991, 1504, f"{index:02} / {total:02}", 25, 600, color=muted, align="right")
    for i in range(total):
        x = 540 - (total * 29 - 7) // 2 + i * 29
        color = (CORAL if dark else RED) if i + 1 == index else rule
        draw.rounded_rectangle((x, 1491, x + 21, 1496), 3, color)
    return draw


def kicker(draw, value, color=RED):
    draw.line((88, 436, 120, 436), color, 3)
    text(draw, 133, 444, value.upper(), 25, 750, color=color)


def checkpoints(draw, labels, top, dark=False):
    accent, rule, ink = (CORAL, "#646459", PAPER) if dark else (RED, "#d9cbc0", MUTED)
    points = [110 + i * 300 for i in range(len(labels))]
    draw.line((points[0], top, points[-1], top), rule, 3)
    for i, (x, label) in enumerate(zip(points, labels)):
        draw.ellipse((x - 9, top - 9, x + 9, top + 9),
                     fill=accent if i == 0 or dark else WARM, outline=accent, width=3)
        text(draw, x - 18, top + 47, label, 26, 650, color=ink)


def worked_example(draw, day, copy):
    label, title = copy[0].split(" · ", 1)
    kicker(draw, label)
    end = paragraph(draw, 96, 475, title, 886, 62, 800, DISPLAY)
    rows = [line.split(": ", 1) if ": " in line else ("", line) for line in copy[1:]]
    top = end + 38
    for i, (label, value) in enumerate(rows):
        highlight = (day, i) in {(1, 2), (3, 2), (4, 1), (5, 3), (6, 2)}
        size = 39 if not highlight else 41
        height = len(wrap(value, 760 if day == 7 else 828, size, 650, BODY)) * round(size * 1.25)
        bottom = top + height + (91 if label else 59)
        if bottom > 1400:
            raise ValueError(f"Example card crowds footer: day {day}")
        draw.rounded_rectangle((88, top, 991, bottom), 23,
                               fill=PEACH if highlight else "#ffffff", outline=RULE, width=2)
        x = 120
        if day == 7:
            draw.ellipse((119, top + 28, 167, top + 76), fill=PEACH)
            text(draw, 143, top + 61, f"{i + 1}", 26, 750, color=RED, align="center")
            x = 190
        if label:
            text(draw, x, top + 49, label, 27, 750, color=RED if highlight else MUTED)
        paragraph(draw, x, top + (63 if label else 28), value, 760 if day == 7 else 828,
                  size, 650, underline="of receipt" if day == 7 else "")
        top = bottom + 14


def render_frame(day, index, total, frame):
    variant = (1, 2, 6)[index - 1]
    background = (WARM, PAPER, DARK)[index - 1]
    canvas = Image.new("RGB", SIZE, background)
    draw = chrome(canvas, day, index, total, variant)
    if frame.sticker is None:
        worked_example(draw, day, frame.copy)
        return canvas, background

    hook = index == 1
    kicker(draw, TOPICS[day - 1] if hook else "Put it into practice", RED if hook else CORAL)
    top = 474
    for i, line in enumerate(frame.copy):
        top = paragraph(draw, 96, top, line, 886, 68 if hook else 62,
                        800, DISPLAY, (INK if i == 0 else RED) if hook else PAPER) + 12
    if hook or (day == 1 and index == 3):
        labels = CUES[day - 1] if hook else ("Review 01", "Review 02", "Review 03")
        checkpoints(draw, labels, top + 24, dark=not hook)
        top += 79
    if top > STICKER_AREA[frame.sticker][1] - 25:
        raise ValueError(f"Story copy crowds the sticker: day {day}, frame {index}")
    return canvas, background


def verify_upload(path, background, sticker):
    with Image.open(path) as upload:
        if upload.format != "PNG" or upload.size != SIZE:
            raise ValueError(f"Expected a 1080x1920 PNG: {path.name}")
        diff = ImageChops.difference(upload, Image.new("RGB", SIZE, background))
    bounds = diff.getbbox()
    if not bounds or not (SAFE[0] <= bounds[0] < bounds[2] <= SAFE[2] and SAFE[1] <= bounds[1] < bounds[3] <= SAFE[3]):
        raise ValueError(f"Outside the Story safe area: {path.name}: {bounds}")
    if sticker and diff.crop(STICKER_AREA[sticker]).getbbox():
        raise ValueError(f"Native sticker zone is not blank: {path.name}")


def sticker_guide(canvas, frame, dark):
    draw = ImageDraw.Draw(canvas)
    x1, y1, x2, y2 = STICKER_AREA[frame.sticker]
    color = CORAL if dark else "#8f594b"
    for y in (y1, y2):
        for x in range(x1, x2, 20):
            draw.line((x, y, min(x + 10, x2), y), color, 3)
    for x in (x1, x2):
        for y in range(y1, y2, 20):
            draw.line((x, y, x, min(y + 10, y2)), color, 3)
    name = "POLL STICKER" if frame.sticker == "Poll" else frame.sticker.upper()
    text(draw, 540, y1 + 54, name, 28, 750, color=color, align="center")
    end = paragraph(draw, 540, y1 + 68, frame.prompt, x2 - x1 - 62, 38, 650,
                    color=color, align="center")
    if frame.sticker == "Poll":
        end = paragraph(draw, 540, end + 12, frame.detail, x2 - x1 - 62, 30,
                        color=color, align="center")
    if end > y2 - 18:
        raise ValueError(f"Sticker copy does not fit inside {frame.sticker} guide")


def render_day(day):
    folder = ROOT / f"W05-D{day:02}-IG-ST"
    title, frames = read_story(folder)
    total = len(frames)
    output = folder / "renders"
    output.mkdir(exist_ok=True)
    sheet = Image.new("RGB", SHEET_SIZE, SHEET)
    draw = ImageDraw.Draw(sheet)
    text(draw, 40, 53, f"WEEK 05 / DAY {day:02} · STORY CONTACT SHEET", 21, 750, color=RED)
    title_size = 37 if width(title, 37, 800, DISPLAY) <= 1190 else 34
    end = paragraph(draw, 40, 65, title, 1190, title_size, 800, DISPLAY)
    if end > 158:
        raise ValueError(f"Contact sheet title crowds thumbnails: {folder.name}")
    sheet.paste(logo("sheet"), (1277, 72))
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
        text(draw, 40, 1050, f"Verify the link destination for {link_asset} before scheduling.",
             19, 650, color=RED)
    sheet_path = output / "contact-sheet.png"
    sheet.save(sheet_path, optimize=True)
    with Image.open(sheet_path) as preview:
        if preview.format != "PNG" or preview.size != SHEET_SIZE:
            raise ValueError(f"Unexpected contact sheet format or size: {folder.name}")
        preview.verify()
    zones = "zone" if stickers == 1 else "zones"
    print(f"{folder.name}: {total} safe 1080x1920 upload PNGs, {stickers} blank sticker {zones}, 1 contact sheet")
    return total, stickers


def main():
    results = [render_day(day) for day in range(1, 8)]
    counts = (sum(total for total, _ in results), sum(stickers for _, stickers in results), len(results))
    if counts != (17, 10, 7):
        raise ValueError(f"Expected 17 frames, 10 sticker zones, and 7 contact sheets; got {counts}")
    print("Verified 17 upload PNGs at 1080x1920 within the safe area, 10 blank sticker zones, and 7 contact sheets.")


if __name__ == "__main__":
    main()
