## Function

`warden tui`: one dense dashboard of everything that the warden does. It shows, and on one page a person can talk to the planner. Enter opens one thing in full.

## Interface

- `tui(config, settings: Path)`: until `q` or ctrl-c; exits with a message if there is no terminal

## Implementation

The one file that knows curses. Four times a second it draws the latest snapshot (`feed.py`) as `frame.py` says, which keeps the ages up to date, and waits for a key, which `view.py` turns into another view. On the page of the chat all characters are text, also `q` and `r`. Without colours, bold, dim and reverse are left.

## Assertions

- Changes nothing itself but the chat (`ask.py`): no lease, no job, no `drain` file. Jobs that come of the chat are made by `warden answer`
- Never takes the daemon's lock, not even to see if it is held: a daemon that starts at that moment would give up
- Crashes and findings can be unreported bugs, so they go to the terminal and nowhere else
