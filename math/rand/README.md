# math/rand

Pseudo-random number generation modeled on Go's `math/rand/v2`, adapted to
Ocean's 64-bit (`int`, `uint`, `float`) and 128-bit (`varint(128)`,
`varuint(128)`, `f128`) numeric types.

```oc
package main;
import "math/rand";

func main() {
    x := rand.Int();              // full signed 64-bit range
    roll := rand.IntN(6) + 1;     // [1, 6]
    u := rand.Float();            // [0.0, 1.0)
    q := rand.Float128();         // [0.0, 1.0) with 113-bit precision

    // Deterministic generator
    r := rand.New(rand.NewPCG(1, 2));
    n := r.Int128();              // full signed 128-bit range
}
```

| Group | Exports |
| --- | --- |
| Integers | `Int()`, `IntN(n)`, `Int128()`, `Int128N(n)`, `Uint()`, `UintN(n)`, `Uint128()`, `Uint128N(n)` |
| Floating-point & distributions | `Float()`, `Float128()`, `NormFloat()`, `ExpFloat()` |
| Permutations | `Perm(n)`, `Shuffle(n, swap)` |
| Generators & sources | `Source`, `Rand`, `New(src)`, `PCG`, `NewPCG(s1, s2)`, `ChaCha8`, `NewChaCha8(seed)`, `Zipf`, `NewZipf(r, s, v, imax)` |

## Behavior

- **Top-level functions** use an auto-seeded global generator that is safe for
  concurrent use on native targets (synchronized with `sync.Mutex`) and usable
  single-threaded on WebAssembly.
- **`Int()` and `Int128()`** return values across the full signed ranges
  `[-2^63, 2^63 - 1]` and `[-2^127, 2^127 - 1]`.
- **`IntN(n)`, `Int128N(n)`, `UintN(n)`, and `Uint128N(n)`** return unbiased
  values in `[0, n)` and panic if `n <= 0` (or `n == 0` for unsigned).
- **`Float()` and `Float128()`** return uniform values in `[0.0, 1.0)` using
  53 and 113 bits of significand precision respectively.
- **`PCG`** implements PCG-DXSM (matching Go's `math/rand/v2.PCG`). **`ChaCha8`** implements a
  ChaCha8-based generator with periodic rekeying and a `Read(*[]u8) Result<int>`
  method. Neither `Source` nor `Rand` is safe for concurrent use without
  external synchronization.
- **`Shuffle(n, swap)`** captures by value in Ocean closures, so capture a
  pointer (`p := &items;`) when swapping elements of a dynamic array.

Run the Ocean unit tests:

```sh
OCEAN_SRC="$PWD" ocean test math/rand --notty
```
