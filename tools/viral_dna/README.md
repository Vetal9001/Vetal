# VIRAL DNA collector

Normalize source observations before scoring:

```bash
python tools/viral_dna/collect_candidates.py observations.json -o normalized.json
python tools/viral_dna/score_candidates.py normalized.json
python -m unittest discover -s tools/viral_dna -p 'test_*.py'
```

The scorer currently expects a JSON array of candidate records; use the
`candidates` array from the collector output as its input. The collector itself is
offline and has no credentials, network access, scraping, or paid dependencies.
