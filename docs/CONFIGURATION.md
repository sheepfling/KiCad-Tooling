# Adapting a project repository

The template layout works without an adapter file. Tooling reads the project
checkout passed to `--root`, or the CLI's current working directory. MCP binds
one absolute checkout at startup. Both surfaces use the same configuration and
services; changing a layout does not require a separate MCP adapter.

## Keep the template defaults

The defaults are `catalog/projects.json` for discovery, `catalog/products.json` for the product
index, `catalog/team-policy.json` for team governance, `templates/` for scaffold inputs,
`docs/workflow/` for named workflow guides, and `projects/` for new projects. Existing discovery
catalogs list `projects` and optionally `examples/projects`; their default search depth is one
directory below each root.

Project manifests continue to own the paths to their KiCad project, source
folders, required inputs, checks, and shared assets. Catalog paths for parts,
interfaces, libraries, toolchains, and release policies already live in the
project discovery catalog. Keep these authored records in the project repository.

## Change repository paths

Create `kicad-tooling.toml` at the project root. Every setting is optional;
unknown settings fail validation so a typo cannot silently select the defaults.
This example moves shared metadata and groups boards by team:

```toml
schema_version = "1"

[layout]
discovery = "policy/discovery.json"
products = "policy/products.json"
team_policy = "policy/team-policy.json"
templates = "starter"
workflow_docs = "handbook"
new_project_root = "hardware/team-a"
product_roots = ["assemblies"]
library_roots = ["shared/cad"]
```

The corresponding `policy/discovery.json` contains:

```json
{
  "schema_version": "1",
  "catalogs": {
    "parts": "policy/parts.json",
    "interfaces": "policy/interfaces.json",
    "libraries": "policy/libraries.json",
    "toolchains": "policy/toolchains.json",
    "release_policies": "policy/release-policies.json"
  },
  "project_roots": ["hardware"],
  "project_depth": 2
}
```

A board then lives at `hardware/team-a/<board-id>/project.json`. Discovery searches
through the declared depth, from 1 to 8, and stops at each project island.
IDs must remain unique across the checkout and match the island directory name.
Creation and import use `new_project_root`, which must place the new island
within a configured discovery root at a discoverable depth. A project cannot be
created inside another project. Discovery roots cannot overlap each other,
shared library roots, or product roots.

Product records remain explicit in the product index and live one island below
a configured product root: `assemblies/<product-id>/product.json`. Libraries
similarly live at `shared/cad/<library-id>/`. Moving a directory requires updating
its authored references; configuration does not move files or rewrite source.

Paths must be portable and relative to the checkout. Parent traversal, absolute
paths, symlinks, hidden state, and generated directories cannot expand source
scopes. Discovery is bounded to 10,000 entries. Receipts retain the conventional
`build/` name; MCP only exposes repository receipts and configured island receipts.

After arranging the files, inspect and verify from the project checkout:

```sh
kicad-team template list --format json
kicad-team template diagnose --project-id <board-id> --format json
kicad-team verify --project <board-id> --format json
kicad-team-mcp --root /absolute/path/to/project
```

MCP inventory, project reads and edits, artifact reads, imports, and named guide
reads use these same paths. Product selection, impact planning, parts input
fingerprints, and release snapshots also bind the configured catalogs and the
adapter file.

## Scope of this adapter

Existing islands may describe their own source/check paths in `project.json`.
MCP reads and validates edits to the declared check contract, including a relocated
JSON contract, through the same project boundary.
New islands still use `project.json`, `kicad/`, `docs/`, and `tests/contract.json`;
the scaffold templates must follow that internal contract. Workflow guide
filenames retain their template names within `workflow_docs`.

`template init` retires the reference template catalogs and therefore requires
the default layout. Initialize a new template checkout before adapting paths.
Template-specific fault probes and sample release rehearsals require the named
public reference boards. The full project gate checks the selected repository;
shared Python regression and quality checks run in the tooling repository.
The adapter does not claim arbitrary repository formats.

Configuration is declarative. It does not execute project-supplied Python or
shell hooks. Add new behavior as a reviewed tooling service shared by CLI and
MCP, with regression tests for the additional contract.

## Review exported copper connectivity

PCB projects can opt in to comparing the connectivity reconstructed from the
fabrication Gerbers and drill files with the expected net contacts in a
KiCad-generated IPC-D-356 file. Add the setting to the project's
`release_exports` object in `project.json`:

```json
{
  "release_exports": {
    "gerber_layers": ["F.Cu", "B.Cu", "Edge.Cuts"],
    "coordinate_origin": "absolute",
    "supplier_formats": ["ipcd356"],
    "fabrication_connectivity": {
      "mode": "review",
      "pixel_density": 50,
      "check_raster_phase_stability": true,
      "check_raster_resolution_stability": false,
      "ignores": []
    }
  }
}
```

The existing `kicad-team release export` command and MCP `export_project`
operation both use this setting through the same service.

Install the tooling's optional `fabrication_connectivity` dependency extra to
run the raster analysis. If it is missing, or the source/export uses an
unsupported format, the result is `UNSUPPORTED`; the release gate does not
report a clean pass. The analyzer supports a positive-polarity stack from
F.Cu through consecutively numbered inner copper layers to B.Cu, with absolute
coordinates and the supported Gerber, Excellon, and IPC-D-356 subset. Plated
vias and through-hole pads must span the full copper stack, and each plated
drill file must explicitly declare that full layer pair. Blind or buried
source vias, partial-span drill metadata, and missing or malformed drill-span
metadata fail closed. Unsupported layer names, artwork, or via spans also fail
closed. Before rasterization, the analyzer compares the IPC-D-356 component
contacts for every net-assigned source pad by footprint reference, pad number,
and assigned net. Missing, unexpected, over-repeated, or reassigned contacts
are `UNSUPPORTED`, so a shortened contact file cannot shrink the expected
copper universe and produce a misleading pass. A present no-connect contact
must match a source pad without a net; omitted no-connect pads are allowed.
Each contact's top, bottom, or through-hole access class is checked against the
source pad at its matched board center, so reassigned layer classes cannot pass
by preserving only the aggregate counts for a repeated pin number. The numeric
IPC-D-356 access code is also checked against the source pad and copper stack:
`00` means through access, `01` means front-side access, and the copper-layer
count identifies back-side access in KiCad's exporter. Other access codes are
unsupported by this outer-layer subset. This catches altered codes that would
otherwise collapse to the same coarse top/bottom class. Supported full-stack
source vias must use `A00`; partial-span vias are unsupported by this analyzer.
Each copper Gerber must declare exactly one metric or inch `MO` unit and
exactly one absolute `FS` coordinate format before its first operation. This
subset accepts the current `%FSLAXn6Yn6*%` form, with equal X/Y integer widths
from 1 through 6 and six decimal digits. Leading-zero omission is supported;
trailing-zero and incremental modes are unsupported. Coordinate fields cannot
exceed their declared integer-plus-decimal width. Missing, repeated, late, or
unsupported unit/format declarations and over-width coordinates make the
artifact `UNSUPPORTED`; historical `G70`/`G71` unit commands are outside this
subset. These constraints follow the [Ucamco Gerber Layer Format Specification
2026.05][gerber-layer-spec-2026-05].
Each copper Gerber must contain one terminal `M02` end-of-file marker; a missing
or repeated marker, or any command or data after it, makes the artifact
`UNSUPPORTED`.
Coordinate records must fully match the supported X/Y form and include one
`D01`, `D02`, or `D03` operation. Repeated fields, unsupported axes or arc
offsets, malformed numbers, and unparsed data also make the artifact
`UNSUPPORTED`.
Aperture dimensions must be finite Gerber decimal values; non-decimal spellings,
empty dimensions, and decimal values outside the finite IEEE double range are
`UNSUPPORTED` before rasterization.
Standard aperture parameters are checked against their supported shapes:
circles have one nonnegative diameter, rectangles and obrounds have two
positive dimensions, and regular polygons have a positive outer diameter and
an integer vertex count from 3 through 12. Polygon rotation remains an optional
finite decimal. Invalid shapes return `UNSUPPORTED`; aperture holes and macros
remain outside this raster subset. Polygon raster bounds use the outer diameter,
not the vertex count. A zero-diameter circular aperture is valid in Gerber; its
flashes and strokes add no copper pixels to connectivity analysis. These ranges
and zero-size semantics follow the [Ucamco Gerber Layer Format
Specification 2026.05][gerber-layer-spec-2026-05].
Supported single-contour Gerber regions must repeat their starting coordinate
at the final vertex. Open contours return `UNSUPPORTED`; multiple contours,
cut-ins, and arc segments remain outside this raster subset. Contours with
self-crossings, non-adjacent touches, repeated vertices, overlapping adjacent
edges, or zero area also return `UNSUPPORTED`. Intersection checks use integer
picometer coordinates and are capped at 2,048 straight edges per contour; larger
contours return `UNSUPPORTED` before rasterization.
This inventory check does not verify that each IPC-D-356 coordinate matches
the source pad location. The analyzer also binds each present component contact
to the source footprint placement and pad offset, including footprint rotation,
and accounts for IPC-D-356's inverted board Y coordinate. Each exported center
must be within half of its declared coordinate unit, plus 1 nm for source
coordinate rounding. For example, CUST 0 permits up to 0.001271 mm per axis;
SI/CUST 1 permits up to 0.000501 mm. A contact with no unique matching source
center or a larger coordinate error is `UNSUPPORTED` before rasterization.
Component-pad X/Y dimensions are compared with the dimensions at that same
matched source center using half the declared coordinate unit plus 1 nm. This
keeps repeated footprint pad numbers from being checked only as an unordered
size inventory. If the IPC-D-356 coordinate precision leaves multiple
non-identical source pads as possible matches, the result is `UNSUPPORTED`.
This does not compare source pad shape or rotation, or establish fabricated
copper coverage.
IPC-D-356 `VIA` records are also matched one-to-one with full-stack source PCB
vias by named net and drill center, accounting for the format's inverted board
Y coordinate. Center tolerance is half the record's declared coordinate unit
plus 1 nm. Missing, extra, duplicated, displaced, wrong-net, or ambiguous VIA
records are `UNSUPPORTED` before rasterization. This confirms that the exported
contact inventory corresponds to the source via inventory; it does not prove
copper continuity, drill quality, or the electrical purpose of a via.
For standard circular vias, the exported IPC-D-356 X diameter must also match
the source via's scalar copper size; the Y size must be zero. Size tolerance is
half the record's declared coordinate unit plus 1 nm. Missing or mismatched
dimensions and custom via padstacks with layer-specific sizes are
`UNSUPPORTED` before rasterization. This checks source-to-export geometry; it
does not verify fabricated via plating, annular-ring quality, or continuity.
The pad-center check does not compare pad shapes, rotations, or copper
coverage; the raster analysis remains a separate check.

For supported through-hole pads and vias, the source declares a full-stack
copper span. When a contact has copper on at least one layer, the raster
comparison checks whether it is assigned to copper on every source copper
layer. A missing inner layer adds a `LAYER_COPPER_MISSING` finding naming the
contact, net, and missing layer. This catches a missing land even when the same
contact remains connected through the other layers. A contact with no copper
on any layer remains covered by `NO_COPPER`. The check uses the analyzer's
bounded raster and contact search tolerance, so it does not verify pad shape,
annular-ring dimensions, or a complete copper outline. The finding follows the
configured `review`/`block` mode and can be ignored only by its exact fingerprint
with a written reason.

For ordinary vias, full-stack plated through-hole pads, and standard circular, oval, rectangular,
or rounded-rectangle surface-mount pads without custom padstacks, the analyzer also requires a
source-sized Gerber D03 flash at the source center. A via or plated through-hole pad requires its
flash on every copper layer; a surface-mount pad requires it only on its assigned outer layer
(`F.Cu` or `B.Cu`). Quarter-turn standard apertures are compared with their exported dimensions.
For the bounded KiCad `RoundRect` macro, pad-local 45° apertures retain their angle, pad-local 90°
apertures swap dimensions, and pad-local 180° apertures are symmetric. Exact-version checks also
cover footprint-only 45°, 90°, and 180° placements; those placements do not alter the local
aperture signature. Exact-version support also recognizes the tested KiCad `RotRect` macro for
pad-local 45° and 135° rectangular apertures and `HorizOval` macro for pad-local 45° and 135° oval
(capsule) apertures. Those macro centers and dimensions use the same 13 nm quantization tolerance,
with the aperture angle compared within 1 mdeg. Footprint-only 45° and 135° placements of standard
rectangular and oval pads export axis-aligned standard apertures at their transformed centers;
their local source dimensions are preserved. Exact combined pairs are supported for both
rectangular and oval lands with pad-local rotations of 45° or 135° inside footprint rotations of
45°, 90°, or 135°. Across these tested combinations, KiCad's exported aperture retains the
pad-local angle and source dimensions, including when the combined land orientation is a quarter
turn. The same bounded combinations are supported for rounded-rectangle lands; exact exports keep
the source dimensions and pad-local 45° or 135° `RoundRect` aperture angle across footprint
rotations of 45°, 90°, and 135°. Pad-local 135° with no footprint rotation is also verified and
retains its 135° aperture angle. Pad-local 225° and 315° export their equivalent 45° and 135°
aperture angles with no footprint rotation and in the tested 45°, 90°, and 135° footprint
placements. Their exact source-combined angles are matched modulo 360°. All three shapes are
verified on KiCad 10.0.0 and 10.0.5. Other
combined source and footprint angles and other pad-local angles remain unreviewed or unsupported.
The capsule's
bounds and raster share its centerline and circular-end geometry, and
paste-area analysis uses its rotation-invariant area. Other aperture macro forms remain
unreviewed or unsupported. The check reports
`SOURCE_LAND_FLASH_MISSING` only when raster analysis still sees copper at that contact on a layer
where the expected source flash is absent. This catches a missing or mismatched land that
same-layer track or other artwork would otherwise make look present. Matching allows 13 nm for
supported six-decimal inch coordinate and aperture quantization and 1 mdeg for the bounded
supported aperture angle. Larger encoded aperture-size differences prompt review rather than being
absorbed as manufacturing tolerance. A region-based substitute for a standard flash prompts for
review rather than being treated as equivalent. This finding uses the same `review`/`block` and
exact-fingerprint ignore policy. It verifies the expected flash record, not the full surrounding
copper shape or annular-ring adequacy.

Eligible copper pads omitted from this matcher because they use a custom padstack, an unsupported
shape or rotation, or incomplete dimensions produce `SOURCE_LAND_GEOMETRY_UNREVIEWED`. The
source-bound finding records the pad shape, copper side, dimensions, rotation, contact, net, and
location. It reports a coverage gap; it does not claim that the land is missing. The finding is
assembled from the board source before Gerber parsing, so it remains visible when a separate
Gerber-format limitation makes the overall analysis `UNSUPPORTED`.

Uncustomized rectangular chamfered pads with unique source centers can be compared with the
complete local outline of one centered KiCad `FreePoly0` or supported `Outline5P` through
`Outline8P` copper flash. The parser accepts those exact macro templates, finite decimal vertices,
simple closed contours, and finite aperture rotations from 0° up to but excluding 360°. It rotates
the aperture-local vertices before comparing the source outline. The source check uses the pad's
own angle separately from its footprint placement angle; native exports tested here leave the
chamfer aperture unrotated when only the footprint placement angle changes. The supported
signature includes each source chamfer and the four-segment rounded corners emitted for the other
corners; all polygon vertices must match within the 13 nm Gerber quantization tolerance. A matching
outline resolves the chamfered-land coverage finding. A centered flash with changed or unsupported
outline geometry remains `SOURCE_LAND_GEOMETRY_UNREVIEWED` with reason
`chamfered_outline_mismatch`; an absent or ambiguous flash remains unreviewed with reason
`unsupported_chamfered_pad`. Other polygon tessellations, out-of-range rotations, coincident source
centers, custom padstacks, and unsupported pad shapes stay unreviewed; an unknown or malformed
Gerber aperture macro can make the full analysis `UNSUPPORTED`. Exact native fixtures cover KiCad
10.0.0 and 10.0.5 on both board sides, including 45° and 90° `FreePoly0` and `Outline8P` apertures
and footprint-only rotation. Other tool versions and angles are not implied by that compatibility
evidence. This compares source pad geometry with exported copper aperture geometry; it does not
prove surrounding copper connectivity, annular-ring adequacy, manufacturing quality, or
fabricated-board continuity. A separate project-authored solder-paste minimum can measure
supported chamfered-rectangle paste openings but does not establish those copper properties.

`review` (the default) retains findings in the export receipt without blocking
the export. `block` fails the export when the analyzer reports an open, short,
missing contact copper, missing source-shaped land flash, unreviewed land
geometry, or missing plated drill. An intentional exception must use the exact
finding fingerprint and a written reason; stale fingerprints fail closed. The
receipt binds the board source, project settings, and each generated artifact
hash. Release verification recomputes the analysis and rejects missing or
mismatched evidence.

This comparison uses IPC-D-356 net names as its expected connectivity domains.
It cannot infer that two separately named connector returns were intended to
be common; declare that relationship in an authored connector/ground contract
or review it with a separate heuristic. Raster connectivity is bounded by the
configured pixel density. This gate is artifact review evidence, not electrical
approval, complete multilayer analysis, or a substitute for first-article
continuity testing.

`check_raster_phase_stability` defaults to `true`. It repeats the raster pass
with three half-pixel grid offsets and compares the resulting contact-to-island
partitions. A topology change adds a `RASTER_SENSITIVE` finding with the
affected contacts and offset (`x_half`, `y_half`, or `xy_half`). In `review`
mode this changes the result to `REVIEW`; in `block` mode it fails the release
check unless the exact finding is ignored with a written reason. Set the option
to `false` to skip these additional passes. The receipt records whether the
phase check was `checked`, `disabled`, or `unavailable`.

Phase sensitivity is a deterministic warning that raster alignment affects the
observed topology; it does not identify the physical cause or prove a real
copper gap. Agreement across all four phases still cannot rule out gaps smaller
than the raster resolution or errors shared by every raster pass.

`check_raster_resolution_stability` defaults to `false`. When enabled, the
analyzer compares contact-to-island partitions against every supported higher
density: 25 px/mm compares with 50 and 100, while 50 compares with 100. A
change adds a `RASTER_RESOLUTION_SENSITIVE` finding carrying the compared
density and affected contacts. It follows the same `review`/`block` policy and
exact-ignore behavior as phase findings. Enabling the check at 100 px/mm is
`UNSUPPORTED`, because no higher supported comparison is available. If a
higher-resolution raster exceeds the analyzer pixel budget, the comparison is
also marked unavailable and the result is `UNSUPPORTED`; it never silently
counts as a clean resolution check.

Resolution sensitivity is a deterministic review heuristic, not proof of a
physical open. Raster agreement across sampled densities still cannot rule out
gaps smaller than all sampled pixels or shared parser/rendering errors. Keep
the check opt-in for boards whose dimensions make the additional raster passes
too expensive.

### Review solder-mask aperture coverage

Set `release_exports.fabrication_connectivity.check_solder_mask_aperture_coverage`
to `true` to compare source pad centers with exported solder-mask artwork. The
release export configuration must include both `F.Mask` and `B.Mask` Gerber
layers. For example:

```json
{
  "release_exports": {
    "gerber_layers": ["F.Cu", "B.Cu", "F.Mask", "B.Mask", "Edge.Cuts"],
    "coordinate_origin": "absolute",
    "supplier_formats": ["ipcd356"],
    "fabrication_connectivity": {
      "check_solder_mask_aperture_coverage": true
    }
  }
}
```

The check selects pads whose KiCad source explicitly assigns `F.Mask` or
`B.Mask`. For supported standard pad shapes, it looks for a negative-polarity
Gerber flash or filled region containing the pad center, using a 13 nm
coordinate quantization tolerance. Missing openings produce a
`SOURCE_MASK_APERTURE_MISSING` finding that follows the configured `review` or
`block` mode and exact-fingerprint ignore policy. The option defaults to
`false`; reports distinguish disabled, complete, partial, and unavailable
coverage and record checked and unreviewed source pads.

This center-coverage check does not compare the opening's size or full shape,
prove solderability, assess mask-web spacing, or evaluate vias and other
fabrication constraints. Custom padstacks and unsupported source geometry
remain unreviewed and make coverage partial or unavailable; the report does
not count those pads as checked.

When the project has a reviewed minimum mask-opening area for a specific pad,
add an exact pad-and-layer requirement to `mask_aperture_minimums`:

```json
{
  "release_exports": {
    "gerber_layers": ["F.Cu", "B.Cu", "F.Mask", "B.Mask", "Edge.Cuts"],
    "coordinate_origin": "absolute",
    "supplier_formats": ["ipcd356"],
    "fabrication_connectivity": {
      "check_solder_mask_aperture_coverage": true,
      "mask_aperture_minimums": [
        {
          "reference": "U1",
          "pad": "17",
          "layer": "F.Mask",
          "minimum_area_ratio": 0.35
        }
      ]
    }
  }
}
```

`minimum_area_ratio` is the minimum measured Gerber opening area divided by
the nominal source pad area. Use a value reviewed for that project's assembly
and fabrication requirements; the tool assumes no universal mask ratio. A
smaller opening produces `SOURCE_MASK_APERTURE_BELOW_MINIMUM_AREA` and follows
the configured `review` or `block` mode and exact-fingerprint ignore process.
A confirmed absence near the pad has zero measured area and produces the same
below-minimum finding. Nearby off-center, segmented, or ambiguous opening
geometry remains unreviewed rather than receiving an area pass. Supported
inputs are standard supported source pads with one centered circular,
rectangular, oval, polygon, supported `FreePoly`, or closed filled-region
opening. Custom padstacks, negative mask margins, mismatched source layers,
unsupported shapes, and unknown aperture geometry remain unreviewed. This
area comparison does not prove mask-web spacing, solderability, manufacturing
quality, or fabrication approval.

### Review solder-paste aperture coverage

Set `release_exports.fabrication_connectivity.check_solder_paste_aperture_coverage`
to `true` to compare explicitly assigned source pad centers with exported
solder-paste artwork. The release export configuration must include both
`F.Paste` and `B.Paste` Gerber layers:

```json
{
  "release_exports": {
    "gerber_layers": ["F.Cu", "B.Cu", "F.Paste", "B.Paste", "Edge.Cuts"],
    "coordinate_origin": "absolute",
    "supplier_formats": ["ipcd356"],
    "fabrication_connectivity": {
      "check_solder_paste_aperture_coverage": true
    }
  }
}
```

The check selects component pads whose KiCad source explicitly assigns
`F.Paste`, `B.Paste`, or `*.Paste`. It requires a positive-polarity Gerber
flash or filled region to contain each supported pad center within a 13 nm
coordinate quantization tolerance. Missing openings produce a
`SOURCE_PASTE_APERTURE_MISSING` finding that follows the configured `review`
or `block` mode and exact-fingerprint ignore policy. The option defaults to
`false`; reports distinguish disabled, complete, partial, and unavailable
coverage and record checked and unreviewed source pads.

This center-coverage check does not compare aperture size or shape, confirm
stencil design, calculate paste volume, or establish solderability. Custom
padstacks and unresolved paste-layer assignments remain unreviewed. The check
does not infer paste expectations from pad, footprint, or net names.

When the project has a reviewed minimum for a specific aperture, add an exact
pad-and-layer requirement to `paste_aperture_minimums`:

```json
{
  "release_exports": {
    "gerber_layers": ["F.Cu", "B.Cu", "F.Paste", "B.Paste", "Edge.Cuts"],
    "coordinate_origin": "absolute",
    "supplier_formats": ["ipcd356"],
    "fabrication_connectivity": {
      "check_solder_paste_aperture_coverage": true,
      "paste_aperture_minimums": [
        {
          "reference": "U1",
          "pad": "17",
          "layer": "F.Paste",
          "minimum_area_ratio": 0.35
        }
      ]
    }
  }
}
```

`minimum_area_ratio` is the minimum area of one centered Gerber opening divided
by the nominal source pad area. Use a project-reviewed value from the board's
stencil or assembly requirements; no universal ratio is assumed. A smaller
measured opening produces `SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA` and follows
the same `review` or `block` policy and exact-fingerprint ignore process. A
complete absence of Gerber output near the source pad has zero measured area
and produces the below-minimum finding. Nearby off-center or segmented output
is left unreviewed and retains the existing missing-opening finding rather than
being interpreted as zero area. The area comparison supports circular,
rectangular, oval, and round-rectangle source pads with a single centered
circular, rectangular, oval, polygon, supported `FreePoly`, or closed
filled-region opening. It also measures a chamfered rectangular source pad when
KiCad provides a finite chamfer ratio, declared corner list, and supported
centered `FreePoly` output. Its source-area calculation subtracts the declared
chamfer triangles and treats the other corners as rounded at the same KiCad
corner length. Its source copper-land outline is evaluated separately by the
source-land geometry check; a paste-area match does not establish that outline.
Unsupported source shapes, malformed chamfer data,
custom padstacks, unsupported rounded-rectangle macro rotation fields,
off-center or skewed RoundRect corner coordinates, ambiguous multiple centered
openings, nearby off-center/segmented openings, and unbound requirements remain
unreviewed instead of receiving an area pass. KiCad's exact RoundRect macro is
supported when its corner centers form a centered rectangle, including
pad-local rotations encoded in those coordinates. The recovered angle is
retained for copper rasterization; paste area remains rotation-invariant.
Native fixtures cover pad-local 45°, 90°, and 180° rotations plus footprint-only
45° and 180° placements on KiCad 10.0.0 and 10.0.5. Other native versions and
angles are not implied. This does not verify stencil segmentation, paste
volume, solderability, or manufacturing quality.

## Approve a different KiCad version

Each project selects a `toolchain_id` from its configured toolchains catalog.
Each record supplies the exact `kicad_version`, a digest-pinned container image,
and the team's installer and migration policy. Updating tooling does not change
these project-owned pins. Multiple approved versions may coexist in one checkout.
`check-toolchain` auto-selects only when the catalog has exactly one entry.
Native doctor requires an explicit project or toolchain ID.

The current native adapter implements the
[KiCad 10 CLI and report contract](https://docs.kicad.org/10.0/en/cli/cli.html).
Existing `10.x` records select it by default. A different major version requires
an explicit `"cli_profile": "kicad-10"` field in that toolchain record, after the
team has established that its required commands and report formats are compatible.
This declaration does not certify the new KiCad version. Run import, native
checks, exports, and the relevant acceptance projects against the exact candidate
version before adopting it. An incompatible CLI needs a new adapter in tooling.

Without a declared compatible profile, native operations stop with an actionable
error while portable operations remain available. Version matching, image digest
requirements, and report schema checks remain enforced even with an explicit
profile. No newer KiCad major version has been validated by this extraction.

## Approve a simulator version

The project-owned electrical contract selects exact `ngspice_version`. Hosted Python lanes reuse
that version from PATH, or build official source after verifying its archive checksum. The bundled
source pin covers version 47. For another reviewed version, add `ngspice_source_sha256` to the
contract; unknown unpinned versions stop before downloading. The build needs a C compiler, make,
bison and flex and retains stage logs under `build/ci-hosted/`. Normal CLI analysis accepts an
explicit `--ngspice` executable; MCP uses its fixed startup environment. Neither changes Python
imports or project search paths. Changing a simulator pin requires rerunning the relevant models.

[gerber-layer-spec-2026-05]: <https://www.ucamco.com/files/downloads/file_en/554/gerber-layer-format-specification-revision-2026-05_en.pdf?326db511181711a85150ce4139bb1c23=>
