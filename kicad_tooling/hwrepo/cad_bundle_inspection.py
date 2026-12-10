"""Capture and validate exact source bytes for one portable CAD bundle."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from . import kicad_sexpr as sx
from .cad_assets import _model_signature, _pads  # pyright: ignore[reportPrivateUsage]
from .cad_source_models import (
    CadBundleCheck,
    CadSourceBundle,
    CadSourceFile,
)
from .content_digest import digest_bytes
from .contracts import (
    lexical_absolute_path,
    parse_model_text,
    read_regular_bytes,
    repo_path,
    repo_path_is_within,
)
from .model_primitives import Digest, RepositoryPath

_MAX_FILE = 32 * 1024 * 1024
_MAX_TOTAL = 96 * 1024 * 1024
_MAX_FILES = 64
_MAX_MANIFEST = 1024 * 1024
_REVIEW_LIMIT = (
    "Pin numbers are internally consistent; manufacturer pin functions and physical fit "
    "still need review. This imports library data without changing the schematic or PCB."
)


@dataclass(frozen=True, slots=True)
class CadBundleManifestCapture:
    """Keep the parsed bundle manifest bound to the bytes and path it came from."""

    path: Path
    bundle: CadSourceBundle
    content: bytes
    sha256: Digest

    def __post_init__(self) -> None:
        if digest_bytes(self.content) != self.sha256:
            raise ValueError("CAD bundle manifest digest differs from its captured bytes")


@dataclass(frozen=True, slots=True)
class CadBundleFileCapture:
    """Pair one declared bundle member with the exact bytes checked for it."""

    source: CadSourceFile
    content: bytes

    def __post_init__(self) -> None:
        if not self.content or digest_bytes(self.content) != self.source.sha256:
            raise ValueError(f"CAD bundle file is empty or changed: {self.source.path}")


@dataclass(frozen=True, slots=True)
class CadBundleFileSet:
    """Retain a complete, path-addressed inventory without a generic byte map."""

    entries: tuple[CadBundleFileCapture, ...]

    def content_for(self, path: RepositoryPath) -> bytes:
        for entry in self.entries:
            if entry.source.path == path:
                return entry.content
        raise ValueError(f"CAD bundle file is missing from its validated inventory: {path}")


@dataclass(frozen=True, slots=True)
class CadBundleValidation:
    """Name the review result and the validated source files it describes."""

    check: CadBundleCheck
    files: CadBundleFileSet


@dataclass(frozen=True, slots=True)
class CadSymbolInspection:
    """Name the exact symbol root and its sorted, unique pin numbers."""

    root: sx.SExprSpan
    pin_numbers: tuple[str, ...]


def require_unlinked_bundle_directory(path: Path) -> Path:
    """Require a real bundle directory without linked path components."""
    absolute = lexical_absolute_path(path)
    for ancestor in (absolute, *absolute.parents):
        if ancestor.is_symlink():
            raise ValueError("CAD bundle directory must not contain a symlink")
    if not absolute.is_dir():
        raise ValueError("CAD bundle directory is missing")
    return absolute


def capture_bundle_files(bundle_dir: Path, expected: tuple[CadSourceFile, ...]) -> CadBundleFileSet:
    """Read a complete portable inventory and bind every member to its declared digest."""
    directory = require_unlinked_bundle_directory(bundle_dir)
    paths = tuple(source.path for source in expected)
    if len(expected) > _MAX_FILES or "bundle.json" in paths:
        raise ValueError("CAD bundle has an invalid or oversized recorded file inventory")
    if len(set(paths)) != len(paths):
        raise ValueError("CAD bundle repeats a recorded file path")
    names: set[str] = set()
    folded: set[str] = set()
    entries = 0
    for path in directory.rglob("*"):
        entries += 1
        if entries > _MAX_FILES * 4:
            raise ValueError("CAD bundle exceeds supported directory entry count")
        name = path.relative_to(directory).as_posix()
        if any(piece.casefold() == ".git" for piece in path.relative_to(directory).parts):
            raise ValueError("CAD bundle may not contain Git metadata")
        repo_path(directory, name)
        if name.casefold() in folded:
            raise ValueError("CAD bundle contains case-conflicting paths")
        folded.add(name.casefold())
        if path.is_symlink():
            raise ValueError("CAD bundle contains a linked file or directory")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("CAD bundle contains a non-regular file")
        if name != "bundle.json":
            names.add(name)
        if len(names) > _MAX_FILES:
            raise ValueError("CAD bundle exceeds supported file count")
    if names != set(paths):
        raise ValueError("CAD bundle files differ from the recorded complete inventory")
    captures: list[CadBundleFileCapture] = []
    total = 0
    for source in sorted(expected, key=lambda item: item.path):
        path = repo_path(directory, source.path)
        try:
            content = read_regular_bytes(path, _MAX_FILE).content
        except ValueError as error:
            if str(error).startswith("File exceeds the "):
                raise ValueError(f"CAD bundle file exceeds size limit: {source.path}") from error
            raise
        total += len(content)
        if total > _MAX_TOTAL:
            raise ValueError("CAD bundle exceeds supported byte limits")
        captures.append(CadBundleFileCapture(source=source, content=content))
    return CadBundleFileSet(entries=tuple(captures))


def inspect_named_symbol(source: str, name: str) -> CadSymbolInspection:
    """Check the one native symbol and collect its explicit pin numbers."""
    parent = sx.sexpr_root(source, "kicad_symbol_lib")
    symbols = sx.sexpr_nodes(source, parent, "symbol")
    if len(symbols) != 1 or sx.sexpr_atoms(source, symbols[0]) != ("symbol", name):
        raise ValueError("CAD bundle must contain exactly its named native symbol")
    symbol = symbols[0]
    if sx.sexpr_nodes(source, symbol, "extends"):
        raise ValueError("Inherited symbols need their full native dependency bundle")
    pins: list[str] = []
    pending = [symbol]
    while pending:
        node = pending.pop()
        pending.extend(sx.sexpr_nodes(source, node, "symbol"))
        for pin in sx.sexpr_nodes(source, node, "pin"):
            number = sx.sexpr_scalar(source, pin, "number")
            if not number or any(ord(char) < 32 for char in number):
                raise ValueError("Sourced symbol has an empty or invalid pin number")
            pins.append(number)
    if not pins:
        raise ValueError("Sourced symbol has no numbered pins")
    return CadSymbolInspection(root=symbol, pin_numbers=tuple(sorted(set(pins))))


def require_native_member_name(name: str) -> None:
    """Reject names that cannot unambiguously identify a portable native member."""
    if not name or any(char in name for char in "/\\:$") or name in {".", ".."}:
        raise ValueError("Native CAD member must have one unambiguous portable name")
    sx.quote_sexpr_atom(name)


def normalize_native_footprint(source: str, name: str) -> str:
    """Normalize only a legacy module header; keep every geometry node intact."""
    if source.lstrip().startswith("(module"):
        parent = sx.sexpr_root(source, "module")
        atoms = sx.sexpr_atoms(source, parent)
        if len(atoms) != 2 or atoms[1] not in {name, "easyeda2kicad:" + name}:
            raise ValueError("Legacy sourced footprint root differs from its recorded identity")
        tokens = sx.sexpr_tokens(source, parent)
        first, identity = tokens[0], tokens[1]
        source = source[: identity.start] + sx.quote_sexpr_atom(name) + source[identity.end :]
        source = source[: first.start] + "footprint" + source[first.end :]
    parent = sx.sexpr_root(source, "footprint")
    if sx.sexpr_atoms(source, parent) != ("footprint", name):
        raise ValueError("Sourced footprint root differs from its recorded identity")
    return source


def _model_reference(source: str, parent: sx.SExprSpan, expected: str) -> str:
    models = sx.sexpr_nodes(source, parent, "model")
    if len(models) != 1:
        raise ValueError("Sourced footprint must have exactly one paired WRL model")
    model = models[0]
    expression = source[model.start : model.end]
    reference, _, _, _, hidden = _model_signature(expression)
    if hidden:
        raise ValueError("Sourced footprint's paired model is hidden")
    if repo_path_is_within(reference, "${KIPRJMOD}"):
        relative = PurePosixPath(reference).relative_to(PurePosixPath("${KIPRJMOD}")).as_posix()
    else:
        relative = reference
    if "$" in relative or relative != expected:
        raise ValueError("Sourced footprint's model path differs from its recorded WRL file")
    if Path(relative).suffix.casefold() != ".wrl":
        raise ValueError(
            "The sourced CAD flow requires its translated WRL model; STEP substitution is unsupported"
        )
    return reference


def capture_bundle_manifest(directory: Path) -> CadBundleManifestCapture:
    """Read and parse one manifest from the exact retained byte sequence."""
    directory = require_unlinked_bundle_directory(directory)
    path = repo_path(directory, "bundle.json")
    if not path.is_file():
        raise ValueError("CAD bundle needs a bounded bundle.json source manifest")
    content = read_regular_bytes(path, _MAX_MANIFEST).content
    try:
        bundle = parse_model_text(content.decode("utf-8"), CadSourceBundle)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
    return CadBundleManifestCapture(
        path=path,
        bundle=bundle,
        content=content,
        sha256=digest_bytes(content),
    )


def validate_bundle(directory: Path, capture: CadBundleManifestCapture) -> CadBundleValidation:
    """Validate exact member bytes against the retained bundle manifest."""
    current = capture_bundle_manifest(directory)
    if (
        current.path != capture.path
        or current.bundle != capture.bundle
        or current.content != capture.content
        or current.sha256 != capture.sha256
    ):
        raise ValueError("CAD bundle manifest changed after sourcing")
    bundle = capture.bundle
    files = capture_bundle_files(directory, bundle.files)
    selected = (bundle.symbol_file, bundle.footprint_file, bundle.model_file)
    available = {entry.source.path for entry in files.entries}
    if len(set(selected)) != 3 or not set(selected).issubset(available):
        raise ValueError("CAD bundle is missing a distinct symbol, footprint or model")
    for name in (bundle.symbol_name, bundle.footprint_name):
        require_native_member_name(name)
    if (
        Path(bundle.symbol_file).suffix != ".kicad_sym"
        or Path(bundle.footprint_file).suffix != ".kicad_mod"
        or Path(bundle.model_file).suffix != ".wrl"
    ):
        raise ValueError("CAD source identities must name native symbol, footprint and WRL files")
    if Path(bundle.footprint_file).name != bundle.footprint_name + ".kicad_mod":
        raise ValueError("Sourced footprint filename differs from its native identity")
    if not Path(bundle.footprint_file).parent.name.endswith(".pretty"):
        raise ValueError("Sourced footprint must be inside a native .pretty library")
    symbol_text = files.content_for(bundle.symbol_file).decode("utf-8")
    symbol = inspect_named_symbol(symbol_text, bundle.symbol_name)
    properties = sx.sexpr_properties(symbol_text, symbol.root)
    for name, expected_value in (
        ("Manufacturer", bundle.manufacturer),
        ("MPN", bundle.mpn),
        ("LCSC Part", bundle.supplier_id),
    ):
        if sx.sexpr_property_value(symbol_text, properties, name, required=True) != expected_value:
            raise ValueError(f"Sourced symbol {name} differs from the recorded exact part identity")
    bound_footprint = sx.sexpr_property_value(symbol_text, properties, "Footprint", required=True)
    if bound_footprint.split(":")[-1] != bundle.footprint_name or bound_footprint.count(":") != 1:
        raise ValueError("Sourced symbol's footprint assignment differs from its paired footprint")
    footprint_text = normalize_native_footprint(
        files.content_for(bundle.footprint_file).decode("utf-8"), bundle.footprint_name
    )
    footprint = sx.sexpr_root(footprint_text, "footprint")
    if sx.sexpr_atoms(footprint_text, footprint) != ("footprint", bundle.footprint_name):
        raise ValueError("Sourced footprint root differs from its recorded identity")
    if sx.sexpr_scalar(footprint_text, footprint, "layer") != "F.Cu":
        raise ValueError("Sourced footprint must use the native front-side coordinate system")
    pads = _pads(footprint_text, footprint)
    numbers: list[str] = []
    for pad in pads:
        if not pad.number:
            if pad.kind != "np_thru_hole":
                raise ValueError("Sourced electrical pad has no number")
            continue
        if pad.kind == "np_thru_hole":
            raise ValueError("Sourced mechanical hole unexpectedly has an electrical pad number")
        numbers.append(pad.number)
    numbered = tuple(sorted(set(numbers)))
    if symbol.pin_numbers != numbered:
        raise ValueError(
            "Symbol pin numbers differ from the paired footprint pad numbers: "
            f"symbol={','.join(symbol.pin_numbers)}; footprint={','.join(numbered)}"
        )
    reference = _model_reference(footprint_text, footprint, bundle.model_file)
    model_text = files.content_for(bundle.model_file).decode("utf-8")
    if (
        not model_text.lstrip().startswith("#VRML V2.0 utf8")
        or re.search(r"\b(?:Shape|IndexedFaceSet)\s*\{", model_text) is None
    ):
        raise ValueError("Paired model must contain native VRML geometry")
    if re.search(
        r"\b(?:Inline|ImageTexture|MovieTexture|AudioClip|Script|EXTERNPROTO|url)\b", model_text
    ):
        raise ValueError("Paired WRL must be self-contained without scripts or external resources")
    check = CadBundleCheck(
        status="READY",
        symbol_pins=symbol.pin_numbers,
        footprint_pads=numbered,
        model_references=(reference,),
        issues=(*bundle.issues, _REVIEW_LIMIT),
    )
    return CadBundleValidation(check=check, files=files)


def inspect_bundle(bundle_dir: Path, bundle: CadSourceBundle) -> CadBundleCheck:
    """Check recorded bytes and pin correspondence, without claiming physical fit."""
    try:
        capture = capture_bundle_manifest(bundle_dir)
        if capture.bundle != bundle:
            raise ValueError("CAD bundle metadata changed after sourcing")
        return validate_bundle(bundle_dir, capture).check
    except (OSError, ValueError, UnicodeError) as error:
        return CadBundleCheck(status="BLOCKED", issues=(str(error),))
