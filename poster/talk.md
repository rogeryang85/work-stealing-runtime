# Poster talk notes

Tape the pages in a 4 x 2 grid: title + 1-3 on top, 4-7 on the bottom. Point at the plot, not the text.

## 30-second version (someone walking by)

"I built a small Cilk-style task runtime as a C++ library: each thread has its own deque and idle threads steal work. [point at title tiles] On 8 cores it gets 7x on n-queens and 6x on an irregular tree search, and on tiny tasks it's about 55x faster than a single shared queue. [point at page 7] This is what the threads are actually doing: blue is working."

## 3-minute walkthrough

1. **Page 1, how it works.** Recursive fork-join code makes millions of tiny tasks. Each thread pushes and pops its own tasks at the bottom of its deque with no locks, and a thread that runs out steals from the *top* of someone else's, which is the oldest and biggest task, so a few steals hand over a lot of work. The baseline at the bottom is one shared queue with one lock.
2. **Page 2, scaling.** On fib and UTS (tiny tasks) only work stealing scales. The central queue and OpenMP (libgomp) get *slower* with more threads. On quicksort and n-queens, where tasks are big, everyone scales about the same, so the scheduler only matters for small tasks.
3. **Page 3, bigger inputs** (the milestone feedback). Work stealing stays flat as inputs grow. The others only catch up when the tasks themselves get bigger (n-queens n >= 15), not when there are just more of them (UTS).
4. **Page 4, how small can a task be?** Turning one knob, task size: the central queue needs about 10 µs tasks, work stealing is fine under 1 µs.
5. **Page 5, the cost of one task.** On one thread, the deque costs only 7 ns. Most of the cost is *creating* the task (closure + counter, 31 ns), plus malloc (12 ns), which the pool removes. A single uncontended lock already costs 35 ns.
6. **Page 6, knobs that barely matter.** Victim choice is within a few percent; the pool only helps tiny tasks. Idle policy doesn't matter until there are more threads than cores; then spinning steals cores from threads that have work. Sleep saves about 25% CPU on quicksort.
7. **Page 7, timelines.** UTS stays 99.9% busy. Quicksort: everyone waits about 0.35 s for the serial first partition, which is why it tops out around 5x. No scheduler fixes that.

## Likely questions

- **Why not compare to Cilk/TBB?** The instructors' feedback was to focus on scaling and design choices, not on beating published runtimes. libgomp is there as a reference.
- **So it beats OpenMP?** Only GCC's libgomp, whose tasking is known to be weak on tiny tasks (one queue shared by the whole team). OpenCilk, TBB and LLVM's libomp would very likely beat mine: same idea, but a spawn costs a few ns with compiler support vs. my 38 ns. I didn't measure them.
- **Child vs. continuation stealing?** I steal the child because I have no compiler support. A thread blocked in `wait()` runs other tasks on its own stack. With a central queue that nesting has no bound: fib overflowed a 64 MB stack at about 830k frames.
- **Is the deque correct on ARM?** It uses the Lê et al. (PPoPP '13) memory orderings, and a stress test (1 owner, 7 thieves, 25M items) passes on both an M3 (ARM) and GHC (x86).
- **Why does the pool stop helping at 8 threads on fib?** Honestly I don't know yet. It's repeatable: from 3 threads on, both versions converge to about 57-60 ns per task per thread, so some other shared cost hides the 12 ns.
- **What would you do next?** Replace `std::function` with a fixed-size task record (the biggest cost), lazy binary splitting so no hand-picked cutoffs are needed, and try a bigger NUMA machine, where victim choice should start to matter.
