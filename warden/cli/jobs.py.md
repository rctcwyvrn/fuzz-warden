## Function

`warden jobs`: what the agents have done, do now and will do next. `warden jobs NUMBER`: one job, with the models that worked on each attempt, and the reason for how it ended, when and why it was opened again or withdrawn, and whether a person asked for it.

## Interface

- `listing(conn, now: float) -> str`: a line for each job, by number, after those that wait and that a person asked for
- `in_full(conn, number: int) -> str`: exits with a message if there is no such job

## Implementation

Jobs and attempts are numbered separately, and the agents' log names attempts. So both numbers are shown.

## Assertions

- Changes nothing: it can run beside the agents
- Waiting jobs are listed in the order in which the agents take them, as in `jobs.begin`
- Reasons can describe unreported bugs, so this prints to whoever can read the state directory, and nowhere else
