"""Validate the JSC option extracts and summarize the paired run logs."""
import csv
import re
from statistics import median
from report import read

def jit_rows(root, group):
    digest = None
    series = {}
    for mode in ('bunjit','bunjitless'):
        rows = []
        for n in range(1,4):
            f = root/group/mode/f'{mode}{n}'
            flags = dict(line.split('=',1) for line in f.with_suffix('.flags').read_text().splitlines())
            if digest is None:
                digest = flags['sha256']
            if digest != flags.pop('sha256') or not re.fullmatch(r'[0-9a-f]{64}',digest):
                raise ValueError(f'Binary mismatch in {f}')
            for key in ['useJIT','useBaselineJIT','useDFGJIT','useFTLJIT','useRegExpJIT']:
                if flags[key] != ('true' if mode == 'bunjit' else 'false'):
                    raise ValueError(f'Unexpected {key} in {f}')
            txt = f.with_suffix('.txt').read_text()
            if group != 'mac' and ('VERIFIED' not in txt or re.findall(r'Cpus_allowed_list:\s*([^\n]+)',txt)!=['2-9','1']):
                raise ValueError(f'Invalid CPU affinity in {f}')
            durations = [float(v)/(1000 if unit=='ms' else 1) for v,unit in re.findall(r'Total:\s*([0-9.]+) (ms|sec)',txt)]
            if len(durations)!=2 or any(abs(a-b)>1 for a,b in zip(durations, [60 if group=='docker60' else 10,30])):
                raise ValueError(f'Unexpected durations in {f}')
            rows.append([round(x,4) for x in read(f.with_suffix('.txt'))])
        series[mode] = rows + [list(map(median,zip(*rows)))]
    return series

def export(root, dest):
    with dest.open('w',encoding='utf-8-sig') as fp:
        out=csv.writer(fp,lineterminator='\n')
        out.writerow('environment warmup_s runtime JIT round QPS CPU_pct avg_RSS_MiB peak_RSS_MiB avg_ms p50_ms p95_ms p99_ms p99.9_ms p99.99_ms max_ms HTTP_200 success_pct p90_ms min_ms'.split())
        for group in ['mac','docker60','docker10']:
            for mode,rows in jit_rows(root,group).items():
                for n,row in zip([1,2,3,'median'],rows):
                    out.writerow(['macOS' if group=='mac' else 'Docker',60 if group=='docker60' else 10,'Bun Compile + Bytecode','on' if mode=='bunjit' else 'off',n]+row)
if __name__=='__main__':
    from pathlib import Path
    export(Path('.run/jit'), Path('.run/bun-jit.csv'))
