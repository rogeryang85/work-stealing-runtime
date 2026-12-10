# work-stealing-runtime

15-418 final project: a small Cilk-like task runtime in C++. Project page: https://rogeryang85.github.io/work-stealing-runtime/

## Layout

- `src/deque.hpp`: Chase-Lev work-stealing deque (memory orderings from Lê et al., PPoPP 2013)
- `src/runtime.hpp`, `src/runtime.cpp`: the runtime (`Runtime`, `TaskGroup`), with a work-stealing and a central-queue scheduler behind the same API
- `bench/bench.cpp`: fib, quicksort, n-queens, UTS in serial / ours / OpenMP
- `tests/test_deque.cpp`: deque stress test (one owner, many thieves)
- `scripts/run.sh EXP`: one experiment (scaling, sizes, granularity, alloc, victim, idle, trace) -> `results/ghc_EXP.csv`
- `scripts/ghc_go.sh EXP...`: build on a GHC machine and run experiments in the background
- `scripts/plot.py`: all report figures -> `report/figs/`
- `scripts/sweep.sh`: old milestone sweep (Mac)
- `report/report.pdf`: final report

## Usage

```cpp
Config c;            // type, alloc, victim, idle, trace
c.alloc = ALLOC_POOL;
Runtime rt(8, c);
rt.run([&] {
  TaskGroup g;
  g.spawn([&] { a = fib(n - 1); });
  b = fib(n - 2);
  g.wait();
});
```

## Build and run

Needs GCC (for `-fopenmp`); on macOS use Homebrew `g++-14`.

```sh
make                                   # CXX=g++ on Linux
./build/test_deque                     # should print PASS
./build/bench --bench uts --impl ws --threads 8 --check
./build/bench --bench fib --impl ws --threads 8 --alloc pool --victim last --idle sleep
scripts/run.sh scaling ghc && scripts/plot.py ghc
```
