#!/usr/bin/env python3
# rpg_dice.py — big terminal dice roller
import os, sys, re, time, random

# ---------------- Config ----------------
LEFT_PAD = 6           # spaces to indent the big output
BIG_NUM_HEIGHT = 9     # keep at 9 (matches font below)
BIG_DIE_BOX = 13       # overall die size (odd numbers look best, >= 11)

# ------------- Terminal helpers -------------
CSI = "\033["
def clear_screen(): sys.stdout.write(CSI + "2J" + CSI + "H"); sys.stdout.flush()
def home(): sys.stdout.write(CSI + "H"); sys.stdout.flush()
def hide_cursor(): sys.stdout.write(CSI + "?25l"); sys.stdout.flush()
def show_cursor(): sys.stdout.write(CSI + "?25h"); sys.stdout.flush()
def gray(s): return "\033[90m" + s + "\033[0m"
def bold(s): return "\033[1m" + s + "\033[0m"

def wait_keypress(prompt="Press any key to ROLL…"):
    print(prompt, flush=True)
    try:
        if os.name == "nt":
            import msvcrt; msvcrt.getch()
        else:
            import termios, tty
            fd = sys.stdin.fileno()
            old = termios.tcgetattr(fd)
            try:
                tty.setraw(fd); sys.stdin.read(1)
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
    except KeyboardInterrupt:
        sys.exit(0)

# ------------- Big ASCII numbers (9 rows) -------------
BIG = {
'0':[
" ███████ ",
"██     ██",
"██     ██",
"██  █  ██",
"██  █  ██",
"██     ██",
"██     ██",
"██     ██",
" ███████ "
],
'1':[
"    ██   ",
"  ████   ",
"    ██   ",
"    ██   ",
"    ██   ",
"    ██   ",
"    ██   ",
"    ██   ",
"████████ "
],
'2':[
" ███████ ",
"██     ██",
"       ██",
"      ██ ",
"    ███  ",
"  ███    ",
" ██      ",
"██       ",
"█████████"
],
'3':[
" ███████ ",
"██     ██",
"       ██",
"    ████ ",
"       ██",
"       ██",
"       ██",
"██     ██",
" ███████ "
],
'4':[
"     ██  ",
"    ███  ",
"   █ ██  ",
"  █  ██  ",
" █   ██  ",
"████████ ",
"     ██  ",
"     ██  ",
"     ██  "
],
'5':[
"████████ ",
"██       ",
"██       ",
"███████  ",
"      ██ ",
"       ██",
"       ██",
"██     ██",
" ███████ "
],
'6':[
"  ██████ ",
" ██      ",
"██       ",
"███████  ",
"██     ██",
"██     ██",
"██     ██",
" ██   ██ ",
"  █████  "
],
'7':[
"█████████",
"      ██ ",
"     ██  ",
"    ██   ",
"   ██    ",
"  ██     ",
"  ██     ",
"  ██     ",
"  ██     "
],
'8':[
" ███████ ",
"██     ██",
"██     ██",
" ██   ██ ",
"  █████  ",
" ██   ██ ",
"██     ██",
"██     ██",
" ███████ "
],
'9':[
" ███████ ",
"██     ██",
"██     ██",
"██     ██",
" ███████ ",
"       ██",
"       ██",
"      ██ ",
" ██████  "
],
'-':[
"         ",
"         ",
"         ",
" ███████ ",
" ███████ ",
"         ",
"         ",
"         ",
"         "
]}

def render_big_number(n:int, left_pad: int = LEFT_PAD) -> str:
    s = str(n)
    rows = ["" for _ in range(BIG_NUM_HEIGHT)]
    for ch in s:
        block = BIG.get(ch, BIG['0'])
        for i in range(BIG_NUM_HEIGHT):
            rows[i] += block[i] + "  "
    pad = " " * left_pad
    return "\n".join(pad + r for r in rows)

# ------------- Big die (for d6 animation) -------------
def render_big_die_face(value:int, box:int = BIG_DIE_BOX, left_pad:int = LEFT_PAD) -> str:
    # box is outer dimension; interior is (box-2)x(box-2)
    if box < 11 or box % 2 == 0:
        box = 13  # sane fallback
    w = h = box
    inner_w = w - 2
    inner_h = h - 2

    # Make canvas
    canvas = [[" "]*w for _ in range(h)]
    # border
    canvas[0][0] = "┌"; canvas[0][-1] = "┐"
    canvas[-1][0] = "└"; canvas[-1][-1] = "┘"
    for x in range(1, w-1): canvas[0][x] = "─"; canvas[-1][x] = "─"
    for y in range(1, h-1): canvas[y][0] = "│"; canvas[y][-1] = "│"

    # pip coordinates scaled from a 3x3 grid
    # normalized 0..1 positions at ~1/6, 1/2, 5/6 of interior
    def pos(frac_x, frac_y):
        x = 1 + int(round(frac_x * (inner_w-1)))
        y = 1 + int(round(frac_y * (inner_h-1)))
        return x, y

    L, C, R = 1/6, 0.5, 5/6
    coords = {
        1: [(C, C)],
        2: [(L, L), (R, R)],
        3: [(L, L), (C, C), (R, R)],
        4: [(L, L), (L, R), (R, L), (R, R)],
        5: [(L, L), (L, R), (C, C), (R, L), (R, R)],
        6: [(L, L), (L, C), (L, R), (R, L), (R, C), (R, R)],
    }

    for fx, fy in coords.get(max(1, min(6, value)), []):
        x, y = pos(fx, fy)
        canvas[y][x] = "●"

    lines = ["".join(row) for row in canvas]
    pad = " " * left_pad
    return "\n".join(pad + ln for ln in lines)

# ------------- Dice parsing / rolling -------------
DICE_RE = re.compile(r"""
^\s*
(?:(\d+)?\s*d\s*(\d+|%))   # count, sides
(!)?                       # exploding '!'
(?:\s*(kh|kl)\s*(\d+))?    # keep highest/lowest
(?:\s*([+-])\s*(\d+))?     # modifier
\s*$""", re.I | re.X)

def parse(expr:str):
    m = DICE_RE.match(expr)
    if not m: raise ValueError("Could not parse dice expression.")
    count = int(m.group(1)) if m.group(1) else 1
    sides = 100 if m.group(2) == '%' else int(m.group(2))
    exploding = bool(m.group(3))
    keep_type = m.group(4)
    keep_n = int(m.group(5)) if m.group(5) else None
    mod = int(m.group(7)) if m.group(7) else 0
    if m.group(6) == '-': mod = -mod
    if count <= 0 or sides < 2: raise ValueError("Dice count must be >=1 and sides >=2 (or %).")
    if keep_n is not None and (keep_n < 1 or keep_n > count): raise ValueError("Keep N must be 1..count.")
    return dict(count=count, sides=sides, exploding=exploding, keep_type=keep_type, keep_n=keep_n, modifier=mod)

def roll_once(sides:int) -> int: return random.randint(1, sides)

def roll(spec):
    rolls = []
    for _ in range(spec["count"]):
        chain = []
        r = roll_once(spec["sides"]); chain.append(r)
        if spec["exploding"]:
            while chain[-1] == spec["sides"]:
                chain.append(roll_once(spec["sides"]))
        rolls.append(chain)
    totals = [sum(c) for c in rolls]

    kept = [True]*len(totals)
    if spec["keep_type"] and spec["keep_n"]:
        idx = list(range(len(totals)))
        if spec["keep_type"] == "kh": idx.sort(key=lambda i: totals[i], reverse=True)
        else: idx.sort(key=lambda i: totals[i])
        keep_set = set(idx[:spec["keep_n"]])
        kept = [i in keep_set for i in range(len(totals))]

    subtotal = sum(t for t,k in zip(totals, kept) if k)
    final = subtotal + spec["modifier"]
    return dict(rolls=rolls, per_die_totals=totals, kept_mask=kept, subtotal=subtotal, final=final)

def fmt_details(spec, result):
    parts=[]
    for chain, tot, keep in zip(result["rolls"], result["per_die_totals"], result["kept_mask"]):
        s = f"{'+'.join(map(str,chain))}={tot}"
        parts.append(s if keep else gray(s))
    mod = spec["modifier"]
    mod_s = (f" + {mod}" if mod>0 else f" - {-mod}") if mod!=0 else ""
    kt = f" ({spec['keep_type']}{spec['keep_n']})" if spec["keep_type"] and spec["keep_n"] else ""
    header = f"{spec['count']}d{spec['sides']}{'!' if spec['exploding'] else ''}{kt}{mod_s}"
    return header, ", ".join(parts)

# ------------- Animation (single, big element) -------------
def rolling_animation(spec, duration=1.2, fps=16):
    frames = max(1, int(duration*fps))
    spinner = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
    for i in range(frames):
        home()
        print(bold("Rolling: ") + f"{spec['count']}d{spec['sides']}{'!' if spec['exploding'] else ''}\n")
        # Show one big die if d6; otherwise one big number
        if spec["sides"] == 6 and spec["count"] == 1 and not spec["exploding"]:
            face = random.randint(1,6)
            print(render_big_die_face(face))
        else:
            # sample a plausible instantaneous total (rough visual only)
            # if a single die: show that die value; else show a random total
            if spec["count"] == 1:
                value = random.randint(1, spec["sides"])
            else:
                low = spec["count"]
                high = spec["count"] * spec["sides"]
                value = random.randint(low, high)
            print(render_big_number(value))
        print("\n" + spinner[i % len(spinner)] + " rolling…", flush=True)
        time.sleep(1/fps)

# ------------- Main -------------
def main():
    try:
        clear_screen()
        print(bold("RPG Dice Roller — BIG terminal edition"))
        print("Examples: d20 | 3d6+2 | 4d6kh3 | 2d20kl1 | d% | d6!")
        expr = input("\nEnter dice expression: ").strip()
        spec = parse(expr)

        hide_cursor()
        print()
        wait_keypress("Press any key to ROLL…")

        clear_screen()
        rolling_animation(spec)

        # Final roll
        result = roll(spec)
        clear_screen()
        print(render_big_number(result["final"]))            # BIG result with left padding
        print()
        header, details = fmt_details(spec, result)
        print(bold("Expression: ") + header)
        print(bold("Rolls:      ") + details)
        print(bold("Subtotal:   ") + str(result["subtotal"]))
        print(bold("Modifier:   ") + str(spec["modifier"]))
        print(bold("TOTAL:      ") + str(result["final"]))
        print("\nPress Ctrl+C to exit, or roll again.\n")
        show_cursor()

        # Repeat same expression
        while True:
            hide_cursor()
            wait_keypress("Press any key to ROLL AGAIN…")
            clear_screen()
            rolling_animation(spec)
            result = roll(spec)
            clear_screen()
            print(render_big_number(result["final"]))
            print()
            header, details = fmt_details(spec, result)
            print(bold("Expression: ") + header)
            print(bold("Rolls:      ") + details)
            print(bold("Subtotal:   ") + str(result["subtotal"]))
            print(bold("Modifier:   ") + str(spec["modifier"]))
            print(bold("TOTAL:      ") + str(result["final"]))
            print("\nPress Ctrl+C to exit, or roll again.\n")
            show_cursor()

    except KeyboardInterrupt:
        show_cursor()
        print("\nMay your crits be frequent!")
    except Exception as e:
        show_cursor()
        print(f"\nError: {e}")

if __name__ == "__main__":
    main()
