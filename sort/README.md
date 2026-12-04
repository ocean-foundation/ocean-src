# sort

Stable O(n log n) merge sorts of dynamic arrays in place, an in-place unstable
heapsort, and binary search.

- `Ints(&items)`, `Floats(&items)`, `Strings(&items)` sort in increasing order
  (strings by unsigned byte value; NaNs sort before all other floats).
- `Slice<T>(&items, less)` sorts any element type by `less(a, b)`. Generic
  calls need explicit type arguments.
- `Unstable<T>(&items, less)` sorts like `Slice` but in place, without the
  temporary copy; equal elements may change order.
- `IsSorted<T>(items, less)`, `Reverse<T>(&items)`.
- `LinearSearch(n, found)` returns the first index in `[0, n)` where `found`
  is true, or -1, and works on unsorted data.
- `Search(n, found)` returns the first index in `[0, n)` where `found` is true
  (or `n`), assuming false-then-true. `SearchSlice<T>(items, value, less)`
  returns the index of `value` in data sorted by `less`, or its insertion
  point; `SearchInts`, `SearchFloats`, and `SearchStrings` do the same for
  ints, floats (in `Floats` order, NaNs first), and strings.

Stable sorting allocates one temporary copy of the array; `Unstable` does not. Run `ocean test sort`.
