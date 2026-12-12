# math/cmplx

Complex mathematics for `complex128`, built on [math](../README.md) with no C
calls.

```oc
package main;
import "math/cmplx";

func main() {
    z := complex(3.0, 4.0);
    size := cmplx.Abs(z);            // 5
    root := cmplx.Sqrt(complex(-4.0, 0.0)); // (0+2i)
}
```

| Group | Exports |
| --- | --- |
| Parts and forms | `Abs`, `Phase`, `Polar(z) (r, theta)`, `Rect(r, theta)`, `Conj` |
| Classification | `Inf()`, `NaN()`, `IsInf`, `IsNaN` |
| Powers and logarithms | `Exp`, `Log`, `Log10`, `Sqrt`, `Pow(x, y)` |
| Trigonometry | `Sin`, `Cos`, `Tan` |

Principal values are returned. `Log`, `Sqrt` and `Pow` have their branch cut
along the negative real axis, and the sign of a zero imaginary part selects
its side: `Sqrt(complex(-4.0, -0.0))` is `(0-2i)`. `IsNaN` is false when
either part is infinite. `Pow(0, y)` is 1 for `y == 0`, 0 when `real(y) > 0`,
and `Inf()` otherwise. Results inherit the accuracy of the `math` functions
they use.
