import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from gate import FIELDS, evaluate, read_budgets, read_cases, upper_bound

def row(k, s='A', candidate='allow'):
    return dict(zip(FIELDS,[str(k), s, 'allow', 'allow', candidate]))

class GateTest(unittest.TestCase):
    def test_demo_cli(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/'out.html'
            r = subprocess.run([sys.executable,'gate.py','synthetic.csv','budgets.json','--html',str(out),'--label','SYNTHETIC DEMO'],capture_output=True,text=True)
            self.assertEqual(r.returncode, 1, r.stderr)
            j = json.loads(r.stdout)
            self.assertEqual(j['status'], 'FAIL')
            self.assertAlmostEqual(j['baseline_accuracy'], .99)
            self.assertAlmostEqual(j['candidate_accuracy'], .998)
            self.assertIn('99.8%', out.read_text())
            self.assertIn('2/20', out.read_text())
    def test_small_clean_sample_reviews(self):
        self.assertEqual(evaluate([row(i) for i in range(20)],{'A':.05})['status'],'REVIEW')
    def test_large_clean_sample_passes(self):
        self.assertEqual(evaluate([row(i) for i in range(200)],{'A':.05})['status'],'PASS')
    def test_absent_required_slice_reviews(self):
        got = evaluate([row(i) for i in range(200)],{'A':.05,'B':.05})
        self.assertEqual(got['status'],'REVIEW')
        self.assertIsNone(got['slices'][1]['upper'])
    def test_unknown_slice_errors(self):
        with self.assertRaisesRegex(ValueError,'no budget'):
            evaluate([row(1,'unknown')],{'A':.05})
    def test_budget_duplicate_errors(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/'b.json'
            f.write_text('{"A":0.1,"A":0.2}')
            with self.assertRaisesRegex(ValueError,'duplicate'):
                read_budgets(f)
    def test_bad_budgets(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/'b.json'
            for s in ['[]','{}','{"a":true}','{"a":NaN}','{"a":1}']:
                with self.subTest(s=s):
                    f.write_text(s)
                    with self.assertRaises(ValueError):read_budgets(f)
    def test_bad_rows(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/'c.csv'
            head = ','.join(FIELDS)+'\n'
            valid = 'one,A,allow,allow,allow\n'
            for bad in [valid+valid,'one,A,allow,allow,?', 'one,A,allow,allow','one,A,allow,allow,allow,x','']:
                with self.subTest(bad=bad):
                    f.write_text(head+bad)
                    with self.assertRaises(ValueError):read_cases(f)
    def test_upper_boundary(self):
        self.assertAlmostEqual(upper_bound(20,20),1)
        self.assertGreater(upper_bound(0,20),.05)
        self.assertLess(upper_bound(0,200),.05)
    def test_report_cannot_overwrite_input(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/'input.csv'
            f.write_bytes(Path('synthetic.csv').read_bytes())
            old = f.read_bytes()
            r = subprocess.run([sys.executable,'gate.py',str(f),'budgets.json','--html',str(f)],capture_output=True,text=True)
            self.assertEqual(r.returncode,2)
            self.assertEqual(f.read_bytes(),old)
    def test_invalid_cli_exits_2(self):
        r = subprocess.run([sys.executable,'gate.py','missing.csv','budgets.json'],capture_output=True,text=True)
        self.assertEqual(r.returncode,2)
        self.assertIn('input/output error',r.stderr)

if __name__=='__main__':
    unittest.main()
