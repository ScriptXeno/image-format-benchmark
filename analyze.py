"""Summarise results.jsonl: file size and encode time each setting needs to reach a SSIMULACRA2 target.

For every image and setting, log(bytes), encode CPU and decode CPU are interpolated linearly against SSIMULACRA2
across the 10 quality steps; targets outside an image's measured range are skipped (count shown). Sizes are bits
per pixel; times are CPU seconds per megapixel. Medians across images. Stdlib only.
Usage: python3 -I analyze.py results.jsonl corpus/ out_dir/   (set = kodak | clic | all, by file name prefix)
"""
import csv, json, math, os, statistics, struct, sys
from collections import defaultdict

TARGETS = [50, 60, 70, 80, 90]
BASE = 'jpeg-turbo'


def png_pixels(path):
    with open(path, 'rb') as f:
        head = f.read(24)
    w, h = struct.unpack('>II', head[16:24])
    return w * h


def interp(points, x):
    """points sorted by s2: [(s2, value)]; linear in s2, None outside range."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= x <= x1:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return None


def main(res, corpus, out):
    os.makedirs(out, exist_ok=True)
    runs = defaultdict(list)
    for line in open(res):
        r = json.loads(line)
        runs[(r['img'], r['set'])].append(r)
    px = {img: png_pixels(os.path.join(corpus, img)) for img, _ in runs}
    group = lambda img: 'kodak' if img.startswith('kodim') else 'clic'
    rows = []
    for subset in ('kodak', 'clic', 'all'):
        cell = defaultdict(lambda: defaultdict(list))  # (set, target) -> metric -> values
        for (img, st), rs in runs.items():
            if subset != 'all' and group(img) != subset:
                continue
            rs = sorted(rs, key=lambda r: r['s2'])
            mp = px[img] / 1e6
            for t in TARGETS:
                lb = interp([(r['s2'], math.log(r['bytes'])) for r in rs], t)
                if lb is None:
                    continue
                c = cell[(st, t)]
                c['img'].append(img)
                c['bpp'].append(math.exp(lb) * 8 / px[img])
                c['enc'].append(interp([(r['s2'], r['enc_cpu']) for r in rs], t) / mp)
                c['dec'].append(interp([(r['s2'], r['dec_cpu']) for r in rs], t) / mp)
        for (st, t), c in sorted(cell.items()):
            base = cell.get((BASE, t))
            # size vs JPEG on the same images only
            ratio = None
            if base and st != BASE:
                b = dict(zip(base['img'], base['bpp']))
                rr = [v / b[i] for i, v in zip(c['img'], c['bpp']) if i in b]
                ratio = statistics.median(rr) if rr else None
            rows.append({'subset': subset, 'setting': st, 's2_target': t, 'images': len(c['bpp']),
                         'median_bpp': round(statistics.median(c['bpp']), 4),
                         'size_vs_jpeg': '' if ratio is None else round(ratio, 3),
                         'enc_cpu_s_per_mp': round(statistics.median(c['enc']), 4),
                         'dec_cpu_s_per_mp': round(statistics.median(c['dec']), 4)})
    with open(os.path.join(out, 'summary.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        if r['subset'] == 'all' and r['s2_target'] in (70, 80):
            print(r)


if __name__ == '__main__':
    main(*sys.argv[1:4])
