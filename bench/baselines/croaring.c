// SPDX-License-Identifier: MIT OR Apache-2.0

#define _POSIX_C_SOURCE 200809L
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#include "roaring.h"

#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "The benchmark reads little-endian u32 arrays"
#endif

static void fail(const char *message) {
    fprintf(stderr, "%s\n", message);
    exit(1);
}

static uint64_t now_ns(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts)) fail("clock_gettime failed");
    return (uint64_t)ts.tv_sec * 1000000000 + (uint64_t)ts.tv_nsec;
}

static void report(const char *name, uint64_t start, uint64_t sum) {
    uint64_t elapsed = now_ns() - start;
    printf("%s %" PRIu64 " %" PRIu64 "\n", name, elapsed, sum);
}

static roaring_bitmap_t *build(const uint32_t *values, uint32_t count) {
    roaring_bitmap_t *set = roaring_bitmap_create();
    if (!set) fail("bitmap allocation failed");
    for (uint32_t i = 0; i < count; i++) roaring_bitmap_add(set, values[i]);
    return set;
}

// Make the materialized set observable before counting and freeing it.
static uint64_t consume(roaring_bitmap_t *set) {
    if (!set) fail("set operation failed");
    __asm__ volatile ("" : : "r"(set) : "memory");
    uint64_t size = roaring_bitmap_get_cardinality(set);
    roaring_bitmap_free(set);
    return size;
}

typedef roaring_bitmap_t *(*binary_op)(const roaring_bitmap_t *, const roaring_bitmap_t *);

static void binary(const char *name, uint32_t reps, binary_op op,
                   const roaring_bitmap_t *a, const roaring_bitmap_t *b) {
    uint64_t sum = 0, start = now_ns();
    for (uint32_t i = 0; i < reps; i++) sum += consume(op(a, b));
    report(name, start, sum);
}

int main(int argc, char **argv) {
    if (argc != 3) fail("usage: croaring INPUT FACTOR");
    char *end;
    unsigned long parsed = strtoul(argv[2], &end, 10);
    if (*end || !parsed || parsed > UINT32_MAX / 32) fail("invalid factor");
    uint32_t factor = (uint32_t)parsed;

    FILE *file = fopen(argv[1], "rb");
    if (!file) fail("cannot open input");
    uint32_t sizes[3];
    if (fread(sizes, sizeof(uint32_t), 3, file) != 3) fail("truncated header");
    size_t count = (size_t)sizes[0] + sizes[1] + sizes[2];
    uint32_t *values = malloc((count + 1) * sizeof(uint32_t));
    if (!values || fread(values, sizeof(uint32_t), count, file) != count ||
        fgetc(file) != EOF || ferror(file)) fail("invalid input");
    fclose(file);
    const uint32_t *a = values, *b = a + sizes[0], *queries = b + sizes[1];
    roaring_bitmap_t *left = build(a, sizes[0]);
    roaring_bitmap_t *right = build(b, sizes[1]);

    uint64_t sum = 0, start = now_ns();
    for (uint32_t i = 0; i < factor; i++) sum += consume(build(a, sizes[0]));
    report("insert", start, sum);

    sum = 0;
    start = now_ns();
    for (uint32_t i = 0; i < factor; i++) {
        // Invalidate any cached answers between passes, never per element.
        __asm__ volatile ("" : : "r"(left), "r"(queries) : "memory");
        for (uint32_t j = 0; j < sizes[2]; j++)
            sum += roaring_bitmap_contains(left, queries[j]);
    }
    report("contains", start, sum);
    binary("union", 32 * factor, roaring_bitmap_or, left, right);
    binary("intersection", 32 * factor, roaring_bitmap_and, left, right);
    binary("difference", 32 * factor, roaring_bitmap_andnot, left, right);

    roaring_bitmap_free(left);
    roaring_bitmap_free(right);
    free(values);
    return 0;
}
