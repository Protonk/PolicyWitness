/* Controlled-clock observations beside three exec allowance edges.
 *
 * The production exec attempt runs against substituted native calls and a
 * counter this file advances, at the 125/3 timebase. No child or sandbox is
 * created. The timing record takes the same omitted-override selections as
 * the worker's main, so each allowance is the compiled header's value. The
 * inputs are fixed here and no outcome is asserted: the same source prints
 * the observation of whichever header it is compiled against.
 *
 *   xcrun --sdk macosx clang -O2 -std=c11 -Wno-deprecated-declarations \
 *     -I controller/tools/pw_probe_runner records/build-refresh/exec-timing/edge_probe.c \
 *     -lsandbox -o edge-probe
 */
#include <errno.h>
#include <mach/mach_time.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

static int64_t now_ms, exit_ms, eof_ms, waitable_ms, waitable_after_kill, kill_ms;
static int spawns, group_kills, waits, interrupted_waits, interrupt_pending, waitable_status;

static kern_return_t controlled_timebase(mach_timebase_info_t info) {
    info->numer = 125; info->denom = 3;
    return KERN_SUCCESS;
}
static uint64_t controlled_counter(int stage) {
    (void)stage;
    return 1000 + (uint64_t)((__uint128_t)now_ms * 1000000u * 3 / 125);
}
static int controlled_spawn(pid_t *pid, const char *path, const posix_spawn_file_actions_t *actions,
                            const posix_spawnattr_t *attr, char *const argv[], char *const env[]) {
    (void)path; (void)actions; (void)attr; (void)argv; (void)env;
    spawns++; *pid = 12345;
    return 0;
}
/* A wait with descriptors reports hangup once the streams have closed;
 * otherwise the whole timeout elapses. */
static int controlled_poll(struct pollfd *fds, nfds_t count, int timeout) {
    if (count && now_ms >= eof_ms) {
        for (nfds_t i = 0; i < count; i++) fds[i].revents = POLLHUP;
        return (int)count;
    }
    now_ms += timeout;
    return 0;
}
static ssize_t controlled_read(int fd, void *buffer, size_t bytes) {
    (void)fd; (void)buffer; (void)bytes;
    return 0;
}
static int controlled_waitid(idtype_t type, id_t id, siginfo_t *info, int options) {
    (void)type; (void)options;
    if (now_ms >= exit_ms) info->si_pid = (pid_t)id;
    return 0;
}
/* The request is accepted. The leader becomes waitable only later. */
static int controlled_kill(pid_t pid, int sig) {
    (void)sig;
    if (pid < 0) group_kills++;
    kill_ms = now_ms;
    if (waitable_after_kill >= 0) waitable_ms = now_ms + waitable_after_kill;
    return 0;
}
static pid_t controlled_waitpid(pid_t pid, int *status, int options) {
    (void)options;
    waits++;
    if (now_ms >= waitable_ms) { *status = waitable_status; return pid; }
    if (interrupt_pending) { interrupted_waits++; errno = EINTR; return -1; }
    return 0;
}
#define PW_TIMEBASE_INFO controlled_timebase
#define PW_CONTINUOUS_READ controlled_counter
#define posix_spawn controlled_spawn
#define poll controlled_poll
#define read controlled_read
#define waitid controlled_waitid
#define waitpid controlled_waitpid
#define kill controlled_kill
#define main worker_main
#include "pw_probe_runner.c"
#undef main

static pw_shm_evidence_t *evidence;

/* Only the two descriptors and the step count the parser requires. */
static pw_shm_slot_t observe(const char *name, const char *input, int64_t active_ms) {
    char *argv[] = {"edge-probe", "--shm-fd", "0", "--ready-fd", "1", "--step-count", "1"};
    pw_args_t args;
    if (parse_args(7, argv, &args) != 0) { fprintf(stderr, "parser refused the plain arguments\n"); _exit(2); }
    /* The initializer in the worker's main. */
    pw_timing_t timing = {
        .proceed_ms = 60000,
        .budget_ms = args.exec_attempt_budget_ms > 0 ? args.exec_attempt_budget_ms : PW_EXEC_ATTEMPT_BUDGET_MS_DEFAULT,
        .child_ms = args.exec_child_deadline_ms > 0 ? args.exec_child_deadline_ms : PW_EXEC_CHILD_DEADLINE_MS_DEFAULT,
    };
    now_ms = 0; spawns = group_kills = waits = interrupted_waits = 0; kill_ms = -1;
    pw_clock_start(&timing.clock);
    if (pw_timing_setup(&timing, evidence) != 0) { fprintf(stderr, "timing setup refused\n"); _exit(2); }
    now_ms = active_ms;
    pw_shm_slot_t slot = {0};
    strcpy(slot.target, "/controlled");
    attempt_exec_spawn(&slot, &timing, 0, 0);
    printf("{\"case\":\"%s\",\"input\":\"%s\",\"budget_ms\":%ld,\"child_ms\":%ld,\"reap_grace_ms\":%ld,"
           "\"attempt_at_ms\":%lld,\"spawns\":%d,\"child_pid\":%d,\"rc\":%d,\"errno\":%d,"
           "\"collection_stop\":%u,\"deadline_kind\":%u,\"leader_exit_observed\":%u,\"cleanup_state\":%u,"
           "\"group_kills\":%d,\"kill_at_ms\":%lld,\"reap_stop\":%u,\"reap_wait_rc\":%d,\"reap_wait_errno\":%d,"
           "\"waits\":%d,\"interrupted_waits\":%d,\"child_exit_code\":%d,\"child_term_signal\":%d,\"ended_at_ms\":%lld}\n",
           name, input, timing.budget_ms, timing.child_ms, (long)PW_EXEC_REAP_GRACE_MS,
           (long long)active_ms, spawns, slot.child_pid, slot.rc, slot.errno_val,
           slot.exec_collection_stop, slot.exec_deadline_kind, slot.exec_leader_exit_observed, slot.exec_cleanup_state,
           group_kills, (long long)kill_ms, slot.exec_reap_stop, slot.exec_reap_wait_rc, slot.exec_reap_wait_errno,
           waits, interrupted_waits, slot.child_exit_code, slot.child_term_signal, (long long)now_ms);
    return slot;
}

static void quiet(void) {
    exit_ms = eof_ms = waitable_ms = INT64_MAX;
    waitable_after_kill = -1; interrupt_pending = 0; waitable_status = 0;
}

int main(void) {
    void *base = mmap(NULL, PW_SHM_REGION_BYTES, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANON, -1, 0);
    if (base == MAP_FAILED) return 2;
    evidence = pw_evidence(base);

    /* Child deadline: the leader exits and both streams close 9500 ms after spawn. */
    quiet(); exit_ms = eof_ms = waitable_ms = 9500;
    observe("child_exits_at_9500", "leader exit and stream EOF 9500 ms after spawn at 0", 0);
    /* The same child a second earlier, inside either allowance. */
    quiet(); exit_ms = eof_ms = waitable_ms = 8500;
    observe("child_exits_at_8500", "leader exit and stream EOF 8500 ms after spawn at 0", 0);

    /* Attempt budget: a child that never exits, attempted at fixed active times. */
    int64_t attempts[] = {112000, 112999, 113000, 114000, 114999, 115000};
    for (size_t i = 0; i < sizeof(attempts) / sizeof(*attempts); i++) {
        quiet(); waitable_after_kill = 0; waitable_status = SIGKILL;
        observe("spawn_attempt", "exec attempted at this worker active time; the child never exits", attempts[i]);
    }

    /* Reap grace: a child that never exits is cut at its deadline; the group
     * request succeeds and the leader becomes waitable a fixed time later. */
    quiet(); waitable_after_kill = 1125; waitable_status = SIGKILL;
    observe("waitable_1125_after_reap_begins", "pending waits until 1125 ms after the termination request", 0);
    quiet(); waitable_after_kill = 1125; waitable_status = SIGKILL; interrupt_pending = 1;
    observe("interrupted_until_1125", "EINTR from every wait until 1125 ms after the termination request", 0);
    quiet(); waitable_after_kill = 500; waitable_status = SIGKILL;
    observe("waitable_500_after_reap_begins", "pending waits until 500 ms after the termination request", 0);
    quiet(); waitable_after_kill = 1500; waitable_status = SIGKILL;
    observe("waitable_1500_after_reap_begins", "pending waits until 1500 ms after the termination request", 0);
    return 0;
}
