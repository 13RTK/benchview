#!/usr/bin/env python3
"""Summarize a run directory. Linux has CLK_TCK=100, macOS stores seconds."""
import csv
from pathlib import Path
import re
from statistics import mean, median
import sys


def read(path):
    report = path.read_text().split('TEST\n')[-1]
    def value(key, duration=False):
        m = re.search(r'(?m)^ +'+re.escape(key)+r'\s+([0-9.]+)(.*)$', report)
        x = float(m[1])
        return x*{'sec':1000, 'ms':1, 'us':.001, 'µs':.001}[m[2].strip()] if duration else x
    if value('Success rate:') != 100 or value('Size/request:') != 12 or report.count('responses') != 1 or 'Error distribution' in report:
        raise ValueError(f'Check response errors in {path}')
    with path.with_suffix('.csv').open() as stream:
        rows = list(csv.reader(stream))
    mac = rows[0][0] == 'seconds'
    samples = [list(map(float,r)) for r in rows[int(mac):]]
    start, cpu, _ = samples[0]
    duration = value('Total:', True)/1000
    samples = [r for r in samples if r[0]-start <= duration]
    end, last, _ = samples[-1]
    if not 0 < end-start >= duration-.55:
        raise ValueError(f'Incomplete samples for {path}')
    rss = [r[2]/(1 if mac else 1024) for r in samples]
    used = (last-cpu)/(end-start)*(100 if mac else 1)
    return [value('Requests/sec:'),used,mean(rss),max(rss)] + [
        value(k,True) for k in ['Average:','50.00% in','95.00% in','99.00% in','99.90% in','99.99% in','Slowest:']
    ] + [value('[200]'),value('Success rate:'),value('90.00% in',True),value('Fastest:',True)]


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    files = sorted(folder.glob('*[0-9].txt'))
    if not files:
        raise SystemExit('Missing oha output')
    rows = [read(p) for p in files]
    with (folder/'summary.csv').open('w') as stream:
        writer = csv.writer(stream)
        writer.writerow('run qps cpu_pct rss_mean_MiB rss_peak_MiB avg_ms p50_ms p95_ms p99_ms p999_ms p9999_ms max_ms http200 success_pct p90_ms min_ms'.split())
        for key, row in list(zip([p.stem for p in files],rows))+[('median',map(median,zip(*rows)))]:
            row = [round(x,4) for x in row]
            writer.writerow([key]+row)
            print(key, row[:5])
