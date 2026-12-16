"""Run from the repository root after building stemwords (and optional dictionary)."""
import argparse
from pathlib import Path
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'korean'))
import rules


def run(exe, words, lang='ko'):
    data = ('\n'.join(words) + '\n').encode()
    lines = subprocess.check_output([exe, '-l', lang], input=data).decode().splitlines()
    if len(lines) != len(words):
        raise AssertionError(f'{exe} returned {len(lines)} rows for {len(words)} words')
    return lines


def check(exe, native):
    files = ['cases.tsv', 'native.tsv'] if native else ['cases.tsv']
    pairs = []
    for file in files:
        path = Path(__file__).with_name(file)
        pairs.extend(line.split('\t') for line in path.read_text(encoding='utf-8').splitlines())
    for word in ['', '힣' * 200 + '공부했다', unicodedata.normalize('NFD', '공부했다'),
                 '한글a학생이', '쀍공부했다', '📚책이', 'a' * 1024]:
        pairs.append((word, word))
    pairs.extend((chr(i), chr(i)) for i in range(0xac00, 0xd7a4))
    words, expected = zip(*pairs)
    for lang in ['korean', 'ko', 'kor']:
        result = run(exe, words, lang)
        for x, y, actual in zip(words, expected, result):
            if actual != y:
                raise AssertionError((exe, lang, x, y, actual))
    if run(exe, result) != result:
        raise AssertionError('non-idempotent result')
    if run(exe, ['running'], 'english') != ['run']:
        raise AssertionError('wrong English registration')
    print(exe, len(words), 'cases passed for korean, ko, kor')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dictionary', action='store_true')
    args = parser.parse_args()
    if rules.generate() != (ROOT / 'algorithms/korean.sbl').read_text():
        raise SystemExit('Regenerate algorithms/korean.sbl with python3 korean/rules.py')
    check(ROOT / 'stemwords', False)
    if args.dictionary:
        for name in ['stemwords', 'stemwords-embedded']:
            check(ROOT / 'korean/build' / name, True)
