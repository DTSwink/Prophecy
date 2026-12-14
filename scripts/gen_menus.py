"""Generate main-menu variations through the Codex CLI's built-in image tool.

Usage: python scripts/gen_menus.py [--briefs scripts/menu_briefs.json] [--start 1] [--end N] [--batch 5] [--jobs 2]
A briefs file is either a list of briefs, or {"prefix", "common", "briefs"}.
Images that already exist in images/temp are skipped, so re-running resumes.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRIEFS = ROOT / "scripts" / "menu_briefs.json"
REF = ROOT / "images" / "reference" / "showtime-menu-ref.webp"
OUT = ROOT / "images" / "temp"
LOGS = OUT / "logs"
PREFIX = "menu"
STYLE = []

COMMON = """You are the art director for a AAA game's main menu. Use your built-in image generation tool (imagegen skill, built-in mode).

The attached image is the CURRENT main menu of the game "SHOWTIME BABY". Use it as a reference for content and brand only, then reinterpret it boldly according to each brief below. Exceptional artistic taste is required: cinematic lighting, strong composition, rich materials, restraint where it matters. It must look like a shipped AAA title screen, not concept clutter.

Every image MUST include, rendered crisply and spelled exactly:
- The title logo "SHOWTIME" with "BABY" in smaller letter-spaced caps beneath it, as an ornate premium logo (the reference uses gold art-nouveau filigree, scallop shells and pearls; keep that DNA unless the brief says otherwise).
- A menu with exactly these five items, in this order: CONTINUE, NEW GAME, LOAD GAME, SETTINGS, QUIT. CONTINUE is shown in a selected/highlighted state. Elegant small-caps serif unless the brief says otherwise. No other menu items.
- A faceless, articulated chrome/metal artist's mannequin figure as the character (unless the brief changes its material).
- A tiny unobtrusive build tag "C17" in the bottom-right corner.
No other text, no watermarks, no extra UI. Wide landscape 16:9 game-screen framing (use the widest landscape size available, e.g. 1536x1024 or wider).

Quality control: after each generation, inspect it. If any logo or menu word is misspelled, missing, duplicated or illegible, regenerate that one image ONCE with a corrected prompt, and keep the better result.

For each brief, generate ONE image, then copy the final image to the exact path given (create folders if needed, never overwrite an existing file, do not create any other files). When done, reply with one line per image: path, and one sentence on the artistic choice.

BRIEFS:
"""


def out_name(idx, b):
    return f"{PREFIX}-{idx:02d}-{b['slug']}.png"


def build_prompt(items):
    lines = [COMMON]
    for idx, b in items:
        path = f"images/temp/{out_name(idx, b)}"
        lines.append(f"\n[{idx:02d}] Save to: {path}\n{b['brief']}\n")
    return "".join(lines)


def run_batch(items, codex):
    first, last = items[0][0], items[-1][0]
    log = LOGS / f"{PREFIX}-batch-{first:02d}-{last:02d}.log"
    prompt = build_prompt(items)
    cmd = [codex, "exec", "--skip-git-repo-check", "-s", "workspace-write",
           "-C", str(ROOT), f"--image={REF}"] + [f"--image={x}" for x in STYLE] + ["-"]
    with open(log, "w", encoding="utf-8") as fh:
        proc = subprocess.run(cmd, input=prompt, text=True, encoding="utf-8",
                              stdout=fh, stderr=subprocess.STDOUT, cwd=ROOT)
    made = [i for i, b in items if (OUT / out_name(i, b)).exists()]
    print(f"batch {first:02d}-{last:02d}: exit {proc.returncode}, {len(made)}/{len(items)} images", flush=True)
    return made


def main():
    global COMMON, PREFIX, REF
    ap = argparse.ArgumentParser()
    ap.add_argument("--briefs", default=str(BRIEFS))
    ap.add_argument("--ref", default=str(REF), help="reference image passed to Codex")
    ap.add_argument("--style", nargs="*", default=[], help="extra style reference images, attached after --ref")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=0)
    ap.add_argument("--batch", type=int, default=5)
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()

    os.environ["PATH"] += os.pathsep + os.pathsep.join([
        r"C:\Program Files\nodejs", str(Path.home() / "AppData" / "Roaming" / "npm")])
    codex = shutil.which("codex")
    if not codex:
        sys.exit("codex not found on PATH")

    REF = Path(a.ref).resolve()
    STYLE[:] = [Path(x).resolve() for x in a.style]
    data = json.loads(Path(a.briefs).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        COMMON, PREFIX, briefs = data["common"], data["prefix"], data["briefs"]
    else:
        briefs = data
    end = a.end or len(briefs)
    OUT.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)

    todo = [(i, briefs[i - 1]) for i in range(a.start, end + 1)
            if not (OUT / out_name(i, briefs[i - 1])).exists()]
    batches = [todo[k:k + a.batch] for k in range(0, len(todo), a.batch)]
    print(f"{len(todo)} images to make in {len(batches)} batches, {a.jobs} at a time", flush=True)

    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        results = list(ex.map(lambda b: run_batch(b, codex), batches))
    total = sum(len(r) for r in results)
    print(f"done: {total}/{len(todo)} images created", flush=True)


if __name__ == "__main__":
    main()
