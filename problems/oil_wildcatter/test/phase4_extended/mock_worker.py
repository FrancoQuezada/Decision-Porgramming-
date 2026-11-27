"""Synthetic infrastructure process. Contains no Julia/solver/algorithm calls."""
import json
import os
from pathlib import Path
import sys
import time

folder, mode, duration = Path(sys.argv[1]), sys.argv[2], float(sys.argv[3])


def save(name, text):
    temp = folder / (name + '.tmp')
    temp.write_text(text)
    os.replace(temp, folder / name)


if mode == 'exit':
    sys.exit(8)
if mode == 'initialization':
    time.sleep(duration)
    sys.exit(0)
save('started.toml', f'monotonic_seconds = {time.monotonic()}\n')
start = time.monotonic()
time.sleep(duration)
elapsed = time.monotonic() - start
text = (f'synthetic_test_record = true\nstatus = "OPTIMAL"\nelapsed = {elapsed}\n'
        'certified_optimal = true\nbest_feasible_objective = 3.0\nbest_upper_bound = 3.0\n'
        'policy_value_exact = "3//1"\nfeasibility_status = "MOCK_FEASIBLE"\n')
save('solved.toml', text)
if mode == 'validation':
    time.sleep(1)
save('result.toml', text)
