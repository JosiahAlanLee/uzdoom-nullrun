// SPDX-License-Identifier: GPL-3.0-or-later
// Compiled only with -DNR_OSC_TEST_CVARS=ON; never in a delivered runtime.
#include "c_cvars.h"
CVAR(Int, nr_test_cheat, 0, CVAR_NROSC | CVAR_CHEAT)
CVAR(Int, nr_test_protected, 0, CVAR_NROSC | CVAR_NOSET)
CVAR(String, nr_test_string, "original", CVAR_NROSC)
CVAR(Bool, nr_test_bool, false, CVAR_NROSC)
CVAR(Bool, nr_test_profileoff, false, 0)
CVAR(Bool, nr_test_traceclock, false, 0)
