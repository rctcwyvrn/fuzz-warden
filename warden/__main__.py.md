## Function

The command line.

## Interface

- `python -m warden [--config FILE] build|verify|planted|daemon|status|drain|resume|soak`
- `verify [PACKAGE...] [--variant V]`: exits with 0 if every target works
- `planted [PACKAGE | PACKAGE/BUG ...] [--revision R] [--seconds S]`: exits with 0 if every planted bug is noticed
- `build --revision R`: all configured packages, from a commit

## Implementation

Sets the umask first: the state can hold bugs that nobody has reported.

## Assertions

- Files that it creates are readable by the user only
