---
name: error_of
---

Two crashes with one cause should have one error, whatever their inputs hold. This is the first half of what makes a group; the second is in reached.

```py-sig
def error_of(output: str) -> str
```

```requires
output: what replay returns for an input that does not pass
```

```ensures
an assertion is named by its file, line and column
in everything else, numbers are N
never empty, and at most 200 characters
```

```test
assertion:  (Assert_failure lib/shop.ml:12:3)        => Assert_failure lib/shop.ml:12:3
phrase:     ("a price is wrong" (what "of a pear") (position 3))  => a price is wrong: of a pear
numbers:    ("version 2 breaks a rule" "a second answer" (frame 7))     => version N breaks a rule: a second answer
exception:  ((Failure int_of_string))                   => Failure: int_of_string
```

## Implementation

It reads the text and not the s-expression, as an error may be cut off. Backtraces are dropped: whether there are any depends on OCAMLRUNPARAM. A second atom that is a phrase tells apart the uses of one check. A harness whose errors quote phrases from the input gets too many groups.
