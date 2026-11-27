"""Aggregate saved records only. Never import or execute an optimization method."""
import csv
import json
import math
from pathlib import Path
import statistics


def numeric(row, key):
    value = row.get(key)
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def stats(rows, key, operation=statistics.mean):
    values = [v for r in rows if (v := numeric(r, key)) is not None]
    return operation(values) if values else None


def is_optimal(row):
    # Original certificates concern only the defective nominal model.
    return row.get('status') == 'OPTIMAL' if row['algorithm'] == 'original' else row.get('certified_optimal', False)


def is_feasible(row):
    return numeric(row, 'nominal_lower_bound' if row['algorithm'] == 'original' else 'best_feasible_objective') is not None


def aggregate(rows):
    optimal = [r for r in rows if is_optimal(r)]
    return dict(planned=len(rows), recorded=sum(r['status'] != 'PENDING' for r in rows),
                optimal=len(optimal), feasible=sum(is_feasible(r) for r in rows),
                pending=sum(r['status'] == 'PENDING' for r in rows),
                timeouts=sum(r['status'] == 'TIME_LIMIT' for r in rows),
                resource_exclusions=sum(r['status'] == 'SKIPPED_RESOURCE' for r in rows),
                memory_limits=sum(r['status'] in ('MEMORY_LIMIT', 'GLOBAL_MEMORY_LIMIT') for r in rows),
                observed_oom=sum(r['status'] == 'OUT_OF_MEMORY' for r in rows),
                mean_time_optimal=stats(optimal, 'elapsed'), median_time_optimal=stats(optimal, 'elapsed', statistics.median),
                time_n=sum(numeric(r, 'elapsed') is not None for r in optimal),
                mean_solver_time_optimal=stats(optimal, 'solver_seconds'),
                mean_constraints=stats(rows, 'constraints'), mean_variables=stats(rows, 'variables'),
                mean_irbb_nodes=stats(rows, 'irbb_nodes'), mean_oracle_evaluations=stats(rows, 'oracle_evaluations'),
                median_gap=stats(rows, 'relative_gap', statistics.median),
                gap_n=sum(numeric(r, 'relative_gap') is not None for r in rows),
                median_peak_mib=scaled(stats(rows, 'peak_observed_rss_bytes', statistics.median), 1024**2),
                max_peak_mib=scaled(stats(rows, 'peak_observed_rss_bytes', max), 1024**2))


def scaled(value, denominator):
    return value / denominator if value is not None else None


def paired(rdp, irbb):
    a = {r['instance_id']: r for r in rdp}
    b = {r['instance_id']: r for r in irbb}
    pairs = [(a[k], b[k]) for k in sorted(a.keys() & b.keys()) if is_optimal(a[k]) and is_optimal(b[k])]
    timed = [(r, i) for r, i in pairs if numeric(r, 'elapsed') is not None and
             numeric(i, 'elapsed') is not None and r['elapsed'] > 0 and i['elapsed'] > 0]
    ratios = [r['elapsed'] / i['elapsed'] for r, i in timed]
    return dict(jointly_solved=len(pairs), timed_pairs=len(timed),
                rdp_exclusive=sum(is_optimal(r) and not is_optimal(b.get(k, dict(algorithm='irbb'))) for k, r in a.items()),
                irbb_exclusive=sum(is_optimal(i) and not is_optimal(a.get(k, dict(algorithm='corrected'))) for k, i in b.items()),
                rdp_mean_paired=stats([r for r, i in timed], 'elapsed'),
                irbb_mean_paired=stats([i for r, i in timed], 'elapsed'),
                rdp_median_paired=stats([r for r, i in timed], 'elapsed', statistics.median),
                irbb_median_paired=stats([i for r, i in timed], 'elapsed', statistics.median),
                median_paired_speedup=statistics.median(ratios) if ratios else None,
                geometric_mean_speedup=math.exp(statistics.mean(map(math.log, ratios))) if ratios else None,
                min_speedup=min(ratios) if ratios else None, max_speedup=max(ratios) if ratios else None)


def agreement(rows, c):
    lookup = {(r['instance_id'], r['algorithm'], r['solver_configuration']): r for r in rows}
    checks = []
    for r in rows:
        if r['algorithm'] != 'corrected' or not is_optimal(r):
            continue
        i = lookup.get((r['instance_id'], 'irbb', 'none'))
        if i is None or not is_optimal(i):
            continue
        x, y = numeric(r, 'best_feasible_objective'), numeric(i, 'best_feasible_objective')
        ok = x is not None and y is not None and abs(x-y) <= max(c['tolerances']['absolute'],
                  c['tolerances']['relative'] * max(abs(x), abs(y)))
        checks.append(dict(instance_id=r['instance_id'], solver_configuration=r['solver_configuration'],
                           rdp_value=x, irbb_value=y, within_tolerance=ok,
                           exact_policy_values_equal=(r.get('policy_value_exact') == i.get('policy_value_exact'))
                           if r.get('policy_value_exact') and i.get('policy_value_exact') else None))
    return checks


def write_csv(path, rows, columns=None):
    columns = columns or sorted(set().union(*(r.keys() for r in rows)))
    with path.open('w') as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows([{k: v for k, v in r.items() if not isinstance(v, (dict, list))} for r in rows])


def display(value):
    if value is None:
        return '--'
    if isinstance(value, float):
        return f'{value:.6g}'
    return str(value)


def latex(value):
    escapes = {'\\':r'\textbackslash{}', '_':r'\_', '%':r'\%', '&':r'\&', '#':r'\#',
               '$':r'\$', '{':r'\{', '}':r'\}', '^':r'\textasciicircum{}', '~':r'\textasciitilde{}'}
    return ''.join(escapes.get(ch,ch) for ch in display(value))


def write_table(folder, name, title, columns, records, note):
    write_csv(folder / f'{name}.csv', records, [k for k, title in columns])
    with (folder / f'{name}.md').open('w') as f:
        f.write(title + '\n\nN=5 instances per problem size.\n\n')
        f.write('| ' + ' | '.join(title for k, title in columns) + ' |\n')
        f.write('| ' + ' | '.join('---' for _ in columns) + ' |\n')
        for r in records:
            f.write('| ' + ' | '.join(display(r.get(k)) for k, title in columns) + ' |\n')
        f.write('\n' + note + '\n')
    with (folder / f'{name}.tex').open('w') as f:
        f.write('% Requires booktabs; populated only from saved campaign records.\n')
        f.write('\\begin{table}[htbp]\n\\centering\n\\scriptsize\n')
        f.write('\\caption{' + latex(title) + '. N=5 instances per problem size.}\n')
        f.write('\\begin{tabular}{' + 'l' * len(columns) + '}\n\\toprule\n')
        f.write(' & '.join(latex(title) for k, title in columns) + r' \\' + '\n\\midrule\n')
        for r in records:
            f.write(' & '.join(latex(r.get(k)) for k, title in columns) + r' \\' + '\n')
        f.write('\\bottomrule\n\\end{tabular}\n\n\\parbox{\\linewidth}{\\scriptsize ' + latex(note) + '}\n\\end{table}\n')


def figures(folder, summaries):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.ticker as ticker
    metrics = [('runtime', 'median_time_optimal', 'Median completed optimal time (s)', True),
               ('optimality', 'optimal', 'Certified optimal count (Original: nominal)', False),
               ('gaps', 'median_gap', 'Median available physical relative gap', False),
               ('memory', 'median_peak_mib', 'Median observed worker RSS (MiB)', True)]
    for name, key, ylabel, logarithmic in metrics:
        fig, axes = plt.subplots(2, 2, figsize=(11, 7), squeeze=False)
        for row, dataset in enumerate(('original', 'informative')):
            for col, config in enumerate(('CPLEX-PaperStyle', 'CPLEX-Default')):
                ax = axes[row][col]
                for alg in ('original', 'corrected', 'irbb'):
                    group = [s for s in summaries if s['dataset'] == dataset and s['solver_configuration'] == config and s['algorithm'] == alg]
                    # No zero-valued placeholder curves for unexecuted experiments.
                    group = [s for s in group if s['recorded'] and s.get(key) is not None and
                             (not logarithmic or s[key] > 0) and not (name == 'gaps' and alg == 'original')]
                    if group:
                        ax.plot([s['M'] for s in group], [s[key] for s in group], 'o-', label=alg)
                ax.set(title=f'{dataset} / {config}', xlabel='M', ylabel=ylabel)
                ax.xaxis.set_major_locator(ticker.MaxNLocator(integer=True))
                if logarithmic:
                    ax.set_yscale('log')
                if name == 'optimality':
                    ax.set_ylim(0, 5.2)
                if ax.lines:
                    ax.legend()
                else:
                    ax.text(.5, .5, 'No saved observations', ha='center', va='center', transform=ax.transAxes)
        fig.suptitle('N=5 per size; paired timing statistics are provided separately')
        fig.tight_layout()
        fig.savefig(folder / f'{name}.png', dpi=160)
        fig.savefig(folder / f'{name}.pdf')
        plt.close(fig)
    return matplotlib.__version__


def summarize(jobs, c, output):
    folder = output / 'reports'
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for j in jobs:
        path = output / 'jobs' / (j['job_id'] + '.json')
        row = dict(j, status='PENDING', certified_optimal=False)
        if path.exists():
            row.update(json.loads(path.read_text()))
        rows.append(row)
    checks = agreement(rows, c)
    write_csv(folder / 'agreement.csv', checks, ['instance_id', 'solver_configuration', 'rdp_value',
                                                'irbb_value', 'within_tolerance', 'exact_policy_values_equal'])
    if any(not r['within_tolerance'] for r in checks):
        raise ValueError('Certified corrected-RDP/IRBB disagreement; inspect reports/agreement.csv')
    write_csv(folder / 'runs.csv', rows)
    summaries, comparisons = [], []
    for dataset, suffix in [('original', 'A'), ('informative', 'B')]:
        for config, table in [('CPLEX-PaperStyle', '6'), ('CPLEX-Default', '7')]:
            table_rows, direct = [], []
            for m in sorted({j['tests'] for j in jobs if j['dataset'] == dataset}):
                groups = {}
                for alg in ('original', 'corrected', 'irbb'):
                    group = [r for r in rows if r['dataset'] == dataset and r['tests'] == m and
                             r['algorithm'] == alg and r['solver_configuration'] == ('none' if alg == 'irbb' else config)]
                    groups[alg] = group
                    s = dict(dataset=dataset, solver_configuration=config, algorithm=alg, M=m, **aggregate(group))
                    summaries.append(s)
                    table_rows.append(dict(s, OF=f"{s['optimal']}/{s['feasible']}"))
                r, i = aggregate(groups['corrected']), aggregate(groups['irbb'])
                p = dict(dataset=dataset, solver_configuration=config, M=m, **paired(groups['corrected'], groups['irbb']),
                         rdp_OF=f"{r['optimal']}/{r['feasible']}", irbb_OF=f"{i['optimal']}/{i['feasible']}",
                         rdp_timeouts=r['timeouts'], irbb_timeouts=i['timeouts'],
                         rdp_resource_exclusions=r['resource_exclusions'], irbb_resource_exclusions=i['resource_exclusions'],
                         rdp_median_all_optimal=r['median_time_optimal'], irbb_median_all_optimal=i['median_time_optimal'],
                         rdp_median_gap=r['median_gap'], irbb_median_gap=i['median_gap'],
                         rdp_gap_n=r['gap_n'], irbb_gap_n=i['gap_n'],
                         rdp_median_peak_mib=r['median_peak_mib'], irbb_median_peak_mib=i['median_peak_mib'])
                comparisons.append(p)
                direct.append(p)
            note = ('Means use optimal completed runs only; time n gives the observed subset. O/F=optimal/feasible, '
                    'out of five planned. Original O/F concerns its nominal defective model. Missing entries are unavailable. '
                    'IRBB appears in both configurations from one execution per instance. '
                    'This follows the paper table structure with N=5 and CPLEX; it is not a reproduction of the 50-instance Gurobi results.')
            columns = [('M','M'), ('algorithm','Method'), ('mean_time_optimal','Mean total (s)'),
                       ('mean_solver_time_optimal','Mean solver (s)'), ('OF','O/F'), ('time_n','Time n'),
                       ('mean_constraints','#c'), ('mean_variables','#v'), ('mean_irbb_nodes','IRBB nodes'),
                       ('mean_oracle_evaluations','Oracle evaluations')]
            write_table(folder, f'table{table}{suffix}', f'Table {table}{suffix}: {dataset}, {config}', columns, table_rows, note)
            columns = [('M','M'), ('rdp_mean_paired','RDP-Corrected mean (paired s)'),
                       ('irbb_mean_paired','IRBB mean (paired s)'), ('rdp_OF','RDP O/F'), ('irbb_OF','IRBB O/F'),
                       ('median_paired_speedup','Median paired speedup'), ('jointly_solved','Jointly solved'),
                       ('rdp_exclusive','RDP only'), ('irbb_exclusive','IRBB only')]
            write_table(folder, f'comparison_{dataset}_{config}', f'Paired comparison: {dataset}, {config}',
                        columns, direct, 'Both means and speedups use the identical jointly solved, timed pairs. '
                        'Exclusive counts indicate solved status of the other method; pending counterparts remain visible in coverage.csv. '
                        'All-optimal survivor medians, timeouts, resource exclusions, gaps and memory are separate in comparison_details.csv.')
    write_csv(folder / 'coverage.csv', summaries)
    write_csv(folder / 'comparison_details.csv', comparisons)
    write_csv(folder / 'gaps.csv', rows, ['job_id', 'dataset', 'tests', 'algorithm', 'solver_configuration',
              'status', 'bound_scope', 'best_feasible_objective', 'best_upper_bound', 'absolute_gap',
              'relative_gap', 'nominal_lower_bound', 'nominal_upper_bound', 'nominal_relative_gap'])
    plot_version = figures(folder, summaries)
    (folder / 'summary.json').write_text(json.dumps(dict(instances_per_size=5, planned_jobs=len(jobs),
        saved_jobs=sum(r['status'] != 'PENDING' for r in rows), agreement_checks=len(checks),
        matplotlib_version=plot_version, note='No timings or outcomes are imputed for missing executions.'), indent=2) + '\n')
    print(f'Saved tables, paired comparisons, coverage, gaps and PNG/PDF figures to {folder}')
