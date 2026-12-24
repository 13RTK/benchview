#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
app="$PWD/.run/linux"
img=debian:bookworm-slim
stack=${1:?node|bun|bunjit|bunjitless|java|native|iris}
warm=${2:-60}
case "$warm" in 10|60) ;; *) exit 2;; esac
runtime=(-e LD_LIBRARY_PATH=/app/lib/usr/lib/aarch64-linux-gnu)
case "$stack" in
  bunjit|bunjitless)
    enabled=true
    if [[ "$stack" == bunjitless ]]; then enabled=false; fi
    runtime+=(-e "BUN_JSC_useJIT=$enabled" -e BUN_JSC_dumpOptions=2)
    set -- ./server-aot ;;
  node) set -- ./node dist/main.js ;;
  bun) set -- ./server-aot ;;
  java) if [[ $warm == 60 ]]; then
          set -- ./jre27/bin/java -jar app27.jar --server.port=3000
        else
          set -- ./jre/bin/java -jar app25.jar --server.port=3000
        fi ;;
  native) set -- ./native-bin/springboot-demo --server.port=3000 ;;
  iris) set -- ./iris-go ;;
  *) echo "Unknown stack: $stack" >&2; exit 2 ;;
esac
rounds=${ROUNDS:-3}
duration=30
if [[ ${SMOKE:-0} == 1 ]]; then rounds=1; warm=1; duration=1; fi
out=$(mktemp -d "$PWD/.run/docker-$warm-$stack.XXXXXX")
echo "$out"
cleanup(){
  docker logs "$id" >"$prefix.log" 2>&1 || true
  docker rm -f "$id" >/dev/null || true
}
for ((i=1;i<=rounds;i++)); do
  prefix="$out/$stack$i"
  id=$(docker run -d --network none --cpuset-cpus=1 -v "$app:/app:ro" -w /app \
    "${runtime[@]}" "$img" "$@")
  trap cleanup EXIT
  docker run --rm --network "container:$id" --pid "container:$id" --cpuset-cpus=2-9 \
    -v "$app:/app:ro" -w /app "$img" bash -c "$(cat scripts/load.sh)" load.sh "$warm" "$duration" \
    >"$prefix.txt" 2>"$prefix.csv"
  grep -E 'Success rate|Requests/sec|99.00%|VERIFIED' "$prefix.txt"
  docker stop -t 3 "$id" >/dev/null
  cleanup
  trap - EXIT
done
python3 scripts/report.py "$out"
