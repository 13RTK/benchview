#!/usr/bin/env bash
set -eu
url=http://127.0.0.1:3000/
grep Cpus_allowed_list /proc/self/status
grep -E 'Name:|Cpus_allowed_list' /proc/1/status
for n in {1..100}; do
 if (echo >/dev/tcp/127.0.0.1/3000) 2>/dev/null; then break;fi
 sleep .1
done
exec 4<>/dev/tcp/127.0.0.1/3000
printf 'GET / HTTP/1.1\r\nHost: 127.0.0.1:3000\r\nConnection: close\r\n\r\n' >&4
body=$(cat <&4)
[[ "$body" = "HTTP/1.1 200"* && "${body: -12}" = 'Hello World!' ]]
echo WARM
./oha -z "${1:-60}s" -c 100 -w --no-tui "$url"
echo TEST
sample(){
 read -ra st </proc/1/stat
 read -r t _ </proc/uptime
 rss=$(awk '/^VmRSS:/{print $2}' /proc/1/status)
 echo "$t,$((st[13]+st[14])),$rss" >&2
}
check(){ awk '/^Cpus_allowed_list:/ && $2!="1"{exit 1}' /proc/1/task/*/status; }
check
sample
./oha -z "${2:-30}s" -c 100 -w --no-tui "$url" &
p=$!
while kill -0 "$p" 2>/dev/null; do sleep .25; sample; done
wait "$p"
check
echo VERIFIED
