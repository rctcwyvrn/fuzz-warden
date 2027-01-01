## Function

The command line.

## Interface

- `python -m warden [--config FILE] build|verify|daemon|status|drain|resume|soak`
- `verify [PACKAGE...] [--variant V]`: exits with 0 if every target works
- `build --revision R`: all configured packages, from a commit

## Implementation

Sets the umask first: the state can hold bugs that nobody has reported.

## Assertions

- Files that it creates are readable by the user only
