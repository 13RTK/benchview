#!/usr/bin/env bash
# Prepare Linux ARM64 artifacts on the benchmark's Apple Silicon host.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
out=$root/.run/linux
cache=$root/.run/cache
mkdir -p "$out" "$cache"
fetch(){
  if [[ ! -s "$cache/$1" ]]; then
    curl -fL --retry 2 "$2" -o "$cache/$1.part"
    mv "$cache/$1.part" "$cache/$1"
  fi
}
fetch oha https://github.com/hatoo/oha/releases/download/v1.15.0/oha-linux-arm64
fetch node.tar.xz https://nodejs.org/dist/v26.12.1/node-v26.12.1-linux-arm64.tar.xz
fetch atomic.deb https://deb.debian.org/debian/pool/main/g/gcc-12/libatomic1_12.2.0-14+deb12u1_arm64.deb
fetch bun.zip https://github.com/oven-sh/bun/releases/download/bun-v1.5.0/bun-linux-aarch64.zip
fetch jre.tgz https://cdn.azul.com/zulu/bin/zulu25.36.205-ca-jre25.0.4.1-linux_aarch64.tar.gz
fetch jre27.tgz https://cdn.azul.com/zulu/bin/zulu27.30.201-ca-jre27.0.1.1-linux_aarch64.tar.gz
(cd "$cache" && shasum -a 256 -c "$root/scripts/linux.sha256")
cp "$cache"/{oha,atomic.deb} "$out/"
cp scripts/load.sh "$out/"
cp .run/mac/app{25,27}.jar "$out/"
cp -R nestjs/{node_modules,dist,package.json} "$out/"
(cd iris && GOOS=linux GOARCH=arm64 go build -o "$out/iris-go" .)
cd "$out"
mkdir -p jre jre27 native-bin
tar -xf "$cache/node.tar.xz" --strip-components 2 node-v26.12.1-linux-arm64/bin/node
tar -xzf "$cache/jre.tgz" -C jre --strip-components 1
tar -xzf "$cache/jre27.tgz" -C jre27 --strip-components 1
unzip -oj "$cache/bun.zip"
chmod +x bun oha
docker run --rm -v "$out:/app" -w /app debian:bookworm-slim dpkg-deb -x atomic.deb lib
docker run --rm -v "$out:/app" -w /app debian:bookworm-slim \
  ./bun build dist/main.js --compile --bytecode --format=esm \
  --external '@nestjs/microservices*' --external '@nestjs/websockets*' \
  --external 'class-transformer*' --external class-validator --outfile server-aot
# Build the native executable in a separate tree to avoid sharing macOS class files.
cd "$root"
mkdir -p .run/native .run/maven
cp -R springboot/{.mvn,mvnw,pom.xml,src} .run/native/
docker run --rm -v "$root/.run/native:/build" -v "$root/.run/maven:/root/.m2" -w /build \
  --entrypoint /bin/bash ghcr.io/graalvm/native-image-community@sha256:0d936f32bb8acb5bc60c41b33e05f064d7a6aaf36b726538296c54949bd4a3c0 \
  -c './mvnw -B -ntp -Djava.version=25 clean -Pnative native:compile'
cp .run/native/target/{springboot-demo,*.so} "$out/native-bin/"
