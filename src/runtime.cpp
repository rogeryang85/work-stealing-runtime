#include "runtime.hpp"

#if defined(__x86_64__)
#include <immintrin.h>
#endif

#include <cstdio>
#include <cstdlib>

#include <algorithm>
#include <chrono>
#include <thread>

static thread_local Worker* current_worker = nullptr;

static const size_t STACK_BUDGET = 8L * 1024 * 1024 * 1024;
static const size_t MAX_STACK = 1024L * 1024 * 1024;

static const int SPIN_LIMIT = 64;

static void cpu_relax() {
#if defined(__x86_64__)
  _mm_pause();
#endif
}

Runtime::Runtime(int n, Config c) {
  num_threads = n;
  config = c;
  stack_size = std::min(MAX_STACK, STACK_BUDGET / (n + 1)) & ~(size_t)4095;
  for (int i = 0; i < num_threads; i++) {
    Worker* w = new Worker();
    w->id = i;
    w->runtime = this;
    w->rng = 0x9E3779B97F4A7C15ull * (i + 1);
    w->last_victim = (i + 1) % num_threads;
    w->stats = Stats{0, 0, 0, 0};
    w->failures = 0;
    w->idle_start = 0;
    workers.push_back(w);
  }
  for (int i = 1; i < num_threads; i++) {
    threads.push_back(start_thread(worker_thread, workers[i]));
  }
}

Runtime::~Runtime() {
  {
    std::lock_guard<std::mutex> lock(mutex);
    stopping = true;
  }
  cv.notify_all();
  for (size_t i = 0; i < threads.size(); i++) {
    pthread_join(threads[i], nullptr);
  }
  for (int i = 0; i < num_threads; i++) {
    for (Task* t : workers[i]->free_tasks) delete t;
    delete workers[i];
  }
}

int64_t Runtime::now_ns() {
  return std::chrono::duration_cast<std::chrono::nanoseconds>(
             std::chrono::steady_clock::now().time_since_epoch())
      .count();
}

pthread_t Runtime::start_thread(void* (*fn)(void*), void* arg) {
  pthread_attr_t attr;
  pthread_attr_init(&attr);
  pthread_attr_setstacksize(&attr, stack_size);
  pthread_t thread;
  int err = pthread_create(&thread, &attr, fn, arg);
  pthread_attr_destroy(&attr);
  if (err != 0) {
    fprintf(stderr, "pthread_create failed: %d\n", err);
    abort();
  }
  return thread;
}

void Runtime::run(std::function<void()> f) {
  root_fn = f;
  run_start = now_ns();
  {
    std::lock_guard<std::mutex> lock(mutex);
    active = true;
  }
  cv.notify_all();

  pthread_t root = start_thread(root_thread, this);
  pthread_join(root, nullptr);

  {
    std::lock_guard<std::mutex> lock(mutex);
    active = false;
  }
  while (num_parked.load() != num_threads - 1) {
    std::this_thread::yield();
  }
  int64_t end = now_ns();
  for (Worker* w : workers) {
    if (w->failures > 0) {
      w->stats.idle_ns += end - w->idle_start;
      if (config.trace) w->idle_log.push_back({w->idle_start - run_start, end - run_start});
      w->failures = 0;
    }
  }
}

void* Runtime::root_thread(void* arg) {
  Runtime* rt = (Runtime*)arg;
  current_worker = rt->workers[0];
  rt->root_fn();
  return nullptr;
}

void* Runtime::worker_thread(void* arg) {
  Worker* w = (Worker*)arg;
  current_worker = w;
  w->runtime->worker_loop(w);
  return nullptr;
}

void Runtime::worker_loop(Worker* w) {
  while (true) {
    {
      std::unique_lock<std::mutex> lock(mutex);
      num_parked++;
      while (!active && !stopping) {
        cv.wait(lock);
      }
      num_parked--;
      if (stopping) {
        return;
      }
    }

    while (active.load(std::memory_order_relaxed)) {
      Task* t = find_task(w);
      if (t != nullptr) {
        got_work(w);
        execute_task(w, t);
      } else {
        no_work(w, false);
      }
    }
  }
}

void Runtime::got_work(Worker* w) {
  if (w->failures == 0) return;
  int64_t end = now_ns();
  w->stats.idle_ns += end - w->idle_start;
  if (config.trace) w->idle_log.push_back({w->idle_start - run_start, end - run_start});
  w->failures = 0;
}

void Runtime::no_work(Worker* w, bool in_wait) {
  if (w->failures == 0) w->idle_start = now_ns();
  w->failures++;
  if (config.idle == IDLE_SPIN || w->failures < SPIN_LIMIT) {
    cpu_relax();
  } else if (config.idle == IDLE_YIELD) {
    std::this_thread::yield();
  } else {
    int shift = std::min(w->failures - SPIN_LIMIT, in_wait ? 4 : 8);
    std::this_thread::sleep_for(std::chrono::nanoseconds(1000L << shift));
  }
}

Task* Runtime::alloc_task(Worker* w) {
  if (config.alloc == ALLOC_POOL && !w->free_tasks.empty()) {
    Task* t = w->free_tasks.back();
    w->free_tasks.pop_back();
    return t;
  }
  return new Task();
}

void Runtime::push_task(Worker* w, Task* t) {
  if (config.type == INLINE) {
    execute_task(w, t);
  } else if (config.type == WORK_STEALING) {
    w->deque.push(t);
  } else {
    std::lock_guard<std::mutex> lock(queue_mutex);
    queue.push_back(t);
    queue_size = queue.size();
  }
}

Task* Runtime::find_task(Worker* w) {
  if (config.type == INLINE) return nullptr;
  if (config.type == WORK_STEALING) {
    Task* t = w->deque.pop();
    if (t != nullptr || num_threads == 1) {
      return t;
    }
    int victim = pick_victim(w);
    w->stats.steal_attempts++;
    t = workers[victim]->deque.steal();
    if (t != nullptr) {
      w->stats.steals++;
      w->last_victim = victim;
    } else if (config.victim == VICTIM_LAST) {
      w->last_victim = -1;
    }
    return t;
  }

  if (queue_size.load() == 0) {
    return nullptr;
  }
  std::lock_guard<std::mutex> lock(queue_mutex);
  if (queue.empty()) {
    return nullptr;
  }
  Task* t = queue.back();
  queue.pop_back();
  queue_size = queue.size();
  return t;
}

void Runtime::execute_task(Worker* w, Task* t) {
  w->stats.tasks++;
  t->fn();
  t->pending->fetch_sub(1, std::memory_order_release);
  if (config.alloc == ALLOC_POOL) {
    t->fn = nullptr;
    w->free_tasks.push_back(t);
  } else {
    delete t;
  }
}

int Runtime::random_victim(Worker* w) {
  uint64_t x = w->rng;
  x ^= x << 13;
  x ^= x >> 7;
  x ^= x << 17;
  w->rng = x;
  int victim = x % (num_threads - 1);
  if (victim >= w->id) {
    victim++;
  }
  return victim;
}

int Runtime::pick_victim(Worker* w) {
  if (config.victim == VICTIM_RANDOM) {
    return random_victim(w);
  }
  if (config.victim == VICTIM_ROUND_ROBIN) {
    int v = (w->last_victim + 1) % num_threads;
    if (v == w->id) v = (v + 1) % num_threads;
    w->last_victim = v;
    return v;
  }
  if (w->last_victim >= 0 && w->last_victim != w->id) {
    return w->last_victim;
  }
  return random_victim(w);
}

Stats Runtime::total_stats() {
  Stats s = {0, 0, 0, 0};
  for (int i = 0; i < num_threads; i++) {
    s.tasks += workers[i]->stats.tasks;
    s.steals += workers[i]->stats.steals;
    s.steal_attempts += workers[i]->stats.steal_attempts;
    s.idle_ns += workers[i]->stats.idle_ns;
  }
  return s;
}

void Runtime::reset_stats() {
  for (int i = 0; i < num_threads; i++) {
    workers[i]->stats = Stats{0, 0, 0, 0};
    workers[i]->idle_log.clear();
  }
}

TaskGroup::TaskGroup() {
  worker = current_worker;
}

TaskGroup::~TaskGroup() {
  wait();
}

void TaskGroup::spawn(std::function<void()> f) {
  Worker* w = worker;
  pending.fetch_add(1, std::memory_order_relaxed);
  Task* t = w->runtime->alloc_task(w);
  t->fn = std::move(f);
  t->pending = &pending;
  w->runtime->push_task(w, t);
}

void TaskGroup::wait() {
  Worker* w = worker;
  Runtime* rt = w->runtime;
  while (pending.load(std::memory_order_acquire) != 0) {
    Task* t = rt->find_task(w);
    if (t != nullptr) {
      rt->got_work(w);
      rt->execute_task(w, t);
    } else {
      rt->no_work(w, true);
    }
  }
  rt->got_work(w);
}
