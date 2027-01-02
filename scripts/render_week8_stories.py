"""Render Week 8 with Python 3.10+ and Pillow 12.3.0.

Run: python scripts/render_week8_stories.py
"""

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont


SCRIPTS = Path(__file__).resolve().parent
INSTAGRAM = SCRIPTS.parent / "instagram"
REFERENCE = INSTAGRAM / "carousels/W01-D01-IG-C/slides"
SIZE = (1080, 1920)
SAFE = (80, 250, 1000, 1670)
LANE = (144, 1136, 936, 1464)

WARM, PAPER, NIGHT = "#f7f5ef", "#fafaf8", "#20211e"
INK, MUTED, RED = "#1a1a18", "#5c5a54", "#bf2e1a"
LINE, SAND, PEACH, GREEN = "#e8e6df", "#f0ede5", "#fbe9e2", "#e9f2ea"
BLUSH = "#f3a28e"

TOPICS = (
    "Portal invitations",
    "Finding an invoice",
    "Project timelines",
    "Reviewing a submission",
    "Keeping feedback together",
    "Checking GST exports",
    "Choosing access",
)

HOOK_CARDS = (
    (("01", "Original inbox", "Invite sent"), ("02", "Colleague’s inbox", "Forwarded invite")),
    (("01", "Proposal", "Link in hand"), ("02", "Invoice", "Still looking")),
    (("01", "Teammate", "Week 3"), ("02", "Client", "Week 4")),
    (("v2", "Cover preview", "Illustrative submission"),),
    (("01", "Reply thread", ""), ("02", "Another reply", "")),
    (("01", "Invoice draft", "Earlier record"), ("02", "GST export", "CSV for selected period")),
    (("01", "Deliverables", "Designer’s work"), ("02", "Invoicing", "Owner’s work")),
)

NEXT_CARDS = {
    1: ("Portal access", "One invitation per address"),
    3: ("Agreed slot · Week 4", "Current in this fictional example"),
    5: ("Cover v3 · Feedback", "Latest in this fictional example"),
}


@dataclass(frozen=True)
class Frame:
    copy: tuple[str, ...]
    sticker: str


def read_story(path):
    source = path.read_text(encoding="utf-8")
    header, *sections = re.split(r"^## Frame (\d+)\s*$", source, flags=re.M)
    heading = re.match(r"# (.+)", header)
    if not heading:
        raise ValueError(f"{path.name}: missing story title")
    declared = re.search(r"^\- \*\*Frame Count:\*\* (\d+)$", header, re.M)
    if not declared or len(sections) != 2 * int(declared[1]) or not sections:
        raise ValueError(f"{path.name}: invalid frame count")

    frames = []
    for index, (number, body) in enumerate(zip(sections[::2], sections[1::2]), 1):
        copy = tuple(line[2:].removesuffix("\\") for line in body.splitlines() if line.startswith("> "))
        sticker = re.search(r"^\*\*Interactive Sticker:\*\* (.+)$", body, re.M)
        if int(number) != index or not copy or not sticker:
            raise ValueError(f"{path.name}: invalid frame {index}")
        frames.append(Frame(copy, "" if sticker[1].startswith("None") else sticker[1]))
    return heading[1], frames


@cache
def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(SCRIPTS / "fonts" / name), size, layout_engine=ImageFont.Layout.BASIC)


@cache
def logo(reference_slide):
    with Image.open(REFERENCE / f"slide-{reference_slide:02}.png") as image:
        return image.convert("RGB").crop((88, 64, 252, 103))


def wrap(text, face, width):
    lines = []
    line = ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if face.getlength(candidate) > width:
            if not line or face.getlength(word) > width:
                raise ValueError("A word is wider than its text box")
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines


def block(draw, xy, text, size, width, *, bold=False, fill=INK, leading=None, avoid_orphan=False):
    x, y = xy
    face = font(size, bold)
    step = leading or round(size * 1.26)
    lines = wrap(text, face, width)
    if avoid_orphan and len(lines) > 1 and " " not in lines[-1] and " " in lines[-2]:
        rest, word = lines[-2].rsplit(" ", 1)
        if face.getlength(f"{word} {lines[-1]}") <= width:
            lines[-2:] = [rest, f"{word} {lines[-1]}"]
    for line in lines:
        draw.text((x, y), line, font=face, fill=fill, anchor="lt")
        y += step
    return y


def eyebrow(draw, text, y, accent=RED):
    draw.line((88, y + 10, 119, y + 10), fill=accent, width=3)
    draw.text((135, y), text.upper(), font=font(26, True), fill=accent, anchor="lt")


def base(day, index, count):
    background, slide = ((WARM, 1), (PAPER, 2), (NIGHT, 6))[index - 1]
    image = Image.new("RGB", SIZE, background)
    image.paste(logo(slide), (88, 260))
    draw = ImageDraw.Draw(image)
    rule, quiet = ("#41433c", "#d5d3c9") if index == 3 else (LINE, MUTED)
    draw.text((992, 265), f"Client check-in  ·  {day:02}", font=font(27), fill=quiet, anchor="rt")
    draw.line((88, 322, 991, 322), fill=rule, width=2)
    draw.line((88, 1578, 991, 1578), fill=rule, width=2)
    draw.text((88, 1611), "@omako.app", font=font(24), fill=quiet, anchor="lt")
    draw.text((992, 1611), f"{index:02} / {count:02}", font=font(24), fill=quiet, anchor="rt")
    for i in range(count):
        x = 540 + (i - (count - 1) / 2) * 31
        active = BLUSH if index == 3 else RED
        draw.rounded_rectangle((x - 10, 1619, x + 10, 1623), radius=2, fill=active if i + 1 == index else rule)
    return image, draw, background


def hook(draw, day, text):
    eyebrow(draw, TOPICS[day - 1], 444)
    y = block(draw, (88, 503), text, 69, 904, bold=True, leading=85, avoid_orphan=True) + 42
    cards = HOOK_CARDS[day - 1]
    width = 441 if len(cards) == 2 else 904
    if y + 177 >= LANE[1]:
        raise ValueError("Hook cards exceed the space available above the sticker")
    for i, (tag, title, detail) in enumerate(cards):
        x = 88 + i * (width + 22)
        draw.rounded_rectangle((x, y, x + width - 1, y + 177), 22, fill=PAPER, outline=LINE, width=2)
        draw.rounded_rectangle((x + 23, y + 26, x + 87, y + 85), 13, fill=PEACH if i == 0 else SAND)
        draw.text((x + 55, y + 55), tag, font=font(25, True), fill=RED if i == 0 else MUTED, anchor="mm")
        last = block(draw, (x + 105, y + 31), title, 31, width - 128, bold=True)
        if detail:
            block(draw, (x + 105, last + 5), detail, 24, width - 128, fill=MUTED)
        else:
            for offset, length in ((9, 212), (31, 152)):
                draw.rounded_rectangle((x + 105, last + offset, x + 105 + length, last + offset + 8), 4, fill=LINE)
            if i == 1:
                block(draw, (x + 105, last + 53), "Changes requested", 24, width - 128, fill=MUTED)
        if day == 1 and i == 1:
            draw.rounded_rectangle((x + 105, y + 116, x + 158, y + 150), 5, outline=MUTED, width=2)
            draw.line(((x + 106, y + 121), (x + 132, y + 137), (x + 157, y + 121)), fill=MUTED, width=2)
        if day == 4:
            draw.rounded_rectangle((x + 672, y + 19, x + 872, y + 158), 12, fill=SAND)
            draw.rounded_rectangle((x + 689, y + 41, x + 777, y + 53), 5, fill=RED)
            draw.rounded_rectangle((x + 689, y + 66, x + 754, y + 74), 4, fill=MUTED)
            draw.rounded_rectangle((x + 787, y + 58, x + 852, y + 139), 8, fill=PEACH)


def example(draw, day, copy):
    label, _, subject = copy[0].partition(" · ")
    draw.rounded_rectangle((88, 448, 390, 496), 11, fill=SAND)
    draw.text((107, 459), label, font=font(26, True), fill=MUTED, anchor="lt")
    y = block(draw, (88, 533), subject, 65, 904, bold=True, leading=80) + 36

    if day == 6:
        for i, line in enumerate(copy[1:3]):
            heading, _, value = line.partition(": ")
            x = 88 + i * 463
            draw.rounded_rectangle((x, y, x + 440, y + 211), 22, fill=SAND if i == 0 else GREEN)
            block(draw, (x + 27, y + 30), heading, 29, 386, bold=True)
            block(draw, (x + 27, y + 94), value.removesuffix("."), 63, 386, bold=True)
        block(draw, (88, y + 265), copy[3], 39, 904, fill=MUTED)
        return

    rows = copy[1:-1] if day == 7 else copy[1:]
    for i, line in enumerate(rows, 1):
        emphasis = (day == 3 and i == 2) or (day == 5 and i == 3)
        face = font(39, emphasis)
        line_count = len(wrap(line, face, 752))
        height = max(116, 60 + 49 * line_count)
        draw.rounded_rectangle((88, y, 991, y + height), 22, fill=GREEN if emphasis else "white", outline=LINE, width=2)
        draw.rounded_rectangle((112, y + 25, 172, y + 85), 13, fill=SAND)
        draw.text((142, y + 55), f"{i:02}", font=font(23, True), fill=MUTED, anchor="mm")
        block(draw, (195, y + 33), line, 39, 752, bold=emphasis, leading=49)
        y += height + 21
    if day == 7:
        block(draw, (88, y + 20), copy[-1], 34, 904, fill=MUTED)


def next_step(draw, day, text):
    eyebrow(draw, "What to do next", 444, BLUSH)
    y = block(draw, (88, 503), text, 59, 904, bold=True, fill=PAPER, leading=75) + 38
    if y + 125 >= LANE[1]:
        raise ValueError("Next step exceeds the space available above the sticker")
    draw.rounded_rectangle((88, y, 991, y + 125), 20, fill="#382c26", outline="#522d22", width=2)
    title, note = NEXT_CARDS[day]
    draw.text((119, y + 23), title, font=font(32, True), fill="#f9e8df", anchor="lt")
    draw.text((119, y + 70), note, font=font(26), fill="#d5d3c9", anchor="lt")


def render_frame(day, index, count, frame):
    image, draw, background = base(day, index, count)
    if index == 1:
        hook(draw, day, " ".join(frame.copy))
    elif index == 2:
        example(draw, day, frame.copy)
    else:
        next_step(draw, day, " ".join(frame.copy))

    ink = ImageChops.difference(image, Image.new("RGB", SIZE, background))
    box = ink.getbbox()
    if box[0] < SAFE[0] or box[1] < SAFE[1] or box[2] > SAFE[2] or box[3] > SAFE[3]:
        raise ValueError("Story content crosses the safe zone")
    if frame.sticker and ink.crop(LANE).getbbox():
        raise ValueError("Story content crosses the blank sticker lane")
    return image


def show_sticker_guide(image, sticker):
    draw = ImageDraw.Draw(image)
    x1, y1, x2, y2 = LANE
    draw.rounded_rectangle(LANE, 24, fill=PAPER)
    for x in range(x1 + 16, x2 - 5, 28):
        for y in (y1, y2):
            draw.line((x, y, min(x + 15, x2 - 5), y), fill=RED, width=4)
    for y in range(y1 + 16, y2 - 5, 28):
        for x in (x1, x2):
            draw.line((x, y, x, min(y + 15, y2 - 5)), fill=RED, width=4)

    kind, _, details = sticker.partition(": ")
    prompt, _, options = details.partition(" — ")
    block(draw, (x1 + 29, y1 + 36), f"{kind.upper()} · PLACEMENT GUIDE", 29, x2 - x1 - 58, bold=True, fill=RED)
    y = block(draw, (x1 + 29, y1 + 96), prompt, 42, x2 - x1 - 58, bold=True) + 18
    y = block(draw, (x1 + 29, y), options, 31, x2 - x1 - 58, fill=MUTED)
    if y > y2 - 20:
        raise ValueError("Sticker text exceeds the contact sheet guide")


def contact_sheet(day, title, frames, images):
    margin, gutter, thumb = 48, 34, (468, 832)
    width = 2 * margin + len(frames) * thumb[0] + (len(frames) - 1) * gutter
    sheet = Image.new("RGB", (width, 1140), "#ebe8df")
    draw = ImageDraw.Draw(sheet)
    draw.text((margin, 40), f"WEEK 08 / DAY {day:02} · CONTACT SHEET", font=font(24, True), fill=RED, anchor="lt")
    heading_end = block(
        draw, (margin, 83), title, 39, width - 2 * margin, bold=True, leading=48, avoid_orphan=True
    )
    if heading_end > 193:
        raise ValueError("Contact sheet title exceeds the header")
    for i, (frame, image) in enumerate(zip(frames, images)):
        x, y = margin + i * (thumb[0] + gutter), 205
        preview = image.copy()
        if frame.sticker:
            show_sticker_guide(preview, frame.sticker)
        draw.rectangle((x - 1, y - 1, x + thumb[0], y + thumb[1]), outline="#d8d4c9")
        sheet.paste(preview.resize(thumb, Image.Resampling.LANCZOS), (x, y))
        draw.text((x, y + thumb[1] + 17), f"FRAME {i + 1:02}", font=font(23, True), fill=MUTED, anchor="lt")
    draw.text((margin, 1100), "Dashed guides are for placement only. Upload the individual frame PNGs.", font=font(22), fill=MUTED, anchor="lt")
    return sheet


def main():
    total = 0
    for day in range(1, 8):
        set_id = f"W08-D{day:02}-IG-ST"
        folder = INSTAGRAM / "stories" / set_id
        title, frames = read_story(folder / "STORY.md")
        images = [render_frame(day, i, len(frames), frame) for i, frame in enumerate(frames, 1)]
        sheet = contact_sheet(day, title, frames, images)
        output = folder / "renders"
        output.mkdir(exist_ok=True)
        for i, image in enumerate(images, 1):
            image.save(output / f"frame-{i:02}.png", optimize=True)
        sheet.save(output / "contact-sheet.png", optimize=True)
        print(f"{set_id}: {len(frames)} frames at 1080x1920 + contact-sheet.png")
        total += len(frames)
    print(f"Rendered {total} frames and 7 contact sheets.")


if __name__ == "__main__":
    main()
