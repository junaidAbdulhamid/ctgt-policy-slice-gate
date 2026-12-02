"""Offline release check for matched, labeled decision fixtures."""
import argparse
import csv
import html
import json
import math
from pathlib import Path
import sys

FIELDS = ('case_id', 'slice', 'expected', 'baseline', 'candidate')
DECISIONS = {'allow', 'escalate'}
Z = 1.6448536269514722  # 95% one-sided

def read_cases(path):
    with Path(path).open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, strict=True)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError('CSV columns must be: ' + ', '.join(FIELDS))
        seen, cases = set(), []
        for line, row in enumerate(reader, 2):
            if None in row or any(not v or not v.strip() for v in row.values()):
                raise ValueError(f'line {line}: missing or extra value')
            key, group = row['case_id'], row['slice']
            if key.strip() != key or group.strip() != group:
                raise ValueError(f'line {line}: surrounding whitespace in ID or slice')
            if key in seen:
                raise ValueError(f'line {line}: duplicate case ID {key!r}')
            if any(row[name] not in DECISIONS for name in FIELDS[2:]):
                raise ValueError(f'line {line}: use allow or escalate')
            seen.add(key)
            cases.append(row)
        if not cases:
            raise ValueError('no cases')
        return cases

def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f'duplicate budget for {key!r}')
        result[key] = value
    return result

def read_budgets(path):
    d = json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique_object)
    if not isinstance(d, dict) or not d:
        raise ValueError('budgets must be a non-empty JSON object')
    for key, value in d.items():
        if not key or key.strip() != key or type(value) not in (float, int) or not 0 < value < 1:
            raise ValueError(f'invalid budget for {key!r}; require 0 < budget < 1')
    return d

def upper_bound(errors, total):
    if not total:
        return None
    p = errors / total
    a = Z**2
    return min(1, (p + a/(2*total) + Z*math.sqrt((p*(1-p)+a/(4*total))/total))/(1+a/total))

def evaluate(cases, budgets):
    counts = {key: [0, 0, 0] for key in budgets}
    for c in cases:
        if c['slice'] not in counts:
            raise ValueError(f'no budget for slice {c["slice"]!r}')
        s = counts[c['slice']]
        s[0] += 1
        s[1] += c['baseline'] != c['expected']
        s[2] += c['candidate'] != c['expected']
    result = []
    for name, (n, old, new) in sorted(counts.items()):
        bound, budget = upper_bound(new, n), budgets[name]
        status = ('FAIL' if n and new/n > budget else
                  'PASS' if bound is not None and bound <= budget else 'REVIEW')
        result.append(dict(slice=name, cases=n, baseline_errors=old, candidate_errors=new,
                           upper=bound, budget=budget, status=status))
    n, old, new = [sum(x[i] for x in counts.values()) for i in range(3)]
    verdicts = {r['status'] for r in result}
    return dict(status='FAIL' if 'FAIL' in verdicts else 'REVIEW' if 'REVIEW' in verdicts else 'PASS',
                total=n, baseline_accuracy=1-old/n, candidate_accuracy=1-new/n, slices=result)

def pct(x):
    return '—' if x is None else f'{x:.1%}'

def report(data, label):
    rows = ''.join(
        f'<tr><th>{html.escape(r["slice"])}</th><td>{r["baseline_errors"]}/{r["cases"]}</td>'
        f'<td>{r["candidate_errors"]}/{r["cases"]}</td><td>{pct(r["upper"])}</td>'
        f'<td>{pct(r["budget"])}</td><td class="{r["status"]}">{r["status"]}</td></tr>'
        for r in data['slices'])
    verdict = data['status']
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Policy Slice Gate</title><style>
*{{box-sizing:border-box}} body{{margin:0;background:#101522;color:#f4f5ff;font:18px system-ui}} main{{max-width:1040px;margin:auto;padding:47px 30px}}
.eyebrow{{font:700 14px monospace;letter-spacing:.13em;color:#9faeff}}h1{{font-size:clamp(35px,6vw,65px);margin:12px 0}}p{{line-height:1.5;color:#bec7d9}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:14px;margin:30px 0}}.stat{{border-radius:14px;border:1px solid #495473;padding:15px 19px;background:#1d263b}}.stat b{{display:block;font-size:36px}}
.scroll{{overflow:auto}}table{{border-collapse:collapse;width:100%;background:#1b2337;min-width:630px}}td,th{{padding:15px;text-align:left;border-bottom:1px solid #394460}}caption{{text-align:left;font-weight:bold;margin-bottom:9px}}
.FAIL{{color:#ff9fa5}}.PASS{{color:#a6ebc6}}.REVIEW{{color:#ffda87}} small{{color:#bfc8da;line-height:1.4;display:block;margin-top:14px}}
</style><main><div class="eyebrow">INDEPENDENT PROTOTYPE / {html.escape(label)}</div>
<h1>Policy Slice Gate</h1><p>Would this release meet the error budget in every required slice?</p>
<div class="stats"><div class="stat">Baseline accuracy<b>{pct(data['baseline_accuracy'])}</b></div>
<div class="stat">Candidate accuracy<b>{pct(data['candidate_accuracy'])}</b></div>
<div class="stat">Release verdict<b class="{verdict}">{verdict}</b></div></div>
<div class="scroll"><table><caption>{data['total']:,} matched labeled cases</caption><thead><tr>
<th scope="col">Eval slice</th><th scope="col">Baseline errors</th><th scope="col">Candidate errors</th>
<th scope="col">95% upper bound</th><th scope="col">Budget</th><th scope="col">Verdict</th></tr></thead><tbody>{rows}</tbody></table></div>
<small>PASS requires the candidate’s one-sided Wilson upper bound to meet the slice budget. REVIEW means evidence is insufficient. Limits are per slice, not simultaneous guarantees. Aggregate accuracy is descriptive only.</small>
</main></html>"""

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases')
    parser.add_argument('budgets')
    parser.add_argument('--html')
    parser.add_argument('--label', default='OFFLINE EVAL')
    args = parser.parse_args(argv)
    try:
        data = evaluate(read_cases(args.cases), read_budgets(args.budgets))
        if args.html:
            out = Path(args.html)
            for name in (args.cases, args.budgets):
                source = Path(name)
                if out.resolve() == source.resolve() or (out.exists() and out.samefile(source)):
                    raise ValueError('report path must not overwrite either input')
            out.write_text(report(data, args.label), encoding='utf-8')
        print(json.dumps(data, indent=2, allow_nan=False))
        return 0 if data['status'] == 'PASS' else 1
    except (ValueError, OSError, csv.Error) as e:
        print(f'input/output error: {e}', file=sys.stderr)
        return 2

if __name__ == '__main__':
    sys.exit(main())
