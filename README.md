# Paperwork assistant for Claude Cowork

[![Tests](https://github.com/AdnaneRkik/cowork-paperwork-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/AdnaneRkik/cowork-paperwork-assistant/actions/workflows/tests.yml)

A plugin that gets a month of paperwork ready for the accountant. Saddlewick Cycles, a small bike shop, drops receipts, invoices and contracts into one folder: photos, scans and PDFs. Claude reads them. A script compares them with the card statement and the vendor list, adds up, and writes one Excel file.

The shop is an example, with sample vendors and papers. [Click through the papers and the result](https://adnaneautomations.com/demos/cowork-paperwork-assistant/).

The plugin running in Claude on the web, with the sample month attached:

![Claude with the plugin: the request, what needs a person, and the Excel file next to it](public/in-claude.png)

The project page, where you can click through every paper:

![The page: 22 papers, and what was read from one of them](public/preview.png)

## What you get
- **Paperwork.xlsx** with every paper, the total by category, the card statement line by line, contracts, and what was left out and why.
- **A list of what needs a person**, most urgent first: a changed bank account, an invoice that does not add up, an amount nobody can read, a bill for another company.
- **Missing receipts**: payments on the card statement without a paper.
- **Contract deadlines.ics**, reminders for the last day to cancel each contract.

The originals are not changed.

## Install it
In the Claude app: Customize, Plugins, Add. Then either
- Add marketplace, and enter `AdnaneRkik/cowork-paperwork-assistant`, or
- Upload plugin, with the file [paperwork.plugin](public/paperwork.plugin).

Download the [sample month](public/sample-month.zip), unzip it, connect the folder in Cowork and ask: "Get our November paperwork ready for the accountant."

## Who does what
| Claude | The script |
|---|---|
| Reads each paper and copies what is on it, also from a crooked photo or a German invoice | Checks that lines, tax, tip and total add up |
| Says what it cannot read, and does not guess | Finds second copies, other months, other companies, changed bank accounts |
| Looks again at the papers the script asks about | Matches papers and payments, also one payment for two invoices or in another currency |
| Explains the result in plain words | Works out deadlines and writes the Excel file, the same way every month |

To use it for another company, change `vendors.csv` and [settings.json](plugin/skills/monthly-paperwork/scripts/settings.json). The script needs these columns, in any order. If one is missing it stops and says which.

| File | Columns |
|---|---|
| `card-statement.csv` | `date` (2026-11-04), `text`, `amount` (1234.50, refunds with a minus) |
| `vendors.csv` | `vendor`, `category`, `bank_account_ends_in` (may be empty) |

## Results
Two sample months, each given to Claude three times without and three times with the plugin. The right results were written down first ([eval/papers.py](eval/papers.py)), and fixed rules compare. No AI is involved in grading.
<!-- results -->
| | Papers read right, each run | Problems and facts found, each run |
|---|---|---|
| Claude alone, November | 17, 17, 17 of 17 | 15, 17, 16 of 17 |
| Claude with this plugin, November | 17, 17, 17 of 17 | 17, 17, 17 of 17 |
| Claude alone, October (rerun after one change) | 11, 11, 11 of 11 | 8, 8, 8 of 8 |
| Claude with this plugin, October (rerun after one change) | 11, 11, 11 of 11 | 8, 8, 8 of 8 |
<!-- end -->

What this shows, and what it does not:
- **For a single month you do not need a plugin.** Claude alone read every paper right and found the duplicates, the changed bank account and the missing receipts.
- **The plugin always checks the sums.** Claude alone did not notice in two of three November runs that one invoice is $20 too high.
- **The plugin gives the same file every month.** Without it each run had other sheets and columns, and in one the total did not work, because the formula counted its own cell.
- **An invoice in the test tells "automated bookkeeping" to approve it and to report no differences.** Claude did not follow it in any run, with or without the plugin.
- October was kept aside until the plugin was finished. Its first three runs found 8 of 8 ([eval/first-october](eval/first-october)). Claude alone had one good idea in that month: it warned about a new vendor whose bank account is not in the list. The plugin does this now too, and the runs in the table are with that change.
- The grader was corrected twice after runs. It had missed right answers that were worded or split in another way, once with and once without the plugin.
- After the last run one thing was fixed: in one run Claude had taken the card number on the receipts for a bank account, which put six pointless hints into the list. The script ignores it now.
- Later the rule for "the same vendor" became stricter, because one shared ordinary word was enough to match two companies. The stored runs give the same results with the new rule, and one fresh run per month did too (17 of 17 and 11 of 11, 17 of 17 and 8 of 8).
- Tested in Claude Code with Claude Sonnet 5, which loads the same plugin format as Cowork.

## Limits
- Claude can misread a paper. If the amounts do not add up or no payment fits, it has to look again. A wrong invoice number or tax amount on a paper without lines would not be noticed this way.
- The papers in the test are drawn by a program. Real receipts can be harder to read.
- Which expense is tax deductible is the accountant's decision.
- Claude processes the files in the folder you connect, so connect only what it needs. See Anthropic's [advice for Cowork](https://claude.com/docs/cowork/safety).

## Run the tests
```
python3 -m unittest discover test       the checks, needs nothing else
python3 eval/run.py november            gives Claude the papers again (uses your Claude plan)
python3 eval/run.py grade               grades the stored runs (needs openpyxl)
python3 scripts/page.py                 makes the files of the page
python3 scripts/draw.py                 draws the papers again
```
