# Informative M=7, Corrected / CPLEX-Default

Prepared on 2026-11-03. No instances, warm-ups, tests, additional validation,
or benchmarks were executed. The new launcher and cgroup integration have not
been validated, as requested.

From the repository root, launch with:

```bash
python3 problems/oil_wildcatter/scripts/phase4_extended/run_informative_m7.py
```

The configuration is
`experiments/phase4_extended/informative_m7_corrected_default.toml`. It inherits
the existing extended Phase-4 configuration and frozen manifest and selects
exactly `B_standard_m7_s7`, `B_standard_m7_s19`, `B_standard_m7_s29`,
`B_standard_m7_s41`, and `B_standard_m7_s53`, all with the `standard` profile,
three states and three reports. It does not generate or restore inputs. Only
`corrected` / `CPLEX-Default` is scheduled, once per selected input.

| Setting | Value |
| --- | --- |
| Simultaneous instances, including initialization and policy recovery | At most 2 |
| Kernel memory limit per instance, including its descendants | 10 GiB = 10737418240 bytes |
| Kernel memory limit for the combined worker group | 20 GiB = 21474836480 bytes |
| Swap allowance for worker groups | 0 |
| CPLEX optimization threads per instance | 1 |
| Measured procedure time limit per instance | 3600 s |
| Informative seeds | 7, 19, 29, 41, 53 |
| CPLEX random seed | 0, inherited |

The launcher uses a transient systemd user scope with `Delegate=yes` and cgroup
v2 memory controls. It requires the existing Julia/CPLEX environment, available
frozen inputs, `systemd-run`, an active user systemd manager and delegated memory
control with `memory.peak` and `cgroup.kill` support. It does not install services
or change persistent system configuration. Failure to obtain the memory fence
stops execution before launching any optimization worker; there is no sampled
memory fallback. The coordinator occupies a separate cgroup outside the 20 GiB
worker budget, covered by the inherited system headroom.

The existing scheduler still applies host memory headroom, process caps,
initialization/termination watchdogs and sampled RSS monitoring. Temporary host
pressure may reduce actual concurrency below two. The old 12 GiB M=7 fallback
reservation is replaced by an explicit 10 GiB cap for these five jobs; this does
not claim that they will complete within that cap. A kernel OOM kill is recorded
as `MEMORY_LIMIT`, with no optimality certificate invented.

The unchanged worker preserves CPLEX parameters (`WorkMem=512`,
`MIP_Limits_TreeMemory=8192`, defaults for strategy and tolerances), Julia/BLAS
single-thread controls, compilation warm-up, objective shifts, policy recovery
and certificate handling. The 3600 s convention is the existing full measured
procedure, including preparation, construction and optimization; the optimizer
receives the remaining procedure budget. Initialization/warm-up and policy
evaluation retain their existing separate watchdogs and timing fields.

Each invocation prints and creates a new directory:

```text
experiments/results/phase4_informative_m7_corrected_default/<UTC timestamp>-<unique id>/
```

It never resumes, migrates or overwrites a previous campaign. The artifacts use
the existing format:

- `jobs/<job_id>.json` and `attempts/<job_id>/0001/record.json`: final status,
  termination reason, times, peak RSS, bounds, gaps and `certified_optimal`.
- `attempts/<job_id>/0001/worker.log`: combined worker stdout and stderr, using
  the inherited CPLEX logging parameters.
- `started.toml`, `solved.toml`, `result.toml`: the usual worker checkpoints
  when available, with native termination status, policy and certificate fields.
- `scheduler.jsonl`, `scheduler_state.json`, `environment.json`, `protocol.json`,
  and `operations/`: events and reproducibility metadata.
- `manifest.json`, `launch.json`: exact selection, input hashes and launch
  configuration; `runs.csv`: export of saved final records only.

JSON records additionally contain `memory_enforcement`, `memory_limit_bytes`,
`cgroup_memory_peak_bytes`, `cgroup_memory_events` and `swap_limit_bytes`.
The cgroup peak measures charged group memory and is kept separate from the
existing RSS high-water fields. Only the existing worker's successful policy
recovery and objective agreement can set `certified_optimal=true`; time or
memory terminations retain available checkpoints and leave absent certificates
and bounds unavailable.
