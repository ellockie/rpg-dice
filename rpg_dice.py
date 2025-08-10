#!/usr/bin/env python3
# rpg_dice.py
import random, re, sys, time, os

# --------- Cross-platform single keypress ----------
def wait_keypress(prompt="Press any key to ROLL…"):
    print(prompt, flush=True)
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.getch()
        else:
            import termios, tty
            fd = sys.stdin.fileno()
            old = termios.tcgetattr(fd)
            try:
                tty.setraw(fd)
                sys.stdin.read(1)
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
    except KeyboardInterrupt:
        sys.exit(0)

# --------- Terminal helpers ----------
CSI = "\033["

def clear_screen():
    sys.stdout.write(CSI + "2J" + CSI + "H")
    sys.stdout.flush()

def move_home():
    sys.stdout.write(CSI + "H")
    sys.stdout.flush()

def hide_cursor():
    sys.stdout.write(CSI + "?25l"); sys.stdout.flush()

def show_cursor():
    sys.stdout.write(CSI + "?25h"); sys.stdout.flush()

def gray(s):  # for dropped dice
    return "\033[90m" + s + "\033[0m"

def bold(s):
    return "\033[1m" + s + "\033[0m"

# --------- Big ASCII digits for totals ----------
BIG = {
    '0': [" █████ ",
          "██   ██",
          "██  ███",
          "██ █ ██",
          "███  ██",
          "██   ██",
          " █████ "],
    '1': ["   ██  ",
          " ████  ",
          "   ██  ",
          "   ██  ",
          "   ██  ",
          "   ██  ",
          " ██████"],
    '2': [" █████ ",
          "██   ██",
          "     ██",
          "  ███  ",
          " ██    ",
          "██     ",
          "███████"],
    '3': [" █████ ",
          "██   ██",
          "     ██",
          "  ████ ",
          "     ██",
          "██   ██",
          " █████ "],
    '4': ["    ██ ",
          "   ███ ",
          "  █ ██ ",
          " █  ██ ",
          "███████",
          "    ██ ",
          "    ██ "],
    '5': ["███████",
          "██     ",
          "██████ ",
          "     ██",
          "     ██",
          "██   ██",
          " █████ "],
    '6': [" █████ ",
          "██   ██",
          "██     ",
          "██████ ",
          "██   ██",
          "██   ██",
          " █████ "],
    '7': ["███████",
          "     ██",
          "    ██ ",
          "   ██  ",
          "  ██   ",
          " ██    ",
          " ██    "],
    '8': [" █████ ",
          "██   ██",
          "██   ██",
          " █████ ",
          "██   ██",
          "██   ██",
          " █████ "],
    '9': [" █████ ",
          "██   ██",
          "██   ██",
          " ██████",
          "     ██",
          "██   ██",
          " █████ "],
    '-': ["       ",
          "       ",
          "       ",
          " █████ ",
          "       ",
          "       ",
          "       "]
}

def render_big_number(n: int) -> str:
    s = str(n)
    rows = [""] * 7
    for ch in s:
        block = BIG.get(ch, BIG['0'])
        for i in range(7):
            rows[i] += block[i] + "  "
    return "\n".join(rows)

# --------- Dice parsing + rolling ----------
DICE_RE = re.compile(
    r"""^\s*
        (?:(\d+)?\s*d\s*(\d+|%))   # groups: count, sides
        (!)?                       # exploding '!'
        (?:\s*(kh|kl)\s*(\d+))?    # keep highest/lowest N
        (?:\s*([+-])\s*(\d+))?     # modifier
        \s*$""",
    re.IGNORECASE | re.VERBOSE
)

def parse(expr: str):
    m = DICE_RE.match(expr)
    if not m:
        raise ValueError("Could not parse dice expression.")
    count = int(m.group(1)) if m.group(1) else 1
    sides = 100 if m.group(2) == '%' else int(m.group(2))
    exploding = bool(m.group(3))
    keep_type = m.group(4)  # 'kh' or 'kl' or None
    keep_n = int(m.group(5)) if m.group(5) else None
    sign = m.group(6)
    mod = int(m.group(7)) if m.group(7) else 0
    if sign == '-':
        mod = -mod
    if count <= 0 or sides < 2:
        raise ValueError("Dice count must be >=1 and sides >=2 (or %).")
    if keep_n is not None and (keep_n < 1 or keep_n > count):
        raise ValueError("Keep N must be between 1 and the dice count.")
    return {
        "count": count,
        "sides": sides,
        "exploding": exploding,
        "keep_type": keep_type,
        "keep_n": keep_n,
        "modifier": mod
    }

def roll_once(sides: int) -> int:
    return random.randint(1, sides)

def roll_dice(spec):
    rolls = []  # list of lists (for exploding chains)
    for _ in range(spec["count"]):
        chain = []
        r = roll_once(spec["sides"])
        chain.append(r)
        if spec["exploding"]:
            while chain[-1] == spec["sides"]:
                chain.append(roll_once(spec["sides"]))
        rolls.append(chain)

    totals = [sum(chain) for chain in rolls]

    kept_mask = [True] * len(totals)
    if spec["keep_type"] and spec["keep_n"] is not None:
        idxs = list(range(len(totals)))
        if spec["keep_type"] == "kh":
            idxs.sort(key=lambda i: totals[i], reverse=True)
        else:  # kl
            idxs.sort(key=lambda i: totals[i])
        to_keep = set(idxs[:spec["keep_n"]])
        kept_mask = [i in to_keep for i in range(len(totals))]

    subtotal = sum(t for t, k in zip(totals, kept_mask) if k)
    final = subtotal + spec["modifier"]
    return {
        "rolls": rolls,
        "per_die_totals": totals,
        "kept_mask": kept_mask,
        "subtotal": subtotal,
        "final": final
    }

# --------- Animation ----------
DIE_FRAMES = [
    ["┌─────┐", "│  •  │", "│     │", "│  •  │", "└─────┘"],
    ["┌─────┐", "│ •   │", "│     │", "│   • │", "└─────┘"],
    ["┌─────┐", "│ • • │", "│     │", "│ • • │", "└─────┘"],
    ["┌─────┐", "│ • • │", "│  •  │", "│ • • │", "└─────┘"],
    ["┌─────┐", "│• • •│", "│     │", "│• • •│", "└─────┘"]
]

def rolling_animation(expr, duration=1.2, fps=20):
    frames = int(duration * fps)
    for i in range(frames):
        move_home()
        print(bold("Rolling: ") + expr + "\n")
        # draw a row of 3 pseudo-dice
        row = []
        for _ in range(3):
            row.append(random.choice(DIE_FRAMES))
        # combine vertically
        for line_idx in range(len(DIE_FRAMES[0])):
            print("   ".join([d[line_idx] for d in row]))
        # simple spinner
        spinner = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
        print("\n" + spinner[i % len(spinner)] + " rolling…")
        sys.stdout.flush()
        time.sleep(1 / fps)

# --------- Formatting of results ----------
def format_rolls(spec, result):
    parts = []
    for i, (chain, tot, keep) in enumerate(zip(result["rolls"], result["per_die_totals"], result["kept_mask"])):
        chain_s = "+".join(str(v) for v in chain)
        cell = f"{chain_s}={tot}"
        if not keep:
            cell = gray(cell)
        parts.append(cell)
    joined = ", ".join(parts)
    mod = spec["modifier"]
    mod_s = (f" + {mod}" if mod > 0 else f" - {-mod}") if mod != 0 else ""
    kt = ""
    if spec["keep_type"] and spec["keep_n"]:
        kt = f" ({spec['keep_type']}{spec['keep_n']})"
    header = f"{spec['count']}d{spec['sides']}{'!' if spec['exploding'] else ''}{kt}{mod_s}"
    return header, joined

# --------- Main ----------
def main():
    try:
        clear_screen()
        print(bold("RPG Dice Roller — terminal edition"))
        print("Supports: NdX, +/-, d%, exploding (!) and keep-high/low (khN/klN). Examples:")
        print("  d20   | 3d6+2 | 4d6kh3 | 2d20kl1 | d% | d6!")
        expr = input("\nEnter dice expression: ").strip()
        spec = parse(expr)
        hide_cursor()
        print()
        wait_keypress("Press any key to ROLL…")
        clear_screen()
        rolling_animation(expr)
        # Final roll
        res = roll_dice(spec)

        # Big total at top
        clear_screen()
        print(render_big_number(res["final"]))
        print()
        header, details = format_rolls(spec, res)
        print(bold("Expression: ") + header)
        print(bold("Rolls:      ") + details)
        print(bold("Subtotal:   ") + str(res["subtotal"]))
        print(bold("Modifier:   ") + str(spec["modifier"]))
        print(bold("TOTAL:      ") + str(res["final"]))
        print("\nPress Ctrl+C to exit, or roll again.\n")
        show_cursor()

        # Optional loop (let user roll same expression repeatedly)
        while True:
            wait_keypress("Press any key to ROLL AGAIN…")
            clear_screen()
            rolling_animation(header)
            res = roll_dice(spec)
            clear_screen()
            print(render_big_number(res["final"]))
            print()
            _, details = format_rolls(spec, res)
            print(bold("Expression: ") + header)
            print(bold("Rolls:      ") + details)
            print(bold("Subtotal:   ") + str(res["subtotal"]))
            print(bold("Modifier:   ") + str(spec["modifier"]))
            print(bold("TOTAL:      ") + str(res["final"]))
            print("\nPress Ctrl+C to exit, or roll again.\n")

    except KeyboardInterrupt:
        show_cursor()
        print("\nGood luck on your next roll!")
    except Exception as e:
        show_cursor()
        print(f"\nError: {e}")

if __name__ == "__main__":
    main()
