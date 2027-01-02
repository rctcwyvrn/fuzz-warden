## Function

`warden tui`: one dense dashboard of everything that the warden does. It only shows. Enter opens one thing in full.

## Interface

- `tui(config)`: until `q` or ctrl-c; exits with a message if there is no terminal

## Implementation

The one file that knows curses. Four times a second it draws the latest snapshot (`feed.py`) as `frame.py` says, which keeps the ages up to date, and waits for a key, which `view.py` turns into another view. Without colours, bold, dim and reverse are left.

## Assertions

- Changes nothing that the daemon or the agents act on: no lease, no job, no `drain` file
- Never takes the daemon's lock, not even to see if it is held: a daemon that starts at that moment would give up
- Crashes and findings can be unreported bugs, so they go to the terminal and nowhere else
