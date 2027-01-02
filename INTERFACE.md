# What a package of fuzzers has to offer

fuzz-warden runs any nix package that keeps to this. It does not know which fuzzer built the package, or for which
language. [dune-fuzz](https://github.com/rctcwyvrn/dune-fuzz) for OCaml does, and is the example to follow.

The package is an output of the flake that `source` names in the settings. This is version 1.

## `bin/fuzz`

`PROGRAM` and `LOCATION` come from the manifest. All of these run in a sandbox without a network, in an empty directory.

| Call | Does |
|---|---|
| `fuzz PROGRAM --target=LOCATION [options of afl-fuzz]` | Runs AFL++'s `afl-fuzz`, as the same process or a child. Without `-i`, it brings its own first inputs |
| `fuzz PROGRAM --target=LOCATION INPUT` | Runs one input. Exits with 0 if it passes, and with another status or a signal if it fails. Prints what failed, for people |
| `fuzz PROGRAM --target=LOCATION --coverage OUTPUT INPUT...` | Writes to OUTPUT, in lcov's format, what the inputs reach. An INPUT can be a directory that afl-fuzz wrote |
| `fuzz --error < TEXT` | Says what went wrong in the run that printed TEXT, in one line of at most 200 characters |

- **`--error` decides which crashes are the same.** Leave out everything that differs from input to input. Crashes are
  grouped by this line, so new words in a new version split the groups that exist. The text can be empty or cut off, and
  can end in `killed by SIGNAL` or be `no end after N s`, which fuzz-warden adds. It must be quick: shrinking asks often.
- **Fuzzing is persistent**: many inputs per process, and the same input always reaches the same.
- `afl-fuzz` runs `bin/PROGRAM` of the package. The launch check looks for that path among the processes.

## `share/coverage/source/`

The source of the library and of the harness, as they were built. Agents read it. The coverage report names the files
below it by their full path there. Files of dependencies are named `dependencies/NAME/...`, and have no source here.

## `share/fuzz/manifest.json`

| Entry | Holds |
|---|---|
| `interface` | `1` |
| `language` | Such as `OCaml`. Agents only write up bugs of OCaml libraries so far |
| `aflplusplus` | The directory that has the `afl-showmap` which fits the programs |
| `abilities` | `state` if `-J` works, `values` if `-r0` does. Variants that need what is missing are not run |
| `harness` | The directories at the top of the source that are the harness. Reaching those counts for nothing |
| `general` | Dependencies that generators use themselves. Reaching those counts for nothing either |
| `operations` | For targets that take a list of operations: `separator`, the bytes between two, as hexadecimal digits, and `mutator`, the library that afl-fuzz loads for them, or null. Left out if there are no such targets |
| `limits_memory` | `true` if running one input ends by itself, as a failure, once it uses about 8 GB. Otherwise fuzz-warden limits its address space, under which AddressSanitizer cannot start. May be left out |
| `targets` | See below |

Each target has:

- `name`: **has to stay the same when the harness is edited**, so no line numbers. Everything that is found belongs to it.
  Unique in the package. With `/` between its parts.
- `program`, `location`: what `bin/fuzz` takes.
- `map_size`: `total_edges` in AFL++'s `fuzzer_stats`. A launch that has another number is stopped.
- `operations`: whether it takes a list of operations.

Unknown entries of a target are refused, and others are ignored.
