"""Generate a tiny synthetic XML export for offline dictionary smoke tests."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'korean'))
from lexicon import extract
from pack import encode, read

root = ET.Element('channel')
ET.SubElement(root, 'lastBuildDate').text = '20000101'
total = ET.SubElement(root, 'total')
rows = [
    ('별01', '명사', ''), ('별02', '부사', ''),
    ('별이', '명사', ''), ('도서-관', '명사', ''),
    ('우리', '대명사', ''), ('빨리', '부사', ''),
    ('공부-하다', '동사', '공부하여 공부해 공부하니'),
    ('아름답다', '형용사', '아름다워 아름다우니'),
    ('먹다', '동사', '먹어 먹으니'), ('나르다', '동사', '날라 나르니'),
    ('날다', '동사', '날아 나니'), ('낫다', '동사', '나아 나으니'),
    ('나아다', '동사', '나아 나아니'),  # artificial ambiguity
    ('-사', '접사', ''), ('테스트', '명사', ''), ('모형', '명사', ''),
]
total.text = str(len(rows))
for i, (word, pos, forms) in enumerate(rows, 1):
    item = ET.SubElement(root, 'item')
    ET.SubElement(item, 'target_code').text = str(i)
    info = ET.SubElement(item, 'word_info')
    ET.SubElement(info, 'word').text = word
    ET.SubElement(info, 'word_unit').text = '단어'
    group = ET.SubElement(info, 'pos_info')
    ET.SubElement(group, 'pos').text = pos
    sense = ET.SubElement(ET.SubElement(group, 'comm_pattern_info'), 'sense_info')
    ET.SubElement(sense, 'type').text = '일반어' if word != '모형' else '옛말'
    ET.SubElement(sense, 'definition').text = '→' if word == '테스트' else '예시'
    for form in forms.split():
        ET.SubElement(info, 'conjugation').text = form

if __name__ == '__main__':
    import tempfile
    import subprocess
    import shutil
    from check import run, ROOT
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        ET.ElementTree(root).write(out / 'example.xml', encoding='utf-8')
        source = out / 'source.tsv'
        stats = extract(out, source)
        assert stats['counts']['included'] == 13
        entries = read(source)
        assert len(entries['별']) == 2
        assert not {'테스트', '모형', '사'} & entries.keys()
        encode(entries, out)
        # Build in a private copy so a user's live dictionary stays untouched.
        for directory in ['algorithms', 'compiler', 'include', 'runtime', 'libstemmer',
                          'examples', 'korean', 'charsets']:
            shutil.copytree(ROOT / directory, out / directory,
                            ignore=shutil.ignore_patterns('build', '*.o', '__pycache__'))
        shutil.copy(ROOT / 'GNUmakefile', out)
        build = out / 'korean/build'
        build.mkdir()
        for name in ['ko.bin', 'bytes.inc', 'index.h', 'lookup.tsv']:
            shutil.copy(out / name, build)
        subprocess.run(['make', '-s', '-j4', '-f', 'korean/Makefile', 'dictionary',
                        'embedded', 'verify-index'], cwd=out, check=True)
        pairs = {'별이': '별이', '별을': '별', '도서관이': '도서관', '도서관가': '도서관가',
                 '우리를': '우리', '빨리를': '빨리를', '공부했다': '공부하다',
                 '아름다웠다': '아름답다', '나았다': '나았다', '먹으면': '먹다',
                 '테스트가': '테스트가', '모형이': '모형이', '먹았다': '먹았다'}
        for name in ['stemwords', 'stemwords-embedded']:
            assert run(build / name, pairs) == list(pairs.values())
        for data in [b'KOS1', b'X' + (out / 'ko.bin').read_bytes()[1:], None]:
            if data is None:
                (build / 'ko.bin').unlink()
            else:
                (build / 'ko.bin').write_bytes(data)
            p = subprocess.run([build / 'stemwords', '-l', 'ko'], input=b'', capture_output=True)
            assert p.returncode != 0 and b'not available' in p.stderr
            assert run(build / 'stemwords-embedded', pairs) == list(pairs.values())
        print('Korean offline smoke tests passed')
