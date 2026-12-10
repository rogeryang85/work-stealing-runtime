---
title: A Small Work-Stealing Task Runtime
---

**Roger Yang (hryang)** · 15-418, Fall 2026

A small Cilk-like task runtime in C++ (a plain library, no compiler support) with spawn/sync and per-thread work-stealing deques. The goal isn't to beat Cilk or OpenMP; it's to measure how the runtime scales and how much each design choice matters: scheduler, task granularity, task allocation, victim choice and idle policy.

## Reports

- [Proposal](proposal/proposal.pdf) (Nov 9)
- [Milestone report](milestone/milestone.pdf) (Nov 23)
- [Final report](report/report.pdf) (Dec 10)
- [Poster](poster/poster.pdf) (Dec 11)

## Final results (Dec 10)

All timing on GHC (i7-9700, 8 cores). Work stealing gets 7.3x on n-queens, 6.3x on UTS and 4.4-5x on quicksort at 8 threads, and keeps scaling with tasks well under a microsecond; a central queue and libgomp need tasks about 50x bigger. Per-task cost is mostly creating the task, not the deque. Victim choice barely matters on 8 cores; idle policy matters for CPU time and when threads outnumber cores.

![Speedup on GHC](report/figs/scaling.png)

![Speedup vs. input size](report/figs/sizes.png)

![Per-thread timelines](report/figs/timeline.png)

## Schedule

| When | Task (all Roger) | Status |
|---|---|---|
| Nov 9–15 | Thread pool, deque, stress tests on ARM, spawn/sync, fib working | done |
| Nov 16–22 | Quicksort, n-queens, UTS; serial and OpenMP versions; central queue; first speedup graphs | done |
| Nov 23 | **Milestone** | done |
| Nov 23–25 | Sweep on GHC; deque stress test on x86; bigger inputs for short benchmarks | done |
| Nov 26–29 | Per-thread task pools; overhead breakdown for fib | done |
| Nov 30–Dec 2 | Round-robin and last-victim steal policies | done |
| Dec 3–6 | Idle policies (spin / yield / sleep), idle-time stats, UTS timeline plot | done |
| Dec 7–8 | Final GHC runs; lazy binary splitting if ahead | runs done; LBS not done |
| Dec 9–10 | Final report | done |
| Dec 11 | **Poster session** | |
