# Korean stemming prototype

The default Snowball build uses [korean.sbl](../algorithms/korean.sbl).
The optional C archive replaces only the Korean entry and keeps the
`sb_stemmer_new("korean", "UTF_8")` interface. Aliases are `ko` and `kor`.
Link exactly one archive. Reindex documents whenever the mode, rules or
dictionary change. Use the same build for indexing and queries.

Pass a single NFC Hangul token. The caller handles tokenization and Unicode
normalization. The result is one string. The stemmer removes one subject or
object particle from recognized nouns and pronouns, and restores selected
predicate endings to dictionary forms. Examples include 학교를 → 학교,
공부했다 → 공부하다 and 아름다웠다 → 아름답다. It preserves 보고, 작고,
걸었다 and 들었다. Homographs, names, compound particles, auxiliary
constructions and unknown words limit recall. There is no POS tagger,
substring matching or sentence analysis.

## Portable build

Run commands in the repository root. Normal builds use the checked-in
algorithm. Python is needed to regenerate it after editing rules.py.

```sh
make -j4 stemwords
printf '%s\n' 고양이가 공부했다 아름다웠다 보고 | ./stemwords -l ko
python3 tests/korean/check.py
python3 tests/korean/demo.py
```

The portable algorithm uses two penultimate-syllable filters before
testing complete bases and forms. It supports only the small sets in
[rules.py](rules.py). Run `python3 korean/rules.py` after changing them.
The offline demo builds both native variants in a temporary directory
using synthetic XML and checks missing, truncated and corrupt files.

## Optional native dictionary

Use a trusted complete XML export of the National Institute of Korean
Language's [Standard Korean Language Dictionary](https://stdict.korean.go.kr/).
The local prototype used the [2026-06-05 export in the unofficial mirror](https://github.com/spellcheck-ko/korean-dict-nikl/tree/42c0d01889f34536e9cf94fe57f62bd2055b1bde/stdict).
Check the [source policy](https://kdict.korean.go.kr/info/copyright) and the
[CC BY-SA 2.0 KR terms](https://creativecommons.org/licenses/by-sa/2.0/kr/)
before distributing any data, derived indexes or linked binaries. No
dictionary export or generated data is included in the source tree for publication.

```sh
python3 korean/lexicon.py /path/to/stdict korean/build
python3 korean/pack.py korean/build
make -j4 -f korean/Makefile dictionary embedded verify-index
python3 tests/korean/check.py --dictionary
printf '%s\n' 반도체가 가르쳤다 파랬다 | korean/build/stemwords -l ko
```

* `korean/build/libstemmer.a` uses POSIX mmap and pthread_once. Link with
  `-pthread`. The compiled-in path defaults to the absolute path of
  `korean/build/ko.bin`. Set `KO_FILE=/absolute/path/to/ko.bin` at make
  time for another target. Supply a trusted, read-only file accessible
  to the service account. Size, magic and a build-specific FNV-1a checksum
  are checked once. Verify SHA-256 in stats.json separately before installation.
  Initialization failure returns NULL. Restart after correcting the file.
  Never overwrite a mapped file in place or unload the library during use.
* `korean/build/libstemmer-embedded.a` includes the same bytes in read-only
  storage and needs no dictionary file. The sample CLI is
  `korean/build/stemwords-embedded`.
* `verify-index` checks every packed key and terminal ID against the source
  mapping. The snapshot-specific cases in native.tsv can change for a new
  dictionary. Run the binary input checks for each archive with
  `cc -Iinclude tests/korean/binary.c ARCHIVE -pthread -o korean/build/test-binary`
  and then `korean/build/test-binary`.

## Index construction and limits

lexicon.py verifies item IDs, export date and total count. It restricts
the input to 단어 with independent POS, a 일반어 sense and a modern Hangul
spelling. It strips homograph numbers and interior hyphens and skips
redirects and unclear entries. This heuristic cannot certify current
standard usage. source.tsv preserves individual IDs, selected tags and
observed conjugations. The runtime groups identical spellings. Senses,
definitions and examples are excluded.

pack.py minimizes a trie of headwords and inflection bases. It stores
little-endian syllables, sparse transitions with 24-bit targets, POS masks
and reversible suffix edits. The C lookup traverses the token once, records
prefix matches, checks the final consonant, and applies the edits to matching
endings. Conflicting lemmas and intact headwords keep the input. Some
ambiguous endings are deliberately skipped. The alternative front-coded
blocks are for size comparison only. The optional archive is a local build
target and is outside the standard release tarball.
