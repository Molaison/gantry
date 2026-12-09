# Gantry

Gantry is a local structure-prediction runner for researchers who run a predictor from the shell. Instead of reconstructing a prediction from shell history and loose PDB files, keep the input FASTA, command, and attempt logs together. Preview the CPU command before installing a model, retry without overwriting a failed attempt, and find the delivered PDB with `gantry catalog`.

[Install and try a preview](#install-and-try-a-preview) · [Run an adapter](#run-an-adapter)

## Install and try a preview

From this checkout, on Unix with Python 3.10 or newer, install into your Python environment:

```sh
python -m pip install .
```

This example needs no model, weights, or scheduler. Start with unused workspace and run directory names. The input is **one protein record**: a filename-safe ID (no description), followed by residue letters.

```console
$ printf '>demo\nA\n' > input.fasta
$ gantry prepare --input input.fasta --output workspace
prepared: demo
$ gantry methods external
external-pdb
$ gantry run external-pdb --input workspace --output predictions --dry-run
preview: demo (external-pdb, local CPU)
gantry-predict --input .gantry/input.fasta --out-dir attempts/1 --device cpu
$ gantry status predictions
{
  "method": "external-pdb",
  "task": "demo",
  "state": "planned",
  "attempt_count": 0
}
$ gantry catalog predictions
[]
```

The preview saved the FASTA snapshot and plan under `predictions/.gantry/`. It did not launch a process or produce coordinates. The input and output paths in the printed command are relative to `predictions/`.

## Run an adapter

Put an executable named `gantry-predict` on `PATH`. It must accept `--input FASTA --out-dir DIR --device cpu` and, on success, write `DIR/<FASTA-ID>/structure.pdb` and exit zero. Gantry launches it from the run directory and captures stdout and stderr in `attempts/<number>/adapter.log`. You supply the adapter, predictor, and weights.

```sh
gantry run external-pdb --input workspace --output predictions
gantry status predictions --tasks
gantry catalog predictions --format tsv
```

| Recorded state | What you can do |
| --- | --- |
| `planned` or `failed` | Run the command without `--dry-run`. Gantry records each attempt separately, including its command and any launch error. |
| `running` | Use `status --tasks` to find the attempt and log. If Gantry was interrupted, check whether the adapter is still active; Gantry does not resume or relaunch an uncertain attempt. |
| `succeeded` | Read the catalog for the run-relative PDB path. Gantry checks for an `ATOM` record, not prediction quality. |

Each run directory holds one FASTA snapshot. Use a new directory for changed input. Gantry does not schedule jobs (Jobyard) or curate structures (Struct Atlas).

**Check the installation:** `sh tests/01_smoke.sh` exercises the installed CLI, including a failed attempt and successful retry with a fixture adapter. The fixture checks file delivery, not model inference.
