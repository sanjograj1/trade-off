# Trade-Off

When a budget shrinks, everyone asks the same question about their own project: *what would it take to keep it?*

Trade-Off answers that with the City of Toronto's real 10-year capital plan. Set a cut, say what matters, and it finds the least harmful plan. Then pick any project that was cut, and it shows the two ways to save it: how much new money it needs, or exactly what you'd have to give up instead.

![What it takes to keep cycling infrastructure](docs/what-it-takes.jpg)

This is an exercise on public data. It isn't the City's advice, and no project here is really being cut.

## Try it

You need Python 3.12+, [uv](https://docs.astral.sh/uv/) and Node 22+.

```bash
cd web && npm install && npm run build && cd ..
uv run trade-off demo
```

Open http://127.0.0.1:8420.

You can also type what you want, such as "protect the libraries, but cut 15% overall". The demo knows four sample requests, with saved sample replies. To type your own with an AI model:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
uv run trade-off live
```

## What the AI does, and doesn't

The AI model turns your sentence into rule changes and shows them to you first. It never picks a project or works out a number. An optimizer does that, so the same rules always give the same plan and every figure can be checked.

## How it works

The plan has 709 projects worth $42.6 billion. Each one is kept, delayed one or two years, or cut. The optimizer ([HiGHS](https://highs.dev)) looks for the least harm: dollars cut, times how much you said that kind of project matters. It has to respect these rules:

- Spending never runs ahead of the money available, year by year. Unspent money carries forward.
- No ward and no program loses more than the share you set.
- Safety and legally required projects stay.
- Projects under $5 million stay.

"What would it take" solves the plan again with that project locked in, and discourages unrelated changes.

## What I found

I expected the answers to say "keeping this makes the plan 2% worse". Instead, at a 10% cut, **all 39 cut projects could be swapped back in with no measurable harm**. The public data says what each project costs and which of five categories it belongs to, but not what it's worth. Within a category, the priorities can't choose.

So the app says so: *"The rules can't settle this one, so a person has to."* A tool that hid this would look more certain than it is. You can check it with `uv run python scripts/count_ties.py`.

## Code

| | |
|---|---|
| `solver.py` | The optimizer, the rules and the what-if |
| `requests.py` | Sentences to rule changes, checked against the plan |
| `service.py` | Answers for the page |
| `scripts/prepare_data.py` | Builds the data file from the City's spreadsheet |
| `web/` | React app |

Tests: `uv run pytest`. They compare the optimizer with a full search on small plans. More: [product brief](docs/product-brief.md), [design decisions](docs/decisions.md).

## Limits

- The plan doesn't say where each project's money comes from. Cutting a project could also lose a provincial or federal grant, and the app can't see that.
- Projects may depend on each other. The data doesn't say.
- "Harm" is only dollars times your weights. It isn't a measure of public benefit.
- Water, waste and parking are left out because their own fees pay for them.

## Data

[Capital Budget & Plan by Ward, 2026–2035](https://open.toronto.ca/dataset/budget-capital-budget-plan-by-ward-10-yr-approved/), downloaded December 31, 2026. Contains information licensed under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-license/).
