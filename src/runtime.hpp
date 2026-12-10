#pragma once
#include <pthread.h>

#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <functional>
#include <mutex>
#include <vector>

#include "deque.hpp"

enum SchedulerType { WORK_STEALING, CENTRAL_QUEUE, INLINE };
enum AllocPolicy { ALLOC_NEW, ALLOC_POOL };
enum VictimPolicy { VICTIM_RANDOM, VICTIM_ROUND_ROBIN, VICTIM_LAST };
enum IdlePolicy { IDLE_SPIN, IDLE_YIELD, IDLE_SLEEP };

struct Config {
  SchedulerType type = WORK_STEALING;
  AllocPolicy alloc = ALLOC_NEW;
  VictimPolicy victim = VICTIM_RANDOM;
  IdlePolicy idle = IDLE_YIELD;
  bool trace = false;
};

struct Task {
  std::function<void()> fn;
  std::atomic<int64_t>* pending;
};

struct Stats {
  uint64_t tasks;
  uint64_t steals;
  uint64_t steal_attempts;
  uint64_t idle_ns;
};

struct Interval {
  int64_t start;
  int64_t end;
};

class Runtime;

struct alignas(64) Worker {
  int id;
  Runtime* runtime;
  Deque<Task*> deque;
  uint64_t rng;
  int last_victim;
  Stats stats;
  std::vector<Task*> free_tasks;
  std::vector<Interval> idle_log;
  int failures;
  int64_t idle_start;
};

class Runtime {
 public:
  Runtime(int num_threads, Config config);
  ~Runtime();

  void run(std::function<void()> f);

  Stats total_stats();
  void reset_stats();
  int size() { return num_threads; }
  std::vector<Interval>& idle_log(int i) { return workers[i]->idle_log; }

  Task* alloc_task(Worker* w);
  void push_task(Worker* w, Task* t);
  Task* find_task(Worker* w);
  void execute_task(Worker* w, Task* t);
  void got_work(Worker* w);
  void no_work(Worker* w, bool in_wait);

 private:
  static void* worker_thread(void* arg);
  static void* root_thread(void* arg);
  void worker_loop(Worker* w);
  int pick_victim(Worker* w);
  int random_victim(Worker* w);
  pthread_t start_thread(void* (*fn)(void*), void* arg);
  int64_t now_ns();

  int num_threads;
  Config config;
  std::vector<Worker*> workers;
  std::vector<pthread_t> threads;
  size_t stack_size;

  std::mutex mutex;
  std::condition_variable cv;
  std::atomic<bool> active{false};
  bool stopping = false;
  std::atomic<int> num_parked{0};

  std::function<void()> root_fn;
  int64_t run_start = 0;

  std::mutex queue_mutex;
  std::vector<Task*> queue;
  std::atomic<int64_t> queue_size{0};
};

class TaskGroup {
 public:
  TaskGroup();
  ~TaskGroup();
  void spawn(std::function<void()> f);
  void wait();

 private:
  Worker* worker;
  std::atomic<int64_t> pending{0};
};
