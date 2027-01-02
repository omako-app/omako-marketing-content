"""Render locally with Python 3.10+, Pillow and fonttools[woff]."""

import base64
import os
import re
from functools import cache
from io import BytesIO
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "carousels/W01-D01-IG-C/slides"
FONT_SOURCE = ROOT.parent / "reels/W01-D01-IG-R/scene.html"
SIZE = (1080, 1920)
SAFE = (88, 264, 992, 1536)
WARM, PAPER, DARK = "#f7f5ef", "#fafaf8", "#20211e"
INK, RED, MUTED = "#1a1a18", "#bf2e1a", "#5c5a54"
RULE, PEACH, SHEET = "#e8e6df", "#f2e5dc", "#eae7df"
STICKER_AREA = {
    "Poll": (186, 972, 894, 1350),
    "Question": (186, 972, 894, 1350),
    "Link": (230, 1072, 850, 1260),
}
TOPICS = (
    "Approval receipts", "Billing contacts", "Project scope", "Client dependencies",
    "The feedback funnel", "Handoff ownership", "The one-screen update",
)
HOOK_LINES = (
    ("The client says", "they approved it, but", "*nobody can find", "*the thread."),
    ("The work is done and", "you still do not know", "*who receives invoices."),
    ("The client says to start,", "but the goal still", "*changes every call."),
    ("The client expects", "Friday even though", "*their copy is missing."),
    ("Four stakeholders", "leave *contradictory", "*notes."),
    ("Everyone agrees the", "job is done, but *nobody", "*owns the final sign-off."),
    ("A client asks for an", "update and you have", "*to reconstruct the week."),
)
ACTION_LINES = {
    1: ("Put the milestone and", "approval record on", "the same project."),
    3: ("Record the agreed scope", "in a proposal before", "converting it to a project."),
    5: ("Log feedback on the", "relevant submission", "and ask for one", "consolidated response."),
}


@cache
def face(family):
    declarations = re.findall(r"@font-face\s*\{([^}]+)\}", FONT_SOURCE.read_text(encoding="utf-8"))
    block = next(
        css for css in declarations
        if f"'{family}'" in css and "U+0000-00FF" in css
    )
    data = re.search(r"base64,([^)]*)", block)[1]
    target = BytesIO()
    with TTFont(BytesIO(base64.b64decode(data))) as source:
        source.flavor = None
        source.save(target)
    return target.getvalue()


@cache
def font(size, weight=500, family="Inter"):
    result = ImageFont.truetype(BytesIO(face(family)), size)
    result.set_variation_by_axes([weight])
    return result


@cache
def rupee_font(size):
    windows_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    candidates = (
        "DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
        windows_fonts / "segoeui.ttf",
        windows_fonts / "arial.ttf",
    )
    for candidate in candidates:
        try:
            face = ImageFont.truetype(str(candidate), size)
        except OSError:
            continue
        glyph = face.getmask("₹")
        if glyph.getbbox() and bytes(glyph) != bytes(face.getmask("\U0010ffff")):
            return face, "₹"
    return ImageFont.load_default(size=size), "INR "


def text(draw, xy, value, size, color=INK, weight=500, family="Inter", align="left"):
    anchor = {"left": "lt", "center": "mt", "right": "rt"}[align]
    draw.text(xy, value, fill=color, font=font(size, weight, family), anchor=anchor)


def wrapped(draw, xy, value, width, size, color=INK, weight=500):
    x, y = xy
    line = ""
    for word in value.split():
        candidate = f"{line} {word}".strip()
        if line and font(size, weight).getlength(candidate) > width:
            text(draw, (x, y), line, size, color, weight)
            y += round(size * 1.32)
            line = word
        else:
            line = candidate
    text(draw, (x, y), line, size, color, weight)


def pill(draw, x, y, value, color=INK, fill=PEACH):
    width = round(font(24, 650).getlength(value)) + 34
    draw.rounded_rectangle((x, y, x + width, y + 46), 12, fill)
    text(draw, (x + 17, y + 12), value, 24, color, 650)
    return width


@cache
def logo(variant):
    if variant == "sheet":
        return Image.open(REFERENCE / "contact-sheet.png").convert("RGB").crop((1277, 66, 1400, 95))
    return Image.open(REFERENCE / f"slide-0{variant}.png").convert("RGB").crop((88, 64, 252, 103))


def fields(body):
    return dict(re.findall(r"^\*\*([^*\n]+):\*\* (.+)$", body, flags=re.M))


def chrome(canvas, day, index, total, variant):
    draw = ImageDraw.Draw(canvas)
    dark = variant == 6
    muted, rule = ("#d5d3c9", "#41433c") if dark else (MUTED, RULE)
    canvas.paste(logo(variant), (88, 275))
    text(draw, (992, 286), f"Client workflows  ·  {day:02}", 25, muted, 600, align="right")
    draw.line((88, 342, 992, 342), rule, 2)
    draw.line((88, 1458, 992, 1458), rule, 2)
    text(draw, (88, 1484), "@omako.app", 25, muted, 600)
    text(draw, (992, 1484), f"{index:02} / {total:02}", 25, muted, 600, align="right")
    for dot in range(total):
        x = 540 - (total * 29 - 7) // 2 + dot * 29
        draw.rounded_rectangle((x, 1491, x + 21, 1496), 3,
                               ("#f3a28e" if dark else RED) if dot + 1 == index else rule)
    return draw


def kicker(draw, y, title, color=RED):
    draw.line((88, y + 9, 120, y + 9), color, 3)
    text(draw, (133, y), title.upper(), 26, color, 750)


def headline(draw, lines, copy, dark):
    if " ".join(lines).replace("*", "") != copy:
        raise ValueError(f"Headline does not match brief: {copy}")
    family = "Plus Jakarta Sans"
    chosen = next(
        font(size, 800, family)
        for size in range(77 if dark else 81, 70, -1)
        if all(font(size, 800, family).getlength(line.replace("*", "")) <= 899 for line in lines)
    )
    for index, line in enumerate(lines):
        plain, _, accent = line.partition("*")
        x = 88 - min(0, chosen.getbbox(plain or accent, anchor="ls")[0])
        y = 506 + round(chosen.size * .8) + 96 * index
        if plain:
            draw.text((x, y), plain, font=chosen, fill=PAPER if dark else INK, anchor="ls")
        if accent:
            draw.text((x + chosen.getlength(plain), y), accent, font=chosen, fill=RED, anchor="ls")


def card(draw, box, fill="#ffffff"):
    draw.rounded_rectangle(box, 25, fill, RULE, 2)


def labeled_row(draw, x, y, label, value, width):
    text(draw, (x, y), label, 27, MUTED, 650)
    wrapped(draw, (x, y + 41), value, width, 34, INK, 650)


def worked_example(draw, day, body):
    sample = re.search(r"^\*\*Illustrative fictional example\*\* · (.+)$", body, re.M)[1]
    name, city, project = sample.split(" · ")
    rows = [re.split(r": | → ", row, maxsplit=1) for row in re.findall(r"^- (.+)$", body, re.M)]
    kicker(draw, 429, "Worked example")
    text(draw, (88, 496), f"{name} · {city}", 63, INK, 800, "Plus Jakarta Sans")
    # The embedded Latin subsets omit the rupee sign.
    rupee, symbol = rupee_font(37)
    draw.text((88, 586), symbol, font=rupee, fill=MUTED, anchor="ls")
    draw.text((88 + rupee.getlength(symbol), 586), project[1:],
              font=font(37), fill=MUTED, anchor="ls")
    pill(draw, 88, 628, "Illustrative fictional example", fill="#eeeadf")

    y = 754
    if day == 2:
        for i, (role, person) in enumerate(rows):
            x = 88 + i * 466
            card(draw, (x, y, x + 438, y + 280))
            draw.rounded_rectangle((x + 31, y + 32, x + 100, y + 101), 16, PEACH)
            text(draw, (x + 65, y + 50), person[0], 33, RED, 750, align="center")
            labeled_row(draw, x + 31, y + 132, role, person, 370)
        return

    if day in (3, 5):
        if day == 5:
            card(draw, (88, y, 992, y + 164), "#f3f0e8")
            draw.rounded_rectangle((121, y + 17, 228, y + 147), 9, "#ffffff", "#d8d2c7", 2)
            draw.rounded_rectangle((133, y + 28, 216, y + 135), 5, "#dce3d3")
            draw.ellipse((157, y + 44, 193, y + 80), outline="#6c7b65", width=2)
            text(draw, (174, y + 91), "CEDAR", 16, "#424f3d", 750, align="center")
            draw.line((151, y + 120, 197, y + 120), "#6c7b65", 2)
            text(draw, (256, y + 43), "Front-label proof", 34, INK, 750)
            pill(draw, 256, y + 93, "v2", RED)
            y += 187
        height = 162 if day == 3 else 126
        for i, (label, value) in enumerate(rows):
            top = y + i * (height + 17)
            card(draw, (88, top, 992, top + height))
            draw.rounded_rectangle((114, top + 34, 172, top + 92), 14, PEACH)
            text(draw, (143, top + 52), f"0{i + 1}", 23, RED, 750, align="center")
            labeled_row(draw, 196, top + 24, label, value, 755)
        return

    if day == 6:
        for i, (label, value) in enumerate(rows[:2]):
            x = 88 + 466 * i
            card(draw, (x, y, x + 438, y + 203))
            pill(draw, x + 29, y + 26, "v4" if i == 0 else "1 approver", RED)
            labeled_row(draw, x + 29, y + 95, label, value, 380)
        card(draw, (88, y + 227, 992, y + 408), "#f3f0e8")
        labeled_row(draw, 120, y + 257, *rows[2], 840)
        return

    left, right = (182, 898) if day == 7 else (88, 992)
    title = {1: "Approval receipt", 4: "Client dependency", 7: "Client update"}[day]
    row_height = 158 if day == 7 else 139
    card(draw, (left, y, right, y + 94 + row_height * len(rows)))
    text(draw, (left + 32, y + 38), title, 31, INK, 750)
    if day != 7:
        chips = {1: ("v3", RED, PEACH), 4: ("Waiting on copy", "#664b25", "#f7edda")}
        value, color, fill = chips[day]
        width = round(font(24, 650).getlength(value)) + 34
        pill(draw, right - 32 - width, y + 24, value, color, fill)
    for i, (label, value) in enumerate(rows):
        top = y + 92 + i * row_height
        draw.line((left + 32, top, right - 32, top), RULE, 2)
        if day == 7:
            color = {"Done": "#46755e", "Blocked": "#9b642e", "Next": "#46728a"}[label]
            draw.ellipse((left + 32, top + 27, left + 43, top + 38), fill=color)
        x = left + (56 if day == 7 else 32)
        labeled_row(draw, x, top + 20, label, value, right - x - 32)


def frame(day, index, total, body, tag):
    variant = (1, 2, 6)[index - 1]
    background = (WARM, PAPER, DARK)[index - 1]
    canvas = Image.new("RGB", SIZE, background)
    draw = chrome(canvas, day, index, total, variant)
    if index == 2:
        worked_example(draw, day, body)
    else:
        kicker(draw, 429, TOPICS[day - 1] if index == 1 else "Put it into practice",
               RED if index == 1 else "#f3a28e")
        headline(draw, HOOK_LINES[day - 1] if index == 1 else ACTION_LINES[day],
                 fields(body)["On-screen copy"], index == 3)
    diff = ImageChops.difference(canvas, Image.new("RGB", SIZE, background))
    x1, y1, x2, y2 = diff.getbbox()
    if not (SAFE[0] <= x1 < x2 <= SAFE[2] + 1 and SAFE[1] <= y1 < y2 <= SAFE[3]):
        raise ValueError(f"Outside the safe area: day {day}, frame {index}")
    if tag and diff.crop(STICKER_AREA[tag]).getbbox():
        raise ValueError(f"Sticker area is not blank: day {day}, frame {index}")
    return canvas


def sticker_guide(canvas, tag, prompt, options, dark):
    draw = ImageDraw.Draw(canvas)
    x1, y1, x2, y2 = STICKER_AREA[tag]
    color = "#f3a28e" if dark else "#8f594b"
    for y in (y1, y2):
        for x in range(x1, x2, 20):
            draw.line((x, y, min(x + 10, x2), y), color, 3)
    for x in (x1, x2):
        for y in range(y1, y2, 20):
            draw.line((x, y, x, min(y + 10, y2)), color, 3)
    text(draw, (540, y1 + 28), f"{tag.upper()} STICKER", 28, color, 750, align="center")
    wrapped(draw, (x1 + 43, y1 + 84), prompt, x2 - x1 - 86, 44, color, 650)
    if options:
        wrapped(draw, (x1 + 43, y2 - 87), options, x2 - x1 - 86, 34, color)


def render_day(day):
    folder = ROOT / f"W01-D{day:02}-IG-ST"
    brief = (folder / "stories.md").read_text(encoding="utf-8")
    title = brief.splitlines()[0].removeprefix("# ").replace("sunday", "Sunday")
    source = brief.split("## Claims & guardrails check")[0]
    parts = re.split(r"^### Frame \d+ — (.+)\n", source, flags=re.M)[1:]
    total = int(re.search(r"\*\*Frame count:\*\* (\d+)", source)[1])
    if len(parts) != 2 * total:
        raise ValueError(f"Frame count does not match brief: {folder.name}")
    output = folder / "renders"
    output.mkdir(exist_ok=True)
    sheet = Image.new("RGB", (1440, 1006), SHEET)
    draw = ImageDraw.Draw(sheet)
    text(draw, (40, 32), f"WEEK 01 / DAY {day:02} · STORY CONTACT SHEET", 21, RED, 750)
    text(draw, (40, 68), title, 45, INK, 800, "Plus Jakarta Sans")
    sheet.paste(logo("sheet"), (1277, 72))
    for index, (label, body) in enumerate(zip(parts[::2], parts[1::2]), 1):
        metadata = fields(body)
        tag = next((kind for kind in STICKER_AREA if f"{kind} sticker" in metadata), None)
        canvas = frame(day, index, total, body, tag)
        canvas.save(output / f"frame-{index:02}.png", optimize=True)
        if tag:
            sticker_guide(canvas, tag, metadata[f"{tag} sticker"], metadata.get("Options"), index == 3)
        x = (1440 - (total * 424 + (total - 1) * 28)) // 2 + (index - 1) * 452
        draw.rectangle((x - 1, 139, x + 424, 894), outline="#d8d2c7")
        sheet.paste(canvas.resize((424, 754), Image.Resampling.LANCZOS), (x, 140))
        text(draw, (x, 910), f"{index:02}  ·  {label}", 24, MUTED, 650)
    text(draw, (40, 963), "Dashed guides show where to add native stickers. Guides are not on the upload PNGs.",
         19, MUTED, 600)
    if day == 5:
        text(draw, (1400, 963), "Hold until the live W01-D05-TPL link is verified.",
             19, RED, 650, align="right")
    sheet.save(output / "contact-sheet.png", optimize=True)
    print(f"{folder.name}: {total} frames, {SIZE[0]}x{SIZE[1]} px - {output.relative_to(ROOT)}/contact-sheet.png")


if __name__ == "__main__":
    for day in range(1, 8):
        render_day(day)
