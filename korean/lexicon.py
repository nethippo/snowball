"""Offline extraction from an unzipped NIKL Standard Korean Dictionary XML export."""
import hashlib
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

from rules import closed, past

POS = "명사 대명사 동사 형용사 부사 관형사 수사 감탄사".split()
WORD = re.compile('[가-힣]+')


def extract(source, out):
    stats = Counter()
    dates, totals, seen = set(), set(), set()
    digest = hashlib.sha256()
    with out.open('w', encoding='utf-8') as output:
        for file in sorted(source.glob('*.xml')):
            data = file.read_bytes()
            digest.update(data)
            root = ET.fromstring(data)
            dates.add(root.findtext('lastBuildDate').split()[0])
            totals.add(int(root.findtext('total')))
            for item in root.findall('item'):
                code = item.findtext('target_code')
                if not code or code in seen:
                    raise ValueError(f'Missing or duplicate target_code {code}')
                seen.add(code)
                info = item.find('word_info')
                if info.findtext('word_unit') != '단어':
                    stats['multiword'] += 1
                    continue
                raw = re.sub('[0-9]+$', '', info.findtext('word'))
                if raw.startswith('-') or raw.endswith('-'):
                    stats['bound'] += 1
                    continue
                word = unicodedata.normalize('NFC', raw.replace('-', ''))
                if not WORD.fullmatch(word):
                    stats['other spelling'] += 1
                    continue
                tags = set()
                excluded = set()
                for group in info.findall('pos_info'):
                    pos = group.findtext('pos')
                    if pos not in POS:
                        excluded.add(pos or 'unknown')
                        continue
                    for sense in group.findall('comm_pattern_info/sense_info'):
                        kind = sense.findtext('type')
                        definition = (sense.findtext('definition') or '').strip()
                        if kind != '일반어':
                            excluded.add(kind or 'unknown')
                        elif not definition or definition.startswith('→') or '비표준' in definition:
                            excluded.add('redirect or unclear')
                        else:
                            tags.add(pos)
                if not tags:
                    stats['/'.join(sorted(excluded)) or 'unknown'] += 1
                    continue
                forms = {x.text for x in info.iter() if x.tag in ('conjugation', 'abbreviation')
                         and WORD.fullmatch(x.text or '')}
                print(code, word, ','.join(sorted(tags)), ','.join(sorted(forms)),
                      file=output, sep='\t')
                stats['included'] += 1
    if totals != {len(seen)} or len(dates) != 1:
        raise ValueError(f'Incomplete or mixed export {len(seen)} / {totals} / {dates}')
    return dict(date=dates.pop(), sha256=digest.hexdigest(), total=len(seen), counts=stats)


def bases(word, tags, forms):
    """Forward generation only. Irregular vowel alternations must occur in XML."""
    if not tags.intersection(('동사', '형용사')) or not word.endswith('다') or len(word) < 2:
        return
    stem = word[:-1]
    yield 'stem', stem
    final = (ord(stem[-1]) - 0xAC00) % 28
    if final in (0, 8):  # ㄹ drops before ㅂ and ㄴ
        bare = stem[:-1] + chr(ord(stem[-1]) - final)
        yield 'formal', bare[:-1] + chr(ord(bare[-1]) + 17)
        if '동사' in tags:
            yield 'present', bare[:-1] + chr(ord(bare[-1]) + 4)
    else:
        yield 'formal', stem + '습'
        if '동사' in tags:
            yield 'present', stem + '는'
    if '동사' in tags:
        yield 'attributive', bare if final == 8 else stem
    if '형용사' in tags and not stem.endswith(('있', '없')):
        if final and final != 8 and stem + '으니' in forms:
            yield 'descriptive', stem
        for form in forms:
            if form.endswith('니') and len(form) > 1 and not closed(form[:-1]):
                # 예쁘니 -> 예쁜, 아름다우니 -> 아름다운. Avoid ambiguous -진 names.
                if len(form) > 2 and not form.endswith(('으니', '지니')):
                    yield 'contracted', form[:-2] + chr(ord(form[-2]) + 4)
    for form in forms:
        if form.endswith('니') and len(form) > 1:
            yield 'conditional', stem if final == 8 else form[:-1]
        elif form and not closed(form):
            # Limit XML variants to productive connective vowels. Exclude
            # other sample endings (e.g. -소, -오, -지, -고).
            vowel = (ord(form[-1]) - 0xAC00) // 28 % 21
            if vowel in (0, 1, 3, 4, 5, 6, 9, 10, 14):
                yield 'connective', form
                yield 'past', past(form)


def read(path):
    entries = defaultdict(set)
    with path.open(encoding='utf-8') as f:
        for line in f:
            code, word, tags, forms = line.rstrip('\n').split('\t')
            tags = set(tags.split(','))
            entries[word].update((tag, 0, '') for tag in tags)
            for key, base in bases(word, tags, forms.split(',')):
                n = 0
                while n < min(len(word), len(base)) and word[n] == base[n]:
                    n += 1
                entries[base].add((key, len(base) - n, word[n:]))
    return entries


if __name__ == '__main__':
    import sys
    dest = Path(sys.argv[2])
    dest.mkdir(parents=True, exist_ok=True)
    temp = dest / 'source.tsv.tmp'
    stats = extract(Path(sys.argv[1]), temp)
    temp.replace(dest / 'source.tsv')
    (dest / 'source.json').write_text(json.dumps(stats, ensure_ascii=False, indent=2))
    print(stats)
