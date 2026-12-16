/* The line-oriented sample CLI stops printing at NUL. Check the ABI directly. */
#include "libstemmer.h"
#include <string.h>

int main(void) {
    static const sb_symbol inputs[][19] = {
        "학생\0이", "\xff학교가", "\xed\xa0\x80공부했다", "학생\xe3\x80"
    };
    static const int sizes[] = {10, 10, 15, 8};
    struct sb_stemmer *s = sb_stemmer_new("ko", NULL);
    if (!s) return 1;
    for (int i = 0; i < 4; ++i) {
        const sb_symbol *out = sb_stemmer_stem(s, inputs[i], sizes[i]);
        if (!out || sb_stemmer_length(s) != sizes[i] ||
            memcmp(out, inputs[i], sizes[i])) return 2;
    }
    sb_stemmer_delete(s);
    return 0;
}
