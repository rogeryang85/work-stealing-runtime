#!/bin/bash
cd "$(dirname "$0")/.."
host=$(hostname -s)
echo "load on $host: $(cut -d" " -f1-3 /proc/loadavg) (want ~0 before timing)"
make CXX=g++ build/bench build/test_deque > logs_build_$host.txt 2>&1 || { echo "build failed, see logs_build_$host.txt"; exit 1; }
make CXX=g++ libomp >> logs_build_$host.txt 2>&1 || echo "no libomp build (clang -fopenmp failed), skipping libomp"
mkdir -p logs
nohup bash -c "./build/test_deque > logs/deque_$host.txt 2>&1; for e in $*; do scripts/run.sh \$e ghc; done; echo ALL_DONE" > logs/run_$host.txt 2>&1 &
echo "started on $host: $*  (progress: tail -f logs/run_$host.txt)"
