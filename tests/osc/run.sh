#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
O=${NR_OSC_TEST_OUT:-/home/echevarian/dev/shared/codex/engine-9-10-osc-v2-20261104}
mkdir -p "$O"
c++ -std=c++20 -Wall -Wextra -Werror -Wno-misleading-indentation -g -fsanitize=address,undefined -Isrc tests/osc/test_core.cpp src/nr_osc.cpp src/nr_clock.cpp -o "$O/test_core"
NR_OSC_TEST_TRACE="$O/clock-frames.csv" "$O/test_core"
