// SPDX-License-Identifier: MIT OR Apache-2.0

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "roaring.h"

#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "The interoperability fixtures use little-endian u32 input"
#endif

int main(int argc, char **argv) {
    if (argc != 4) return 1;
    FILE *in = fopen(argv[2], "rb");
    if (!in || fseek(in, 0, SEEK_END)) return 1;
    long size = ftell(in);
    if (size < 0) return 1;
    rewind(in);
    void *data = malloc((size_t)size + 1);
    if (!data || fread(data, 1, size, in) != (size_t)size) return 1;
    fclose(in);

    roaring_bitmap_t *set;
    void *bytes;
    size_t n;
    if (!strcmp(argv[1], "decode")) {
        set = roaring_bitmap_portable_deserialize_safe(data, size);
        if (!set) return 1;
        n = roaring_bitmap_get_cardinality(set) * sizeof(uint32_t);
        bytes = malloc(n + 1);
        if (!bytes) return 1;
        roaring_bitmap_to_uint32_array(set, bytes);
    } else {
        if (size % 4) return 1;
        set = roaring_bitmap_of_ptr(size / 4, data);
        if (!set) return 1;
        if (!strcmp(argv[1], "optimize")) roaring_bitmap_run_optimize(set);
        else if (!strcmp(argv[1], "encode")) roaring_bitmap_remove_run_compression(set);
        else return 1;
        n = roaring_bitmap_portable_size_in_bytes(set);
        bytes = malloc(n);
        if (!bytes || roaring_bitmap_portable_serialize(set, bytes) != n) return 1;
    }
    roaring_bitmap_free(set);
    free(data);
    FILE *out = fopen(argv[3], "wb");
    if (!out || fwrite(bytes, 1, n, out) != n || fclose(out)) return 1;
    free(bytes);
    return 0;
}
