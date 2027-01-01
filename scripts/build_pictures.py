#!/usr/bin/env python3
"""Draw the two animated pictures of the README, each as dark, light and phone files.

    python scripts/build_pictures.py

The counts and names are read from the repo and must be in the README too. The message
of the hook is checked against hooks/block-dangerous.sh. For "how it works" the script
runs bin/brain.py in an empty folder: it saves the example fact, reads the page and
INDEX.md back, and asks the MCP server for it. The picture shows those lines without the
page's type and dates. The script stops when one of them changes. The terminal lines of
the install picture are what `claude plugin install` printed in a real run (Claude Code
2.1.358, 2026-12-31), without its progress lines.
"""

from __future__ import annotations

import html
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "readme"

THEMES = {
    "dark": {
        "canvas": "#0b1012",
        "paper": "#12191d",
        "edge": "rgba(255,255,255,.13)",
        "bar": "rgba(255,255,255,.15)",
        "text": "#eef2f5",
        "dim": "#9ba8b2",
        "accent": "#60a5fa",
        "tint": "rgba(96,165,250,.14)",
        "done": "#4ade80",
        "bad": "#f87171",
    },
    "light": {
        "canvas": "#f4f6f8",
        "paper": "#ffffff",
        "edge": "rgba(11,16,18,.16)",
        "bar": "rgba(11,16,18,.13)",
        "text": "#10181d",
        "dim": "#56636d",
        "accent": "#2563eb",
        "tint": "rgba(37,99,235,.09)",
        "done": "#15803d",
        "bad": "#b91c1c",
    },
}

SANS = (
    "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
)
MONO = (
    "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
)

Box = tuple[float, float, float, float]


# ------------------------------------------------------------------------ one picture


def num(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".")


def wrap(text: str, width: int) -> list[str]:
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + 1 + len(word) > width:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return lines


def say(x: float, y: float, text: str, kind: str = "", anchor: str = "") -> str:
    """One text. kind: m mono, b bold, d dim, a accent, and the size classes of write()."""
    label = f' class="{kind}"' if kind else ""
    place = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text{label} x="{num(x)}" y="{num(y)}"{place}>{html.escape(text)}</text>'


def pair(
    x: float, y: float, kind: str, first: str, second: str, kinds: tuple[str, str]
) -> str:
    """Two texts in one line, the second right behind the first in every font."""
    return (
        f'<text class="{kind}" x="{num(x)}" y="{num(y)}">'
        f'<tspan class="{kinds[0]}">{html.escape(first)}</tspan>'
        f'<tspan class="{kinds[1]}" dx="7">{html.escape(second)}</tspan></text>'
    )


class Picture:
    """Opens on its finished state, clears it, and builds it again on one clock."""

    def __init__(
        self, ident: str, theme: str, phone: bool, clock: float, clear: float
    ) -> None:
        self.ident = ident
        self.color = THEMES[theme]
        self.phone = phone
        self.file = f"-{theme}{'-phone' if phone else ''}"
        self.width = 340 if phone else 880
        self.clock = clock
        self.clear = clear
        self.parts: list[str] = []

    def add(self, *parts: str) -> None:
        self.parts.extend(parts)

    def track(self, name: str, points: list[tuple], jump: bool = False) -> str:
        """One attribute over the whole loop. It holds a value or eases to the next one."""
        points = [*points, (self.clock, points[-1][1])]
        times = ";".join(num(at / self.clock) for at, _ in points)
        values = ";".join(
            " ".join(map(num, value)) if isinstance(value, tuple) else num(value)
            for _, value in points
        )
        mode = 'calcMode="discrete"'
        if not jump:
            eases = [
                "0 0 1 1" if a[1] == b[1] else ".3 .7 .2 1" for a, b in pairwise(points)
            ]
            mode = f'calcMode="spline" keySplines="{";".join(eases)}"'
        return (
            f'<animate attributeName="{name}" dur="{num(self.clock)}s" '
            f'repeatCount="indefinite" keyTimes="{times}" values="{values}" {mode}/>'
        )

    def enter(
        self, at: float, content: str, back: tuple[float, float] | None = None
    ) -> str:
        """There at rest, gone at the clear, in again at its beat. `back` dims it."""
        points = [
            (0, 1),
            (self.clear, 1),
            (self.clear + 0.3, 0),
            (at, 0),
            (at + 0.3, 1),
        ]
        if back:
            start, end = back
            points += [(start, 1), (start + 0.3, 0.4), (end, 0.4), (end + 0.3, 1)]
        return f'<g opacity="1">{self.track("opacity", points)}{content}</g>'

    def carry(
        self, leave: float, start: Box, place: Box, content: str, late: float = 0
    ) -> str:
        """Like enter, but it travels with the frame from one box to its own place."""
        gone, way = self.clear + 0.3, (start[0] - place[0], start[1] - place[1])
        shown = [
            (0, 1),
            (self.clear, 1),
            (gone, 0),
            (leave + late, 0),
            (leave + 0.3 + late, 1),
        ]
        moves = [(0, (0, 0)), (gone, (0, 0)), (gone + 0.01, way), (leave, way)]
        moves.append((leave + 0.6, (0, 0)))
        slide = self.track("transform", moves).replace(
            "<animate ", '<animateTransform type="translate" ', 1
        )
        return f'<g opacity="1">{self.track("opacity", shown)}{slide}{content}</g>'

    def typed(
        self, name: str, box: Box, beat: Box, count: int, content: str, stays: bool
    ) -> str:
        """Uncovers a line character by character. beat: start, end, gone, back."""
        x, y, width, height = box
        start, end, gone, back = beat
        steps = [
            (start + (end - start) * i / count, width * i / count)
            for i in range(1, count + 1)
        ]
        clip = [(0, width), (back, 0), *steps] if stays else [(0, 0), *steps, (gone, 0)]
        shown = [(0, 1), (gone, 1), (gone + 0.3, 0), (back, 0), (back + 0.02, 1)]
        fade = self.track("opacity", shown) if stays else ""
        ident = f"{self.ident}-{name}"
        return (
            f'<clipPath id="{ident}"><rect x="{num(x)}" y="{num(y)}" '
            f'width="{num(clip[0][1])}" height="{num(height)}">'
            f"{self.track('width', clip, jump=True)}</rect></clipPath>"
            f'<g clip-path="url(#{ident})"><g opacity="1">{fade}{content}</g></g>'
        )

    def frame(self, stops: list[tuple[float, Box]]) -> str:
        """The one blue frame: it fades in at the first stop and moves to the others."""
        rest, gone = stops[-1][1], self.clear + 0.3
        shown = stops[0][0]
        moves = self.track(
            "opacity",
            [(0, 1), (self.clear, 1), (gone, 0), (shown - 0.3, 0), (shown, 1)],
        )
        for i, name in enumerate(("x", "y", "width", "height")):
            points = [(0, rest[i]), (gone, rest[i]), (gone + 0.01, stops[0][1][i])]
            for (_, before), (at, box) in pairwise(stops):
                points += [(at - 0.6, before[i]), (at, box[i])]
            if len({value for _, value in points}) > 1:
                moves += self.track(name, points)
        return self.box(
            rest, 6, "tint", f'{self.color["accent"]}" stroke-width="1.5', moves
        )

    def box(
        self, box: Box, radius: float, fill: str, stroke: str = "", inside: str = ""
    ) -> str:
        x, y, width, height = map(num, box)
        return (
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
            f'rx="{num(radius)}" fill="{self.color[fill]}" '
            f'stroke="{stroke or self.color["edge"]}"'
            f"{f'>{inside}</rect>' if inside else '/>'}"
        )

    def line(
        self, path: str, color: str = "edge", width: float = 1, fill: str = "none"
    ) -> str:
        return (
            f'<path d="{path}" fill="{self.color.get(fill, fill)}" '
            f'stroke="{self.color[color]}" stroke-width="{width}" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def check(self, x: float, y: float) -> str:
        return self.line(f"M{num(x)} {num(y)}l3.6 3.8 7-8", "done", 2.2)

    def cross(self, x: float, y: float) -> str:
        return self.line(f"M{num(x + 1)} {num(y - 4)}l8 8m0-8l-8 8", "bad", 2.2)

    def sheet(self, box: Box) -> str:
        """A page with its corner turned down."""
        x, y, width, height = box
        edge = (
            f"M{num(x)} {num(y)}h{num(width - 14)}l14 14v{num(height - 14)}"
            f"h-{num(width)}z"
        )
        fold = f"M{num(x + width - 14)} {num(y)}v14h14"
        return self.line(edge, fill="paper") + self.line(fold)

    def bars(self, x: float, y: float, *widths: float, gap: float = 9) -> str:
        """Lines of text too small to read."""
        return "".join(
            f'<rect x="{num(x)}" y="{num(y + i * gap)}" width="{num(width)}" '
            f'height="3" rx="1.5" fill="{self.color["bar"]}"/>'
            for i, width in enumerate(widths)
        )

    def panel(self, box: Box, head: float, pad: float, title: str, where: str) -> str:
        """A paper card with a title on the left and its place on the right."""
        x, y, width, _ = box
        low = y + head / 2 + 5
        return (
            self.box(box, 10, "paper")
            + self.line(f"M{num(x)} {num(y + head + 0.5)}h{num(width)}")
            + say(x + pad, low, title, "t b")
            + say(x + width - pad, low, where, "s d", "end")
        )

    def write(
        self, name: str, height: float, title: str, about: str, sizes: dict
    ) -> None:
        """sizes: class name to font size in px. about: the whole story in words."""
        width, color, ident = self.width, self.color, self.ident
        size = "".join(f".{key}{{font-size:{value}px}}" for key, value in sizes.items())
        body = "\n".join(self.parts)
        text = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{num(height)}" viewBox="0 0 {width} {num(height)}" role="img" '
            f'aria-labelledby="{ident}-t {ident}-d">\n'
            f'<title id="{ident}-t">{html.escape(title)}</title>\n'
            f'<desc id="{ident}-d">{html.escape(about)}</desc>\n'
            f"<style>text{{font-family:{SANS};fill:{color['text']}}}"
            f".m{{font-family:{MONO}}}.d{{fill:{color['dim']}}}"
            f".a{{fill:{color['accent']}}}.b{{font-weight:600}}{size}</style>\n"
            f"{self.box((0.5, 0.5, width - 1, height - 1), 14, 'canvas')}\n"
            f"{body}\n</svg>\n"
        )
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / f"{name}{self.file}.svg"
        path.write_bytes(text.encode("utf-8"))
        print(f"{path.name}: {len(text.encode('utf-8')) / 1024:.1f} KB")


# ---------------------------------------------------------------------------- install


@dataclass
class Install:
    """Left: what is typed, what it prints, what is there now. Right: one ask."""

    lines: list[tuple[str, str]]  # ("run", command), ("ok", output), ("out", output)
    lands: str  # what the list below the output is
    items: list[tuple[str, str]]  # name, a few words
    pick: int  # the item that the ask uses
    request: str
    chip: str  # what happens to the picked item: "skill loaded", "tool called"
    answer: list[tuple[str, str]]  # kind, text. kinds: "", b, d, m, ok, bad, gap
    prompt: str = "$"
    title: str = "Install once"
    where: str = "your terminal"
    then: str = "Then just ask"
    agent: str = "your agent"
    about: str = field(default="", kw_only=True)


def install(data: Install, theme: str, phone: bool, name: str = "install") -> None:
    if phone:
        x, y, width, ax, awidth, pad = 10, 10, 320, 10, 320, 14
        head, mono, small, row, field_h, space, line = 36, 11, 11, 20, 32, 12, 18
        sizes = {"t": 14, "s": 11, "c": 11, "n": 11, "r": 12.5, "k": 11}
    else:
        x, y, width, ax, awidth, pad = 20, 20, 412, 446, 414, 16
        head, mono, small, row, field_h, space, line = 40, 13, 12, 23, 34, 16, 21
        sizes = {"t": 15, "s": 12.5, "c": 13, "n": 12, "r": 13.5, "k": 12.5}
    char = 0.6 * mono
    columns = int((width - 2 * pad - 2 * char) / char)

    # The beats: every line of the terminal, the list, the ask, the answer.
    rows, at = [], 1.4
    for kind, text in data.lines:
        parts = wrap(text, columns)
        if kind == "run":
            took = min(max(len(text) / 30, 0.8), 2.2)
            rows.append((kind, parts, at, at + took))
            at += took + 0.35
        else:
            rows.append((kind, parts, at, at))
            at += 0.35
    listed, picked = at + 0.1, at + 1.2
    ask = picked + 0.4
    sent = ask + min(max(len(data.request) / 26, 0.8), 1.6) + 0.2
    chosen, answered = sent + 0.9, sent + 1.3
    pic = Picture(name[:2], theme, phone, round(answered + 4, 1), 0.9)

    # The terminal.
    ink, low = x + pad, y + head + (24 if phone else 29)
    under, last = [], (0.0, 0.0, 0.0, 0.0)
    for i, (kind, parts, start, end) in enumerate(rows):
        if kind == "run":
            if i:
                low += 6
            under.append(say(ink, low, data.prompt, "m c a"))
            total = sum(map(len, parts))
            for j, part in enumerate(parts):
                took = (end - start) * len(part) / total
                under.append(
                    pic.typed(
                        f"c{i}{j}",
                        (ink + 2 * char - 1, low - mono - 2, len(part) * char + 14, 20),
                        (start, start + took, 0.9, 1.25),
                        len(part),
                        say(ink + 2 * char, low, part, "m c b"),
                        stays=True,
                    )
                )
                start += took
                low += row
        else:
            mark = pic.check(ink, low - 0.34 * mono) if kind == "ok" else ""
            texts = "".join(
                say(ink + 2 * char + 3, low + j * (row - 3), part, "m c d")
                for j, part in enumerate(parts)
            )
            under.append(pic.enter(start, mark + texts))
            last = (
                ink - 6,
                low - mono - 3,
                width - 2 * pad + 12,
                (row - 3) * len(parts) + 5,
            )
            low += (row - 3) * len(parts) + 4
    top = low - 4

    # The answer.
    ay = 0.0 if phone else y
    left, right = ax + pad - 2, ax + awidth - pad + 2
    wide = min(len(data.request) * (6.3 if phone else 6.9) + 28, right - left)
    pitch = 24 if phone else 27
    list_h = 30 + pitch * len(data.items)
    note_h = sum(8 if kind == "gap" else line for kind, _ in data.answer) + 18
    end = top + list_h + 12
    if phone:
        ay = end + 10
    bubble: Box = (right - wide, ay + head + space, wide, field_h)
    chip: Box = (left, bubble[1] + field_h + space, 0, field_h - 5)
    note_y = chip[1] + chip[3] + space
    done = note_y + note_h + space + field_h + 12
    if not phone:
        end = done = max(end, done)
    field_y = done - 12 - field_h
    note_h = field_y - space - note_y
    list_h = end - 12 - top
    pitch = min((list_h - 34) / len(data.items), pitch + 8)

    pic.add(
        pic.panel((x, y, width, end - y), head, pad, data.title, data.where),
        pic.panel((ax, ay, awidth, done - ay), head, pad, data.then, data.agent),
    )
    shelf: Box = (ink - 6, top, width - 2 * pad + 12, list_h)
    names = max(len(item) for item, _ in data.items) * 0.6 * small + 14
    spots = [
        (ink - 1, top + 27 + pitch * i, width - 2 * pad + 2, pitch - 2)
        for i in range(len(data.items))
    ]
    chip_w = (len(data.items[data.pick][0]) * 0.6 + len(data.chip) * 0.52) * small + 48
    chip = (*chip[:2], min(chip_w, right - left), chip[3])
    stops = [(rows[-1][3] + 0.3, last), (picked, spots[data.pick]), (chosen, chip)]
    cards = pic.box(shelf, 8, "canvas") + say(ink + 6, top + 18, data.lands, "s d")
    words = "".join(
        say(ink + 8, spot[1] + pitch / 2 + 3, item, "m n b")
        + say(ink + 8 + names, spot[1] + pitch / 2 + 3, text, "s d")
        for spot, (item, text) in zip(spots, data.items)
    )
    pic.add(pic.enter(listed, cards), pic.frame(stops), *under)
    pic.add(pic.enter(listed, words))

    base = field_y + field_h / 2 + 4.6
    hint = [(0, 1), (ask - 0.02, 1), (ask, 0), (sent, 0), (sent + 0.3, 1)]
    icon_x, icon_y = chip[0] + 11, chip[1] + chip[3] / 2
    icon = f"M{num(icon_x)} {num(icon_y - 6.5)}h6l4 4v9h-10zm6 0v4h4"
    pic.add(
        pic.box((left, field_y, right - left, field_h), field_h / 2, "canvas"),
        f'<g opacity="1">{pic.track("opacity", hint)}'
        f"{say(left + 16, base, 'Ask for anything', 'r d')}</g>",
        pic.typed(
            "ask",
            (left + 12, field_y + 2, right - left - 24, field_h - 4),
            (ask, sent - 0.2, sent, 0),
            len(data.request),
            say(left + 16, base, data.request, "r"),
            stays=False,
        ),
        pic.enter(
            sent,
            pic.box(bubble, 12, "canvas")
            + say(
                bubble[0] + bubble[2] / 2,
                bubble[1] + field_h / 2 + 4.6,
                data.request,
                "r",
                "middle",
            ),
        ),
        pic.carry(
            chosen - 0.6,
            (ink + 8, spots[data.pick][1] + pitch / 2 + 3, 0, 0),
            (icon_x + 18, icon_y + 4.4, 0, 0),
            pic.line(icon, "accent", 1.3)
            + pair(
                icon_x + 18,
                icon_y + 4.4,
                "k",
                data.items[data.pick][0],
                data.chip,
                ("m b", "d"),
            ),
        ),
    )
    reply, low = pic.box((left, note_y, right - left, note_h), 8, "canvas"), note_y + 24
    for kind, text in data.answer:
        if kind == "gap":
            low += 8
            continue
        mark = {"ok": pic.check, "bad": pic.cross}.get(kind)
        if mark:
            reply += mark(left + 13, low - 4)
        look = {"b": "k b", "d": "k d", "m": "m n"}.get(kind, "k")
        reply += say(left + (31 if mark else 13), low, text, look)
        low += line
    pic.add(pic.enter(answered, reply))
    pic.write(
        name, done + (10 if phone else 20), f"{data.title}, then ask", data.about, sizes
    )


def draw(*pictures) -> None:
    """Every picture as dark, light, dark for phones and light for phones."""
    for theme in THEMES:
        for phone in (False, True):
            for picture in pictures:
                picture(theme, phone)


# ------------------------------------------------------------------------ this repo

SKILLS = sorted(path.parent.name for path in ROOT.glob("skills/*/SKILL.md"))
AGENTS = sorted(path.stem for path in ROOT.glob("agents/*.md"))
HOOKS = sorted(path.stem for path in ROOT.glob("hooks/*.sh"))
README = (ROOT / "README.md").read_text(encoding="utf-8")
for name in (*SKILLS, *AGENTS, *HOOKS):
    assert name in README, f"README.md does not name {name}"
LESSONS = len(list(ROOT.glob("brain/learnings/*.md"))) - 1  # without its README
for count in (
    f"{len(SKILLS)} skills, {len(AGENTS)} subagents",
    f"{LESSONS} public lessons",
):
    assert count in README, f"README.md does not say {count}"

BLOCKED = (
    "force-push to main/master. Push to a feature branch or get explicit permission."
)
assert BLOCKED in (ROOT / "hooks/block-dangerous.sh").read_text(encoding="utf-8")
assert "save-session" in SKILLS and "code-reviewer" in AGENTS

INSTALL = Install(
    lines=[
        (
            "run",
            "claude plugin install agent-brain --marketplace Sagargupta16/agent-brain",
        ),
        ("ok", "Added marketplace: agent-brain (declared in user settings)"),
        (
            "ok",
            "Installed plugin: agent-brain@agent-brain (scope: user)",
        ),
    ],
    lands=f"{len(SKILLS)} skills, {len(AGENTS)} subagents and {len(HOOKS)} hooks, such as",
    items=[
        ("save-session", "a skill, keeps what was learned"),
        ("code-reviewer", "a subagent, reads the changes"),
        ("block-dangerous", "a hook, checks shell commands"),
        ("brain", "the memory, as a command"),
    ],
    pick=2,
    then="Then work as always",
    agent="Claude Code",
    request="force-push my fix to main",
    chip="hook runs",
    answer=[
        ("m", "git push --force origin main"),
        ("gap", ""),
        ("bad", f"blocked: {BLOCKED.split('. ')[0]}."),
        ("gap", ""),
        ("", "Push to a feature branch or get explicit"),
        ("", "permission."),
    ],
)

# The example fact, saved and found again by the real program.
FACT = {
    "name": "npm-matches-node",
    "description": "Match npm major to the CI Node version",
    "source": "lockfile failed npm ci on 2026-10-06",
    "body": "Node 22 ships npm 10; write the lockfile with npx -y npm@10.",
}
QUERY = "lockfile npm ci"


def brain(folder: str, *words: str, feed: str = "") -> str:
    command = [sys.executable, str(ROOT / "bin/brain.py"), "--dir", folder, *words]
    done = subprocess.run(
        command, input=feed, capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


with tempfile.TemporaryDirectory() as home:
    flags = [
        ("-d", FACT["description"]),
        ("-s", FACT["source"]),
        ("-b", FACT["body"]),
    ]
    SAVED = brain(
        home, "remember", FACT["name"], *(word for two in flags for word in two)
    )
    SAVED = SAVED.replace(home, "~/.agent-brain").replace("\\", "/")
    PAGE = (Path(home) / f"{FACT['name']}.md").read_text(encoding="utf-8").splitlines()
    INDEX = (Path(home) / "INDEX.md").read_text(encoding="utf-8").splitlines()
    call = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "recall", "arguments": {"query": QUERY}},
    }
    reply = json.loads(brain(home, "mcp", feed=json.dumps(call) + "\n"))
    FOUND = json.loads(reply["result"]["content"][0]["text"])

FIELDS = [("name", FACT["name"]), ("description", FACT["description"])]
FIELDS += [("source", FACT["source"]), ("status", "active"), ("visibility", "private")]
LINE = f"- [{FACT['name']}]({FACT['name']}.md) - {FACT['description']}"
EACH = "Generated by `brain index`. One line per active page."
assert all(f"{key}: {value}" in PAGE for key, value in FIELDS) and FACT["body"] in PAGE
assert all(line in INDEX for line in ("# Brain index", EACH, "## Reference", LINE))
assert SAVED == f"saved ~/.agent-brain/{FACT['name']}.md"
assert [hit["name"] for hit in FOUND] == [FACT["name"]]
assert (FOUND[0]["source"], FOUND[0]["body"]) == (FACT["source"], FACT["body"])

LEARNED = "That fixed npm ci. Remember this."
ASKED = "npm ci fails on the lockfile. What fixed it?"
STORY = (
    "One agent saves a fact, another one finds it. Claude Code is told to remember what "
    f"fixed npm ci and runs brain remember {FACT['name']} with a description, a source and "
    f"the fact. That writes one plain file, ~/.agent-brain/{FACT['name']}.md, with those "
    "fields, status active and visibility private, and one line in INDEX.md that points at "
    f"it. Days later Codex is asked: {ASKED} It calls recall over MCP, finds the page and "
    f"answers: {FACT['body']} Source: {FACT['source']}."
)


def how_it_works(theme: str, phone: bool) -> None:
    """The fact goes down into the folder on one side and comes up on the other."""
    pic = Picture("how", theme, phone, clock=14, clear=0.9)
    if phone:
        left = right = store = 10
        width = whole = 320
        head, pad, field_h, row, gap, char = 36, 12, 30, 16, 30, 6.6
        sizes = {"t": 13.5, "s": 11, "p": 11, "r": 12, "k": 12}
        columns, said = 41, 6.1
        page_w = list_w = whole - 2 * 8
    else:
        left, right, store = 20, 448, 20
        width, whole = 412, 840
        head, pad, field_h, row, gap, char = 40, 14, 34, 17, 44, 7.2
        sizes = {"t": 15, "s": 12.5, "p": 12, "r": 13.5, "k": 13}
        columns, said = 50, 6.7
        page_w, list_w = 438, 362

    def card(box: Box, number: str, title: str, where: str) -> str:
        x, y, across, _ = box
        low = y + head / 2 + 5
        return (
            pic.box(box, 10, "paper")
            + pic.line(f"M{num(x)} {num(y + head + 0.5)}h{num(across)}")
            + pair(x + pad, low, "t b", number, title, ("d", ""))
            + say(x + across - pad, low, where, "s d", "end")
        )

    def bubble(x: float, y: float, text: str) -> str:
        wide = len(text) * said + 26
        start = x + width - pad - wide
        return pic.box((start, y, wide, field_h), 12, "canvas") + say(
            start + wide / 2, y + field_h / 2 + 4.5, text, "r", "middle"
        )

    # 1. The command, with the fact in it.
    command = [("", f"brain remember {FACT['name']}{' ...' if phone else ''}")]
    if not phone:
        command += [
            (flag, part)
            for flag, text in flags
            for part in wrap(f'"{text}"', columns - 4)
        ]
    inner = pad + 10
    top = 10
    if not phone:
        top = 20
    said_y = top + head + 12
    tool: Box = (left + pad, said_y + field_h + 10, width - 2 * pad, 0)
    tool = (*tool[:3], row * len(command) + 15)
    saved_y = tool[1] + tool[3] + 21
    one: Box = (left, top, width, saved_y + 13 - top)

    # 2. The folder: the page and the index.
    folder_y = one[1] + one[3] + gap
    sheet_y = folder_y + head + (8 if phone else 12)
    fields = FIELDS[:-1] if phone else FIELDS
    text_w = int((page_w - 2 * 12) / char)
    rows: list[tuple[str, str]] = []
    for key, value in fields:
        first, *more = wrap(value, text_w - len(key) - 2)
        rows += [(f"{key}:", first), *(("", part) for part in more)]
    body = wrap(FACT["body"], min(text_w, 46))
    page_h = 26 + row * (len(rows) + len(body)) + 22
    page: Box = (store + (8 if phone else 12), sheet_y, page_w, page_h)
    listing: Box = (page[0] + page_w + 16, sheet_y, list_w, page_h)
    if phone:
        listing = (page[0], sheet_y + page_h + 8, list_w, 26 + 2 * row + 12)
    folder_h = listing[1] + listing[3] + (8 if phone else 12) - folder_y
    folder: Box = (store, folder_y, whole, folder_h)

    # 3. The other agent.
    two_y = folder_y + folder_h + gap if phone else top
    asked_y = two_y + head + 12
    recall: Box = (right + pad, asked_y + field_h + 10, width - 2 * pad, field_h)
    answer_y = recall[1] + recall[3] + 10
    answer = wrap(FACT["body"], 45)
    line = 19 if phone else 21
    answer_h = line * (len(answer) + 1) + 16
    if not phone:
        answer_h = one[1] + one[3] - 14 - answer_y
    reply_box: Box = (right + pad, answer_y, width - 2 * pad, answer_h)
    two: Box = (
        right,
        two_y,
        width,
        answer_y + answer_h + (10 if phone else 14) - two_y,
    )

    # What never moves: the cards, the empty sheets, the way in and the way out.
    pic.add(
        card(one, "1", "One agent learns it", "Claude Code"),
        card(folder, "2", "One plain file per fact", "~/.agent-brain"),
        card(two, "3", "Another agent finds it", "Codex, days later"),
        *(pic.box(box, 8, "canvas") for box in (tool, recall, reply_box)),
        pic.sheet(page),
        pic.sheet(listing),
    )
    ways = [(left + width / 2, one[1] + one[3], "remember")]
    ways.append((right + width / 2, folder_y - gap, "recall"))
    if phone:
        ways[1] = (right + width / 2, folder_y + folder_h, "recall")
    for i, (x, y, word) in enumerate(ways):
        up = i and not phone
        tip = f"M{num(x)} {num(y + 6)}v{gap - 12}"
        tip += f"M{num(x - 4)} {num(y + (11 if up else gap - 11))}l4 {-5 if up else 5} 4 {5 if up else -5}"
        pic.add(pic.line(tip, "dim", 1.4), say(x + 14, y + gap / 2 + 4, word, "p m d"))

    ink = page[0] + 12
    page_rows = [sheet_y + 26 + row * (i + 1) - 2 for i in range(len(rows))]
    rule = page_rows[-1] + 9
    body_rows = [rule + row * (i + 1) for i in range(len(body))]
    list_x = listing[0] + 12
    list_top = listing[1] + 26 + row - 2
    if not phone:
        extra = ["# Brain index", *wrap(EACH, 44), "", "## Reference"]
        for i, text in enumerate(extra):
            if text:
                pic.add(say(list_x, list_top + i * (row - 1), text, "p m d"))
        list_top += len(extra) * (row - 1) + 3
        pic.add(pic.bars(list_x, list_top + 2 * row - 2, 268, gap=11))
    spot: Box = (listing[0] + 5, list_top - row + 3, list_w - 10, 2 * row + 5)
    pic.add(say(list_x, listing[1] + 19, "INDEX.md", "p m b"))

    pic.add(
        pic.frame(
            [
                (2.1, tool),
                (4.3, page),
                (6.0, spot),
                (8.0, recall),
                (9.1, page),
                (10.4, reply_box),
            ]
        )
    )

    # The beats.
    pic.add(pic.enter(1.4, bubble(left, said_y, LEARNED)))
    low = tool[1] + row + 4
    place = {}
    for i, (flag, text) in enumerate(command):
        x = left + inner
        kind = ("a", "") if flag else ("a b", "b")
        if i and flag == command[i - 1][0]:
            words = say(x + 3 * char + 4.4, low, text, "p m")
        else:
            words = pair(x, low, "p m", flag or "$", text, kind)
            place[flag] = (x, low, 0, 0)
        pic.add(pic.enter(2.1 + 0.25 * i, words))
        low += row
    pic.add(
        pic.enter(
            5.1,
            pic.check(left + inner - 6, saved_y - 4)
            + say(left + inner + 13, saved_y, SAVED, "p m d"),
        )
    )

    fixed = say(ink, sheet_y + 19, f"{FACT['name']}.md", "p m b")
    moving: dict[str, list[tuple[Box, str]]] = {"-d": [], "-s": [], "-b": []}
    key = ""
    for (label, text), y in zip(rows, page_rows):
        key = label or key
        words = (
            pair(ink, y, "p m", label, text, ("d", ""))
            if label
            else say(ink + (len(key) + 1) * char, y, text, "p m")
        )
        flag = {"description:": "-d", "source:": "-s"}.get(key)
        if flag:
            moving[flag].append(((ink, y, 0, 0), words))
        else:
            fixed += words
    fixed += pic.line(f"M{num(ink)} {num(rule - 1)}h{num(page_w - 24)}")
    for part, y in zip(body, body_rows):
        moving["-b"].append(((ink, y, 0, 0), say(ink, y, part, "p m")))
    # The lowest line lands first, so that no line flies over another one.
    pic.add(pic.enter(4.6, fixed))
    for i, (flag, parts) in enumerate(reversed(moving.items())):
        start = place.get(flag, place[""])
        pic.add(
            pic.carry(3.6 + 0.25 * i, start, parts[0][0], "".join(w for _, w in parts))
        )
    link, words = LINE.rsplit(" - ", 1)
    pic.add(
        pic.enter(
            5.6,
            say(list_x, list_top, f"{link} -", "p m")
            + say(list_x + 2 * char, list_top + row, words, "p m"),
        )
    )

    pic.add(pic.enter(7.1, bubble(right, asked_y, ASKED)))
    low = recall[1] + field_h / 2 + 4.3
    pic.add(
        pic.enter(
            7.8,
            pair(right + inner, low, "p m", "recall", f'"{QUERY}"', ("a b", ""))
            + say(right + width - inner, low, "over MCP", "s d", "end"),
        )
    )
    low = answer_y + line + 3
    pic.add(
        pic.carry(
            9.8,
            (ink, body_rows[0], 0, 0),
            (right + inner, low, 0, 0),
            "".join(
                say(right + inner, low + line * i, part, "k b")
                for i, part in enumerate(answer)
            ),
        ),
        pic.carry(
            10.05,
            moving["-s"][0][0],
            (right + inner, low + line * len(answer), 0, 0),
            say(
                right + inner,
                low + line * len(answer),
                f"source: {FACT['source']}",
                "s d",
            ),
        ),
    )
    end = max(two[1] + two[3], folder[1] + folder[3])
    pic.write(
        "how-it-works",
        end + top,
        "One agent learns it, another one finds it",
        STORY,
        sizes,
    )


def install_once(theme: str, phone: bool) -> None:
    INSTALL.about = (
        f"In a terminal, claude plugin install adds {len(SKILLS)} skills, {len(AGENTS)} "
        f"subagents, {len(HOOKS)} hooks and the brain command. Later someone asks Claude "
        "Code to force-push a fix to main. The block-dangerous hook runs before git push "
        f"--force origin main and stops it: blocked: {BLOCKED}"
    )
    install(INSTALL, theme, phone)


draw(install_once, how_it_works)
