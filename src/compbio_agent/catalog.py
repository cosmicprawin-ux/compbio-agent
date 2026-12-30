"""Bounded, hash-checked retrieval from a local, explicitly supplied skill catalog.

Each skill resolves within its owning catalog. Skill passages are procedural
guidance; they do not establish the validity of a scientific result or paper.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any, Iterable


_STOP_WORDS = frozenset(
    "a an and are as at be by can could do does for from get have how i in is it "
    "its may me my of on or please run should so that the their them there these "
    "they this to use using was we what when where which who will with would you your".split()
)

# Irregular plural/scientific forms normalized before suffix stemming.
_IRREGULAR_STEMS = {
    "analyses": "analysis",
    "matrices": "matrix",
    "indices": "index",
    "vertices": "vertex",
    "criteria": "criterion",
    "spectra": "spectrum",
    "equilibria": "equilibrium",
    "minima": "minimum",
    "maxima": "maximum",
    "axes": "axis",
    "bases": "basis",
}

# Targeted domain/tool aliases mapping unambiguous terms to owning skill IDs.
_METHOD_ALIASES: dict[str, tuple[str, ...]] = {
    "mbar": ("free-energy-bar-audit", "umbrella-overlap-reweighting"),
    "pymbar": ("free-energy-bar-audit", "umbrella-overlap-reweighting"),
    "wham": ("umbrella-overlap-reweighting",),
    "fep": ("alchemical-free-energy-setup", "relative-binding-cycle-validation", "free-energy-bar-audit"),
    "lomap": ("alchemical-free-energy-setup", "relative-binding-cycle-validation"),
    "abfe": ("absolute-binding-restraint-validation", "alchemical-free-energy-setup"),
    "rbfe": ("relative-binding-cycle-validation", "alchemical-free-energy-setup"),
    "ti": ("amber-ti-output-review", "alchemical-free-energy-setup"),
    "mmpbsa": ("endpoint-mmpbsa-mmgbsa-review", "endpoint-binding-energy-execution"),
    "mmgbsa": ("endpoint-mmpbsa-mmgbsa-review", "endpoint-binding-energy-execution"),
    "conformal": ("protein-candidate-uncertainty-calibration", "qsar-applicability-calibration-review"),
    "deseq2": ("bulk-rnaseq-differential-expression", "bulk-rnaseq-transcript-aware-import"),
    "edger": ("bulk-rnaseq-differential-expression",),
    "salmon": ("bulk-rnaseq-quantification-handoff", "bulk-rnaseq-transcript-aware-import"),
    "scanpy": ("single-cell-normalization-clustering", "single-cell-integration-validation"),
    "soupx": ("single-cell-soupx-ambient-correction",),
    "celltypist": ("single-cell-celltypist-external-annotation",),
    "vina": ("vina-receptor-intake", "vina-ligand-curation", "docking-evidence-review"),
    "autodock": ("vina-receptor-intake", "vina-ligand-curation", "docking-evidence-review"),
    "meeko": ("vina-ligand-curation", "vina-receptor-intake"),
    "haddock": ("protein-protein-docking-intake", "protein-peptide-docking-intake"),
    "haddock3": ("protein-protein-docking-intake", "protein-peptide-docking-intake"),
    "diffdock": ("diffdock-ligand-docking",),
    "gmx": ("gromacs-continuation", "gromacs-production", "gromacs-equilibration", "gromacs-system-preparation"),
    "mdrun": ("gromacs-continuation", "gromacs-production", "gromacs-equilibration"),
    "cpi": ("gromacs-continuation",),
    "tpr": ("gromacs-continuation", "gromacs-production"),
    "cpptraj": ("trajectory-analysis", "trajectory-contact-occupancy", "trajectory-hydrogen-bonds-water-bridges"),
    "pmemd": ("amber-production", "amber-restart", "amber-equilibration"),
    "sander": ("amber-minimization", "amber-equilibration", "amber-production"),
    "openmm": ("openmm-system-preparation", "openmm-minimization-equilibration", "openmm-production", "openmm-restart", "ligand-forcefield-coverage"),
    "pdbfixer": ("openmm-system-preparation",),
    "plumed": ("plumed-collective-variable-audit",),
    "molprobity": ("structure-quality-molprobity-audit",),
    "foldseek": ("foldseek-structural-homology-search",),
    "alphamissense": ("afdb-alphamissense-api-lookup",),
    "alphagenome": ("alphagenome-regulatory-variant-review",),
    "kinome": ("alphafold-kinome-phosphorylation-review",),
    "alphafoldkinome": ("alphafold-kinome-phosphorylation-review",),
    "afk": ("alphafold-kinome-phosphorylation-review",),
    "phosphosite": ("alphafold-kinome-phosphorylation-review",),
    "txgemma": ("txgemma-therapeutic-property-triage",),
    "cellgemma": ("cellgemma-single-cell-perturbation",),
    "gnina": ("gnina-ml-docking-vs-physics-audit",),
    "posebusters": ("gnina-ml-docking-vs-physics-audit",),
    "mmseqs2": ("msa-generation-mmseqs2-colabfold",),
    "colabfoldsearch": ("msa-generation-mmseqs2-colabfold",),
    "openalex": ("literature-and-citation-verification",),
    "retraction": ("literature-and-citation-verification",),
    "crossref": ("literature-and-citation-verification",),
    "af3": ("alphafold3-prediction-workflow", "alphafold3-input-review"),
    "alphafold3": ("alphafold3-prediction-workflow", "alphafold3-input-review"),
    "af2": ("alphafold2-prediction-workflow",),
    "boltz2": ("boltz2-prediction-workflow", "boltz2-input-review"),
    "boltz": ("boltz2-prediction-workflow", "boltz2-input-review"),
    "boltzgen": ("boltzgen-binder-design",),
    "chai1": ("chai1-prediction-workflow", "chai1-input-review"),
    "colabfold": ("colabfold-prediction-workflow",),
    "esmfold": ("esmfold-prediction-workflow", "esmfold2-prediction-workflow"),
    "plddt": ("afdb-confidence-review", "predicted-structure-evidence", "alphafold3-prediction-workflow"),
    "iptm": ("alphafold3-prediction-workflow", "boltz2-prediction-workflow", "predicted-structure-evidence"),
    "pae": ("afdb-confidence-review", "predicted-structure-evidence", "structure-confidence-pairing"),
    "rfdiffusion": ("rfdiffusion-backbone-design", "rfdiffusion-aa-ligand-design", "rfdiffusion2-active-site-design", "rfdiffusion3-all-atom-design"),
    "rfdiffusion3": ("rfdiffusion3-all-atom-design",),
    "rfd3": ("rfdiffusion3-all-atom-design",),
    "ligandmpnn": ("ligandmpnn-sequence-design",),
    "esm2": ("esm2-model-basics", "esm2-residue-embeddings"),
    "esm3": ("esm3-model-basics",),
    "ddg": ("protein-mutation-ddg-curation-and-evaluation", "ppi-mutation-affinity-evidence", "protein-folding-stability-evidence", "mutation-prediction-cohort-replay"),
    "pka": ("continuum-pka-propka-delphi-review", "protein-protonation-state-assessment", "amber-constant-ph-validation", "continuum-electrostatics-energy-review"),
    "propka": ("continuum-pka-propka-delphi-review", "protein-protonation-state-assessment", "ligand-protonation-and-tautomers"),
    "delphi": ("continuum-pka-propka-delphi-review", "continuum-electrostatics-energy-review", "electrostatic-potential-grid-validation"),
    "delphipka": ("continuum-pka-propka-delphi-review",),
    "pymol": ("pymol-headless-render",),
    "chimerax": ("chimerax-headless-render",),
    "vmd": ("vmd-headless-render",),
    "slurm": ("palmetto-slurm-jobs", "scientific-job-lifecycle"),
    "sbatch": ("palmetto-slurm-jobs", "scientific-job-lifecycle"),
    "squeue": ("palmetto-slurm-jobs", "scientific-job-lifecycle"),
    "sacct": ("palmetto-slurm-jobs", "scientific-job-lifecycle"),
    "a100": ("palmetto-slurm-jobs",),
    "h100": ("palmetto-slurm-jobs",),
    "h200": ("palmetto-slurm-jobs",),
    "work1": ("palmetto-slurm-jobs",),
    "icelake": ("palmetto-slurm-jobs",),
    "viennarna": ("rna-secondary-structure-ensemble-computation",),
    "rmsd": ("trajectory-analysis", "small-molecule-pose-qa", "docking-pose-frame-readback"),
    "itc": ("itc-binding-isotherm-review",),
    "saxs": ("saxs-fit-review",),
    "hdx": ("hdx-ms-peptide-uptake-review",),
    "nmr": ("nmr-chemical-shift-mapping", "nmr-ensemble-restraint-review"),
    "gaff2": ("gaff2-ligand-parameterization",),
    "micromamba": ("environment-isolation-and-packaging-setup",),
    "mamba": ("environment-isolation-and-packaging-setup",),
    "apptainer": ("environment-isolation-and-packaging-setup",),
    "singularity": ("environment-isolation-and-packaging-setup",),
    "spack": ("environment-isolation-and-packaging-setup",),
    "lmod": ("environment-isolation-and-packaging-setup",),
    "gguf": ("compbio-agent-onboarding-and-serving",),
    "llamacpp": ("compbio-agent-onboarding-and-serving",),
    "ollama": ("compbio-agent-onboarding-and-serving",),
    "lmstudio": ("compbio-agent-onboarding-and-serving",),
    "mlxlm": ("compbio-agent-onboarding-and-serving",),
    "eula": ("licensed-compbio-software-navigation",),
    "schrodinger": ("licensed-compbio-software-navigation",),
    "maestro": ("licensed-compbio-software-navigation",),
}

# Lightweight query-time synonym expansion (applied with reduced weight).
_QUERY_SYNONYMS: dict[str, tuple[str, ...]] = {
    "mbar": ("free", "energy", "bar", "reweighting", "overlap"),
    "pymbar": ("free", "energy", "bar", "reweighting", "overlap"),
    "gmx": ("gromacs",),
    "mdrun": ("gromacs", "production", "continuation"),
    "cpi": ("checkpoint", "continuation", "gromacs"),
    "tpr": ("gromacs", "checkpoint", "continuation"),
    "af3": ("alphafold3",),
    "af2": ("alphafold2",),
    "boltz": ("boltz2",),
    "boltzgen": ("binder", "design", "all-atom"),
    "rfd3": ("rfdiffusion3", "all-atom", "diffusion", "foundry"),
    "kinome": ("phosphorylation", "kinase", "substrate", "ser", "thr"),
    "chai": ("chai1",),
    "ddg": ("binding", "affinity", "stability", "mutation"),
    "pka": ("protonation", "electrostatics", "constant", "ph"),
    "propka": ("protonation", "pka"),
    "delphi": ("electrostatics", "continuum", "potential"),
    "fep": ("alchemical", "free", "energy", "perturbation"),
    "lomap": ("alchemical", "perturbation", "relative", "binding"),
    "wham": ("umbrella", "reweighting", "overlap"),
    "pmf": ("umbrella", "free", "energy"),
    "mmpbsa": ("endpoint", "binding", "energy", "mmgbsa"),
    "mmgbsa": ("endpoint", "binding", "energy", "mmpbsa"),
    "deseq2": ("differential", "expression", "rnaseq"),
    "edger": ("differential", "expression", "rnaseq"),
    "salmon": ("quantification", "rnaseq", "transcript"),
    "scanpy": ("single", "cell", "clustering", "normalization"),
    "conformal": ("uncertainty", "calibration"),
    "plddt": ("confidence", "predicted", "structure"),
    "iptm": ("confidence", "interface", "complex"),
    "pae": ("confidence", "alignment", "error"),
    "vina": ("docking", "ligand", "receptor"),
    "autodock": ("vina", "docking"),
    "meeko": ("vina", "ligand", "docking"),
    "cpptraj": ("trajectory", "amber", "analysis"),
    "pmemd": ("amber", "production", "restart"),
    "sbatch": ("slurm", "job", "submission"),
    "squeue": ("slurm", "job", "status"),
    "sacct": ("slurm", "job", "accounting"),
    "gpu": ("slurm", "job"),
    "lincs": ("constraint", "equilibration", "gromacs"),
    "exploding": ("minimization", "equilibration", "timestep"),
    "blowup": ("minimization", "equilibration", "timestep"),
}

_PROTECTED_SUFFIX_ENDINGS = ("ss", "us", "is", "ics", "os", "as")
_OPS_QUERY_TERMS = frozenset(
    "palmetto slurm sbatch squeue sacct cluster hpc partition work1 a100 h100 h200 "
    "icelake ssh execute execution submit submission receipt receipts lifecycle "
    "handoff queue job jobs gpu scratch module conda preflight "
    "install installer mamba micromamba pip uv venv apptainer singularity docker "
    "container spack lmod cmake nvcc gguf llamacpp doctor onboarding license licensed eula".split()
)
_COMPOUND_RE = re.compile(r"[a-z0-9]+(?:[-_/][a-z0-9]+)+")
_ALPHA_DIGIT_RE = re.compile(r"^([a-z]{3,})([0-9]{1,2})$")
_HEADING_RE = re.compile(r"^#{1,3}\s+(.+)$")


def _normalize_text(value: str) -> str:
    text = value.lower()
    for src, dst in (("δδg", " ddg "), ("ΔΔg", " ddg "), ("∆∆g", " ddg "),
                     ("δg", " dg "), ("–", "-"), ("—", "-"), ("−", "-")):
        if src in text:
            text = text.replace(src, dst)
    return text


def _stem(token: str) -> str:
    if token in _IRREGULAR_STEMS:
        return _IRREGULAR_STEMS[token]
    if len(token) <= 4 or token.isdigit():
        return token
    if token.endswith("ies") and len(token) >= 6:
        return token[:-3] + "y"
    if token.endswith("ches") or token.endswith("shes") or token.endswith("xes") or token.endswith("zes"):
        return token[:-2]
    if token.endswith("s") and not token.endswith(_PROTECTED_SUFFIX_ENDINGS):
        token = token[:-1]
    if len(token) >= 7 and token.endswith("ing"):
        base = token[:-3]
        if len(base) >= 4:
            if len(base) >= 2 and base[-1] == base[-2] and base[-1] not in "lsz":
                base = base[:-1]
            return base
    if len(token) >= 7 and token.endswith("tion"):
        return token[:-4] + "t"
    if len(token) >= 7 and token.endswith("ed") and not token.endswith("eed"):
        base = token[:-2]
        if len(base) >= 4:
            return base
    return token


def _token_list(value: str) -> list[str]:
    """Tokenize with compound/hyphen normalization and lightweight stemming."""
    text = _normalize_text(value)
    out: list[str] = []
    # Emit joined compound forms (e.g. mm-pbsa -> mmpbsa, boltz-2 -> boltz2, alpha-fold-3 -> alphafold3).
    for match in _COMPOUND_RE.finditer(text):
        parts = re.split(r"[-_/]+", match.group(0))
        if 2 <= len(parts) <= 4:
            joined = "".join(parts)
            if 3 <= len(joined) <= 24 and joined not in _STOP_WORDS:
                out.append(joined)
            # Also emit adjacent pairs for 3-part compounds (e.g. alpha-fold-3 -> alphafold, fold3).
            if len(parts) == 3:
                for pair in (parts[0] + parts[1], parts[1] + parts[2]):
                    if 3 <= len(pair) <= 20 and pair not in _STOP_WORDS:
                        out.append(pair)
    for raw in re.findall(r"[a-z0-9]+", text):
        if raw in _STOP_WORDS:
            continue
        out.append(raw)
        stemmed = _stem(raw)
        if stemmed != raw and stemmed not in _STOP_WORDS:
            out.append(stemmed)
        m = _ALPHA_DIGIT_RE.match(raw)
        if m:
            prefix = m.group(1)
            if prefix not in _STOP_WORDS:
                out.append(prefix)
    return out


def _tokens(value: str) -> set[str]:
    return set(_token_list(value))


def _raw_tokens(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", _normalize_text(value))) - _STOP_WORDS


def _strip_frontmatter(text: str) -> tuple[str, int]:
    """Return (body_without_frontmatter, body_start_line_index)."""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for idx in range(1, min(len(lines), 40)):
            if lines[idx].strip() == "---":
                return "\n".join(lines[idx + 1:]), idx + 1
    return text, 0


@dataclass(frozen=True)
class CatalogRoot:
    """Local ownership for an independently versioned catalog."""

    name: str
    path: Path
    sha256: str


@dataclass
class _IndexedDoc:
    title_tf: Counter[str]
    meta_tf: Counter[str]
    desc_tf: Counter[str]
    body_tf: Counter[str]
    title_len: int
    meta_len: int
    desc_len: int
    body_len: int
    all_terms: frozenset[str]


def _relative_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError("Catalog paths must be nonempty relative paths")
    if ".." in Path(relative).parts:
        raise ValueError("Catalog path traversal is forbidden")
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError("Catalog path escapes skills root")
    return candidate


def _split_heading_chunks(lines: list[str], body_start: int) -> list[tuple[int, int, str, bool]]:
    """Split a Markdown file into heading-aware chunks with exact 0-based [start, end) line ranges.

    Returns tuples of (start_idx, end_idx_exclusive, chunk_text, is_frontmatter).
    """
    chunks: list[tuple[int, int, str, bool]] = []
    if body_start > 0:
        fm_text = "\n".join(lines[:body_start])
        if fm_text.strip():
            chunks.append((0, body_start, fm_text, True))
    # Partition body lines into sections at Markdown headings (#, ##, ###).
    sections: list[tuple[int, int]] = []
    sec_start = body_start
    for idx in range(body_start, len(lines)):
        if idx > sec_start and _HEADING_RE.match(lines[idx]):
            sections.append((sec_start, idx))
            sec_start = idx
    if sec_start < len(lines):
        sections.append((sec_start, len(lines)))

    max_lines = 16
    max_chars = 2400
    for start, end in sections:
        section_lines = lines[start:end]
        joined = "\n".join(section_lines)
        if not joined.strip():
            continue
        if len(section_lines) <= max_lines and len(joined) <= max_chars:
            chunks.append((start, end, joined, False))
            continue
        # Sub-chunk large sections cleanly at line/paragraph boundaries.
        sub_start = start
        acc_lines: list[str] = []
        acc_len = 0
        for idx in range(start, end):
            line = lines[idx]
            add_len = len(line) + (1 if acc_lines else 0)
            if acc_lines and (len(acc_lines) >= max_lines or acc_len + add_len > max_chars):
                chunk_text = "\n".join(acc_lines)
                if chunk_text.strip():
                    chunks.append((sub_start, idx, chunk_text, False))
                sub_start = idx
                acc_lines = [line]
                acc_len = len(line)
            else:
                acc_lines.append(line)
                acc_len += add_len
        if acc_lines:
            chunk_text = "\n".join(acc_lines)
            if chunk_text.strip():
                chunks.append((sub_start, end, chunk_text, False))
    return chunks


def _trim_chunk_cleanly(text: str, maximum: int = 2400) -> str:
    if len(text) <= maximum:
        return text
    window = text[:maximum]
    # Prefer cutting at a newline, then sentence end, then whitespace boundary.
    for sep in ("\n", ". ", "; ", " "):
        pos = window.rfind(sep)
        if pos >= int(maximum * 0.65):
            return window[:pos + (1 if sep == ". " else 0)].rstrip()
    return window


class SkillCatalog:
    """Unified lookup while keeping file resolution and pin checks local to each owner."""

    def __init__(self, root: str | Path, include_palmetto: bool = False, expected: str | None = None,
                 *, agent_root: str | Path | None = None, agent_expected: str | None = None):
        self.include_palmetto = include_palmetto
        self.entries: dict[str, dict[str, Any]] = {}
        self._owners: dict[str, CatalogRoot] = {}
        self.catalogs: dict[str, CatalogRoot] = {}
        self._nav_aliases: dict[str, list[str]] = {}
        self._workflows: list[dict[str, Any]] | None = None
        self._index: dict[str, _IndexedDoc] | None = None
        self._idf: dict[str, float] = {}
        self._avg_lens: dict[str, float] = {"title": 1.0, "meta": 1.0, "desc": 1.0, "body": 1.0}
        self._add_catalog("scientific", root, expected, {"scientific"} if agent_root is not None else None)
        if agent_root is not None:
            agent_dir = Path(agent_root).expanduser().resolve(strict=True)
            science_dir = self.catalogs["scientific"].path
            if agent_dir.is_relative_to(science_dir) or science_dir.is_relative_to(agent_dir):
                raise ValueError("Scientific and Agent catalogs must have separate, non-overlapping roots")
            self._add_catalog("agent", agent_root, agent_expected, {"execution", "palmetto"})

    def _add_catalog(self, name: str, root: str | Path, expected: str | None, layers: set[str] | None) -> None:
        directory = Path(root).expanduser().resolve(strict=True)
        index = _relative_path(directory, "catalog.json")
        if not index.is_file() or index.stat().st_size > 8_000_000:
            raise ValueError(f"Missing or oversized {name} catalog")
        with index.open("rb") as stream:
            raw_catalog = stream.read(8_000_001)
        if len(raw_catalog) > 8_000_000:
            raise ValueError(f"Oversized {name} catalog")
        pin = hashlib.sha256(raw_catalog).hexdigest()
        if expected is not None and pin != expected:
            raise ValueError(f"Pinned skills catalog hash mismatch ({name}); adopt a new release explicitly")
        data = json.loads(raw_catalog)
        if not isinstance(data, dict) or data.get("schema_version", data.get("schema")) != 1:
            raise ValueError(f"Expected skill catalog schema 1 ({name})")
        entries = data.get("entries")
        if not isinstance(entries, list) or len(entries) > 20_000:
            raise ValueError(f"Invalid or oversized catalog entries ({name})")
        owner = CatalogRoot(name, directory, pin)
        for item in entries:
            if not isinstance(item, dict):
                raise ValueError("Catalog entry must be an object")
            item = dict(item, catalog=name)
            skill_id = item.get("id")
            if not isinstance(skill_id, str) or not skill_id or len(skill_id) > 200:
                raise ValueError("Invalid skill ID")
            if skill_id in self.entries:
                raise ValueError(f"Duplicate skill ID: {skill_id}")
            if layers is not None and item.get("layer") not in layers:
                raise ValueError(f"Skill {skill_id} has a layer outside the {name} catalog")
            _relative_path(directory, item.get("path", ""))
            if not re.fullmatch(r"[0-9a-fA-F]{64}", str(item.get("sha256", ""))):
                raise ValueError(f"Missing SHA-256: {skill_id}")
            item["sha256"] = item["sha256"].lower()
            self.entries[skill_id] = item
            self._owners[skill_id] = owner
        self.catalogs[name] = owner
        self._load_navigation_aliases(directory, name)

    def _load_navigation_aliases(self, directory: Path, catalog_name: str) -> None:
        """Load optional navigation/skills.json aliases, filtering repeated boilerplate headings."""
        try:
            nav_path = _relative_path(directory, "navigation/skills.json")
        except ValueError:
            return
        if not nav_path.is_file() or nav_path.stat().st_size > 8_000_000:
            return
        try:
            data = json.loads(nav_path.read_bytes())
        except (OSError, ValueError, UnicodeError):
            return
        skills = data.get("skills") if isinstance(data, dict) else None
        if not isinstance(skills, list):
            return
        # Count alias frequency across skills in this catalog so boilerplate H2s are stripped.
        alias_df: Counter[str] = Counter()
        raw_per_skill: dict[str, list[str]] = {}
        for row in skills:
            if not isinstance(row, dict):
                continue
            sid = row.get("id")
            if not isinstance(sid, str) or sid not in self.entries or self._owners[sid].name != catalog_name:
                continue
            collected: list[str] = []
            display = row.get("display_name")
            if isinstance(display, str) and display.strip():
                collected.append(display.strip())
            aliases = row.get("search_aliases")
            if isinstance(aliases, list):
                seen_local: set[str] = set()
                for alias in aliases:
                    if isinstance(alias, str) and alias.strip():
                        norm = alias.strip().lower()
                        if norm not in seen_local:
                            seen_local.add(norm)
                            alias_df[norm] += 1
                            collected.append(alias.strip())
            raw_per_skill[sid] = collected
        for sid, items in raw_per_skill.items():
            kept = [a for a in items if alias_df.get(a.lower(), 0) < 4]
            if kept:
                self._nav_aliases[sid] = kept

    def _ensure_index(self) -> None:
        if self._index is not None:
            return
        docs: dict[str, _IndexedDoc] = {}
        df: Counter[str] = Counter()
        totals = {"title": 0, "meta": 0, "desc": 0, "body": 0}
        for skill_id, item in self.entries.items():
            title_text = " ".join(str(item.get(k, "")) for k in ("id", "name"))
            kw_raw = item.get("keywords")
            if isinstance(kw_raw, (list, tuple)):
                kw_text = " ".join(str(x) for x in kw_raw)
            elif kw_raw:
                kw_text = str(kw_raw)
            else:
                kw_text = ""
            nav_text = " ".join(self._nav_aliases.get(skill_id, ()))
            meta_text = " ".join([
                str(item.get("topic", "")),
                str(item.get("family", "")),
                str(item.get("subject", "")),
                kw_text,
                nav_text,
            ])
            desc_text = str(item.get("description", ""))
            body_text = ""
            try:
                loaded = self.load(skill_id)
                stripped, _ = _strip_frontmatter(loaded["text"])
                # Emphasize Markdown headings inside the body gently.
                headings = " ".join(m.group(1) for line in stripped.splitlines() if (m := _HEADING_RE.match(line)))
                body_text = stripped + ("\n" + headings if headings else "")
            except (OSError, ValueError, UnicodeError):
                body_text = ""
            title_toks = _token_list(title_text)
            meta_toks = _token_list(meta_text)
            desc_toks = _token_list(desc_text)
            body_toks = _token_list(body_text)
            title_tf = Counter(title_toks)
            meta_tf = Counter(meta_toks)
            desc_tf = Counter(desc_toks)
            body_tf = Counter(body_toks)
            all_terms = frozenset(title_tf) | frozenset(meta_tf) | frozenset(desc_tf) | frozenset(body_tf)
            for term in all_terms:
                df[term] += 1
            doc = _IndexedDoc(
                title_tf=title_tf, meta_tf=meta_tf, desc_tf=desc_tf, body_tf=body_tf,
                title_len=max(1, len(title_toks)), meta_len=max(1, len(meta_toks)),
                desc_len=max(1, len(desc_toks)), body_len=max(1, len(body_toks)),
                all_terms=all_terms,
            )
            docs[skill_id] = doc
            totals["title"] += doc.title_len
            totals["meta"] += doc.meta_len
            totals["desc"] += doc.desc_len
            totals["body"] += doc.body_len
        n_docs = max(1, len(docs))
        self._avg_lens = {k: max(1.0, v / n_docs) for k, v in totals.items()}
        self._idf = {term: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5)) for term, freq in df.items()}
        self._index = docs

    def _term_idf(self, term: str) -> float:
        if term in self._idf:
            return self._idf[term]
        n_docs = max(1, len(self.entries))
        return math.log(1.0 + (n_docs + 0.5) / 0.5)

    def _bm25_field(self, tf: int, doc_len: int, avg_len: float, k1: float = 1.2, b: float = 0.6) -> float:
        if tf <= 0:
            return 0.0
        denom = tf + k1 * (1.0 - b + b * (doc_len / avg_len))
        return (tf * (k1 + 1.0)) / denom

    def _normalize_boost_terms(self, boost_terms: str | Iterable[str] | None) -> set[str]:
        if boost_terms is None:
            return set()
        if isinstance(boost_terms, str):
            return _tokens(boost_terms[:4000])
        tokens: set[str] = set()
        for entry in boost_terms:
            if isinstance(entry, str) and entry.strip():
                tokens.update(_tokens(entry[:400]))
        return tokens

    def search(self, query: str, layer: str | None = None, limit: int = 8, *,
               boost_terms: str | Iterable[str] | None = None,
               min_score: float | None = None) -> list[dict]:
        if not isinstance(query, str):
            raise TypeError("query must be text")
        query = query[:16_000]
        limit = max(0, min(int(limit), 32))
        primary_terms = _tokens(query)
        if not primary_terms or not limit:
            return []
        self._ensure_index()
        assert self._index is not None

        # Build query term weights: primary query tokens get 1.0, expanded synonyms get 0.45.
        term_weights: dict[str, float] = {t: 1.0 for t in primary_terms}
        for term in list(primary_terms):
            for syn in _QUERY_SYNONYMS.get(term, ()):
                for syn_tok in _tokens(syn):
                    if syn_tok not in term_weights:
                        term_weights[syn_tok] = 0.45

        # Map method alias hits to target skill IDs.
        alias_hits: Counter[str] = Counter()
        for term in primary_terms:
            for target_id in _METHOD_ALIASES.get(term, ()):
                alias_hits[target_id] += 1

        boost_set = self._normalize_boost_terms(boost_terms)
        query_lower = query.lower()
        query_words = set(query_lower.split())
        query_stripped = query_lower.strip()
        prefers_scientific = (layer is None) and not bool(primary_terms & _OPS_QUERY_TERMS)

        avg_title = self._avg_lens["title"]
        avg_meta = self._avg_lens["meta"]
        avg_desc = self._avg_lens["desc"]
        avg_body = self._avg_lens["body"]

        candidates = []
        for skill_id, item in self.entries.items():
            if item.get("layer") == "palmetto" and not self.include_palmetto:
                continue
            if layer is not None and item.get("layer") != layer:
                continue
            doc = self._index[skill_id]
            exact = 1 if (skill_id.lower() in query_words or skill_id.lower() == query_stripped) else 0
            bm25_score = 0.0
            title_hits = 0
            matched_primary = 0
            idf_cov = 0.0
            for term, q_weight in term_weights.items():
                if term not in doc.all_terms:
                    continue
                idf = self._term_idf(term)
                t_tf = doc.title_tf.get(term, 0)
                m_tf = doc.meta_tf.get(term, 0)
                d_tf = doc.desc_tf.get(term, 0)
                b_tf = doc.body_tf.get(term, 0)
                field_score = (
                    3.2 * self._bm25_field(t_tf, doc.title_len, avg_title, k1=1.2, b=0.4)
                    + 2.2 * self._bm25_field(m_tf, doc.meta_len, avg_meta, k1=1.2, b=0.5)
                    + 1.5 * self._bm25_field(d_tf, doc.desc_len, avg_desc, k1=1.2, b=0.6)
                    + 0.9 * self._bm25_field(b_tf, doc.body_len, avg_body, k1=1.4, b=0.7)
                )
                bm25_score += q_weight * idf * field_score
                if q_weight >= 1.0:
                    matched_primary += 1
                    idf_cov += idf
                    if t_tf > 0 or m_tf > 0:
                        title_hits += 1

            alias_bonus = 24.0 * alias_hits.get(skill_id, 0)
            base_score = bm25_score + alias_bonus
            if base_score <= 0.0 and not exact:
                continue
            if prefers_scientific and item.get("layer") == "scientific":
                base_score *= 1.15

            # Apply session/engine boost only to candidates that matched the query.
            boost_bonus = 0.0
            if boost_set:
                for bterm in boost_set:
                    if bterm in doc.title_tf or bterm in doc.meta_tf:
                        boost_bonus += 8.0 * self._term_idf(bterm)
                    elif bterm in doc.desc_tf:
                        boost_bonus += 3.0 * self._term_idf(bterm)
                    elif bterm in doc.body_tf:
                        boost_bonus += 1.2 * self._term_idf(bterm)

            total_score = 100.0 * exact + base_score + boost_bonus
            candidates.append((total_score, base_score + boost_bonus, exact, title_hits, matched_primary, idf_cov, skill_id, item))

        if not candidates:
            return []

        # Apply relevance floor to drop accidental low-signal junk on full catalogs.
        if min_score is not None:
            floor = float(min_score)
            filtered = [row for row in candidates if row[2] == 1 or row[0] >= floor]
        elif len(self.entries) >= 20:
            top_non_exact = max(row[1] for row in candidates)
            floor = max(6.0, 0.16 * min(top_non_exact, 45.0))
            filtered = [
                row for row in candidates
                if row[2] == 1
                or (row[0] >= floor and (row[3] > 0 or row[4] >= 2 or row[0] >= 8.0))
            ]
        else:
            filtered = candidates
        if not filtered:
            return []

        filtered.sort(key=lambda row: (-round(row[0], 6), -row[2], -row[3], -row[4], -round(row[5], 6), row[6]))
        return [dict(row[7], retrieval_score=round(row[0], 4)) for row in filtered[:limit]]

    def load(self, skill_id: str) -> dict:
        if skill_id not in self.entries:
            raise KeyError(f"Unknown skill ID: {skill_id}")
        item = self.entries[skill_id]
        path = _relative_path(self._owners[skill_id].path, item["path"])
        if not path.is_file() or path.stat().st_size > 512_000:
            raise ValueError(f"Missing or oversized skill file: {skill_id}")
        with path.open("rb") as stream:
            raw = stream.read(512_001)
        if len(raw) > 512_000:
            raise ValueError(f"Oversized skill file: {skill_id}")
        digest = hashlib.sha256(raw).hexdigest()
        if digest != item["sha256"]:
            raise ValueError(f"Skill integrity mismatch: {skill_id}")
        return dict(item, text=raw.decode("utf-8"), sha256=digest, source_path=item["path"])

    def evidence(self, query: str, limit: int = 4, *,
                 boost_terms: str | Iterable[str] | None = None) -> list[dict]:
        """Return actual matched file passages, never inferred scientific support."""
        terms = _tokens(query[:16_000])
        limit = max(0, min(int(limit), 12))
        if not terms or not limit:
            return []
        self._ensure_index()
        # Expand chunk scoring terms lightly with query synonyms so body matches rank cleanly.
        score_weights: dict[str, float] = {t: 1.0 for t in terms}
        for term in list(terms):
            for syn in _QUERY_SYNONYMS.get(term, ()):
                for syn_tok in _tokens(syn):
                    if syn_tok not in score_weights:
                        score_weights[syn_tok] = 0.45

        passages = []
        search_hits = self.search(query, limit=min(12, max(limit * 2, 1)), boost_terms=boost_terms)
        for rank_idx, item in enumerate(search_hits):
            loaded = self.load(item["id"])
            lines = loaded["text"].splitlines()
            _, body_start = _strip_frontmatter(loaded["text"])
            chunks = _split_heading_chunks(lines, body_start)
            for start, end, raw_chunk, is_fm in chunks:
                chunk_terms = _tokens(raw_chunk)
                overlap = sum(weight * self._term_idf(t) for t, weight in score_weights.items() if t in chunk_terms)
                if overlap <= 0.0:
                    continue
                # Slightly prefer substantive body sections over pure YAML frontmatter.
                chunk_score = overlap * (0.75 if is_fm else 1.0)
                chunk = _trim_chunk_cleanly(raw_chunk, 2400)
                passages.append((chunk_score, -rank_idx, item["id"], start, {
                    "skill_id": item["id"], "layer": item.get("layer"), "catalog": item["catalog"],
                    "source_path": loaded["source_path"], "sha256": loaded["sha256"],
                    "locator": {"line_start": start + 1, "line_end": end,
                                "max_characters": 2400},
                    "text": chunk,
                    "passage_sha256": hashlib.sha256(chunk.encode()).hexdigest(),
                    "evidence_kind": "skill_guidance",
                    "qualification": item.get("qualification"),
                }))
        passages.sort(key=lambda row: (-round(row[0], 6), -row[1], row[2], row[3]))
        # Prefer breadth over several near-duplicate windows from one skill.
        result, seen = [], set()
        for _, _, skill_id, _, passage in passages:
            if skill_id not in seen:
                seen.add(skill_id)
                result.append(passage)
                if len(result) >= limit:
                    break
        return result

    def _load_workflows(self) -> list[dict[str, Any]]:
        if self._workflows is not None:
            return self._workflows
        loaded: dict[str, dict[str, Any]] = {}
        # Prefer agent catalog's multi-layer workflows first, then scientific workflows.
        order = [name for name in ("agent", "scientific") if name in self.catalogs]
        for cat_name in order:
            directory = self.catalogs[cat_name].path
            try:
                wf_path = _relative_path(directory, "navigation/workflows.json")
            except ValueError:
                continue
            if not wf_path.is_file() or wf_path.stat().st_size > 4_000_000:
                continue
            try:
                data = json.loads(wf_path.read_bytes())
            except (OSError, ValueError, UnicodeError):
                continue
            rows = data.get("workflows") if isinstance(data, dict) else None
            if not isinstance(rows, list):
                continue
            for row in rows:
                if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                    continue
                wf_id = row["id"]
                if wf_id not in loaded:
                    loaded[wf_id] = dict(row, catalog=cat_name)
        self._workflows = list(loaded.values())
        return self._workflows

    def find_workflows(self, query: str, limit: int = 5) -> list[dict]:
        """Search curated task workflows from navigation/workflows.json if present."""
        if not isinstance(query, str):
            raise TypeError("query must be text")
        query = query[:16_000]
        limit = max(0, min(int(limit), 20))
        workflows = self._load_workflows()
        if not workflows or not limit:
            return []
        primary_terms = _tokens(query)
        if not primary_terms:
            return []
        self._ensure_index()
        term_weights: dict[str, float] = {t: 1.0 for t in primary_terms}
        for term in list(primary_terms):
            for syn in _QUERY_SYNONYMS.get(term, ()):
                for syn_tok in _tokens(syn):
                    if syn_tok not in term_weights:
                        term_weights[syn_tok] = 0.45

        query_lower = query.lower().strip()
        ranked = []
        for wf in workflows:
            wf_id = wf["id"]
            exact = 1 if (wf_id.lower() == query_lower or wf_id.lower() in query_lower.split()) else 0
            title_toks = _tokens(f"{wf_id} {wf.get('title', '')}")
            when_toks = _tokens(f"{wf.get('when_to_use', '')} {wf.get('scope', '')}")
            branch_text = " ".join(
                str(b.get("when", "")) + " " + " ".join(str(s) for s in b.get("skill_ids", []))
                for b in wf.get("branches", []) if isinstance(b, dict)
            )
            member_ids = list(wf.get("scientific_skill_ids", [])) + list(wf.get("execution_skill_ids", []))
            if self.include_palmetto:
                member_ids.extend(wf.get("palmetto_skill_ids", []))
            body_toks = _tokens(branch_text + " " + " ".join(str(s) for s in member_ids))

            score = 0.0
            for term, weight in term_weights.items():
                idf = self._term_idf(term)
                if term in title_toks:
                    score += weight * idf * 3.0
                if term in when_toks:
                    score += weight * idf * 1.8
                if term in body_toks:
                    score += weight * idf * 1.0
            total = 100.0 * exact + score
            if total <= 0.0:
                continue
            entry: dict[str, Any] = {
                "id": wf_id,
                "title": wf.get("title", ""),
                "when_to_use": wf.get("when_to_use", ""),
                "catalog": wf.get("catalog", ""),
                "scientific_skill_ids": list(wf.get("scientific_skill_ids", [])),
                "execution_skill_ids": list(wf.get("execution_skill_ids", [])),
                "branches": list(wf.get("branches", [])),
                "handoff_evidence": list(wf.get("handoff_evidence", [])),
                "scope": wf.get("scope", ""),
                "retrieval_score": round(total, 4),
            }
            if self.include_palmetto:
                entry["palmetto_skill_ids"] = list(wf.get("palmetto_skill_ids", []))
            ranked.append((total, exact, wf_id, entry))
        ranked.sort(key=lambda row: (-round(row[0], 6), -row[1], row[2]))
        return [row[3] for row in ranked[:limit]]

    def verify(self) -> dict:
        failures = []
        catalogs = {name: {"sha256": owner.sha256, "total": 0, "verified": 0} for name, owner in self.catalogs.items()}
        for skill_id in sorted(self.entries):
            name = self._owners[skill_id].name
            catalogs[name]["total"] += 1
            try:
                self.load(skill_id)
            except (OSError, ValueError, UnicodeError) as exc:
                failures.append({"id": skill_id, "catalog": name, "error": str(exc)[:400]})
            else:
                catalogs[name]["verified"] += 1
        return {"schema_version": 1, "total": len(self.entries),
                "verified": len(self.entries) - len(failures), "ok": not failures,
                "catalogs": catalogs, "failures": failures}
