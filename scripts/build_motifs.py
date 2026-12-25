"""Build the bundled CoolLED 16x96 motifs from the CoolLED1248 app assets.

Usage: python3 scripts/build_motifs.py <assets_dir>

<assets_dir> holds data1696_static.json, data1696_dynamic.json and
emoji_1696.json from the app's assets/ folder. Writes:

- custom_components/coolledx/data/coolled_16x96.json.gz  (motif data)
- docs/motifs.md and docs/motifs/<id>.gif                  (catalog)
- the motif options of send_motif in custom_components/coolledx/services.yaml

Each app entry carries 24 zero bytes, the frame count, the frame time
(2 bytes, ms) and the pixel data: per plane (red, green, blue) all frames,
each frame 96 columns x 2 bytes (8+8 rows). Emojis are 16x16 and are placed
in the middle of the 96-column panel.
"""

from __future__ import annotations

import base64
import gzip
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "custom_components/coolledx/data/coolled_16x96.json.gz"
DOCS = ROOT / "docs"
COLUMNS, ROWS = 96, 16
PLANE = COLUMNS * 2

STATIC = {
    62: "666", 61: "Emoticon", 60: "Skull", 59: "Christmas", 58: "Angry",
    57: "Football", 56: "Frog", 55: "Heart", 54: "Ghost", 53: "Dot muncher",
    52: "Bird", 51: "Cartoon", 50: "No smoking", 49: "Warning",
    48: "Right arrow", 47: "Left arrow", 46: "Flag Norway", 45: "Flag Greece",
    44: "I love you", 43: "Happy Easter", 42: "World Cup", 41: "Birthday",
    40: "Safe journey (Chinese text)", 39: "Construction ahead (Chinese text)",
    38: "Love", 37: "Owl", 36: "Tiger", 35: "Koi",
    34: "Welcome (Chinese text)", 33: "Happy National Day (Chinese text)",
    32: "Happy Mid-Autumn Festival (Chinese text)",
    31: "Happy Spring Festival (Chinese text)", 30: "Marry me",
    29: "Santa Claus", 28: "Wear mask", 27: "Halloween",
    26: "Christmas elements", 25: "Good luck", 24: "Christmas Day",
    23: "Hello", 22: "Stop", 21: "Wear mask 2", 20: "Right arrow 2",
    19: "Left arrow 2", 18: "Flag Vietnam", 17: "Flag Mexico",
    16: "Flag Ukraine", 15: "Flag Brazil", 14: "Flag Argentina",
    13: "Flag Australia", 12: "Flag India", 11: "Flag South Korea",
    10: "Flag Italy", 9: "Flag Spain", 8: "Flag Portugal", 7: "Flag France",
    6: "Flag Russia", 5: "Flag Germany", 4: "Flag Canada", 3: "Flag UK",
    2: "Flag China", 1: "Flag USA",
}  # fmt: skip

DYNAMIC = {
    152: "Christmas stocking", 151: "Christmas decoration",
    150: "Santa with gift bag", 149: "Give and take",
    148: "Old man and Christmas cat", 147: "Christmas bauble",
    146: "Santa heading home", 145: "Santa and giant snowman",
    144: "Snowman and gingerbread man", 143: "Cute snowman and old man",
    142: "Kind Santa", 141: "Christmas penguin", 140: "Santa skipping rope",
    139: "Christmas scene", 138: "Snowflake", 137: "Merry X-mas",
    136: "Christmas frame", 135: "Grumpy Santa", 134: "Gift box",
    133: "Santa dancing", 132: "Cleaver and pineapple", 131: "Ghost",
    130: "Vampire", 129: "Pumpkin skull", 128: "Many eyes",
    127: "Trick or treat", 126: "Halloween scene", 125: "Coin",
    124: "Ghost 2", 123: "Monster", 122: "Skull", 121: "Spider",
    120: "Eyeballs", 119: "Eye", 118: "Tongue out", 117: "Spider 2",
    116: "I don't care", 115: "Smile", 114: "Yellow minion", 113: "Monster 2",
    112: "Heart", 111: "Warning", 110: "No smoking", 109: "Forward arrow",
    108: "Right arrow", 107: "Left arrow", 106: "Eyes", 105: "Bird",
    104: "Eco", 103: "Repair", 102: "Game over", 101: "Halloween 2",
    100: "Halloween", 99: "Happy time", 98: "Bear", 97: "Hot food",
    96: "Hallo (German)", 95: "Bonjour (French)", 94: "Big sale",
    93: "Bienvenue (French)", 92: "Coin 2", 91: "Wait for you",
    90: "God bless", 89: "Drinks", 88: "Pizza", 87: "Kaffee (German)",
    86: "Cheers", 85: "Come on", 84: "Bar", 83: "Willkommen (German)",
    82: "Tesla", 81: "Social apps", 80: "Doge", 79: "SpaceX",
    78: "Hollywood", 77: "Pepsi", 76: "TikTok", 75: "Uber and Lyft",
    74: "KFC", 73: "DoorDash", 72: "Uber Eats", 71: "Vote",
    70: "Prosperity (Chinese text)", 67: "Good fortune (Chinese text)",
    64: "Christmas 2", 63: "Christmas 1", 62: "Amazon 2", 61: "Amazon 1",
    60: "Amazon", 59: "Merry Christmas", 58: "Thanksgiving", 57: "Hazard",
    56: "Please wait", 55: "Haircuts", 54: "No smoking 2", 53: "Be back soon",
    52: "Now hiring", 51: "Book now", 50: "Discount",
    49: "Keep distance (Chinese text)", 48: "Today's special (Chinese text)",
    47: "Out, back soon (Chinese text)", 46: "Power on face",
    45: "Low battery face", 44: "Ready face",
    43: "Taxi available (Chinese text)", 41: "Learner driver (Chinese text)",
    40: "On holiday (Chinese text)", 39: "Open (Chinese text)",
    38: "Slow down (Chinese text)", 37: "Happy birthday (Chinese text)",
    36: "Breakdown, keep clear (Chinese text)",
    35: "Happy National Day (Chinese text)",
    34: "Happy Mid-Autumn Festival (Chinese text)", 33: "First aid",
    32: "Follow us", 31: "Delivery", 30: "Reception", 29: "Takeaway",
    28: "Hey taxi", 27: "Open", 26: "Uber", 25: "Love you", 24: "Yummy",
    23: "Good morning", 22: "Good evening", 21: "Happy birthday 2",
    20: "Happy birthday", 19: "Welcome", 18: "Closed", 17: "Food",
    16: "Open 2", 15: "Warning triangle", 14: "Santa Claus", 13: "Marry me",
    12: "Wear mask", 11: "Dinosaur catching ball", 10: "Parking",
    9: "Emergency light", 8: "Strobe warning light", 7: "Halloween 3",
    6: "Winking eyes", 5: "Christmas", 4: "Traffic jam",
    3: "Rain, drive slowly", 2: "Turn right arrow", 1: "Turn left arrow",
}  # fmt: skip

EMOJI_HEAD = [
    "HI", "Check mark", "Arrow right", "Arrow left", "Plus", "Minus", "Cross",
    *[f"Face {i}" for i in range(1, 31)],
    "Turkey", "Santa 1", "Santa 2", "Christmas tree", "Deer", "Star",
    "Snowflake 1", "Snowflake 2", "Music", "Halloween", "Halloween pumpkin",
    "Clown", "Strawberry", "Money", "Person", "Poop", "Rabbit", "Heart",
    "Hero", "Pig head", "Flag", "Flag USA", "Flag UK", "Flag France",
    "Flag Canada", "Flag Portugal", "Flag Spain", "Flag Italy",
    "Flag Germany", "Flag Australia", "Flag Russia", "Flag Brazil",
    "Flag Argentina", "Flag Mexico", "Flag China", "Flag Japan",
    "Flag South Korea", "Flag India",
]  # fmt: skip


def _entries(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["data"]


def _header(send: list[int]) -> tuple[int, int, list[int]]:
    return send[24], send[25] * 256 + send[26], send[27:]


def _center_emoji(pixels: list[int], width: int) -> list[int]:
    """Place a narrow single-frame bitmap in the middle of the panel."""
    narrow = width * 2
    offset = ((COLUMNS - width) // 2) * 2
    out: list[int] = []
    for plane in range(3):
        full = [0] * PLANE
        full[offset : offset + narrow] = pixels[plane * narrow : (plane + 1) * narrow]
        out.extend(full)
    return out


def decode_frames(frames: int, data: bytes) -> list[Image.Image]:
    """RGB images of a motif (plane-grouped layout, 8+8 rows)."""
    images = []
    for frame in range(frames):
        planes = [
            data[(p * frames + frame) * PLANE : (p * frames + frame + 1) * PLANE]
            for p in range(3)
        ]
        image = Image.new("RGB", (COLUMNS, ROWS))
        pixels = image.load()
        for col in range(COLUMNS):
            for row in range(ROWS):
                byte, bit = 2 * col + (row >= 8), 7 - (row % 8)
                pixels[col, row] = tuple(
                    255 * ((plane[byte] >> bit) & 1) for plane in planes
                )
        images.append(image)
    return images


def build(assets: Path) -> list[dict]:
    motifs: list[dict] = []
    for kind, file, names in (
        ("s", "data1696_static.json", STATIC),
        ("d", "data1696_dynamic.json", DYNAMIC),
    ):
        for entry in _entries(assets / file):
            number = int(entry["describe"].split(".", 1)[0])
            frames, speed, pixels = _header([int(v) for v in entry["sendData"]])
            assert len(pixels) == frames * 3 * PLANE, entry["describe"]
            motifs.append(
                {
                    "id": f"{kind}{number:03d}",
                    "name": names[number],
                    "frames": frames,
                    "speed_ms": speed,
                    "data": bytes(pixels),
                }
            )
    for index, entry in enumerate(_entries(assets / "emoji_1696.json"), start=1):
        frames, speed, pixels = _header([int(v) for v in entry["sendData"]])
        assert frames == 1 and len(pixels) == 3 * 32, entry["describe"]
        name = EMOJI_HEAD[index - 1] if index <= len(EMOJI_HEAD) else f"Emoji {index}"
        motifs.append(
            {
                "id": f"e{index:03d}",
                "name": f"Emoji: {name}",
                "frames": 1,
                "speed_ms": speed,
                "data": bytes(_center_emoji(pixels, 16)),
            }
        )
    motifs.sort(key=lambda m: m["id"])
    return motifs


def main() -> None:
    assets = Path(sys.argv[1])
    motifs = build(assets)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = [
        {**m, "data": base64.b64encode(m["data"]).decode("ascii")} for m in motifs
    ]
    OUT.write_bytes(
        gzip.compress(
            json.dumps(payload, separators=(",", ":")).encode(),
            compresslevel=9,
            mtime=0,
        )
    )

    gif_dir = DOCS / "motifs"
    gif_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Bundled motifs (16x96 CoolLED panels)",
        "",
        "Send one with `coolledx.send_motif` and its id. `s` = still image,",
        "`d` = animation, `e` = emoji (16x16, centered). Taken from the",
        "CoolLED1248 app; see the README for the source.",
        "",
        "| Id | Name | Frames | Preview |",
        "|----|------|--------|---------|",
    ]
    for motif in motifs:
        images = [
            image.resize((COLUMNS * 3, ROWS * 3), Image.NEAREST)
            for image in decode_frames(motif["frames"], motif["data"])
        ]
        images[0].save(
            gif_dir / f"{motif['id']}.gif",
            save_all=True,
            append_images=images[1:],
            duration=max(motif["speed_ms"], 100),
            loop=0,
        )
        lines.append(
            f"| `{motif['id']}` | {motif['name']} | {motif['frames']} | "
            f"![{motif['id']}](motifs/{motif['id']}.gif) |"
        )
    (DOCS / "motifs.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    services = ROOT / "custom_components/coolledx/services.yaml"
    text = services.read_text(encoding="utf-8")
    start, end = "# motif-options:start\n", "          # motif-options:end\n"
    head, rest = text.split(start, 1)
    _, tail = rest.split(end, 1)
    options = "".join(
        f'            - label: "{m["id"]} {m["name"]}"\n'
        f'              value: "{m["id"]}"\n'
        for m in motifs
    )
    services.write_text(head + start + options + end + tail, encoding="utf-8")
    print(f"{len(motifs)} motifs, {OUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
