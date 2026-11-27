"""Scientific worker invocation contract, unchanged from the v1 scheduler.

Keep this separate from operational scheduling so changes to solve arguments,
thread controls or the worker command invalidate scientific compatibility.
"""
import os
from pathlib import Path

THREAD_ENV = {k: '1' for k in ('JULIA_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
                              'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
                              'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS')}


def command_for_job(job, c, folder, root):
    return [os.environ.get('DP_BENCHMARK_JULIA', 'julia'),
            '--project=' + str(root / c['execution']['cplex_project']),
            '--startup-file=no', '--history-file=no', '--threads=1', '--gcthreads=1,0',
            str(Path(__file__).with_name('worker.jl')), str(root / job['instance']),
            job['algorithm'], job['solver_configuration'], str(c['limits']['time_seconds']),
            str(folder), str(root / c['execution']['solver_config']),
            str(c['execution']['warmup']).lower(), str(c['tolerances']['absolute']),
            str(c['tolerances']['relative'])]
