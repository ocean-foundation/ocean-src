# mem

Low-level raw byte operations backed by platform C library primitives
(`memmove`, `memcmp`, `memset`, `memchr`) for `Copy`, `Compare`, `Equal`,
`Set`, `Zero`, and `IndexByte` on native targets, with portable aligned
64-bit word and byte loops on WebAssembly/bare-metal targets and for
`LastIndexByte` and `Swap`. None of these functions allocate memory.

- `Copy(src *const void, dest *void, bytes int)` — copies `bytes` bytes from `src` to `dest` (overlap-safe).
- `Compare(a *const void, b *const void, bytes int) int` — unsigned lexicographical comparison (`< 0`, `0`, or `> 0`).
- `Equal(a *const void, b *const void, bytes int) bool` — reports whether `bytes` bytes at `a` and `b` are equal.
- `Set(dest *void, value u8, bytes int)` — fills `bytes` bytes at `dest` with `value`.
- `Zero(dest *void, bytes int)` — zeroes `bytes` bytes at `dest`.
- `IndexByte(src *const void, value u8, bytes int) int` — index of first byte equal to `value`, or `-1`.
- `LastIndexByte(src *const void, value u8, bytes int) int` — index of last byte equal to `value`, or `-1`.
- `Swap(a *void, b *void, bytes int)` — swaps `bytes` non-overlapping bytes between `a` and `b`.

All functions permit `bytes == 0` without dereferencing pointers and panic on negative byte counts.

```oc
import "mem";

// Shift the first three bytes one position to the right.
data: [4]u8 = {1, 2, 3, 4};
mem.Copy(&data[0], &data[1], 3); // data is now {1, 1, 2, 3}
```

These functions operate on raw bytes and do not copy ownership or adjust references.
Use ordinary Ocean assignment to copy values containing owned data.

Run tests with `ocean test mem`.
