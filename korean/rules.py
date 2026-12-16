"""Shared Korean endings. Regenerate algorithms/korean.sbl with this file."""
from pathlib import Path

PARTICLES = ("가를", "이을")
PROTECT = "걸었다 들었다 나는 내가 네가 제가 누가 나가 너가 저가 보고 작고 역사가 고양이 만화가 종이 경제가 물이 연구가 에게 까지".split()
# Each key selects a stem allomorph. The dictionary supplies its spelling.
ENDINGS = {
    "stem": "고 게 지 지만 거나",
    "connective": "서 요 도",
    "past": "다 고 지 지만 어요 습니다 다고 으면",
    "conditional": "면 니까",
    "formal": "니다",
    "present": "다",
    "attributive": "는",
    "descriptive": "은",
    "contracted": "",
}
NOUNS = """
학생 학교 사과 책 고양이 마을 한국어 서울 선생님 우리 저희 너희 집 밥 꽃 나무
친구 바다 사람 사랑 자동차 우유 강아지 아이 뉴스 도서관 컴퓨터 한국 한국말
한글 검색 문장 단어 언어 데이터 정보 음악 영화 시간 오늘 내일 회사 음식
가족 부모님 어머니 아버지 물 하늘 눈 마음 이름 나라 서울시 대학 회사원
경제 사회 문화 역사 기술 연구 개발 교육 세계 도시 시장 문제 정책 정부
""".split()


def closed(word):
    return bool((ord(word[-1]) - 0xAC00) % 28)


def past(word):
    # Past tense adds final ssangsiot to the connective's last open syllable.
    assert not closed(word)
    return word[:-1] + chr(ord(word[-1]) + 20)


def literal(word):
    return "'" + ''.join('{U+%04X}' % ord(c) for c in word) + "'"


def alternatives(words):
    # 'among' can produce very large sparse tables for wide Hangul symbols.
    items = list(map(literal, words))
    chunks = [' or '.join(items[i:i + 4]) for i in range(0, len(items), 4)]
    return '( ' + ' or\n                '.join(chunks) + ' )'


def generate():
    lines = ['// Korean stemming for single NFC words.',
             '// The penultimate syllable filters out unlikely bases before exact matching.',
             '// In backwards mode, atlimit prevents a matching suffix from changing a',
             '// longer word. Sparse Hangul alternatives avoid large wide-character tables.',
             'externals ( stem )', 'stringescapes {}', '',
             'define stem as backwards (', '    do (']
    branches = []
    groups = {'nounbase': set()}
    contexts = set()

    def branch(tails, bases, result):
        action = '<- ' + literal(result) if result else 'delete'
        if result:
            for tail in tails:
                if len(tail) > 1:
                    contexts.add(tail[-2:])
                else:
                    contexts.update(base[-1] + tail for base in bases)
        else:
            groups['nounbase'].update(w[-1] for w in bases)
        guard = alternatives(sorted(bases, key=len, reverse=True)) if bases else ''
        text = f'[ {alternatives(sorted(tails, key=len, reverse=True))} ] {guard} atlimit {action}'
        branches.append('            ( ' + text + ' )')

    for i, particles in enumerate(PARTICLES):
        bases = [w for w in NOUNS if closed(w) == i]
        safe = [w for w in bases if all(w + p not in PROTECT for p in particles)]
        branch(particles, safe, '')
        for p in particles:
            partial = [w for w in bases if w not in safe and w + p not in PROTECT]
            if partial:
                branch(p, partial, '')

    split = len(branches)
    # Restrict the portable rules to known stems and their allomorphs.
    def forms(key):
        return ENDINGS[key].split()

    for bases, prefix in [(['먹', '읽'], '어'), (['좋', '작'], '아')]:
        branch([past(prefix) + e for e in forms('past')] +
               [prefix + e for e in forms('connective')] +
               ['습니다', '으면', '으니까'] +
               (['고'] if prefix == '어' else ['은', '게']), bases, '다')
    branch(['는'], ['먹', '읽'], '다')
    branch(['고'], ['좋'], '다')
    ha = ['했' + e for e in forms('past')] + ['해' + e for e in forms('connective')]
    ha += '합니다 한다 하고 하면 하는'.split()
    branch(ha, ['공부', '검색', '개발', '운동', '사용', '시작', '설명', '연구', '사랑', '일', '필요', '확인', '준비', '기록', '발표', '도착', '결정'], '하다')
    branch([w for w in ha if w.startswith('했') or w in ('한다', '합니다', '하는')], [], '하다')
    for lemma, conns, extra in [
        ('보다', ['봐', '보아'], '보는'),
        ('주다', ['줘', '주어'], ''),
        ('예쁘다', ['예뻐'], '예쁘고 예쁘면 예쁘게 예쁜'),
        ('빠르다', ['빨라'], '빠르고 빠르면 빠르게 빠른'),
        ('돕다', ['도와'], '돕고 도우면'),
        ('모르다', ['몰라'], '모르고 모르면 모르는'),
        ('달리다', ['달려'], '달리고 달리면 달리는'),
        ('아름답다', ['아름다워'], '아름다운 아름답고 아름다우면'),
    ]:
        tails = extra.split()
        for conn in conns:
            tails += [past(conn) + e for e in ('다', '어요', '습니다')]
            tails += [conn + '요']
        branch(tails, [], lemma)
    groups['verbbase'] = {c[0] for c in contexts}
    declarations = ['groupings ( nounbase verbbase )']
    for key, chars in groups.items():
        declarations.append('define ' + key + ' ' + literal(sorted(chars)))
    start = lines.index('stringescapes {}') + 1
    lines[start:start] = declarations
    lines.extend(['        ( test ( next nounbase ) (', ' or\n'.join(branches[:split]), '        ) )',
                  '        or', '        ( test ( next verbbase ) (',
                  ' or\n'.join(branches[split:]), '        ) )'])
    lines.extend(['    )', ')', ''])
    return '\n'.join(lines)


if __name__ == '__main__':
    (Path(__file__).resolve().parents[1] / 'algorithms/korean.sbl').write_text(
        generate(), encoding='utf-8')
