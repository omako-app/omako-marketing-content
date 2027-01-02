"""Run: uv run --with pillow --with 'fonttools[woff]' python instagram/stories/render-week-06.py."""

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
    "Poll": (186, 1010, 894, 1370),
    "Question box": (186, 990, 894, 1370),
    "Quiz": (186, 990, 894, 1390),
    "Link sticker": (188, 1080, 892, 1300),
}
TOPICS = ("Approved milestone", "GST split", "Unlabelled transfer", "Part payment",
          "Reimbursement", "Quarter-end records", "Invoice correction")


@dataclass(frozen=True)
class StoryFrame:
    copy: tuple[str, ...]
    sticker: str | None
    prompt: str = ""
    detail: str = ""


def read_story(folder):
    source = (folder / "STORY.md").read_text(encoding="utf-8")
    title, _, _ = source.partition("\n")
    count = re.search(r"^- \*\*Frame Count:\*\* (\d+)$", source, re.M)
    parts = re.split(r"^## Frame (\d+)[ \t]*\n", source, flags=re.M)[1:]
    if not title.startswith("# ") or count is None or not parts or parts[::2] != [
        str(i) for i in range(1, int(count[1]) + 1)
    ]:
        raise ValueError(f"Invalid title, frame count or frame order: {folder.name}")

    frames = []
    for number, body in zip(parts[::2], parts[1::2]):
        copy = tuple(line.rstrip("\\").strip() for line in re.findall(r"^> (.*)$", body, re.M))
        sticker = re.search(r"^\*\*Interactive Sticker:\*\* (.+)$", body, re.M)
        if not copy or not all(copy) or sticker is None:
            raise ValueError(f"Missing copy or sticker direction: {folder.name}, frame {number}")
        if sticker[1].split(" —", 1)[0] == "None":
            if not copy[0].startswith("Fictional example · "):
                raise ValueError(f"Missing fiction label: {folder.name}, frame {number}")
            frames.append(StoryFrame(copy, None))
            continue
        match = re.fullmatch(r'([^:]+): “(.+?)”( — (.+))?', sticker[1])
        if (
            match is None or match[1] not in STICKER_AREA
            or (match[1] != "Question box" and not match[4])
        ):
            raise ValueError(f"Invalid sticker direction: {folder.name}, frame {number}")
        detail = match[4] or ""
        if match[1] == "Quiz":
            detail = detail.removesuffix(". Label the quiz figures fictional.")
        frames.append(StoryFrame(copy, match[1], match[2], detail))
    return title.removeprefix("# "), frames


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
    words = value.split()
    lines = []
    line = ""
    for word in words:
        if width(word, size, weight, family) > max_width:
            raise ValueError(f"Text does not fit {max_width}px: {ascii(word)}")
        candidate = f"{line} {word}" if line else word
        if width(candidate, size, weight, family) > max_width:
            lines.append(line)
            line = word
        else:
            line = candidate
    if lines and len(line.split()) == 1 and " " in lines[-1]:
        previous, last_word = lines[-1].rsplit(" ", 1)
        tail = f"{last_word} {line}"
        if width(tail, size, weight, family) <= max_width:
            lines[-1], line = previous, tail
    return [*lines, line]


def paragraph(draw, x, top, value, max_width, size, weight=500, family=BODY, color=INK,
              align="left"):
    step = round(size * 1.25)
    for line in wrap(value, max_width, size, weight, family):
        text(draw, x, top + size, line, size, weight, family, color, align)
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
    text(draw, 990, 307, f"Invoicing and GST  ·  {day:02}", 25, 600, color=muted, align="right")
    draw.line((88, 342, 991, 342), rule, 2)
    draw.line((88, 1458, 991, 1458), rule, 2)
    text(draw, 89, 1504, "@omako.app", 25, 600, color=muted)
    text(draw, 990, 1504, f"{index:02} / {total:02}", 25, 600, color=muted, align="right")
    for i in range(total):
        x = 540 - (total * 29 - 7) // 2 + i * 29
        color = (CORAL if dark else RED) if i + 1 == index else rule
        draw.rounded_rectangle((x, 1491, x + 21, 1496), 3, color)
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
    if day == 1:
        chip(draw, 90, top, "Milestone approved", "#e5eee7", "#305d46")
        card(draw, 88, top + 56, 991, 91)
        text(draw, 121, top + 112, "Invoice", 33, 750)
        text(draw, 959, top + 112, "Draft · not sent", 30, 650, color=RED, align="right")
        return top + 147
    if day in (2, 3):
        rows = (("Invoice A", "CGST + SGST"), ("Invoice B", "IGST")) if day == 2 else (
            ("INV-014", "₹24,000"), ("INV-019", "₹24,000"),
        )
        if day == 3:
            text(draw, 90, top + 24, "Fictional example", 25, 700, color=RED)
            top += 40
        for label, value in rows:
            card(draw, 88, top, 991, 61)
            text(draw, 121, top + 43, label, 29, 750)
            text(draw, 959, top + 43, value, 29, 650, color=MUTED, align="right")
            top += 71
        return top - 10
    if day == 4:
        chip(draw, 90, top, "Fictional quiz figures")
        return top + 42
    if day == 5:
        draw.line((135, top + 48, 945, top + 48), RULE, 3)
        for x in (88, 818):
            card(draw, x, top + 24, x + 173, 48)
            draw.line((x + 31, top + 48, x + 142, top + 48), RULE, 2)
        card(draw, 344, top, 736, 96)
        text(draw, 540, top + 58, "Return courier slip", 31, 700, align="center")
        return top + 96
    if day == 6:
        card(draw, 88, top, 991, 113)
        text(draw, 121, top + 43, "CA: Please send the quarter’s invoices.", 30, 650)
        chip(draw, 121, top + 59, "Reporting period")
        text(draw, 457, top + 89, "Buyer GSTIN", 25, 650, color=MUTED)
        draw.rounded_rectangle((647, top + 59, 954, top + 101), 8, outline=RULE, width=2)
        return top + 113
    chip(draw, 90, top, "Incorrect amount")
    card(draw, 88, top + 53, 991, 80)
    text(draw, 121, top + 105, "Sent invoice", 29, 750)
    draw.line((437, top + 93, 923, top + 93), RULE, 3)
    return top + 133


def example_row(draw, top, label, value, highlight=False, marker=""):
    height = 125
    card(draw, 88, top, 991, height, PEACH if highlight else "#ffffff")
    x = 122 if not marker else 187
    if marker:
        draw.ellipse((118, top + 39, 163, top + 84), fill=WARM)
        text(draw, 140, top + 73, marker, 31, 750, color=RED, align="center")
    text(draw, x, top + 43, label, 26, 700, color=RED if highlight else MUTED)
    size = 47 if highlight else 36
    if width(value, size, 750, DISPLAY) > 950 - x:
        raise ValueError(f"Example card value too wide: {ascii(value)}")
    text(draw, x, top + 100, value, size, 750, DISPLAY)
    return top + height + 16


def worked_example(draw, day, copy):
    label, title = copy[0].split(" · ", 1)
    kicker(draw, label)
    top = paragraph(draw, 94, 463, title, 890, 59, 800, DISPLAY) + 36
    items = copy[1:]
    if day == 1:
        amount, due, status = items
        card(draw, 88, top, 991, 327)
        chip(draw, 123, top + 34, status.split(": ", 1)[1].capitalize())
        value, tax = amount.split(" · ", 1)
        text(draw, 122, top + 151, value, 51, 800, DISPLAY)
        text(draw, 122, top + 206, tax, 34, 650, color=MUTED)
        draw.line((122, top + 236, 955, top + 236), RULE, 2)
        text(draw, 122, top + 291, due, 34, 650)
        top += 327
    elif day == 2:
        assumption, intra, inter, note = items
        top = paragraph(draw, 94, top, assumption, 890, 36, 650) + 21
        for item in (intra, inter):
            top = example_row(draw, top, *item.split(": ", 1))
        top = paragraph(draw, 94, top + 19, note, 890, 36, 650)
    elif day == 3:
        *fields, note = items
        for field in fields:
            top = example_row(draw, top, *field.split(": ", 1))
        top = paragraph(draw, 94, top + 18, note, 890, 36, 650)
    elif day == 4:
        for item, marker in zip(items, ("+", "−", "="), strict=True):
            top = example_row(draw, top, *item.split(": ", 1), marker == "=", marker)
    elif day == 5:
        for item in items:
            category, value = item.split(": ", 1)
            top = example_row(draw, top, category, value.capitalize())
    elif day == 6:
        missing, export, report, note = items
        top = example_row(draw, top, "For CA review", missing, True)
        for item in (export, report):
            top = paragraph(draw, 94, top + 18, item, 890, 37, 650)
        chip(draw, 90, top + 28, note)
        top += 70
    else:
        comparison, status, record = items
        sent, agreed = (item.split(": ", 1) for item in comparison.split(" · ", 1))
        card(draw, 88, top, 991, 132)
        draw.line((540, top + 23, 540, top + 109), RULE, 2)
        for (label, value), x in ((sent, 122), (agreed, 573)):
            text(draw, x, top + 44, label, 27, 700, color=MUTED)
            text(draw, x, top + 103, value, 45, 800, DISPLAY, RED if x == 122 else INK)
        top += 160
        for item in (status, record):
            top = paragraph(draw, 94, top + 16, item, 890, 37, 650)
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
    top = 462
    for i, line in enumerate(frame.copy):
        size = (60, 52)[min(i, 1)] if hook else 66 if day == 1 else 58
        color = (INK if i == 0 else RED) if hook else (PAPER if i == 0 else CORAL)
        blocks = re.split(r"(?<=\.) ", line) if not hook and day in (1, 5) else [line]
        for block in blocks:
            top = paragraph(draw, 94, top, block, 890, size, 800, DISPLAY, color) + 6
        if not (day == 1 and not hook):
            top += 8
    if hook:
        top = hook_cue(draw, day, top + 17)
    if top > STICKER_AREA[frame.sticker][1] - 28:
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
    heading = {
        "Poll": "POLL STICKER",
        "Quiz": "QUIZ STICKER · FICTIONAL FIGURES",
        "Question box": "QUESTION BOX",
        "Link sticker": "LINK STICKER",
    }[frame.sticker]
    text(draw, 540, y1 + 54, heading, 28, 750, color=color, align="center")
    end = paragraph(draw, 540, y1 + 72, frame.prompt, x2 - x1 - 72, 38, 650,
                    color=color, align="center")
    if frame.sticker in ("Poll", "Quiz"):
        for option in frame.detail.split(" / "):
            end = paragraph(draw, 540, end + 5, option, x2 - x1 - 72, 31, 600,
                            color=color, align="center")
    if end > y2 - 18:
        raise ValueError(f"Sticker copy does not fit inside {frame.sticker} guide")


def render_day(day):
    folder = ROOT / f"W06-D{day:02}-IG-ST"
    title, frames = read_story(folder)
    total = len(frames)
    output = folder / "renders"
    output.mkdir(exist_ok=True)
    sheet = Image.new("RGB", SHEET_SIZE, SHEET)
    draw = ImageDraw.Draw(sheet)
    text(draw, 40, 53, f"WEEK 06 / DAY {day:02} · STORY CONTACT SHEET", 21, 750, color=RED)
    title = title.replace("the ca call", "the CA call")
    end = paragraph(draw, 40, 65, title, 1190, 37, 800, DISPLAY)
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
