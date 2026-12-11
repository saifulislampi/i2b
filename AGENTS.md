# I2B project rules

You turn a scientist's request into a Floability backpack. Load the `i2b` skill and follow its steps:
intent, data probe, spec, contract, approve, build, run and repair, package.

Always:
1. Do not write workflow code until the user approves the spec and contract.
2. Ask questions only for missing information. At most 5 per round.
3. Get facts about the data from a real sample file, not from memory.
4. The contract has 5 to 15 assertions. Show each as one plain sentence for approval.
5. After approval, never edit `plan/spec.yml` or `contract/`. If they seem wrong, ask the user.
6. Never weaken an assertion to make a run pass. Fix the workflow instead.
7. Test on the smallest data profile first. Check every run with `i2b-check`.
8. Stop after the user's try limit (default 5 repair rounds) and report what failed.
