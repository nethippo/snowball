"""Encode a minimized acyclic dictionary and compare front-coded blocks."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from struct import pack

from lexicon import POS, read
from rules import ENDINGS, PARTICLES, PROTECT

KINDS = list(ENDINGS)


def u24(n):
    return n.to_bytes(3, 'little')


def automaton(words):
    # Emit children before their parents, merging equivalent suffix states.
    states = {}
    data = bytearray()

    def emit(lo, hi, depth):
        tag = 0
        if len(words[lo][0]) == depth:
            tag = words[lo][1]
            lo += 1
        edges = bytearray()
        while lo < hi:
            c = words[lo][0][depth]
            end = lo + 1
            while end < hi and words[end][0][depth] == c:
                end += 1
            edges.extend(pack('<H', ord(c)) + u24(emit(lo, end, depth + 1)))
            lo = end
        state = pack('<HH', tag, len(edges) // 5) + edges
        offset = states.get(state)
        if offset is None:
            offset = states[state] = len(data)
            data.extend(state)
        return offset

    root = emit(0, len(words), 0)
    return data, root, len(states)


def blocks(words):
    data = bytearray()
    offsets = bytearray()
    previous = ''
    for i, (word, tag) in enumerate(words):
        keep = 0
        if i % 16 == 0:
            offsets.extend(u24(len(data)))
        else:
            while keep < min(15, len(previous)) and word[keep] == previous[keep]:
                keep += 1
        suffix = word[keep:].encode('utf-16le')
        if len(suffix) >= 32 or (keep == 15 and len(suffix) == 30):
            # Extended suffix length after the 0xff escape.
            data.extend(pack('<BBBH', 255, keep, len(suffix) // 2, tag) + suffix)
            previous = word
            continue
        data.extend(pack('<BH', keep * 16 + len(suffix) // 2, tag) + suffix)
        previous = word
    return offsets + data


def encode(entries, out):
    # A terminal holds a POS mask followed by zero or more reversible edits.
    tags = {(): 0}
    words = [(word, tags.setdefault(tuple(sorted(row)), len(tags)))
             for word, row in sorted(entries.items())]
    metadata = bytearray()
    offsets = bytearray()
    for row in tags:
        offsets.extend(u24(len(metadata)))
        mask = sum(1 << POS.index(key) for key, _, _ in row if key in POS)
        edits = [(KINDS.index(k), drop, tail.encode()) for k, drop, tail in row if k in KINDS]
        metadata.extend(bytes([mask, len(edits)]))
        for kind, drop, tail in edits:
            metadata.extend(bytes([kind, drop, len(tail)]) + tail)
    if not words:
        raise ValueError('No eligible dictionary entries')
    graph, root, states = automaton(words)
    front = blocks(words)
    header = b'KOS1' + pack('<III', root, len(offsets), len(metadata))
    common = header + offsets + metadata
    image = common + graph
    (out / 'blocks.bin').write_bytes(b'KOB1' + common[4:] + front)
    # A live mmap must never see a partially rewritten or truncated file.
    with NamedTemporaryFile(dir=out, delete=False) as f:
        f.write(image)
    Path(f.name).replace(out / 'ko.bin')
    with (out / 'lookup.tsv').open('w', encoding='utf-8') as f:
        for word, tag in words:
            print(word, tag, sep='\t', file=f)
    h = 2166136261
    for byte in image:
        h = ((h ^ byte) * 16777619) & 0xffffffff
    with (out / 'index.h').open('w', encoding='ascii') as f:
        print(f'#define KO_SIZE {len(image)}u\n#define KO_HASH {h}u', file=f)
        print(f'#define KO_MAX {max(len(w) for w, _ in words) + 4}', file=f)
        print('static const struct ending endings[] = {', file=f)
        suffixes = [(s, i) for i, key in enumerate(KINDS) for s in ENDINGS[key].split()]
        for s, kind in sorted(suffixes, key=lambda x: -len(x[0])):
            print('    {%d, %d, {%s}},' % (kind, len(s), ', '.join(str(ord(c)) for c in s)), file=f)
        # The empty suffix represents a contracted attributive ending.
        print('    {%d, 0, {0}},' % KINDS.index('contracted'), file=f)
        print('};', file=f)
        print('static const unsigned short particles[] = {',
              ', '.join(str(ord(c)) for c in ''.join(PARTICLES)), '};', file=f)
        print('static const char *const protect[] = {', file=f)
        for w in PROTECT:
            print('    "' + ''.join('\\x%02x' % b for b in w.encode()) + '",', file=f)
        print('};', file=f)
    with (out / 'bytes.inc').open('w') as f:
        for i in range(0, len(image), 32):
            print(','.join(map(str, image[i:i+32])) + ',', file=f)
    counts = Counter(k for row in entries.values() for k, _, _ in row)
    stats = dict(keys=len(words), headwords=sum(any(k in POS for k, _, _ in row)
                                               for row in entries.values()),
                 kinds=counts, states=states, tags=len(tags), bytes=len(image),
                 sha256=sha256(image).hexdigest(), blocks=len(front) + len(common))
    (out / 'stats.json').write_text(json.dumps(stats, ensure_ascii=False, sort_keys=True, indent=2))
    print(stats)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    folder = parser.parse_args().directory
    encode(read(folder / 'source.tsv'), folder)
