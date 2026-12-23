# Cold Chain Excursion Auditor

The logger reads 10°C at 10:20 and 9°C at 10:50. Did the load spend that half hour above its limit? The two readings alone cannot tell us. This tool gives a quality reviewer a timeline of the evidence and the missing records to request.

[Review the interval ledger](example/intervals.csv) · [See the shipment summary](example/summary.csv)

## Try it locally

Python 3.11+ with SQLite 3.25+ and the standard library. No server, API key or package installation.

    git clone https://github.com/sahibturk/cold-chain-excursion-auditor.git
    cd cold-chain-excursion-auditor
    python audit.py shipments.csv readings.csv
    python -m unittest discover -v

Open out/summary.csv, then filter out/intervals.csv by shipment. Use a new --out directory to preserve previous results.

## Investigate the synthetic hour

| Shipment | Outside points | Gap | Changing state | Same-side pairs | Next step |
|---|---:|---:|---:|---:|---|
| A | 3 | 30 min | 20 min | 10 min high | Request the raw logger export for 10:20–10:50 UTC |
| B | 2 | 30 min | 15 min | 15 min low | Check logger activation and handoff times |
| C | 0 | 60 min | 0 | 0 | Locate the missing device file |

For A, reducing max_gap_s from 600 to 300 reclassifies the whole hour as gaps. The three outside observations remain visible. The sampling policy changes the available evidence, not the observations.

## Bring a shipment

Copy the CSV headers into private/. Each manifest row defines one shipment and one sensor stream. Use unique IDs containing letters, digits, periods, underscores and hyphens, starting with a letter or digit. Use ISO timestamps with offsets, whole seconds, decimal Celsius values (up to three decimal places) and a positive maximum sampling interval in seconds. Supply your approved limits and logger policy. All fixture values are fictional.

    python audit.py private/shipments.csv private/readings.csv --out private/review

The SQL window query pairs consecutive observations within each shipment in UTC. Missing endpoints and intervals longer than the configured maximum take priority as GAP. Other pairs with different states become CHANGE. Remaining pairs inherit the shared endpoint state, including IN_RANGE at either limit. Durations in seconds partition the shipment window. The summary also counts outside points independently so a lone spike survives. Duplicate instants, unknown IDs and out-of-window data stop the run.

**Scope:** Pair spans measure time between samples, never continuous exposure. The tool does not infer crossing times, check calibration, determine product safety or authorize release. Review source logs and follow the applicable quality process. Data must fit in memory.

## Basis

The [CDC excursion response guide](https://www.cdc.gov/vaccines/hcp/admin/storage/downloads/temperature-excursion-508.pdf) describes documenting temperature incidents and following product-specific guidance. The gap categories and paired-sample method here are independent engineering choices.
