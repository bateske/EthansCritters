#!/usr/bin/env python3
"""A release of Ethan's Critters on GitHub Releases.

The release files are too big for the repository's history (the cart is
~14 MB, almost all of it the card's world), so they are never committed:
they are built into out/release/ and attached to a GitHub release instead.

    python tools/release.py              build and check everything, write the notes; publish nothing
    python tools/release.py --publish    then tag v<version>, push the tag and create the release

What it does:
  1. checks: the working tree is clean (the release is a commit), the tag
     v<ECRT_VERSION> (config.h) does not exist yet; with --publish also that
     the repository has an `origin` remote and gh is logged in
  2. EthansCritters/tools/export_cart.py: mkcard, the release build, the
     cover, the cart, the spec's checks
  3. out/release/:
       EthansCritters-<v>.chgame              the cart, for CHGame's tools and menu: a
                                              binary for each board (rev0, rev1)
       EthansCritters-<v>-sdcard-<board>.zip  the same laid out as a card for one board
                                              (chgame cart prepare --device): unzip onto a
                                              FAT32 card's root. A card is for one board
                                              (CHGame's docs/hardware-revisions.md: the
                                              one place a file name says the board)
       release-notes.md                       what the release page says
  4. --publish: an annotated tag v<v> on HEAD, pushed to origin, and
     `gh release create` with the notes and the files

Bump ECRT_VERSION in EthansCritters/config.h and commit before each
release. Needs the CHGame checkout (../CHGame or $CHGAME_ROOT) for the cart
tools, and gh (https://cli.github.com) for --publish.
"""
import argparse
import os
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKETCH = ROOT / "EthansCritters"
OUT = ROOT / "out" / "release"
CHGAME = pathlib.Path(os.environ.get("CHGAME_ROOT", ROOT.parent / "CHGame"))
CHGAME_PY = CHGAME / "tools" / "chgame.py"
BOARDS = {"rev0": "CHGame Rev0", "rev1": "CHGame Rev1 or Rev 1.5"}

# The notes' "What's new", by version (a version not listed has none).
CHANGES = {
    "1.2": """\
- **More microSD cards work.** The game sent the card its setup commands back to back,
  without the short gap the SD specification asks for between a card's answer and the
  next command. Most cards do not mind; a strict one (a SanDisk 32 GB among them) took
  the commands misaligned and stopped answering, so the game said there was no card
  while the SD menu read it fine. Found, fixed and tested on that card by Willems Davy
  (joyrider3774) in PR #4.
- **A card left switched on after CHSDtoUSB.** CHSDtoUSB turns on the card's checking
  of a checksum the game does not send, and a card that stayed powered could keep it
  on when the game started, and refuse it. The game now turns that checking off, as the
  SD menu does.

Nothing else changed: the same game, and the same `CRITTERS.DAT` as 1.1.
""",
}


def sh(argv, capture=False, check=True):
    r = subprocess.run([str(a) for a in argv], cwd=str(ROOT), capture_output=capture, text=True)
    if check and r.returncode:
        raise SystemExit(f"failed: {' '.join(str(a) for a in argv)}\n{(r.stdout or '') + (r.stderr or '')}".strip())
    return r


def version():
    m = re.search(r'#define\s+ECRT_VERSION\s+"([^"]+)"', (SKETCH / "config.h").read_text(encoding="utf-8"))
    if not m:
        raise SystemExit("no ECRT_VERSION in EthansCritters/config.h")
    return m.group(1)


def notes(v, cart, card_zips):
    img = max((SKETCH / "build" / b / "release" / "EthansCritters.ino.bin").stat().st_size for b in BOARDS)
    zips = "".join(f"| `{z.name}` ({z.stat().st_size / 1e6:.1f} MB) | The same for a {BOARDS[b]}, ready to copy: "
                   "unzip it onto the root of a FAT32 microSD card |\n" for b, z in card_zips.items())
    new = f"## What's new in {v}\n\n{CHANGES[v]}\n" if v in CHANGES else ""
    return f"""# Ethan's Critters {v}

A squire, one big swamp, six critter nests and a giant toad, for the CHGame
handheld. Every pixel of the swamp is streamed off the SD card while you play.

{new}## Download

| File | What it is |
|---|---|
| `{cart.name}` ({cart.stat().st_size / 1e6:.1f} MB) | The cart, for every board (Rev0, Rev1 and Rev 1.5): the game for CHGame's SD menu and tools. `chgame --board rev1 cart deploy {cart.name} --card E:\\` lays out a card for a Rev1 |
{zips}
Take the card zip for your board: Rev1 and Rev 1.5 boards take the `rev1` one. On the other
board the menu shows the game greyed and will not install it.

## Playing it

1. Put the files on the card (either way above). The game's data, `CRITTERS.DAT`
   (44 MB), goes in the card's root, and the menu's files in `GAMES/`.
2. Switch the CHGame on: the SD menu lists ETHAN'S CRITTERS. Pick it and it installs
   ({img:,} B program).
3. The first start with a new card reads the whole data file once (STIRRING THE SWAMP,
   about 20 s); later starts go straight to the title.

D-pad walks, A thrusts, B guards (tap it just before a blow to parry), START pauses on
the map. Clear the six nests, then go through the brambles into The Rot.

## Credits

Game by Kevin Bates (bateske), written with Claude, under the MIT licence (the code; not the
art). Sprites and tileset by Elthen
([elthen.itch.io](https://elthen.itch.io/)), bought as sprite packs; the game's name is
a misreading of theirs. Built on CHGame, CHGfx and CHSd (Apache-2.0 and MIT).
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--publish", action="store_true", help="tag, push the tag and create the GitHub release")
    ap.add_argument("--allow-dirty", action="store_true", help="build from an uncommitted tree (never with --publish)")
    a = ap.parse_args(argv)
    v = version()
    tag = f"v{v}"
    dirty = sh(["git", "status", "--porcelain"], capture=True).stdout.strip()
    if dirty and (a.publish or not a.allow_dirty):
        raise SystemExit("the working tree has changes: commit them first (a release is a commit)")
    if sh(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], capture=True, check=False).returncode == 0:
        raise SystemExit(f"tag {tag} exists: bump ECRT_VERSION in EthansCritters/config.h")
    if a.publish:
        if not sh(["git", "remote", "get-url", "origin"], capture=True, check=False).stdout.strip():
            raise SystemExit("no `origin` remote: create the GitHub repository and push main first "
                             "(gh repo create ... --source . --push)")
        if sh(["gh", "auth", "status"], capture=True, check=False).returncode:
            raise SystemExit("gh is not logged in: gh auth login")
    if not CHGAME_PY.exists():
        raise SystemExit(f"no CHGame checkout at {CHGAME} (set CHGAME_ROOT)")

    OUT.mkdir(parents=True, exist_ok=True)
    cart = OUT / f"EthansCritters-{v}.chgame"
    sh([sys.executable, SKETCH / "tools" / "export_cart.py", "--out", cart])
    card_zips = {}
    for b in BOARDS:
        card = OUT / "sdcard"
        shutil.rmtree(card, ignore_errors=True)
        sh([sys.executable, CHGAME_PY, "cart", "prepare", "--device", b, cart, card])
        card_zip = card_zips[b] = OUT / f"EthansCritters-{v}-sdcard-{b}.zip"
        with zipfile.ZipFile(card_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in sorted(card.rglob("*")):
                if f.is_file():
                    z.write(f, f.relative_to(card).as_posix())
        shutil.rmtree(card)
    note_file = OUT / "release-notes.md"
    note_file.write_text(notes(v, cart, card_zips), encoding="utf-8", newline="\n")
    print(f"\n{tag}: {cart.name} {cart.stat().st_size:,} B, "
          + ", ".join(f"{z.name} {z.stat().st_size:,} B" for z in card_zips.values()) + f", notes in {note_file}")
    if not a.publish:
        print("not published (--publish tags, pushes the tag and creates the release)")
        return
    sh(["git", "tag", "-a", tag, "-m", f"Ethan's Critters {v}"])
    sh(["git", "push", "origin", tag])
    sh(["gh", "release", "create", tag, "--title", f"Ethan's Critters {v}", "--notes-file", note_file,
        cart, *card_zips.values()])
    print(f"published {tag}")


if __name__ == "__main__":
    main()
