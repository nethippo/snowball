# From the project root: make -f korean/Makefile dictionary
include GNUmakefile
K := korean/build
KO_FILE ?= $(abspath $(K)/ko.bin)
KO_OBJS := $(RUNTIME_OBJECTS) $(filter-out src_c/stem_UTF_8_korean.o,$(C_LIB_OBJECTS))
KO_FLAGS := $(CFLAGS) $(CPPFLAGS) -Ikorean -I$(K)

.PHONY: dictionary embedded verify-index FORCE
dictionary: $(K)/stemwords
embedded: $(K)/stemwords-embedded
verify-index: $(K)/verify
	$(K)/verify < $(K)/lookup.tsv > $(K)/actual.txt
	diff -u $(K)/tags.txt $(K)/actual.txt

# Replace only the Korean factory in a private copy of the module registry.
$(K)/registry.o: libstemmer/libstemmer.c libstemmer/modules.h $(C_LIB_HEADERS) korean/dictionary.h
	@mkdir -p $(K)
	sed 's/korean_UTF_8_create_env/ko_create/g' libstemmer/modules.h > $(K)/modules.h
	cp libstemmer/libstemmer.c $(K)/registry.c
	$(CC) $(KO_FLAGS) -Ilibstemmer -include korean/dictionary.h -c $(K)/registry.c -o $@

$(K)/mapped.o: korean/dictionary.c korean/dictionary.h $(K)/index.h src_c/stem_UTF_8_korean.h FORCE
	$(CC) $(KO_FLAGS) -DKO_FILE='"$(KO_FILE)"' -pthread -c $< -o $@

$(K)/embedded.o: korean/dictionary.c korean/dictionary.h $(K)/index.h $(K)/bytes.inc src_c/stem_UTF_8_korean.h
	$(CC) $(KO_FLAGS) -c $< -o $@

$(K)/libstemmer.a: $(K)/registry.o $(K)/mapped.o $(KO_OBJS)
	$(AR) $(ARFLAGS_)$@ $^

$(K)/libstemmer-embedded.a: $(K)/registry.o $(K)/embedded.o $(KO_OBJS)
	$(AR) $(ARFLAGS_)$@ $^

$(K)/stemwords: $(STEMWORDS_OBJECTS) $(K)/libstemmer.a
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $^ -pthread

$(K)/stemwords-embedded: $(STEMWORDS_OBJECTS) $(K)/libstemmer-embedded.a
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $^

$(K)/verify: korean/dictionary.c $(RUNTIME_OBJECTS) korean/dictionary.h $(K)/lookup.tsv $(K)/index.h src_c/stem_UTF_8_korean.h FORCE
	cut -f2 $(K)/lookup.tsv > $(K)/tags.txt
	$(CC) $(KO_FLAGS) -DKO_FILE='"$(KO_FILE)"' -DKO_VERIFY -o $@ $< $(RUNTIME_OBJECTS) -pthread
