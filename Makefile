CXX = g++
CXXFLAGS = -std=c++17 -O3 -march=native -Wall -Wextra -pthread

all: build/bench

build/bench: bench/bench.cpp src/runtime.cpp src/runtime.hpp src/deque.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -fopenmp bench/bench.cpp src/runtime.cpp -o build/bench

clean:
	rm -rf build

.PHONY: all clean
