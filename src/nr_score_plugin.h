// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef NR_SCORE_PLUGIN_H
#define NR_SCORE_PLUGIN_H

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/*
 * Null Run Score Plugin ABI (C-only, versioned).
 *
 * Each score plugin is a standalone shared library (.so on Linux, .dll on Windows)
 * carrying its own private copy of the Heavy (hvcc) runtime and exporting a single
 * C entry point:
 *
 *   NR_SCORE_PLUGIN_EXPORT const NRScorePluginV1* nr_score_plugin_v1(void);
 *
 * Isolation invariant:
 *   The host engine NEVER passes an NRScoreInstance* to its own linked Heavy
 *   runtime functions, and never shares C++ vtables or HvMessage structs across
 *   the plugin boundary. All calls go exclusively through NRScorePluginV1 function
 *   pointers into the plugin's private runtime.
 *
 * Standard Null Run receivers (sent as float by nr_heavy_dsp.cpp):
 *   - "nr_section"   : float in [0, 299]      (score section / bar offset)
 *   - "nr_intensity" : float in [0, 1]        (encounter intensity)
 *   - "nr_menace"    : float in [0, 1]        (threat / dread level)
 *   - "nr_room"      : float in [0, 5]        (room acoustic / zone index)
 *   - "nr_seed"      : float in [0, 99999999] (run seed)
 */

#define NR_SCORE_PLUGIN_ABI_VERSION 1u
#define NR_SCORE_PLUGIN_ENTRYPOINT "nr_score_plugin_v1"

#if defined(_WIN32) || defined(__CYGWIN__)
#  define NR_SCORE_PLUGIN_EXPORT __declspec(dllexport)
#elif defined(__GNUC__) && __GNUC__ >= 4
#  define NR_SCORE_PLUGIN_EXPORT __attribute__((visibility("default")))
#else
#  define NR_SCORE_PLUGIN_EXPORT
#endif

typedef struct NRScoreInstance NRScoreInstance;

/* Pure-C hook callbacks (no Heavy structs cross the plugin boundary). */
typedef void (*NRScorePrintHook)(void* user_data, const char* print_name, const char* message);
typedef void (*NRScoreSendHook)(void* user_data, const char* send_name, uint32_t send_hash,
                                float value, int has_float);

typedef struct NRScorePluginV1 {
    uint32_t abi_version;        /* Must equal NR_SCORE_PLUGIN_ABI_VERSION (1). */
    uint32_t struct_size;        /* Must equal (uint32_t)sizeof(NRScorePluginV1). */
    const char* name;            /* Canonical score name, e.g. "croydon_vault". */
    double default_bpm;          /* Default tempo in BPM, e.g. 138.0. */

    /* Create and destroy an opaque patch instance (Heavy pool sizes in KB). */
    NRScoreInstance* (*create)(double sample_rate, int pool_kb, int in_queue_kb, int out_queue_kb);
    void (*destroy)(NRScoreInstance* inst);

    /* Process interleaved stereo float frames (in_interleaved may be NULL). Returns frames processed. */
    int (*process_interleaved)(NRScoreInstance* inst, float* in_interleaved,
                               float* out_interleaved, int frames);

    /* Send float or bang to a named Pd receiver. Returns non-zero if accepted. */
    int (*send_float)(NRScoreInstance* inst, const char* receiver_name, float value);
    int (*send_bang)(NRScoreInstance* inst, const char* receiver_name);

    /* Optional hooks (function pointer may be NULL if unused; pass hook=NULL to clear). */
    void (*set_print_hook)(NRScoreInstance* inst, NRScorePrintHook hook, void* user_data);
    void (*set_send_hook)(NRScoreInstance* inst, NRScoreSendHook hook, void* user_data);
} NRScorePluginV1;

typedef const NRScorePluginV1* (*NRScorePluginV1EntryFn)(void);

#ifdef __cplusplus
}
#endif

#endif /* NR_SCORE_PLUGIN_H */
