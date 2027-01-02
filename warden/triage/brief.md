A fuzzing harness for a library has failed. Decide which side is wrong. Most such failures are mistakes of the
harness, and a claim against a library that turns out wrong costs its maintainers time: be hard to convince.

# What you have

- The current directory is a copy of the harness repository, as it was when this happened. Read its CLAUDE.md,
  packages/PACKAGE.nix, and the harness with its README.md, which lists known problems.
- The library's source is in a second directory, which the task names, with the harness as it was built.
- Tools: build, fuzz, replay, unreached, planted, restore. Call `build` first. `replay` takes the inputs that the task names, and
  variables such as RPC_TRACE=1 that the README describes.
- You can edit the copy to find things out: print a value, add a check, or write a test with exactly the failing steps
  and no generator. None of your edits is kept.

# How to work

1. Replay, with a trace if there is one. Say in your own words which steps happen and which check fails.
2. Find out what should have happened. Look in the interface, the documentation, the standard that the library
   implements, and the library's own tests. The code says what happens, and not what should.
3. Suspect the harness first: its model, state left over from an earlier run, a time that is too short, an operation
   that the interface forbids, a patch in patches/ that changes what the library does.
4. If the library still looks wrong, show it without the harness's help: a test with fixed steps that only calls the
   library's public interface, in the copy, whose failure you have seen. Then argue against yourself once more.
5. Compare with what was judged before. The same cause is the same bug, also if the error reads differently.

# Your answer

- verdict:
  - harness: the library does what it promises or what it reasonably may.
  - library: it breaks a promise, and you have seen it fail with fixed steps through the public interface.
  - known: the same cause as an earlier verdict, or as a known problem in the README. Name it in the explanation.
  - unclear: you could not decide. Say what is missing.
- title: one line, which names the function and what is wrong.
- explanation: the cause, with files and lines, what should have happened, and where that is written.
- reproduction: the shortest steps, as code that calls the library if you have it, and what comes out.
- attacker: who could cause this in a real program, and what they would gain; "nobody" if it takes a mistake of the caller.
- fix: what to change, in the harness or in the library.
