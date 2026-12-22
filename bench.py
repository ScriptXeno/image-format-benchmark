#!/usr/bin/env python3
"""sx-imgbench: JPEG vs WebP vs AVIF vs JPEG XL on public photo sets.
One job = (image, codec setting, quality). Encode, decode to PNG, score with ssimulacra2 and butteraugli.
CPU time per child comes from os.wait4, so contention from parallel workers barely skews it.
Resumable: results.jsonl is appended per job; finished keys are skipped on restart.
Usage: bench.py WORKERS   (run from the study dir; corpus in ./corpus/*.png)
"""
import json, os, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.expanduser('~/opt/imgbench/root/usr')
BIN = ROOT + '/bin/'
ENV = dict(os.environ, LD_LIBRARY_PATH=ROOT + '/lib/x86_64-linux-gnu')
QS = [30, 40, 50, 60, 70, 75, 80, 85, 90, 95]
# setting -> (ext, encode argv builder, decoder argv builder)
SETTINGS = {
    'jpeg-turbo':  ('jpg',  lambda q, s, o: [BIN + 'cjpeg', '-quality', str(q), '-optimize', '-progressive', '-outfile', o, s[:-4] + '.ppm'],
                            lambda i, o: [BIN + 'djpeg', '-outfile', o[:-4] + '.ppm', i]),
    'webp-m4':     ('webp', lambda q, s, o: [BIN + 'cwebp', '-quiet', '-q', str(q), '-m', '4', s, '-o', o],
                            lambda i, o: [BIN + 'dwebp', '-quiet', i, '-o', o]),
    'webp-m6':     ('webp', lambda q, s, o: [BIN + 'cwebp', '-quiet', '-q', str(q), '-m', '6', s, '-o', o],
                            lambda i, o: [BIN + 'dwebp', '-quiet', i, '-o', o]),
    'avif-s6':     ('avif', lambda q, s, o: [BIN + 'avifenc', '-j', '1', '-s', '6', '-q', str(q), s, o],
                            lambda i, o: [BIN + 'avifdec', '-j', '1', i, o]),
    'avif-s2':     ('avif', lambda q, s, o: [BIN + 'avifenc', '-j', '1', '-s', '2', '-q', str(q), s, o],
                            lambda i, o: [BIN + 'avifdec', '-j', '1', i, o]),
    'jxl-e7':      ('jxl',  lambda q, s, o: [BIN + 'cjxl', '--quiet', '--num_threads=0', '-e', '7', '-q', str(q), s, o],
                            lambda i, o: [BIN + 'djxl', '--quiet', '--num_threads=0', i, o]),
    'jxl-e9':      ('jxl',  lambda q, s, o: [BIN + 'cjxl', '--quiet', '--num_threads=0', '-e', '9', '-q', str(q), s, o],
                            lambda i, o: [BIN + 'djxl', '--quiet', '--num_threads=0', i, o]),
}


def run(argv):
    """Run a child; return (cpu_seconds, wall_seconds, stdout)."""
    t = time.perf_counter()
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ENV)
    out = p.stdout.read(); err = p.stderr.read()
    _, status, ru = os.wait4(p.pid, 0)
    p.returncode = os.waitstatus_to_exitcode(status)
    if p.returncode:
        raise RuntimeError(f'{argv[0]} exit {p.returncode}: {err[-300:]!r}')
    return ru.ru_utime + ru.ru_stime, time.perf_counter() - t, out.decode()


def prep(src):
    """PPM copy of each PNG (cjpeg can't read PNG), made losslessly via cjxl -d 0 / djxl."""
    ppm = src[:-4] + '.ppm'
    if not os.path.exists(ppm):
        with tempfile.TemporaryDirectory() as d:
            run([BIN + 'cjxl', '--quiet', '-d', '0', '-e', '1', src, d + '/l.jxl'])
            run([BIN + 'djxl', '--quiet', d + '/l.jxl', ppm + '.tmp.ppm'])
            os.replace(ppm + '.tmp.ppm', ppm)


def job(src, setting, q):
    ext, enc, dec = SETTINGS[setting]
    with tempfile.TemporaryDirectory(dir='/tmp') as d:
        o = f'{d}/out.{ext}'; png = f'{d}/dec.png'
        ecpu, ewall, _ = run(enc(q, src, o))
        size = os.path.getsize(o)
        dcpu, dwall, _ = run(dec(o, png))
        dpng = png[:-4] + '.ppm' if setting.startswith('jpeg') else png
        s2 = float(run([BIN + 'ssimulacra2', src, dpng])[2].split()[-1])
        ba = run([BIN + 'butteraugli_main', src, dpng])[2].split()
        # butteraugli_main prints max distance, then "3-norm: x"
        bmax = float(ba[0]); b3 = float(ba[ba.index('3-norm:') + 1]) if '3-norm:' in ba else None
    return dict(img=os.path.basename(src), set=setting, q=q, bytes=size, enc_cpu=round(ecpu, 3), enc_wall=round(ewall, 3),
                dec_cpu=round(dcpu, 3), s2=round(s2, 3), ba_max=bmax, ba_3n=b3)


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    corpus = sorted(os.path.join(HERE, 'corpus', f) for f in os.listdir(os.path.join(HERE, 'corpus')) if f.endswith('.png'))
    for s in corpus:
        prep(s)
    res = os.path.join(HERE, 'results.jsonl'); done = set()
    if os.path.exists(res):
        for line in open(res):
            r = json.loads(line); done.add((r['img'], r['set'], r['q']))
    todo = [(s, st, q) for st in SETTINGS for s in corpus for q in QS if (os.path.basename(s), st, q) not in done]
    print(f'{len(corpus)} images, {len(todo)} jobs to do, {len(done)} done', flush=True)
    with ProcessPoolExecutor(workers) as ex, open(res, 'a') as f, open(os.path.join(HERE, 'errors.log'), 'a') as el:
        futs = {ex.submit(job, *t): t for t in todo}
        for n, fu in enumerate(as_completed(futs), 1):
            try:
                f.write(json.dumps(fu.result()) + '\n'); f.flush()
            except Exception as e:  # keep going; log the failed job
                el.write(f'{futs[fu]} {e}\n'); el.flush()
            if n % 50 == 0:
                print(time.strftime('%H:%M'), n, '/', len(todo), flush=True)
    open(os.path.join(HERE, 'DONE'), 'w').write(time.strftime('%Y-%m-%d %H:%M\n'))


if __name__ == '__main__':
    main()
