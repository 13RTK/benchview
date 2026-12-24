# Benchview · HTTP 服务性能对比

[English](README.md) · **简体中文**

[打开交互图表](https://benchview-54jw.netlify.app/) · [逐轮数据](results/) · [Docker 运行脚本](scripts/docker.sh) · [本机运行脚本](scripts/mac.py)

同一个 `GET /`，包括 Bun 运行时 JIT 开关对照的六种运行方式。三个项目都返回 HTTP 200 和 12 字节的 `Hello World!`，不含换行、数据库、鉴权或外部网络请求。这里比较简单 HTTP 路径的吞吐、延迟和服务进程资源消耗。

| 项目 | 请求路径与运行方式 | macOS ARM64 | Docker 10 秒 | Docker 60 秒 |
| --- | --- | --- | --- | --- |
| [NestJS](nestjs/src) | 12.7.6 + Express 5.3.0，Controller 调用 Service | Node.js 26.12.1 | 同左 | 同左 |
| [NestJS](nestjs/src) | 同一份编译后的 JS，Bun Compile + Bytecode | Bun 1.5.0（本次对照） | Bun 1.5.0 | Bun 1.5.0 |
| [Spring Boot](springboot/src/main/java/com/example/springbootdemo) | 4.2.1 + MVC + Tomcat 11.0.30，控制器直接返回字符串 | Zulu 25.0.4.1 | Zulu 25.0.4.1 | Zulu 27.0.1.1 |
| [Spring Boot](springboot/pom.xml) | 同一控制器，GraalVM CE Native Image，Serial GC | 25.0.2 | 未测 | 25.0.2 |
| [Iris MVC](iris/main.go) | Go 1.26.5 + Iris 12.2.12，框架注入 GreetingService | darwin/arm64 | linux/arm64 | linux/arm64 |

**Bun Compile + Bytecode** 将 JavaScriptCore 字节码打包为独立可执行文件，默认仍保留运行时 JIT 编译。本机历史数据使用已有可执行文件，未核实其构建参数和内嵌版本。下文提供经验证的重建方式。本机及 Docker 的五组数据来自不同批次，不能把差距完全归因于语言或编译方式。

## Bun Compile + Bytecode · 运行时 JIT 开关对照

网页默认展示新对照组，选择「历史数据」可查看此前的记录。每个平台的开关两组使用同一份可执行文件。关闭 JavaScriptCore JIT 后，应用字节码由解释器执行，和 GraalVM Native Image 在构建期生成应用机器码的方式不同。

两组分别设置 `BUN_JSC_useJIT=true` 和 `BUN_JSC_useJIT=false`，并同时设置 `BUN_JSC_dumpOptions=2`。逐轮检查启动输出中的 `useJIT`、`useBaselineJIT`、`useDFGJIT`、`useFTLJIT` 和 `useRegExpJIT`。每轮选项摘录与可执行文件 SHA-256 见[原始记录](results/raw/)下的 `.flags` 文件。引擎参数在 Bun 1.5.0 上验证过，切换版本须重新核对。

每轮按本机、Docker 预热 60 秒、Docker 预热 10 秒的顺序测试。同环境下两组连续执行，第二轮反转开关顺序。Docker 60 秒组的第一和第三轮先关后开，其他环境先开后关。各组均为 100 并发，正式测 30 秒。原始 42 轮成绩保留，另附 [18 轮对照数据](results/bun-jit.csv)。

本次对照的 18 轮全部从头重跑。本机使用端口 18377（通过 `BENCH_PORT` 指定），Docker 使用隔离网络中的端口 3000。不同批次的后台负载可能变化，建议同时查看同轮对照和三轮中位数。

按下文准备工具链后，在仓库根目录执行。Linux 构建脚本也会准备其他运行时。

```sh
bash scripts/build-mac.sh nest
bash scripts/build-mac.sh java25
bash scripts/build-mac.sh java27
bash scripts/build-linux.sh
BENCH_PORT=18377 python3 scripts/jit-pairs.py
```

如只跑一个环境，在最后一条命令后追加 `mac`、`docker60` 或 `docker10`。脚本复用 `.run/jit/` 已完成的测量，重新测试前请移走该目录。全量执行会生成 `.run/bun-jit.csv`。单独复测也可以给 `scripts/mac.py` 和 `scripts/docker.sh` 传入 `bunjit` 或 `bunjitless`。为保持命令兼容，沿用可执行文件名 `server-aot`。

## 核对已发布数据

只需 Python 3.10+。从仓库根目录运行以下命令，会从 [原始记录](results/raw) 重新计算 60 轮数据，校验汇总 CSV 并生成可离线打开的单文件网页。已提交的 [public/index.html](public/index.html) 可直接打开。

```sh
git clone https://github.com/13RTK/benchview.git
cd benchview
python3 scripts/site.py
python3 -m http.server 8080 --bind 127.0.0.1 --directory public
```

访问 http://127.0.0.1:8080/ 。如需自行发布，只上传 public 目录。新的测量输出保存在被 Git 忽略的 .run 目录，不会覆盖历史数据。

## 测试流程与统计方法

1. 使用同一台 Apple Silicon Mac，每次启动一个全新进程，不使用 PM2、反向代理或多副本。验证监听进程、状态码及响应体。响应头可能因框架不同而异。
2. 使用 oha 1.15.0，HTTP/1.1 明文回环，100 并发，连接复用。先预热，再让同一服务进程接受 30 秒正式压测。每个组合执行三轮，预热不进入统计。保留 `-w` 以等待在途请求结束。
3. 本机单实例不限核，预热 10 秒。Docker Desktop 使用 Debian bookworm-slim ARM64，虚拟机 10 个逻辑 CPU。服务绑定 CPU 1，压测容器与采样程序绑定 CPU 2–9，共享服务的网络和 PID 命名空间。核对所有服务线程允许的 CPU 列表。未单独设置内存上限。绑定虚拟 CPU 不保证独占物理核心。
4. Node、Bun、JVM 的本机和 Docker 60 秒组按 Node/Bun/Java、Bun/Java/Node、Java/Node/Bun 轮换。Docker 10 秒组按 Node/Bun/Java 重复三轮。Native、Iris 分批追加。复测脚本为单项入口，需要按这个顺序时用下方轮换示例。
5. 约每 250 ms 采样一次。macOS 用 ps 的进程 CPU 累计时间及 RSS，Linux 用 /proc/1/stat 的 utime + stime、/proc/uptime 和 /proc/1/status 的 VmRSS，实测 CLK_TCK=100。CPU% = 进程 CPU 时间增量 ÷ 实际采样时长 × 100。100% 对应一个逻辑核心。RSS 是包含共享驻留页的进程内存，单位为 MiB。平均 RSS 取正式采样点算术平均，峰值为最高采样值，可能漏掉瞬时峰值。
6. 每轮 QPS 和延迟分位数取自 oha。P99 表示约 99% 的响应耗时不超过该值。网页逐列取三轮中位数，包括各轮的峰值 RSS，不合并请求重新计算分位数。原始输出与汇总分别见 [本机](results/mac-all.csv)、[Docker 10 秒](results/single-core.csv)、[Docker 60 秒](results/four-single-core.csv)、[Go 三组](results/go-iris.csv)。缺测不补零。

## 本机构建与运行

以下命令使用 macOS ARM64、Bash、Python 3、curl、lsof、ps 和 oha 1.15.0。准备 Node.js 26.12.1、Bun 1.5.0、Go 1.26.5、Zulu JDK 25 和 27。Native 额外需要 Xcode Command Line Tools 与 GraalVM CE 25.0.2。将 GRAALVM_HOME 指向解压后的 Contents/Home。仓库带 Maven Wrapper 3.10.2，pom 保留 Java 27，由命令覆盖编译目标。若有多个 JDK 25，先检查 /usr/libexec/java_home -v 25 选中的是 Zulu。

```sh
# 按需构建，均在仓库根目录执行
bash scripts/build-mac.sh nest     # bun install --frozen-lockfile、nest build、Bun Compile
bash scripts/build-mac.sh java25
bash scripts/build-mac.sh java27   # Docker 60 秒 JVM 组
bash scripts/build-mac.sh iris
export GRAALVM_HOME="/path/to/graalvm/Contents/Home"
bash scripts/build-mac.sh native
```

[完整构建命令](scripts/build-mac.sh) 中的 native 调用 Maven 的 -Pnative native:compile。每次 Spring 构建均先 clean 并将结果保存到 .run/mac。以下命令每次选一条，在另一终端进行手动压测。NestJS 的默认监听地址可能对局域网开放，请在受信任环境运行。

```sh
PORT=3000 node nestjs/dist/main.js
PORT=3000 .run/mac/server-aot
"$(/usr/libexec/java_home -v 25)/bin/java" -jar .run/mac/app25.jar --server.port=3000 --server.address=127.0.0.1
.run/mac/springboot-demo --server.port=3000 --server.address=127.0.0.1
.run/mac/iris-go
```

```sh
curl -i --noproxy '*' http://127.0.0.1:3000/
oha -z 10s -c 100 -w --no-tui http://127.0.0.1:3000/
oha -z 30s -c 100 -w --no-tui http://127.0.0.1:3000/
```

停止手动服务后可改用自动脚本。每组自动启动和停止服务，独立写入原始记录、采样与 summary.csv。只检查能否启动时在命令前加 SMOKE=1，预热及测量各 1 秒，不作为正式成绩。

```sh
for stack in node bun java native iris; do python3 scripts/mac.py "$stack" || break; done
```

## Docker 单核运行

先完成本机 nest、java25、java27 的构建。需要 Docker Desktop、tar、unzip、shasum 和 Go。默认复现 Apple Silicon 的 10 vCPU 环境。脚本从官方分发地址取得 Linux ARM64 依赖并核对 SHA-256，使用同一锁文件的 NestJS JS、两份 JAR、Linux 版 Bun、Go 交叉编译和独立的 GraalVM 构建容器。首次运行需要网络。若只测一种服务，可直接查看 [Linux 构建脚本](scripts/build-linux.sh) 中对应步骤。

```sh
bash scripts/build-linux.sh
# 每个命令三轮，第二个参数是预热秒数
for stack in node bun java native iris; do bash scripts/docker.sh "$stack" 60 || break; done
for stack in node bun java iris; do bash scripts/docker.sh "$stack" 10 || break; done
```

[容器启动脚本](scripts/docker.sh) 接受的实际服务命令如下，工作目录为 /app。

| 选项 | 容器内启动命令 |
|---|---|
| node | `./node dist/main.js` |
| bun | `./server-aot` |
| java 10 | `./jre/bin/java -jar app25.jar --server.port=3000` |
| java 60 | `./jre27/bin/java -jar app27.jar --server.port=3000` |
| native | `./native-bin/springboot-demo --server.port=3000` |
| iris | `./iris-go` |

手动复现一轮 Node.js。替换最后的服务命令可以切换技术栈。两个容器通过回环地址通信，无需向主机发布端口。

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

[采样脚本](scripts/load.sh) 输出的 Linux CSV 依次为 uptime 秒、累计 CPU ticks、RSS KiB。本机 CSV 依次为相对秒数、CPU 秒增量、RSS MiB。可对同一技术栈的独立输出目录执行 `python3 scripts/report.py 目录`。短测、不同环境和不同技术栈不要放在同一目录汇总。

## 轮换复测

每次只测一轮，通过循环重建三轮顺序。每次命令都会打印本轮独立目录。Docker 10 秒组可把每行顺序固定为 node bun java 并将 60 改成 10。Native 和 Iris 另行执行三轮。

```bash
for stack in node bun java bun java node java node bun; do
  ROUNDS=1 python3 scripts/mac.py "$stack" || break
done
for stack in node bun java bun java node java node bun; do
  ROUNDS=1 bash scripts/docker.sh "$stack" 60 || break
done
```

## 解读限制

各组使用相同响应体，但实际执行路径、运行时和垃圾回收器不同。Iris 和 NestJS 都注入服务，Spring MVC 直接返回字符串。macOS 共享整机资源。单核结果同时受到虚拟化和系统调度影响。后台工作负载与温度未完全控制。Docker 两个预热组还改变了 JVM 版本，不能据此单独归因于预热或版本升级。结果仅适用于这个端点。
