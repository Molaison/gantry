"""The command and output contract for a user-supplied predictor."""
import re
import shutil
from pathlib import Path

METHOD = "external-pdb"
EXECUTABLE = "gantry-predict"


def resolve(name):
    if name.lower() not in (METHOD, "external"):
        raise ValueError(f"unknown method {name!r}; available: {METHOD}")
    return METHOD


def read_fasta(path):
    """Read one named protein; keep the identifier safe as a path component."""
    lines = path.read_text(encoding="ascii").splitlines()
    if not lines or not re.fullmatch(r">[A-Za-z0-9][A-Za-z0-9_.-]*", lines[0]):
        raise ValueError("expected a FASTA header like >demo (one ID, no description)")
    sequence = "".join(line.strip() for line in lines[1:]).upper()
    if not re.fullmatch(r"[A-Z]+", sequence):
        raise ValueError("expected one nonempty protein sequence of residue letters A-Z")
    return lines[0][1:], f"{lines[0]}\n{sequence}\n"


def command(output):
    found = shutil.which(EXECUTABLE)
    executable = str(Path(found).absolute()) if found else EXECUTABLE
    return [executable, "--input", ".gantry/input.fasta",
            "--out-dir", str(output), "--device", "cpu"]


def coordinate(root, directory, identifier):
    path = directory / identifier / "structure.pdb"
    artifact = root / path
    if not artifact.resolve().is_relative_to(root / directory) or not artifact.is_file():
        raise ValueError(f"adapter did not deliver {path} inside the attempt directory")
    with artifact.open("rb") as handle:
        if not any(line.startswith(b"ATOM  ") for line in handle):
            raise ValueError(f"no PDB atom record in {path}")
    return str(path)
