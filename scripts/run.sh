#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
EXP=$1
TAG=${2:-ghc}
REPS=${REPS:-5}
export OMP_STACKSIZE=64M OMP_WAIT_POLICY=passive
HDR=bench,impl,threads,n,cutoff,alloc,victim,idle,median_s,min_s,cpu_s,result,tasks,steals,steal_attempts,idle_s
B=${B:-./build/bench}
BENCHES="fib qsort nqueens uts"
mkdir -p results

start() { out=results/${TAG}_$1.csv; echo $HDR > $out; }
run() { $B "$@" --check >> $out; echo "$EXP: $*" >&2; }

omps() { echo omp; [ -x build/bench_libomp ] && echo libomp || true; }
run_omp() {
  local which=$1; shift
  if [ $which = libomp ]; then
    build/bench_libomp "$@" --check | sed 's/,omp,/,libomp,/' >> $out
  else
    run "$@"
  fi
}

case $EXP in
scaling)
  start scaling
  for b in $BENCHES; do
    run --bench $b --impl serial --reps $REPS
    for t in 1 2 3 4 5 6 7 8; do
      run --bench $b --impl ws --threads $t --reps $REPS
      run --bench $b --impl ws --alloc pool --threads $t --reps $REPS
      r=$REPS; [ $b = fib ] && r=3
      run --bench $b --impl cq --threads $t --reps $r
      for o in $(omps); do run_omp $o --bench $b --impl omp --threads $t --reps $r; done
    done
  done ;;
sizes)
  start sizes
  sz() { case $1 in fib) echo 25 30 35 40;; qsort) echo 1000000 10000000 100000000 200000000;;
         nqueens) echo 12 13 14 15 16;; uts) echo 22 18 19 21;; esac; }
  for b in $BENCHES; do
    for n in $(sz $b); do
      r=$REPS; [ $b = fib ] && [ $n -ge 40 ] && r=3
      run --bench $b --impl serial --n $n --reps $r
      run --bench $b --impl ws --threads 1 --alloc pool --n $n --reps $r
      run --bench $b --impl ws --threads 8 --alloc pool --n $n --reps $r
      if ! { [ $b = fib ] && [ $n -ge 40 ]; }; then
        run --bench $b --impl cq --threads 8 --n $n --reps 3
        for o in $(omps); do run_omp $o --bench $b --impl omp --threads 8 --n $n --reps 3; done
      fi
    done
  done ;;
granularity)
  start granularity
  for c in 1 4 8 12 16 20 24; do
    run --bench fib --impl serial --cutoff $c --reps $REPS
    run --bench fib --impl ws --alloc pool --threads 8 --cutoff $c --reps $REPS
    run --bench fib --impl cq --threads 8 --cutoff $c --reps 3
    for o in $(omps); do run_omp $o --bench fib --impl omp --threads 8 --cutoff $c --reps 3; done
  done
  for k in 1 4 16 64 256; do
    run --bench uts --impl serial --rounds $k --reps $REPS
    run --bench uts --impl ws --alloc pool --threads 8 --rounds $k --reps $REPS
    run --bench uts --impl cq --threads 8 --rounds $k --reps 3
    for o in $(omps); do run_omp $o --bench uts --impl omp --threads 8 --rounds $k --reps 3; done
  done
  run --bench uts --impl serial --n 22 --rounds 1 --reps $REPS
  for t in 1 2 4 8; do run --bench uts --impl ws --alloc pool --threads $t --n 22 --rounds 1 --reps $REPS; done ;;
alloc)
  start alloc
  for b in $BENCHES; do
    run --bench $b --impl serial --reps $REPS
    for t in 1 2 4 8; do for a in new pool; do
      run --bench $b --impl ws --alloc $a --threads $t --reps $REPS
    done; done
  done ;;
victim)
  start victim
  for b in $BENCHES; do
    run --bench $b --impl serial --reps $REPS
    for t in 2 4 8; do for v in random rr last; do
      run --bench $b --impl ws --alloc pool --victim $v --threads $t --reps $REPS
    done; done
  done
  for v in random rr last; do
    run --bench uts --impl ws --alloc pool --victim $v --threads 8 --n 22 --rounds 1 --reps $REPS
  done ;;
idle)
  start idle
  for b in $BENCHES; do
    run --bench $b --impl serial --reps $REPS
    for t in 4 8 12 16; do for i in spin yield sleep; do
      r=$REPS; [ $t -gt 8 ] && r=3
      run --bench $b --impl ws --alloc pool --idle $i --threads $t --reps $r
    done; done
  done ;;
overhead)
  start overhead
  run --bench fib --impl serial --reps $REPS
  for a in new pool; do
    run --bench fib --impl inline --alloc $a --threads 1 --reps $REPS
    run --bench fib --impl ws --alloc $a --threads 1 --reps $REPS
    run --bench fib --impl cq --alloc $a --threads 1 --reps $REPS
  done
  run --bench fib --impl omp --threads 1 --reps $REPS ;;
trace)
  mkdir -p results/trace
  out=/dev/null
  run --bench uts --impl ws --alloc pool --threads 8 --reps 3 --trace results/trace/${TAG}_uts.csv
  run --bench qsort --impl ws --alloc pool --threads 8 --reps 3 --trace results/trace/${TAG}_qsort.csv
  run --bench uts --impl ws --alloc pool --threads 8 --n 22 --rounds 1 --reps 3 --trace results/trace/${TAG}_uts_small.csv ;;
all)
  for e in scaling sizes granularity alloc victim idle overhead trace; do "$0" $e $TAG; done ;;
*) echo "unknown experiment $EXP" >&2; exit 2 ;;
esac
echo "$EXP done" >&2
