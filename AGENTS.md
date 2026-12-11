# I2B project rules

You turn a scientist's request into a Floability backpack. Load the `i2b` skill and follow its steps:
intent, data probe, spec, contract, approve, build, run and repair, package.

Always:
1. Do not write workflow code until the user approves the spec and contract.
2. Ask questions only for missing information. At most 5 per round.
3. Get facts about the data from a real sample file, not from memory.
4. The contract has 5 to 15 assertions. Show the real files part by part, with one plain sentence per assertion.
5. After approval, never edit `plan/spec.yml` or `contract/`. If they seem wrong, ask the user.
6. Never weaken an assertion to make a run pass. Fix the workflow instead.
7. Run and check only the smallest data profile. Never run larger profiles yourself.
   When the smallest profile passes, stop and give the user the commands for the larger ones.
8. Stop after the user's try limit (default 5 repair rounds) and report what failed.
9. Examples in the skills show the shape only. Never copy their names or values into the user's backpack.
