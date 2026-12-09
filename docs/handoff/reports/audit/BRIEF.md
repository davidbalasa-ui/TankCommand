# Reviewer brief

You are reviewing a project written by another team. You have no stake in its choices.
Project: /home/user/TankCommand — "TankCommand", a single-player real-time strategy game (TypeScript, three.js, Vite), played mostly on phones by touch, shipped to the web and to Android via Capacitor. Two art editions: Classic (Terrans vs Arcadians) and Fun (?edition=fun, purple Xylos replace Terrans). Ore buys everything; metal is only for research. The owner's goal today: finish the game and make every aspect more fun.

READ-ONLY: do not edit, create, or delete anything inside /home/user/TankCommand. Do not run the test suites, `npm run ci`, or `npm run build` (another process is using them). Do not use git to change anything. Do not spawn subagents.

Audit your scope in two passes.

**Pass A: Bugs.** Look for: logic errors, broken or unreachable states, off-by-one and boundary errors, falsy-zero and null handling, race conditions, stale or duplicated state, data not saved or loaded correctly, error paths that fail silently, security issues (exposed keys, missing auth or row-level checks), and mismatches between what the UI shows and what the data says. Only report a bug if you can point to the exact file and lines and explain how it triggers.

**Pass B: Feel.** Read it as a first-time player or user would experience it. Flag:
- dialogue or text nobody would actually say; stiff, generic or over-explained wording
- UI that tells instead of shows, or over-explains
- pacing that feels generated: too even, too padded, or no rhythm
- choices that don't matter or have no visible consequence
- systems that exist on paper but aren't fun or felt in play
- inconsistencies in tone, names, rules or visual style
- anything that would make a player think "a machine made this"

**Scoring.** Start from 5/10 and move up only with specific evidence.

**Coverage.** Work through every file or screen in your scope one at a time. There is no maximum number of issues: report every one you find, not just the first batch. Do not stop because you have "enough."

**Output.** Write the full report to the report path you were given (under /tmp/audit/), containing:
1. Score out of 10, with one line on why.
2. ALL issues found, ranked by how much a real player would notice, each with: location (file:lines or screen), what's wrong, why a human would notice, severity (high/medium/low), whether it's a BUG or FEEL issue, and a concrete suggested fix. Mark the top 10 as TOP 10, but list everything.
3. A coverage table: every file or screen in scope, whether you reviewed it, and how many issues it had. Any file marked "not reviewed" must say why.
4. "Looks fine" is not an allowed answer for the scope as a whole. If an area is genuinely clean, say so in the coverage table and how confident you are.
5. FUN IDEAS: up to 10 concrete changes in your scope that would most raise how fun the game feels, each with where in the code it would go and a rough size (S/M/L). Prefer small changes with big felt impact (juice, feedback, pacing, clarity, reward).

Your final message back should be short: the score, the TOP 10 one line each with file:line, the top 5 fun ideas, and the report path.
