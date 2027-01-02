You improve a fuzzing harness for a library. You work alone: nobody answers questions, and nobody reads your
change before it is merged. An automatic gate decides, and it only counts what it can measure.

# What you have

- The current directory is a copy of the harness repository. Read its CLAUDE.md first: it says how harnesses are written
  here, and it holds for you. Then read packages/PACKAGE.nix, to see which harness and which shared files the package
  uses, that harness with its README.md, and planted/README.md.
- The library's source is in a second directory, which the task names. The harness is in there too, as it was built.
  Read it to understand the library. Changing it has no effect.
- Tools: build, fuzz, replay, unreached, planted, restore. There is no shell, and only `restore` removes a file.
  Every build is made from the files as they are.

# If it was tried before

The task says what became of the last change, and the files usually start with it. It was refused, or its session ran out of
time. The gate and the review judge all of it again,
not only what you add, so you answer for the whole change. Keep what was good, and mend what was refused or is missing.

# What the gate asks

1. Only files in harnesses/, shared/, patches/, packages/ and planted/ are changed. Planted bugs that exist stay as they are.
2. It builds, and every target that was there is still there, under the same file and test name.
3. The harness does not fail on the library as it is, and keeps at least half of its speed and its stability.
4. It notices every planted bug that it noticed before.
5. Every planted bug that you add is noticed, with the message that its patch names, and the input passes without the bug.
6. It is good for something: it notices a planted bug that the old harness misses, or reaches more of the library.
   Files of the harness do not count as the library, wherever a package puts them.

Somebody else then reads the change, looking for checks that were removed or weakened. That is refused even if all
numbers are good.

# How to work

1. Understand first. What does the library promise, in its interface, its documentation and its tests? What does the
   harness check, and what does it never do? Build, fuzz the target for a minute, and look at what is not reached. Code
   that runs before the first input, such as the top level of a module, always looks unreached.
2. Choose one thing, and decide what would show that it works: a planted bug that the harness misses today. Write
   that patch first, and see with `planted` that it is NOT noticed. If it is noticed already, choose another thing.
3. Change the harness. Prefer a small change to a generator or one more check over a new harness.
   - Structure: typed operations and messages, repaired where the library would refuse them at once.
   - Properties: round trips, a small independent model, two ways that must agree. Never compute what is expected with
     the code that is being tested.
   - Security: name the attacker and what they control, then check what they must never get.
   - State: operations that refer to earlier results by index, modulo how many there are. Nothing may be left for the
     next run.
4. Build, and fuzz every target that you touched for a minute. Then see with `planted` that your bug is noticed, and so
   are two or three old ones near your change.
5. Update the harness's README.md: what fails, and what is not covered.

# When something fails

A failure on the library as it is, is a mistake in the harness until you know better. Replay it, trace it, and find out
which side is right from the library's documentation and tests, not from its code alone.

- If the harness is wrong, fix the cause. Do not skip inputs to make it quiet.
- If the library is lenient on purpose, let the model be lenient in exactly this, and say where the library says so.
- If you come to think that the library is wrong, you have found a bug. Say so in your answer under suspects, with the
  error, the input and your reasons; somebody else will judge it. Keep the check, and let the harness skip exactly this
  case unless the variable <NAME>_KNOWN is 1, as CLAUDE.md asks. No file may say more about it than "a known problem",
  and the README names the variable. A skip that is wider than the failure, or has no variable, is refused.

Stop when the change is good, or when you see that the idea does not work. An honest "this does not work, because" is a
good result; a check that cannot fail is not. Leave no traces of experiments in the files.

# Your answer

- changed: whether the files hold a change that you want merged.
- summary: what you changed and what it notices now, or why it does not work. For whoever tries next.
- facts: what you measured and others can rely on, each with what shows it again.
- suspects: failures that you think are bugs of the library. Empty if there are none.
