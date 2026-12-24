#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out="$PWD/.run/mac"
mkdir -p "$out"
case "${1:-all}" in
  nest)
    cd nestjs
    bun install --frozen-lockfile
    bun run build
    bun build dist/main.js --compile --format=esm --bytecode \
      --external '@nestjs/microservices*' --external '@nestjs/websockets*' \
      --external 'class-transformer*' --external class-validator --outfile "$out/server-aot"
    ;;
  java25|java27)
    version=${1#java}
    export JAVA_HOME="$(/usr/libexec/java_home -v "$version")"
    cd springboot
    ./mvnw -B -ntp "-Djava.version=$version" clean package
    cp target/springboot-demo-0.0.1-SNAPSHOT.jar "$out/app$version.jar"
    ;;
  native)
    export JAVA_HOME="${GRAALVM_HOME:?Set GRAALVM_HOME to the GraalVM CE 25.0.2 JDK home}"
    export PATH="$JAVA_HOME/bin:$PATH"
    cd springboot
    native-image --version
    ./mvnw -B -ntp -Djava.version=25 clean -Pnative native:compile
    cp target/springboot-demo "$out/springboot-demo"
    ;;
  iris) cd iris; go build -o "$out/iris-go" . ;;
  all) for group in nest java25 java27 iris native; do bash scripts/build-mac.sh "$group"; done ;;
  *) exit 2 ;;
esac
