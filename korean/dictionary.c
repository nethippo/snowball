/* Optional dictionary backend. Only the selected archive uses this factory. */
#include <stdint.h>
#include <string.h>
#include "../runtime/snowball_runtime.h"
#include "../src_c/stem_UTF_8_korean.h"
#include "dictionary.h"

struct ending {
    unsigned char kind, length;
    unsigned short text[3];
};
#include "index.h"

#define COUNT(a) (sizeof(a) / sizeof((a)[0]))
typedef const unsigned char *Bytes;

#ifdef KO_FILE
#include <fcntl.h>
#include <pthread.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

static pthread_once_t once = PTHREAD_ONCE_INIT;
static Bytes image;

/* Map a trusted immutable build artifact once, shared by all stemmers.
 * The checksum detects accidental replacement, not malicious input. */
static void open_image(void)
{
    struct stat st;
    uint32_t hash = 2166136261u;
    int fd = open(KO_FILE, O_RDONLY);
    if (fd < 0) return;
    if (fstat(fd, &st) || st.st_size != KO_SIZE || !S_ISREG(st.st_mode)) {
        close(fd);
        return;
    }
    void *p = mmap(NULL, KO_SIZE, PROT_READ, MAP_PRIVATE, fd, 0);
    close(fd);
    if (p == MAP_FAILED) return;
    Bytes data = (Bytes)p;
    for (size_t i = 0; i < KO_SIZE; ++i)
        hash = (hash ^ data[i]) * 16777619u;
    if (hash != KO_HASH || memcmp(data, "KOS1", 4)) {
        munmap(p, KO_SIZE);
        return;
    }
    image = data;
}
#else
static const unsigned char image[] = {
#include "bytes.inc"
};
typedef char check_size[sizeof(image) == KO_SIZE ? 1 : -1];
#endif

struct SN_env *ko_create(void)
{
#ifdef KO_FILE
    if (pthread_once(&once, open_image) || !image) return NULL;
#endif
    return SN_new_env_no_vars();
}

static unsigned read16(Bytes p) { return p[0] + (p[1] << 8); }
static unsigned read24(Bytes p) { return read16(p) + (p[2] << 16); }
static unsigned read32(Bytes p) { return read16(p) + (read16(p + 2) << 16); }

/* A state is (tag, degree) followed by (syllable, 24-bit target) pairs.
 * Cache terminal tags along the single traversal for all suffix lengths. */
static void traverse(const unsigned short *word, int n, unsigned short *tags)
{
    Bytes graph = image + 16 + read32(image + 8) + read32(image + 12);
    Bytes node = graph + read32(image + 4);
    for (int i = 0; i < n; ++i) {
        unsigned lo = 0, hi = read16(node + 2);
        for (;;) {
            if (lo == hi) return;
            unsigned mid = (lo + hi) / 2;
            Bytes edge = node + 4 + 5 * mid;
            unsigned c = read16(edge);
            if (c == word[i]) {
                node = graph + read24(edge + 2);
                tags[i + 1] = (unsigned short)read16(node);
                break;
            }
            if (c < word[i]) lo = mid + 1;
            else hi = mid;
        }
    }
}

static Bytes record(unsigned tag)
{
    return image + 16 + read32(image + 8) + read24(image + 16 + 3 * tag);
}

/* NFC modern Hangul syllables are all three-byte UTF-8 sequences. */
static int decode(Bytes p, int len, unsigned short *word)
{
    if (len > KO_MAX * 3 || len % 3) return 0;
    for (int i = 0; i < len; i += 3) {
        if (p[i] < 0xea || p[i] > 0xed ||
            (p[i + 1] & 192) != 128 || (p[i + 2] & 192) != 128) return 0;
        unsigned c = ((p[i] & 15) << 12) | ((p[i + 1] & 63) << 6) | (p[i + 2] & 63);
        if (c < 0xac00 || c > 0xd7a3) return 0;
        word[i / 3] = (unsigned short)c;
    }
    return len / 3;
}

int korean_UTF_8_stem(struct SN_env *z)
{
    unsigned short word[KO_MAX], tags[KO_MAX + 1] = {0};
    int n = decode(z->p, z->l, word);
    if (n < 2) return 1;
    unsigned last = word[n - 1];
    int pair = ((word[n - 2] - 0xac00) % 28 != 0) * 2;
    int noun = last == particles[pair] || last == particles[pair + 1];
    if (!noun) {
        size_t i = 0;
        while (i + 1 < COUNT(endings) && last != endings[i].text[endings[i].length - 1]) ++i;
        if (i + 1 == COUNT(endings) && (last - 0xac00) % 28 != 4) return 1;
    }
    traverse(word, n, tags);
    if (record(tags[n])[0]) return 1; /* An intact headword always wins. */
    for (size_t i = 0; i < COUNT(protect); ++i)
        if (strlen(protect[i]) == (size_t)z->l && !memcmp(z->p, protect[i], z->l))
            return 1;
    /* Topic particles collide with attributive and descriptive endings.
     * Protect possible noun readings, including e.g. 도시는 and 그는. */
    unsigned pos = record(tags[n - 1])[0];
    unsigned final = (word[n - 2] - 0xac00) % 28;
    if ((pos & 3) && ((last == 0xb294 && !final) || (last == 0xc740 && final)))
        return 1;
    /* Three-syllable administrative names ending in 면. */
    if (last == 0xba74 && n == 3 && (pos & 1)) return 1;
    if (noun) {
        if (pos & 3) /* noun or pronoun */
            return replace_s(z, z->l - 3, z->l, 0, NULL) < 0 ? -1 : 1;
        return 1;
    }

    unsigned char result[3 * KO_MAX];
    int length = 0;
    for (size_t i = 0; i < COUNT(endings); ++i) {
        const struct ending *e = endings + i;
        int base = n - e->length;
        if (base <= 0 || !tags[base] || (e->length && last != e->text[e->length - 1]) ||
            memcmp(word + base, e->text, e->length * sizeof(*word))) continue;
        Bytes rec = record(tags[base]);
        Bytes edit = rec + 2;
        for (int j = rec[1]; j; --j, edit += 3 + edit[2]) {
            if (edit[0] != e->kind) continue;
            int keep = (base - edit[1]) * 3;
            int len = keep + edit[2];
            if (keep < 0 || len > (int)sizeof(result)) return 1;
            if (!length) {
                memcpy(result, z->p, keep);
                memcpy(result + keep, edit + 3, edit[2]);
                length = len;
            } else if (length != len || memcmp(result, z->p, keep) ||
                       memcmp(result + keep, edit + 3, edit[2])) {
                return 1; /* Multiple distinct lemmas. */
            }
        }
    }
    if (length && replace_s(z, 0, z->l, length, result) < 0) return -1;
    return 1;
}

#ifdef KO_VERIFY
#include <stdio.h>
int main(void)
{
    struct SN_env *z = ko_create();
    if (!z) return 1;
    char line[3 * KO_MAX + 32];
    while (fgets(line, sizeof(line), stdin)) {
        unsigned short word[KO_MAX], tags[KO_MAX + 1] = {0};
        int n = decode((Bytes)line, (int)strcspn(line, "\t\n"), word);
        traverse(word, n, tags);
        printf("%u\n", tags[n]);
    }
    SN_delete_env(z);
    return 0;
}
#endif
