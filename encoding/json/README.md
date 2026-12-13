# encoding/json

A small Go-inspired JSON package. Recoverable failures use Ocean `Result<T>`.

```ocean
import "encoding/json";

struct Person { Name string; Age int; }
encoded := json.Marshal(Person{"Ada", 36}).unwrap();
value := json.Unmarshal(encoded).unwrap();
object := value.(map[string]any);
age := object["Age"].(json.Number).Int64().unwrap();
```

- `Marshal(value any) Result<string>` encodes null, booleans, strings, all integer
  widths, finite floats of every width (`f128` with enough digits to round-trip
  to its original width, and `f80` with enough digits to round-trip on x86-64
  only), structs (exported fields only), `map[string]any`,
  `mixed []any`, and dynamic `[]string`, `[]int`, `[]float`, and `[]bool`
  arrays. Object keys are sorted. Built-in complex numbers have no JSON form and
  are errors (defined types over complex reflect as structs unless converted to
  a built-in complex type).
- `Unmarshal(text string) Result<any>` decodes to null, bool, string, `Number`,
  `mixed []any`, or `map[string]any`. Duplicate object keys retain the last value.
- `Valid(text string) bool` checks an entire JSON document.
- `Compact(text string) Result<string>` removes insignificant whitespace from a
  valid document.
- `Indent(text, prefix, indent string) Result<string>` puts each array element
  and object member on its own line. Every line after the first starts with
  `prefix` plus one `indent` per nesting level; empty arrays and objects stay
  `[]` and `{}`, and a colon is followed by one space.
  `MarshalIndent(value any, prefix, indent string) Result<string>` is `Marshal`
  followed by `Indent`.

## Streams

`NewEncoder(out Writer) Encoder` and `NewDecoder(in Reader) Decoder` work with
any value that has `Write(text string) Result<int>` or `Readchunk(count int)
Result<[]i8>`, including `os.File`.

- `(*Encoder).Encode(value any) Result<bool>` marshals a value and writes it
  followed by a newline. `SetIndent(prefix, indent)` switches later documents
  to `MarshalIndent` formatting; empty strings switch back. A short write is
  an error.
- `(*Decoder).Decode() Result<any>` reads the next document and decodes it like
  `Unmarshal`. Documents may be separated by any whitespace, as in
  newline-delimited JSON. When only whitespace remains it returns an error equal
  to `json.EndOfInput`. A document cut off by the end of input is an error, and
  read errors are returned as-is.
- `(*Decoder).More() bool` reports whether another document follows (or a read
  error is pending), so `for (decoder.More()) { … decoder.Decode() … }` reads a
  whole stream.

The decoder reads 4096-byte chunks and keeps only the current document and
unread input in memory. After an invalid document it continues with the next
one, so a caller can report bad records and keep going.

```ocean
input := os.Open("events.ndjson", os.FileMode.Read).unwrap();
decoder := json.NewDecoder(input);
for (decoder.More()) {
    event := decoder.Decode().unwrap().(map[string]any);
    io.Println(event["type"]);
}
input.Close();
```
- `Marshaler { MarshalJSON() Result<string> }` lets a type encode itself.
  Marshal calls it wherever such a value appears (top level, struct field, map
  value, or array element), returns its error unchanged, and rejects output
  that isn't valid JSON. The output is compacted before it is embedded.
- `Unmarshaler { UnmarshalJSON(text string) Result<bool> }` lets a type decode
  itself, normally with a pointer receiver. `UnmarshalTo(text string, target
  Unmarshaler) Result<bool>` validates the document and passes it to
  `target.UnmarshalJSON`; call `Unmarshal(text)` there to read the generic value:

```ocean
struct Point { x int; y int; }
func (p *Point) UnmarshalJSON(text string) Result<bool> {
    pair := json.Unmarshal(text).unwrap().(mixed []any);
    p.x = pair[0].(json.Number).Int64().unwrap();
    p.y = pair[1].(json.Number).Int64().unwrap();
    return Result<bool>.value(true);
}

point: Point;
json.UnmarshalTo("[3, 4]", &point).unwrap();
```
- `Number { Text string }` preserves the original JSON number, including large
  integers and exponents. `Int64() Result<int>`, `Float64() Result<float>`,
  `Float32() Result<f32>` and `Float128() Result<f128>` convert it with range
  checking. Marshal validates Number before emitting it.

Strings require valid UTF-8. Escapes, including UTF-16 surrogate pairs, are
validated; isolated surrogates are errors. NaN and infinities are rejected.
Nesting is limited to 128 levels. Unsupported types return errors.

Differences from Go: input and output are strings; Unmarshal returns a dynamic
value rather than assigning through a pointer. Numbers always use Number rather
than float64. Struct encoding includes fields that are exported (not marked
`@private`) and whose names start with an uppercase letter, under their exact
names in declaration order; `@private` excludes an uppercase field, while
`@export` on a lowercase field does not override the uppercase convention.
Struct tags are not implemented; use Marshaler to rename fields.
Fixed arrays, pointers, and concrete maps such as `map[string]int` are not
encoded, and there is no automatic decoding into structs: implement
`Unmarshaler` and use `UnmarshalTo` instead. These need reflection support
from the compiler.

Requires the compiler's interface-array mutation, enum tuple boxing, and boxed
array ownership fixes. Run `ocean test encoding/json` with the matching compiler
and `OCEAN_SRC` pointing to this tree.
