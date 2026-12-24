#!/usr/bin/env python3
"""Frame-level inspection of a screen recording. Needs ffmpeg/ffprobe; no pip packages.

  frames.py scan    VIDEO [--start S] [--end S] [--crop X,Y,W,H]
  frames.py sheet   VIDEO --frames A-B -o OUT.png [--crop X,Y,W,H] [--cols N] [--width PX]
  frames.py compare BEFORE A-B AFTER C-D -o OUT.png [--crop ...] [--crop-after ...] [--width PX]

Frame numbers count decoded frames from 0, with no resampling, so the same number
means the same frame in every command. Times are the recording's own timestamps.
"""
import argparse, operator, shutil, statistics, struct, subprocess, sys, zlib

MAX_TILES = 60
FONT = {  # 5x7, one int per row
    "0": (14,17,19,21,25,17,14), "1": (4,12,4,4,4,4,14), "2": (14,17,1,2,4,8,31),
    "3": (31,2,4,2,1,17,14), "4": (2,6,10,18,31,2,2), "5": (31,16,30,1,1,17,14),
    "6": (6,8,16,30,17,17,14), "7": (31,1,2,4,8,8,8), "8": (14,17,17,14,17,17,14),
    "9": (14,17,17,15,1,2,12), ".": (0,0,0,0,0,12,12), "#": (10,10,31,10,31,10,10),
    "s": (0,0,15,16,14,1,30), "A": (14,17,17,31,17,17,17), "B": (30,17,17,30,17,17,30),
    "E": (31,16,16,30,16,16,31), "F": (31,16,16,30,16,16,16), "O": (14,17,17,17,17,17,14),
    "R": (30,17,17,30,20,18,17), "T": (31,4,4,4,4,4,4), " ": (0,)*7,
}

def die(msg):
    sys.exit("error: " + msg)

def timestamps(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "frame=best_effort_timestamp_time", "-of", "csv=p=0", video],
                       capture_output=True, text=True)
    if r.returncode:
        die(r.stderr.strip() or "ffprobe could not read " + video)
    out = []
    for line in r.stdout.splitlines():
        v = line.strip().strip(",")
        if v:
            out.append(float(v) if v != "N/A" else (out[-1] if out else 0.0))
    if not out:
        die("no video frames in " + video)
    return [t - out[0] for t in out]

def decode(video, width, crop=None, first=0, last=None):
    """Yield (frame_number, w, h, rgb_bytes)."""
    vf = []
    if last is not None:
        vf.append("select=between(n\\,%d\\,%d)" % (first, last))
    if crop:
        x, y, w, h = crop
        vf.append("crop=%d:%d:%d:%d:exact=1" % (w, h, x, y))
    vf.append("scale=%d:-1:flags=area" % width)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-map", "0:v:0", "-vf", ",".join(vf),
                          "-fps_mode", "passthrough", "-f", "image2pipe", "-c:v", "ppm", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    n = first
    while p.stdout.readline().strip() == b"P6":
        w, h = map(int, p.stdout.readline().split())
        p.stdout.readline()
        yield n, w, h, p.stdout.read(w * h * 3)
        n += 1
    err = p.stderr.read().decode().strip()
    if p.wait() or n == first:
        die(err or "no frames decoded from %s in that range" % video)

def video_size(video):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-map", "0:v:0", "-frames:v", "1",
                        "-f", "image2pipe", "-c:v", "ppm", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        die(r.stderr.decode().strip() or "could not decode " + video)
    return tuple(map(int, r.stdout.split(b"\n", 2)[1].split()))

def parse_crop(s):
    try:
        v = tuple(int(n) for n in s.split(","))
        assert len(v) == 4 and v[2] > 0 and v[3] > 0
        return v
    except (ValueError, AssertionError):
        raise argparse.ArgumentTypeError("crop is X,Y,W,H in source pixels")

def parse_range(s):
    try:
        a, _, b = s.partition("-")
        a, b = int(a), int(b or a)
        assert 0 <= a <= b
        return a, b
    except (ValueError, AssertionError):
        raise argparse.ArgumentTypeError("frame range is A-B, e.g. 41-52")

# ---------- scan ----------
CELL = 10       # analysis pixels per grid cell
AW = 160        # analysis width
MOVE = 3.0      # mean 0-255 difference in a cell that counts as visible change

def cells(a, b, w, h):
    """Mean absolute difference per grid cell."""
    out, stride = [], w * 3
    d = bytes(map(abs, map(operator.sub, a, b)))
    for cy in range(0, h, CELL):
        ys = range(cy, min(cy + CELL, h))
        for cx in range(0, stride, CELL * 3):
            end = min(cx + CELL * 3, stride)
            out.append(sum(sum(d[y * stride + cx:y * stride + end]) for y in ys) / (len(ys) * (end - cx)))
    return out

def scan(a):
    ts = timestamps(a.video)
    vw, vh = video_size(a.video)
    crop = a.crop or (0, 0, vw, vh)
    end = a.end if a.end is not None else ts[-1]
    idx = [i for i, t in enumerate(ts) if a.start <= t <= end]
    if len(idx) < 3:
        die("fewer than 3 frames in that time range")
    frames = [(n, buf) for n, w, h, buf in decode(a.video, AW, a.crop, idx[0], idx[-1])]
    w = AW
    h = len(frames[0][1]) // (w * 3)
    cols = -(-w // CELL)
    scale = crop[2] / w

    def where(ci):
        cy, cx = divmod(ci, cols)
        return "x%d y%d" % (crop[0] + (cx + .5) * CELL * scale, crop[1] + (cy + .5) * CELL * scale)

    n = len(frames)
    T = [ts[f[0]] for f in frames]
    diff = [None] + [cells(frames[i - 1][1], frames[i][1], w, h) for i in range(1, n)]
    peak = [0.0] + [max(d) for d in diff[1:]]
    area = [0.0] + [100.0 * sum(c > MOVE for c in d) / len(d) for d in diff[1:]]
    total = [0.0] + [sum(d) / len(d) for d in diff[1:]]
    found = []

    # FLASH: some region changes, then is back where it was within 100 ms.
    i = 1
    while i < n:
        hit = None
        if peak[i] > 4 * MOVE:
            for k in range(i + 1, n):
                if T[k] - T[i] > 0.1:
                    break
                back = cells(frames[i - 1][1], frames[k][1], w, h)
                lit = [j for j, v in enumerate(diff[i]) if v > 4 * MOVE]
                c = [j for j in lit if back[j] < diff[i][j] * 0.2]
                if len(c) > 0.6 * len(lit):  # a moving object only restores the cells it leaves
                    j = max(c, key=lambda q: diff[i][q])
                    hit = (k, j, 100.0 * len(c) / len(back))
                    break
        if hit:
            k, j, pct = hit
            found.append((pct * 10, "FLASH", frames[i][0], frames[k - 1][0], T[i],
                          "%d%% of the area changes for %d ms then reverts, near %s" % (round(pct), (T[k] - T[i]) * 1000, where(j))))
            i = k + 1
        else:
            i += 1

    # JUMP: one step far larger than the motion around it.
    for i in range(1, n):
        near = [total[j] for j in range(max(1, i - 4), min(n, i + 5)) if j != i and peak[j] > MOVE]
        base = statistics.median(near) if near else 0
        if peak[i] > 4 * MOVE and total[i] > 3 * max(base, 0.1):
            j = max(range(len(diff[i])), key=diff[i].__getitem__)
            found.append((total[i], "JUMP", frames[i][0], frames[i][0], T[i],
                          "step is %.0fx the motion around it, near %s" % (total[i] / max(base, 0.1), where(j))
                          if base else "abrupt change from stillness, near %s" % where(j)))

    # STALL: motion, a pause, then more motion. Gap in timestamps or run of repeated frames.
    ch = [i for i in range(1, n) if peak[i] > MOVE]
    gaps = [T[q] - T[p] for p, q in zip(ch, ch[1:])]
    if gaps:
        limit = max(0.05, 2.5 * statistics.median(gaps))
        for p, q in zip(ch, ch[1:]):
            g = T[q] - T[p]
            if limit < g < 1.0:
                found.append((g * 100, "STALL", frames[p][0], frames[q][0], T[p],
                              "no visible change for %d ms between two moving frames" % (g * 1000)))

    iv = [q - p for p, q in zip(ts, ts[1:])]
    med = statistics.median(iv) if iv else 0
    print("%s: %d frames, %.3f s, %dx%d, median interval %.1f ms, longest %.1f ms" %
          (a.video, len(ts), ts[-1], vw, vh, med * 1000, max(iv or [0]) * 1000))
    print("\nframe    time   gap_ms  area%   peak  (frames with visible change)")
    for i in range(1, n):
        if peak[i] > MOVE:
            print("%5d %7.3f %8.1f %6.1f %6.1f  %s" % (frames[i][0], T[i], (T[i] - T[i - 1]) * 1000, area[i], peak[i],
                                                 "#" * max(1, min(40, int(area[i] * .4)))))
    print("\nCANDIDATES (places to look, not findings)")
    for _, kind, f0, f1, t, msg in sorted(found, key=lambda r: r[2]):
        print("  %-5s frames %d-%d  %.3f s  %s" % (kind, f0, f1, t, msg))
    if not found:
        print("  none. Ghosting and clipping are not detected here: use sheet.")

# ---------- images ----------
def png(path, w, h, rows):
    raw = b"".join(b"\0" + bytes(r) for r in rows)
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))

class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.rows = [bytearray(b"\x20\x20\x24" * w) for _ in range(h)]
    def blit(self, x, y, w, h, buf):
        for r in range(h):
            self.rows[y + r][x * 3:(x + w) * 3] = buf[r * w * 3:(r + 1) * w * 3]
    def text(self, x, y, s, rgb=(255, 255, 255), k=2):
        for ch in s:
            for r, bits in enumerate(FONT[ch]):
                for c in range(5):
                    if bits >> (4 - c) & 1:
                        for dy in range(k):
                            for dx in range(k):
                                px = (x + c * k + dx) * 3
                                if px + 3 <= self.w * 3:
                                    self.rows[y + r * k + dy][px:px + 3] = bytes(rgb)
            x += 6 * k

LABEL, PAD = 22, 6

def tiles(video, rng, crop, width):
    a, b = rng
    if b - a + 1 > MAX_TILES:
        die("%d frames is too many to read on one sheet; keep it to %d" % (b - a + 1, MAX_TILES))
    ts = timestamps(video)
    if b >= len(ts):
        die("%s has frames 0-%d" % (video, len(ts) - 1))
    return [(n, ts[n], w, h, buf) for n, w, h, buf in decode(video, width, crop, a, b)]

def draw(cv, items, x0, y0, cols, tw, th):
    for i, (n, t, w, h, buf) in enumerate(items):
        x = x0 + (i % cols) * (tw + PAD)
        y = y0 + (i // cols) * (th + LABEL + PAD)
        cv.text(x + 2, y + 4, "#%d %.3fs" % (n, t))
        cv.blit(x, y + LABEL, w, h, buf)

def sheet(a):
    width = max(a.width, 130)
    items = tiles(a.video, a.frames, a.crop, width)
    cols = min(a.cols, len(items))
    tw, th = items[0][2], items[0][3]
    rows = -(-len(items) // cols)
    cv = Canvas(cols * (tw + PAD) + PAD, rows * (th + LABEL + PAD) + PAD)
    draw(cv, items, PAD, PAD, cols, tw, th)
    png(a.out, cv.w, cv.h, cv.rows)
    print("%s: %dx%d, frames %d-%d" % (a.out, cv.w, cv.h, items[0][0], items[-1][0]))

def compare(a):
    width = max(a.width, 130)
    top = tiles(a.before, a.before_frames, a.crop, width)
    bot = tiles(a.after, a.after_frames, a.crop_after or a.crop, width)
    cols, tw = max(len(top), len(bot)), width
    h1, h2 = top[0][3], bot[0][3]
    if cols > 12:
        die("keep each side to 12 frames so the strip stays readable")
    head = 24
    cv = Canvas(cols * (tw + PAD) + PAD, 2 * (head + LABEL + PAD) + h1 + h2 + PAD)
    cv.text(PAD, PAD, "BEFORE", (255, 120, 110))
    draw(cv, top, PAD, PAD + head, cols, tw, h1)
    y = PAD + head + LABEL + h1 + PAD
    cv.text(PAD, y, "AFTER", (120, 220, 140))
    draw(cv, bot, PAD, y + head, cols, tw, h2)
    png(a.out, cv.w, cv.h, cv.rows)
    print("%s: %dx%d" % (a.out, cv.w, cv.h))

def main():
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            die(tool + " not found; install ffmpeg 5.1 or newer")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("video")
    s.add_argument("--start", type=float, default=0.0)
    s.add_argument("--end", type=float)
    s.add_argument("--crop", type=parse_crop)
    s = sub.add_parser("sheet")
    s.add_argument("video")
    s.add_argument("--frames", type=parse_range, required=True)
    s.add_argument("--crop", type=parse_crop)
    s.add_argument("--cols", type=int, default=6)
    s.add_argument("--width", type=int, default=240)
    s.add_argument("-o", "--out", required=True)
    s = sub.add_parser("compare")
    s.add_argument("before")
    s.add_argument("before_frames", type=parse_range)
    s.add_argument("after")
    s.add_argument("after_frames", type=parse_range)
    s.add_argument("--crop", type=parse_crop)
    s.add_argument("--crop-after", type=parse_crop)
    s.add_argument("--width", type=int, default=240)
    s.add_argument("-o", "--out", required=True)
    a = p.parse_args()
    {"scan": scan, "sheet": sheet, "compare": compare}[a.cmd](a)

main()
