# How it was built

*In plain words: who did what, how the work was stopped and checked, and what the checks changed.*

## Who did what

- **I'm Matt Burkhart.** I chose the question, set the rules and made every decision.
- **AI coding agents wrote the code** and the tests, and drafted these pages. They worked to written briefs that said what to build, what not to touch and where to stop.
- **A separate Claude chat supervised.** It helped me write the briefs and checked the work.
- **A separate model reviewed the result blind.** It got the files alone, with no history, no brief and no reports.

## The stops

The work was done in steps. At each stop the agent wrote a report with its open questions, and nothing went on until I had answered. The agents never pushed: I did.

1. **The sources and the scope.** Which fields exist, which offices are federal, and which industry codes mean a convenience store. The first version of this project had used the code for supermarkets.
2. **The count against OSHA's own totals.** The allowed difference, 1% a year, was set before the comparison. Until the count passed, nothing was built on it.
3. **The result,** with its charts, tests and limits. I approved a headline here.
4. **The blind review,** described below.

Later, the main tables were rebuilt a second time in SQL. That work had its own brief and stops, and its rule was that no published number could change.

The twelve cuts of [the wait for a first citation](results.md#how-long-the-first-citation-takes) were chosen after a first look at it, by one rule: each type of inspection and each state with 20 or more cited inspections in both periods, plus every cited inspection, private employers, and the years without FY2020 and FY2021. The fourteen ways of counting it were fixed earlier, for another measure.

## What the blind review overturned

**The headline.** The approved one said that the share of inspections ending in a citation was lower "in both programs". The reviewer recomputed every number and found them right, and found the sentence wrong. For State Plans, the fall went away under each other way of counting that it tried.

**What was done about it.** A list of 14 ways of counting, and the rule for reading them, were written down before any was run. For federal OSHA the fall held in all 14. For State Plans it held in 7. The headline now says that the State Plan change is not settled.

**The check itself.** The reviewer also could not get `make verify` to pass on another machine. It needed git, and it compared the charts in a way that differs between machines. Both were fixed. It now runs on GitHub's Linux machine too. The first run there failed on two charts; one line on them was drawn another way, and the next run passed.

## What is not in the public copy

- **Store names.** OSHA's records hold them, and some are a person's own name. They are public records, but this project is about counts. They were read once, in private, to mark which records look like truck stops, dollar stores or offices. Only the mark is kept.
- **Two small tables were made in private,** so the public copy cannot rebuild them: the one that holds those marks, and one row about the first version's data file. Everything else there is rebuilt from its raw files.
- **Inspection numbers are kept,** because the tables cannot be rebuilt without them. A store can be looked up by its inspection number on OSHA's site.
- **The working papers:** the briefs, the reports, the review and the first version.
