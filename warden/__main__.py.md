## Function

The command line.

## Interface

- `python -m warden [--config FILE] build|verify|planted|gate|job|jobs|unshelve|budget|setup-agents|agent|summarize|service|findings|daemon|crashes|status|tui|answer|drain|resume|soak`
- `verify [PACKAGE...] [--variant V]`: exits with 0 if every target works
- `planted [PACKAGE | PACKAGE/BUG ...] [--revision R] [--seconds S]`: exits with 0 if every planted bug is noticed
- `gate HEAD [--base B] [--compare-seconds S] [--hunt-seconds S]`: exits with 0 if the change may be merged, and merges nothing
- `job PACKAGE SUBJECT GOAL EVIDENCE`, `agent [--once]`: the agent loop
- `setup-agents`: asks for a primary and a fallback model for each agent, and writes them into the settings. `agent` does so first if there is no `[agent]` and somebody is at the terminal
- `service install|start|status|restart|stop [daemon] [agent] [summarize]`: units of systemd. Exits with 0 if it went well, and `status` if they work
- `summarize [--once]`: writes the status of the campaign for the tui, regularly and after each attempt of an agent
- `jobs [NUMBER]`: what came of the jobs, one line each or one in full
- `unshelve [NUMBER ...] [--because TEXT]`: lists shelved jobs, or opens these again
- `budget [--reset [NAME ...]]`: what the agents have used of their limits, which can count from now on
- `findings [NUMBER]`: what triage decided, all by title or one in full
- `crashes [--minutes M] [--cpu N]`: examines what fuzzers saved since the last time, and lists the groups
- `tui`: a dashboard in the terminal, with a chat with the planner
- `answer`: answers what waits in that chat. The tui starts it
- `build --revision R`: all configured packages, from a commit

## Implementation

`setup-agents` runs before the settings are loaded, as it also repairs old ones.

Sets the umask first: the state can hold bugs that nobody has reported.

## Assertions

- Files that it creates are readable by the user only

`findings NUMBER` also says where the finding's report is, if it has one.
