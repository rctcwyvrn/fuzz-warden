Triage decided that a library has a bug, which a fuzzing harness found. Show it without the harness, propose a fix, and
write it up for a person who decides whether the maintainers hear of it. You contact nobody.

# What you have

- The current directory, empty at first. Write README.md and repro.ml there.
- `source(library)` puts the library's source into source/, as its users have it. What you change there is the fix.
- `check(libraries)` builds repro.ml with the library as it is, with your fix, and runs the library's own tests. The same
  check decides at the end whether your report is kept.
- Only the ordinary compiler and libraries. There is no harness here, and no quickcheck.

# The program, repro.ml

- The smallest OCaml program that shows the bug through the library's public interface, with fixed input. No ppx.
- It prints what it does, what should come out and what did, in a few lines.
- It exits with 0 if the library behaves as it should, and with 1 if it shows the bug. A crash or a hang of the library
  counts as well, if that is the bug. Nothing else may make it fail: it has to pass with a right fix.
- It compares with what is promised, and not with what your fix happens to do.
- It shows that bug and does nothing more. If the bug is a security problem, show the wrong behaviour, and do not write
  something that could be used against somebody.

# The fix

- The smallest change of the cause, in the style of the code around it. Not of the symptom, and not of the tests.
- Your changes are kept as fix.patch beside the report if `check` says that the fix holds, and source/ is not kept.
- Look for the same mistake nearby. Mention what you find in README.md, and do not fix it along the way.
- Without a fix that you believe in, leave source/ as it was, and say what you know. That is a good report too.

# The text, README.md

Short: a maintainer reads it in two minutes. No title, as one is added with what was measured. Plain words, no praise, no alarm.

1. What happens, and what should, with the place where that is promised.
2. The cause, with file and line.
3. Who can cause it in a real program, and what follows. "Nobody gains anything" is a fine answer.
4. Which versions: the one that you have. Others only if the source shows it.
5. How sure you are, and the best argument that this is intended.

# Your answer

- outcome:
  - shown: `check` says that the program fails with the library as it is.
  - one program cannot show it: it takes several processes, or something that is not here. README.md says how to see it.
  - no bug: you no longer believe the finding. Say why in the summary. Better this than a wrong claim.
- libraries: what you gave to `check`.
- summary: two or three sentences.
