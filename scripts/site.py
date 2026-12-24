"""Check all measurements and regenerate a self-contained HTML file."""
from pathlib import Path
import csv
import json
from statistics import median
from report import read
from jit_data import jit_rows

root = Path(__file__).resolve().parents[1]
results = root/'results'
def rows(filename):
    with (results/filename).open(encoding='utf-8-sig') as fp:
        return list(csv.reader(fp))[1:]

data = []
for env, filename, label in [('docker60','four-single-core.csv','Docker 60s'),
                             ('mac','mac-all.csv','macOS 10s'),
                             ('docker10','single-core.csv','Docker 10s')]:
    group = {}
    for j, row in enumerate(rows(filename)):
        key = [2,0,1,3][j//4]
        group.setdefault(key,[]).append(list(map(float,row[2:])) + ([] if env=='mac' else [None,None]))
    group[4] = [list(map(float,r[3:])) for r in rows('go-iris.csv') if r[0]==label]
    for k, stack in enumerate(['bun','java','node','native','iris']):
        if stack == 'native' and env=='docker10':
            continue
        measured = [read(results/'raw'/env/stack/f'{stack}{i}.txt') for i in (1,2,3)]
        measured.append(list(map(median,zip(*measured))))
        assert len(group[k])==4
        for actual, expected in zip(measured,group[k]):
            assert len(expected)==15
            for i, (x,y) in enumerate(zip(actual,expected)):
                if y is not None and abs(x-y) > 0.000051:
                    raise ValueError((env, stack, i, x, y))
    paired = jit_rows(results/'raw',env)
    for key, mode in [(5,'bunjit'), (6,'bunjitless')]:
        group[key] = paired[mode]
        expected = [list(map(float,r[5:])) for r in rows('bun-jit.csv')
                    if r[0]==('macOS' if env=='mac' else 'Docker')
                    and r[1]==('60' if env=='docker60' else '10')
                    and r[3]==('on' if key==5 else 'off')]
        if expected != group[key]:
            raise ValueError((env, mode, 'summary mismatch'))
    data.append(group)

template = (root/'site/template.html').read_text()
out = root/'public/index.html'
out.parent.mkdir(exist_ok=True)
out.write_text(template.replace('__DATA__',json.dumps(data)))
print('Verified 60 runs and generated public/index.html')
