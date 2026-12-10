# work-stealing-runtime

15-418 final project: a small Cilk-like task runtime in C++. Project page: https://rogeryang85.github.io/work-stealing-runtime/

## Layout

- `src/deque.hpp`: Chase-Lev work-stealing deque (memory orderings from Lê et al., PPoPP 2013)
- `src/runtime.hpp`, `src/runtime.cpp`: the runtime (`Runtime`, `TaskGroup`), with a work-stealing and a central-queue scheduler behind the same API
- `bench/bench.cpp`: fib, quicksort, n-queens and UTS in serial, on the runtime, and with OpenMP tasks
- `results/`: raw measurements from the GHC machines
- `report/report.pdf`, `poster/poster.pdf`: final report and poster

## Usage

```cpp
Config c;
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

Needs GCC for `-fopenmp`. On macOS, use Homebrew GCC: `make CXX=g++-14`.

```sh
make
./build/bench --bench uts --impl ws --threads 8 --check
./build/bench --bench fib --impl cq --threads 8 --check
./build/bench --bench fib --impl ws --threads 8 --alloc pool --victim last --idle sleep
```

Options: `--impl serial|ws|cq|inline|omp`, `--alloc new|pool`, `--victim random|rr|last`, `--idle spin|yield|sleep`, `--n`, `--cutoff`, `--rounds`, `--reps`, `--trace FILE`.
