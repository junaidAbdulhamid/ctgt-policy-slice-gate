# Policy Slice Gate

An independent, offline portfolio prototype inspired by [CTGT's research internship](https://www.ycombinator.com/companies/ctgt/jobs/rN5ZtuG-research-intern-interpretability-reliability-summer-2027), which highlights evaluation under imbalanced data. Not part of CTGT; no model, CTGT system, or live policy was used.

Requires Python 3.10+; no packages, keys or network.

```sh
python -m unittest -v
python gate.py synthetic.csv budgets.json --html report.html --label 'SYNTHETIC DEMO'
```

Open report.html. The demonstration intentionally exits 1: accuracy rises from 99.0% to 99.8%, yet the candidate misses 2 of 20 mandatory escalations (10% against a 5% budget). The gate fails even though the aggregate improves. A cold slice or zero errors with too few cases will return REVIEW, not PASS.

Each CSV row is one unique, paired case with a hand-labeled expected decision and both release predictions. Each case is in exactly one configured slice. Labels are allow or escalate. JSON budgets are fractions between zero and one. Exit 0 means all slices pass, 1 means not clear for release, 2 means input/output error. Use distinct input/output paths; generated HTML is standalone.

The upper bound is the one-sided approximate 95% Wilson binomial bound on the candidate's absolute error within that slice. It assumes representative and approximately independent cases. It is not a paired test of the baseline change, a joint confidence guarantee, or evidence of regulatory compliance. Select budgets and slices before measuring; real deployment would require calibrated labels, representative sampling and explicit handling of correlated cases.
