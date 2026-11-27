"""Recover the historical reference CSV from the user's Supplementary_material_rev3.pdf."""
import argparse
import csv
import hashlib
import io
import subprocess
from pathlib import Path

EXPECTED = "fec75a5799a8aa84d6af7bc06c6a4b8d2b8747aa8e1896267f8e3e72898851ff"


def extract(pdf):
    text = subprocess.check_output(["pdftotext", "-layout", str(pdf.resolve()), "-"], text=True)
    table = text.split("Table 3: Results of the sequential extended oil wildcatter", 1)[1]
    lines = [line.split() for line in table.splitlines() if line.split()][:12]
    data = [row for row in lines if len(row) == 19 and row[0].isdigit()]
    if [r[0] for r in data] != list("12345678"):
        raise ValueError("Unexpected Table 3 layout")
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["method", "M", "published_total_text", "published_solver_text", "published_optimal",
                     "published_feasible", "published_RR_text", "published_constraints_text", "published_variables_text"])
    for index, method in enumerate(("rdp", "rjt", "dp_milp")):
        for row in data:
            start = 1 + 6 * index
            total, solver, counts, rr, constraints, variables = row[start:start + 6]
            writer.writerow([method, row[0], total, solver, *counts.split("/"), rr, constraints, variables])
    output = buf.getvalue().encode()
    if hashlib.sha256(output).hexdigest() != EXPECTED:
        raise ValueError("Reference differs from the archived transcription")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    data = extract(parser.parse_args().pdf)
    path = Path(__file__).with_name("PublishedTable3.csv")
    if path.exists() and path.read_bytes() != data:
        raise FileExistsError(path)
    if not path.exists():
        path.write_bytes(data)
    print(path.name, EXPECTED)
