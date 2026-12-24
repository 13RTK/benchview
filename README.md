# Benchview · HTTP server benchmarks

**English** · [简体中文](README.zh-CN.md)

[Interactive dashboard](https://benchview-54jw.netlify.app/) · [Results](results/) · [Docker runner](scripts/docker.sh) · [macOS runner](scripts/mac.py)

Benchview compares throughput, latency, CPU usage, and resident memory across three HTTP services, including paired Bun runs with runtime JIT enabled and disabled. Each handles `GET /` with HTTP 200 and the same 12-byte body, `Hello World!`, with no trailing newline. The endpoint performs no authentication, database queries, or outbound network calls.

## Stacks and versions

The times in the column headers are warm-up durations. Each measured run lasts 30 seconds.

| Project | Request path and runtime | macOS ARM64 · 10 s | Docker · 10 s | Docker · 60 s |
| --- | --- | --- | --- | --- |
| [NestJS](nestjs/src) | NestJS 12.7.6 with Express 5.3.0, controller calls a service | Node.js 26.12.1 | Node.js 26.12.1 | Node.js 26.12.1 |
| [NestJS](nestjs/src) | Same compiled JS, Bun Compile + Bytecode | Bun 1.5.0 (paired runs) | Bun 1.5.0 | Bun 1.5.0 |
| [Spring Boot](springboot/src/main/java/com/example/springbootdemo) | Spring Boot 4.2.1, Spring MVC, Tomcat 11.0.30, controller returns a string directly | Zulu 25.0.4.1 | Zulu 25.0.4.1 | Zulu 27.0.1.1 |
| [Spring Boot](springboot/pom.xml) | Same controller, GraalVM CE Native Image with Serial GC | 25.0.2 | Untested | 25.0.2 |
| [Iris MVC](iris/main.go) | Go 1.26.5 with Iris 12.2.12, framework injects `GreetingService` | darwin/arm64 | linux/arm64 | linux/arm64 |

**Bun Compile + Bytecode** packages JavaScriptCore bytecode in a standalone executable. Runtime JIT compilation remains enabled by default. The original macOS runs used an existing executable whose build flags and embedded Bun version were unverified. The build instructions below provide a tested way to rebuild it.

## Bun Compile + Bytecode · JIT on and off

The dashboard opens on the new paired measurements. Select **历史数据** to see the original results. Both modes use the same executable on each platform. Disabling JavaScriptCore’s JIT leaves the JavaScript bytecode running in the interpreter. This does not turn the application into a native machine-code build like GraalVM Native Image.

The runner sets `BUN_JSC_useJIT=true` or `false`. It also sets `BUN_JSC_dumpOptions=2` in both modes and checks the startup values of `useJIT`, `useBaselineJIT`, `useDFGJIT`, `useFTLJIT` and `useRegExpJIT`. The [raw results](results/raw/) include the selected options and executable SHA-256 for each trial in the `.flags` files. These engine options were verified with Bun 1.5.0. Recheck them on other versions.

Each of three passes covers macOS, Docker with a 60-second warm-up, and Docker with a 10-second warm-up, in that order. Both modes run back to back in each environment. The order reverses on pass two. The Docker 60-second group starts with JIT disabled on passes one and three. Each timed run lasts 30 seconds with 100 connections. The previous 42 runs are unchanged. The 18 additional trials are in [bun-jit.csv](results/bun-jit.csv).

All 18 paired trials were rerun from scratch. The macOS pairs used port 18377 (set via `BENCH_PORT`). Docker used port 3000 inside the isolated network namespace. Host load may vary between batches. Compare modes within pairs as well as across medians.

After installing the prerequisites below, run the following from the repository root. The Linux build script also prepares the other runtimes.

```sh
bash scripts/build-mac.sh nest
bash scripts/build-mac.sh java25
bash scripts/build-mac.sh java27
bash scripts/build-linux.sh
BENCH_PORT=18377 python3 scripts/jit-pairs.py
```

To run only one environment, append `mac`, `docker60`, or `docker10` to the last command. The script resumes completed trials in `.run/jit/`. Move that directory aside for a fresh series. A full run writes `.run/bun-jit.csv`. The runner names `bunjit` and `bunjitless` also work individually in `scripts/mac.py` and `scripts/docker.sh`. The executable filename `server-aot` is retained for compatibility.

## Verify the published results

Python 3.10+ is the only requirement for this step. The verification script recalculates all 60 runs from the [raw measurements](results/raw), checks the summary CSVs, and builds a standalone HTML dashboard. You can also open the checked-in [public/index.html](public/index.html) offline.

```sh
git clone https://github.com/13RTK/benchview.git
cd benchview
python3 scripts/site.py
python3 -m http.server 8080 --bind 127.0.0.1 --directory public
```

Open <http://127.0.0.1:8080/>. To host the dashboard yourself, publish only the `public/` directory. New benchmark runs write to the Git-ignored `.run/` directory and leave the published measurements intact.

## Methodology

1. **Start a fresh process.** All runs used the same Apple Silicon Mac and one server process at a time, without PM2, reverse proxies, or replicas. The runners check the listener, HTTP status, and response body. Response headers can vary by framework.
2. **Warm up and measure.** oha 1.15.0 sends plain HTTP/1.1 requests over loopback using 100 concurrent connections with connection reuse. Each server stays running between warm-up and the 30-second measurement. The `-w` flag lets in-flight requests finish. Each configuration has three measured runs. Warm-up requests are excluded.
3. **Control CPU placement.** macOS runs have no CPU affinity restriction. Docker Desktop runs use Debian Bookworm Slim ARM64 in a VM with 10 logical CPUs. The server runs on CPU 1. The load generator and sampler use CPUs 2–9 and share the server's network and PID namespaces. The runner checks the allowed CPU list for every server thread. No extra container memory limit is set. Pinning a virtual CPU does not reserve a physical core.
4. **Rotate the order.** The macOS and Docker 60-second groups ran Node/Bun/Java, then Bun/Java/Node, then Java/Node/Bun. The Docker 10-second group repeated Node/Bun/Java three times. Native Image and Iris were measured in separate batches. See [Rotate the run order](#rotate-the-run-order) to reproduce the sequence.
5. **Sample resources.** Every 250 ms or so, the macOS runner reads cumulative process CPU time and RSS from `ps`. Linux uses `utime + stime` from `/proc/1/stat`, elapsed time from `/proc/uptime`, and `VmRSS` from `/proc/1/status`. The measured Linux clock rate was 100 ticks per second. CPU usage equals the change in process CPU time divided by elapsed wall time, multiplied by 100. One fully used logical CPU counts as 100%. Resident set size (RSS) includes shared resident pages and is reported in MiB. Mean RSS is the arithmetic mean of the samples. The sampled peak can miss brief spikes.
6. **Summarize each metric.** oha reports requests per second (QPS) and latency percentiles for each run. P99 is the latency at or below which approximately 99% of requests complete. The dashboard takes the median of the three run values independently for each metric, including peak RSS. It does not pool requests across runs. Missing measurements stay blank.

Download the summaries for [macOS](results/mac-all.csv), [Docker with 10 s warm-up](results/single-core.csv), [Docker with 60 s warm-up](results/four-single-core.csv), or [Go across all three environments](results/go-iris.csv).

## Build and run on macOS

Run commands from the repository root. The scripts target Apple Silicon and use Bash, Python 3, curl, lsof, ps, and oha 1.15.0. Install the tools needed for your chosen stack from the version table above. Native Image also requires Xcode Command Line Tools and GraalVM CE 25.0.2. Set `GRAALVM_HOME` to the extracted JDK's `Contents/Home` directory.

The repository includes Maven Wrapper 3.10.2. The POM targets Java 27 by default. The build script overrides the target for Java 25. If you have multiple JDK 25 installations, check that `/usr/libexec/java_home -v 25` selects Zulu for the JVM run.

```sh
# Build only the targets you need from the repository root
bash scripts/build-mac.sh nest     # bun install --frozen-lockfile, nest build, Bun Compile
bash scripts/build-mac.sh java25
bash scripts/build-mac.sh java27   # JVM for the Docker 60-second group
bash scripts/build-mac.sh iris
export GRAALVM_HOME="/path/to/graalvm/Contents/Home"
bash scripts/build-mac.sh native
```

The [build script](scripts/build-mac.sh) invokes Maven with `-Pnative native:compile` for Native Image. Each Spring build runs `clean` first and saves its output under `.run/mac/`.

For a manual run, choose **one** server command below. NestJS may listen on your LAN by default, so use a trusted network.

```sh
PORT=3000 node nestjs/dist/main.js
PORT=3000 .run/mac/server-aot
"$(/usr/libexec/java_home -v 25)/bin/java" -jar .run/mac/app25.jar --server.port=3000 --server.address=127.0.0.1
.run/mac/springboot-demo --server.port=3000 --server.address=127.0.0.1
.run/mac/iris-go
```

In a second terminal, check the response, warm up the server, and run the benchmark.

```sh
curl -i --noproxy '*' http://127.0.0.1:3000/
oha -z 10s -c 100 -w --no-tui http://127.0.0.1:3000/
oha -z 30s -c 100 -w --no-tui http://127.0.0.1:3000/
```

For automated runs, stop any manually started server first. The runner starts and stops each service and writes the raw output, resource samples, and `summary.csv` to a separate directory. To check startup only, prefix a runner command with `SMOKE=1`. This shortens warm-up and measurement to one second each. Exclude smoke tests from benchmark results.

```sh
for stack in node bun java native iris; do python3 scripts/mac.py "$stack" || break; done
```

## Run on a single Docker CPU

First complete the `nest`, `java25`, and `java27` macOS builds. The Linux build requires Docker Desktop, tar, unzip, shasum, Go, and network access on the first run. Configure Docker Desktop with 10 virtual CPUs to match the original setup.

The [Linux build script](scripts/build-linux.sh) downloads Linux ARM64 dependencies from their official distribution sites and verifies SHA-256 checksums. It reuses the NestJS build and both JARs, packages the JS with Linux Bun, cross-compiles Go, and builds Native Image in a separate GraalVM container.

```sh
bash scripts/build-linux.sh
# Three runs per stack. The second argument sets warm-up time in seconds.
for stack in node bun java native iris; do bash scripts/docker.sh "$stack" 60 || break; done
for stack in node bun java iris; do bash scripts/docker.sh "$stack" 10 || break; done
```

The [Docker runner](scripts/docker.sh) starts the following commands inside the container with `/app` as its working directory.

| Runner arguments | Server command |
| --- | --- |
| node | `./node dist/main.js` |
| bun | `./server-aot` |
| java 10 | `./jre/bin/java -jar app25.jar --server.port=3000` |
| java 60 | `./jre27/bin/java -jar app27.jar --server.port=3000` |
| native | `./native-bin/springboot-demo --server.port=3000` |
| iris | `./iris-go` |

To run one Node.js trial manually, use the commands below. Substitute a server command from the table to switch stacks. Both containers communicate over loopback without publishing a host port.

```bash
app="$PWD/.run/linux"
image=debian:bookworm-slim
id=$(docker run -d --network none --cpuset-cpus=1 -v "$app:/app:ro" -w /app \
  -e LD_LIBRARY_PATH=/app/lib/usr/lib/aarch64-linux-gnu "$image" ./node dist/main.js)
docker run --rm --network "container:$id" --pid "container:$id" --cpuset-cpus=2-9 \
  -v "$app:/app:ro" -w /app "$image" bash -c "$(cat scripts/load.sh)" load.sh 60 30 \
  > .run/node1.txt 2> .run/node1.csv
docker stop -t 3 "$id"
docker rm "$id"
```

The [Linux sampler](scripts/load.sh) records uptime in seconds, cumulative CPU ticks, and RSS in KiB. The macOS CSV records elapsed seconds, cumulative process CPU seconds since the first sample, and RSS in MiB. Run `python3 scripts/report.py <directory>` on one stack's output directory. Keep smoke tests, environments, and stacks in separate directories.

## Rotate the run order

The following loops run one trial per invocation and print each trial's output directory. To reproduce the Docker 10-second group, use `node bun java node bun java node bun java` and change the warm-up argument from 60 to 10. Run Native Image and Iris separately for three trials each where applicable.

```bash
for stack in node bun java bun java node java node bun; do
  ROUNDS=1 python3 scripts/mac.py "$stack" || break
done
for stack in node bun java bun java node java node bun; do
  ROUNDS=1 bash scripts/docker.sh "$stack" 60 || break
done
```

## Limitations

The services return identical bodies, but their request paths, runtimes, and garbage collectors differ. Iris and NestJS inject a service, while the Spring MVC controller returns the response directly. Local runs share the machine with the load generator. Docker results also reflect virtualization and scheduling. Background load and temperature were not fully controlled. The two Docker warm-up groups use different JVM versions, so the comparison cannot isolate the effect of warm-up duration or a JDK upgrade. These measurements describe this endpoint only.
