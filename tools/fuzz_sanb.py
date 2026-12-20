#!/usr/bin/env python3
"""Feed the VM corrupted .sanb files; it must reject or run them, never crash.

Compiles the examples and conformance programs, then runs mutated copies
(bit flips, overwritten bytes, truncation, inserted bytes) through the VM.
A run fails on a signal or a sanitizer report. A program that still runs
past the time limit is counted but allowed: valid bytecode may loop forever.

Usage: python3 tools/fuzz_sanb.py [--vm vm/sansvm_asan] [--runs 300] [--seed 1]
"""

import argparse
import glob
import os
import random
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def corpus(tmp):
    files = []
    sources = sorted(glob.glob(os.path.join(ROOT, 'examples', '*.sans')) +
                     glob.glob(os.path.join(ROOT, 'tests', 'conformance', '*.sans')))
    for src in sources:
        with open(src, encoding='utf-8') as f:
            if 'सञ्चिका_लिख' in f.read():
                continue  # a mutated path could write anywhere
        out = os.path.join(tmp, os.path.basename(src) + '.sanb')
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'bootstrap', 'sansc.py'), src, '-o', out],
                           capture_output=True)
        if r.returncode == 0:
            with open(out, 'rb') as f:
                files.append((os.path.basename(src), f.read()))
    return files


def mutate(data, rng):
    b = bytearray(data)
    for _ in range(rng.randint(1, 4)):
        kind = rng.randrange(4)
        pos = rng.randrange(len(b)) if b else 0
        if kind == 0 and b:
            b[pos] ^= 1 << rng.randrange(8)
        elif kind == 1 and b:
            b[pos] = rng.choice([0, 1, 0x7F, 0x80, 0xFF, rng.randrange(256)])
        elif kind == 2 and len(b) > 1:
            del b[rng.randrange(len(b)):]
        else:
            b[pos:pos] = bytes(rng.randrange(256) for _ in range(rng.randint(1, 4)))
    return bytes(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--vm', default=os.path.join(ROOT, 'vm', 'sansvm'))
    ap.add_argument('--runs', type=int, default=300)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--timeout', type=float, default=3.0)
    args = ap.parse_args()
    args.vm = os.path.abspath(args.vm)

    rng = random.Random(args.seed)
    failures = timeouts = 0
    with tempfile.TemporaryDirectory() as tmp:
        files = corpus(tmp)
        target = os.path.join(tmp, 'fuzz.sanb')
        for n in range(args.runs):
            name, data = rng.choice(files)
            mutated = mutate(data, rng)
            with open(target, 'wb') as f:
                f.write(mutated)
            try:
                r = subprocess.run([args.vm, target], capture_output=True, cwd=tmp,
                                   timeout=args.timeout, stdin=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                timeouts += 1
                continue
            err = r.stderr.decode('utf-8', 'replace')
            if r.returncode < 0 or 'Sanitizer' in err or 'runtime error:' in err:
                failures += 1
                keep = os.path.join(ROOT, f'fuzz_crash_{args.seed}_{n}.sanb')
                with open(keep, 'wb') as f:
                    f.write(mutated)
                print(f"CRASH run {n} (from {name}): exit {r.returncode}, saved {keep}")
                print('  ' + '\n  '.join(err.strip().splitlines()[:8]))

    print(f"fuzz: {args.runs} runs, {failures} crashes, {timeouts} still running at the time limit")
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
