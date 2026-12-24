"""Run paired Bun measurements using the same binary in each environment."""
from pathlib import Path
import hashlib, os, re, shutil, subprocess, sys
from report import read

os.chdir(Path(__file__).resolve().parents[1])
base = Path('.run/jit')
for i in (1,2,3):
    for group in ('mac','docker60','docker10'):
        if sys.argv[1:] and group not in sys.argv[1:]:
            continue
        mac = group == 'mac'
        binary = Path('.run/mac/server-aot' if mac else '.run/linux/server-aot')
        digest = hashlib.sha256(binary.read_bytes()).hexdigest()
        order = ['bunjit','bunjitless']
        if (i==2) != (group=='docker60'):
            order.reverse()
        for stack in order:
            dest = base/group/stack
            dest.mkdir(parents=True, exist_ok=True)
            target = dest/(stack+str(i))
            if target.with_suffix('.flags').exists():
                assert digest in target.with_suffix('.flags').read_text()
                continue
            print(group, stack, i, flush=True)
            cmd = [sys.executable,'scripts/mac.py',stack] if mac else ['bash','scripts/docker.sh',stack,group[6:]]
            run = subprocess.check_output(cmd,env=dict(os.environ,ROUNDS='1',SMOKE='0'),text=True)
            source = Path(run.splitlines()[0])/(stack+'1')
            log = source.with_suffix('.log').read_text()
            flags = ['useJIT','useBaselineJIT','useDFGJIT','useFTLJIT','useRegExpJIT']
            evidence = ['sha256='+digest]
            for flag in flags:
                match = re.search(r'(?m)^\s*'+flag+r'=(true|false)', log)
                if not match or (match[1]=='true') != (stack=='bunjit'):
                    raise RuntimeError((flag,source))
                evidence.append(flag+'='+match[1])
            if not mac:
                text = source.with_suffix('.txt').read_text()
                assert 'VERIFIED' in text and re.findall(r'Cpus_allowed_list:\s*([^\n]+)',text)==['2-9','1']
            result = read(source.with_suffix('.txt'))
            for ext in ('.txt','.csv'):
                shutil.copyfile(source.with_suffix(ext),target.with_suffix(ext))
            target.with_suffix('.flags').write_text('\n'.join(evidence)+'\n')
            print([round(v,4) for v in result[:8]],flush=True)
from jit_data import export
if not sys.argv[1:]:
    export(base, Path('.run/bun-jit.csv'))
