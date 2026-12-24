#!/usr/bin/env python3
"""Run a fresh server per round on macOS."""
import csv
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

root = Path(__file__).resolve().parents[1]
os.chdir(root)
stack = sys.argv[1]
build = root / '.run/mac'
command = {
    'node': ['node', 'nestjs/dist/main.js'],
    'bun': [build / 'server-aot'],
    'bunjit': [build / 'server-aot'],
    'bunjitless': [build / 'server-aot'],
    'native': [build / 'springboot-demo', '--server.port=3000', '--server.address=127.0.0.1'],
    'iris': [build / 'iris-go']
}
if stack == 'node':
    command['node'][0] = sp.check_output(['node', '-p', 'process.execPath'], text=True).strip()
if stack == 'java':
    home = sp.check_output(['/usr/libexec/java_home', '-v', '25'], text=True).strip()
    command['java'] = [home+'/bin/java', '-jar', build/'app25.jar',
                       '--server.port=3000', '--server.address=127.0.0.1']
folder = Path(tempfile.mkdtemp(prefix='mac-'+stack+'-', dir=root/'.run'))
print(folder, flush=True)
port = str(int(os.environ.get('BENCH_PORT', '3000'))) if stack in ('bunjit','bunjitless') else '3000'
url = f'http://127.0.0.1:{port}/'
smoke = os.getenv('SMOKE') == '1'


def listeners():
    return sp.run(['lsof', '-nP', f'-iTCP:{port}', '-sTCP:LISTEN', '-t'],
                  capture_output=True, text=True).stdout.strip()


def sample(pid):
    cpu, rss = sp.check_output(['ps', '-p', str(pid), '-o', 'time=,rss='], text=True).split()
    seconds = sum(float(x)*60**j for j,x in enumerate(reversed(cpu.split(':'))))
    return time.monotonic(), seconds, int(rss)/1024


env = dict(os.environ, PORT=port)
if stack in ('bunjit', 'bunjitless'):
    env.update(BUN_JSC_useJIT='true' if stack == 'bunjit' else 'false', BUN_JSC_dumpOptions='2')
rounds = 1 if smoke else int(os.getenv('ROUNDS', '3'))
for i in range(1, rounds+1):
    prefix = folder / (stack+str(i))
    if listeners():
        raise RuntimeError(f'Port {port} is in use')
    with prefix.with_suffix('.log').open('w') as log:
        p = sp.Popen(command[stack], stdout=log, stderr=sp.STDOUT, env=env)
        try:
            for _ in range(120):
                if p.poll() is not None:
                    raise RuntimeError('Server exited, check the log')
                if listeners() == str(p.pid):
                    break
                time.sleep(.1)
            else:
                raise TimeoutError('No listener')
            if sp.check_output(['curl','-fsS','--noproxy','*',url]) != b'Hello World!':
                raise ValueError('Unexpected response')
            def oha(seconds):
                return ['oha','-z',str(1 if smoke else seconds)+'s','-c','100','-w','--no-tui',url]
            with prefix.with_suffix('.txt').open('w') as stream:
                sp.run(oha(10),stdout=stream,check=True)
                print('TEST',file=stream,flush=True)
                a = [sample(p.pid)]
                with sp.Popen(oha(30),stdout=stream) as load:
                    while load.poll() is None:
                        try:
                            load.wait(timeout=.25)
                        except sp.TimeoutExpired:
                            pass
                        a.append(sample(p.pid))
                    if load.returncode:
                        raise RuntimeError('oha failed')
            with prefix.with_suffix('.csv').open('w') as stream:
                w = csv.writer(stream)
                w.writerow(['seconds','cpu_seconds','rss_MiB'])
                for t,c,m in a:
                    w.writerow([t-a[0][0],c-a[0][1],m])
        finally:
            p.terminate()
            p.wait(timeout=10)
sp.run([sys.executable, 'scripts/report.py', folder], check=True)
