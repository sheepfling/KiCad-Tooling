# Connector pin relationship review

KiCad ERC checks unconnected pins and undriven power inputs according to their
symbol pin types. It cannot decide whether three otherwise valid connector pins
must share one rail or remain separate. Make that decision in an independently
approved connector pinout. Project source, requirements, and approvals stay in
the project repository. See the [KiCad ERC rules][kicad-erc].

## Inspect candidate relationships

From a project checkout, capture a fresh netlist with its catalogued exact
KiCad version:

```sh
kicad-team contract-coach --project-id <board-id> --capture --format text
```

The CLI and MCP contract coach compare pin functions on repeated instances of
the same connector symbol. A function such as `PWR` on `J1`, `J2`, and `J3`
appears for review when any of those pins is absent from the exported nets or
they use differing nets. Ground/return-like functions also compare across
connector symbol types and within one connector, so a `GND` pin on a USB symbol
and an `RTN` pin on a serial symbol can surface together. A narrow set of named
supply functions also compares across symbols: `PWR`/`POWER`, `VBUS`, `VCC`,
`VDD`, and common voltage labels. The checker preserves rail identity, so
`VBUS` and `VCC` are not treated as synonyms. These hints use symbol pin
definitions even when a pin is unconnected. The connector-reference hint
recognizes `J`, `P`, `X`, and `CN` numbers. Other pin names and unusual
reference prefixes may need direct review without a hint.

A connector with at least three connected non-shield pins and no connected
ground/return-like pin also appears for review. A shield connection does not
count as a signal return. This is a missing-context prompt; isolated interfaces
can be valid. If assigned nets have return-like names but the symbol pin
functions do not identify a return, the lint report shows those names as
context. It does not treat the net label as proof of the connector pin's role.

Design lint also reports an individual named supply or return pin when the
native netlist shows no net assignment and no repeated-function finding already
covers it. This catches a potentially forgotten connector power or return pin
even when there is no matching pin on another connector. It remains a review
hint because unused pins and isolated interfaces can be intentional.

The report also flags numbered return-like net names such as `0V CTRL 1` /
`0V CTRL 2` and `USB1_GND` / `USB2_GND`. Net-name hints are deliberately
narrow and do not include shield names. Every hint is `UNREVIEWED`: similar
names or functions are reasons to compare the approved pinout with the design,
not proof that the pins should be tied.

The separate [design lint lane](DESIGN_LINT.md) gives these patterns stable
finding fingerprints and project-owned review decisions. Native `verify` and
`ci --kicad` runs retain that lint report alongside the KiCad results.

Capture writes only under the project's ignored `build/` directory. A retained
native summary can be inspected with
`--native-summary build/<run>/<board-id>/summary.json` after its source,
toolchain, and netlist hashes are checked. Native PCB validation exports the
netlist even when the component contract is empty; it still fails that empty
contract and names any detected connector candidates in the failure.

## Record connector interface coverage

Design lint reports whether each symbol-backed connector candidate has a
project-owned interface pin map or a reasoned not-applicable decision. The
candidate scan recognizes numeric `J`, `P`, `X`, and `CN` references and
symbols from standard `Connector` or `Connector_*` libraries, excluding
`Connector:TestPoint*`. It can miss custom library aliases and can include
local jumpers or test headers; `UNASSESSED` never means that every physical
interface was found. When one custom symbol instance has a project-owned
interface review, instances using the same exact symbol are also listed for
inventory disposition. Each peer still needs its own interface map or
not-applicable review; matching symbol identity does not establish wiring.

The project manifest can bind a catalogued interface to a schematic component
and map each interface pin number to the component's pin number. Every other
exported symbol pin needs a reason in `unlisted_pin_reasons`. For example, a
shield or mounting pin can be accounted for there without asserting that it is
connected to signal return:

```json
{
  "connector_inventory_review": {
    "basis": "Reviewed the complete schematic component inventory for external interfaces"
  },
  "interfaces": ["service-serial"],
  "connector_reviews": [
    {
      "reference": "J1",
      "disposition": "interface",
      "basis": "Reviewed service connector pinout revision C",
      "interface_id": "service-serial",
      "pin_map": {"1": "1", "2": "2"},
      "unlisted_pin_reasons": {"3": "Shield pin reviewed separately"}
    },
    {
      "reference": "J2",
      "disposition": "not_applicable",
      "basis": "Local manufacturing jumper; not an external interface"
    }
  ]
}
```

This is a fragment of `project.json`. `connector_inventory_review` records the
project owner's review basis for the complete schematic interface inventory.
Every external or local connector candidate still needs an entry in
`connector_reviews`; use `not_applicable` for a reviewed component that is not
an external interface. If the project has no external connectors, the basis
can say that the complete schematic inventory was reviewed and none are
present. `service-serial` must exist in the configured interface catalog.
Coverage compares catalog pin numbers and the complete pin-number inventory
exported for each symbol; it does not compare signal names or assert net
relationships. For exported pins omitted from the review map and unlisted-pin
reasons, the report shows KiCad's native symbol function, electrical type, and
net assignment when available, including `<unconnected>` for an open pin. This
makes an open ground-looking contact visible for review without asserting that
it must be connected. Use the electrical contract's `pin_connectivity` and
`grounding` sections for required common nets, isolated domains, and grounds.

When the inventory review is present, a connected, unaccounted connector pin
with native electrical type `power_in` also gets the
`connector.unreviewed_power_input_assignment` finding. Add it to the approved
interface map or document why it is outside the interface. This is a coverage
prompt: KiCad's electrical type does not identify a supply, return, or required
peer connection. Turning the rule off does not complete connector coverage.

An assigned native `power_out` pin left outside the reviewed pinout receives
the same kind of coverage prompt from
`connector.unreviewed_power_output_assignment`. The type does not prove the
connector pin is a board source or establish a required shared net; the
project-owned pinout still supplies that role decision.

Some connector libraries type supply contacts as `passive` while naming the
pin function `VBUS`, `VCC`, or another recognized supply alias. An assigned
passive contact of this kind also receives a review prompt when it is absent
from the current pinout, through
`connector.unreviewed_passive_supply_assignment`. Qualified functions such as
`VBUS_SENSE`, return contacts, open pins, and pins with directional power types
are excluded. The name is only a clue: it does not establish voltage,
direction, board role, or a required common connection.

An assigned passive contact whose native function is return-like but remains
outside the authored pinout receives a separate prompt from
`connector.unreviewed_passive_return_assignment`. It asks for a pinout role
or an explicit reason that the pin is outside the interface. It does not
require separate returns to be joined; a reviewed interface can preserve
distinct return domains. Shield and chassis functions stay separate, and
schematic assignment does not prove PCB continuity.

Other assigned, named passive contacts left outside the approved pinout receive
`connector.unreviewed_passive_contact_assignment` when a complete connector
inventory review exists. This catches contacts such as `UART_TX`, `SDA`, or
`D+` that are not classified by the bounded supply or return rules. The
connector coverage report already lists unaccounted pins and keeps the project
at `REVIEW`; this rule adds a focused, individually overridable pin finding.
Qualified names such as `VBUS_SENSE` can receive this neutral contact prompt
because the supply check does not classify them as a supply. Function text
does not identify the contact's role or say whether it should share a net.
Generic and numeric-only functions, open contacts, directional types, stale
evidence, DNP connectors, and incomplete inventory reviews remain outside this
rule. Turning it off does not complete connector coverage.

Assigned active signal contacts with meaningful functions receive a similar
`connector.unreviewed_active_contact_assignment` prompt for native input,
output, bidirectional, tri-state, open-collector, and open-emitter types. It
helps review singleton connectors that peer-comparison checks cannot compare.
The symbol does not establish protocol, board-boundary direction, required net
relationships, or PCB continuity.

## Scope comparisons between similar connector instances

Some boards use the same generic connector symbol for separate interfaces,
such as UART1 and UART2 headers. A reviewed connector can set
`peer_assignment_group` to define which instances the generic pin-assignment
heuristics should compare. Each group needs a `peer_assignment_basis`:

```json
{
  "interfaces": ["uart-header"],
  "connector_reviews": [
    {
      "reference": "J1",
      "disposition": "interface",
      "basis": "Reviewed UART1 connector pinout revision A",
      "interface_id": "uart-header",
      "pin_map": {"1": "1", "2": "2", "3": "3"},
      "peer_assignment_group": "uart1",
      "peer_assignment_basis": "J1 is the UART1 interface"
    },
    {
      "reference": "J2",
      "disposition": "interface",
      "basis": "Reviewed UART2 connector pinout revision A",
      "interface_id": "uart-header",
      "pin_map": {"1": "1", "2": "2", "3": "3"},
      "peer_assignment_group": "uart2",
      "peer_assignment_basis": "J2 is the UART2 interface"
    }
  ]
}
```

Peer groups scope comparisons of generic pin numbers and non-return/supply pin
functions. Return pins and mapped supply contacts have separate optional
comparison groups because they can have different electrical review scopes
from the connector's data interface:

```json
{
  "reference": "J1",
  "disposition": "interface",
  "basis": "Reviewed connector pinout revision A",
  "interface_id": "usb-interface",
  "pin_map": {"1": "1", "2": "2", "3": "3"},
  "return_comparison_group": "host-side-returns",
  "return_comparison_basis": "Compare this return with the shared host reference"
}
```

Every mapped return participant must have a complete, current source-matched
group before return comparisons are partitioned. A split among members of one
group still prompts review. Missing or stale scope restores the broad return
comparison. A declared return group on an interface with no mapped return role
makes connector coverage incomplete. Group membership controls which pins the
heuristic compares; it does not assert electrical continuity, bonding, or
isolation. As with other review prompts, the project owner must decide the
actual electrical relationship.

For generic or numeric-only supply contacts, use
`supply_comparison_group` and `supply_comparison_basis` when connectors with the
same exact catalogued `voltage_domain` belong to separate power comparison
scopes. A split within one group still prompts review; separate groups suppress
only cross-group comparisons. Every participating supply map must be complete,
current, and source-matched before the scope applies. Missing or stale scope
restores the broad comparison, and a declared supply group without a mapped
voltage-domain supply role makes connector coverage incomplete. This field
does not say that pins in one group must be electrically connected, or that
different groups are isolated. Use an independently reviewed
`pin_connectivity` or `grounding` requirement to assert a required connection.

```json
{
  "reference": "J1",
  "disposition": "interface",
  "basis": "Reviewed connector pinout revision A",
  "interface_id": "usb-interface",
  "pin_map": {"1": "1", "2": "2", "3": "3"},
  "supply_comparison_group": "always-on-5v",
  "supply_comparison_basis": "Compare only connectors on the reviewed always-on 5 V domain"
}
```

The interface catalog can give each pin an optional heuristic role: `signal`,
`return`, `supply`, `shield`, or `other`. A complete source-matched map can
refine connector checks when native pin-function text is absent, generic
(`Pin_N`), or numeric-only: `return` roles participate in the repeated-return
and connected-return hints, while unconnected `return` and `supply` roles
participate in their pin-specific hints. Generic or numeric-only supply
contacts across connector symbols also receive a repeated-pin review prompt
when their exact authored `voltage_domain` values match and their net
assignments differ. This can expose a split supply that native pin functions
do not name. Stale, incomplete, or digestless coverage is ignored for this
role refinement. Matching roles and domains only identify a review candidate;
they do not declare common nets, bonds, or required connectivity. Independent,
switched, ORed, or isolated sources can be intentional. Use the electrical
contract's `pin_connectivity` and `grounding` sections to author required
relationships.

For a mapped signal pin with a generic or missing native function and no net
assignment, `connector.mapped_interface_signal_unassigned` requests review.
Record an intentional open on the mapped component pin with
`unconnected_pin_reasons`, for example
`{"2": "Intentionally unused in this interface revision"}`. This field is
separate from `unlisted_pin_reasons`: the former documents a mapped contact
that is intentionally open, while the latter accounts for a symbol pin that
is outside the selected interface. If a pin with an intentional-open reason is
assigned to a net, connector coverage becomes incomplete. The lint remains a
review prompt; it does not decide which net belongs on the contact.

The project can also opt in to the return-distribution heuristic described in
the [design lint guide](DESIGN_LINT.md#review-connector-return-contact-distribution).
For that check, classify every mapped pin. Its threshold counts only `signal`
and `return`; the other roles are excluded and shown in the report. These
classification roles still do not declare that return contacts share a net.

The report distinguishes `COMPLETE`, `INCOMPLETE`, `UNDECLARED`,
`SCOPE_UNREVIEWED`, and `UNASSESSED` coverage. An unreviewed or incomplete
candidate, missing inventory review, or empty unassessed scope keeps design
lint at `REVIEW` even if all heuristic findings were ignored. `COMPLETE` means
the project recorded its inventory review and the declared interface and
symbol pin inventories were accounted for; it does not independently prove
that the review found every real-world interface.

## Author the connection requirement

In the project-owned electrical contract, a required `pin_connectivity`
section lists reviewed pin relationships. For three hypothetical connector
power pins that must share the approved `+5V` net:

```json
{
  "pin_connectivity": {
    "mode": "required",
    "basis": "Approved synthetic connector pinout and electrical-owner review",
    "rules": [
      {
        "id": "shared-port-power",
        "basis": "All three ports receive the same reviewed rail",
        "topology": "common_net",
        "pins": ["J1.1", "J2.1", "J3.1"],
        "net": "+5V"
      }
    ]
  }
}
```

These references are synthetic, not a USB or serial connector pinout. The
`net` field names an approved rail; omitting it checks only that the pins
share one net. Include a supply-source pin in the rule or use the reviewed
net name when the source connection matters. A missing pin, a pin on several
nets, the wrong net, or an unknown component fails the check.

For intentionally independent outputs, use `"topology": "separate_nets"`
with the selected pins and no `net` field. This fails if those pins become
shorted onto one schematic net. A repeated function name alone never selects
`common_net` or `separate_nets`. To record an intentionally unused pin, use
`"topology": "unconnected"` with the exact pin and a basis explaining the
approved disposition. The check fails if the pin later receives a schematic
net assignment. It also requires native symbol pin inventory for each referenced
component; absent inventory fails closed as missing evidence, and a stale pin
reference fails against the available inventory. Pin relationships can cover
power, returns, and other reviewed connector functions. The separate
`grounding` section still covers declared ground domains and component
ground-pin review.

Use `"topology": "assigned"` when each exact pin must have one schematic net
assignment but the project does not require those pins to share a net or name a
specific rail. It accepts either shared or different nets and fails for an open
pin or a pin assigned to multiple nets. If a required pin is open, native symbol
pin inventory must establish that the pin exists; an observed net assignment
itself identifies a connected pin. This makes the assignment requirement
explicit without inferring commoning from similar connectors or pin names.

```json
{
  "id": "required-port-contacts",
  "basis": "Each approved port power contact is wired",
  "topology": "assigned",
  "pins": ["J1.1", "J2.1"]
}
```

```json
{
  "id": "reserved-mode-pin",
  "basis": "This assembly does not populate the optional mode connection",
  "topology": "unconnected",
  "pins": ["J1.7"]
}
```

New `kicad-team electrical --init` contracts start with `pin_connectivity`
pending, so the owner must review it. Older contracts without the section
remain valid for compatibility, but their electrical report makes no claim
about connector pin relationships. Review and add the section before relying
on this check for a production handoff.

## Regression cases and limits

The tooling regressions use only synthetic connector symbols and netlists:

- Three approved `PWR` pins must share `+5V`; one unconnected or on another
  net fails the reviewed relationship.
- Three approved return pins must share `GND`; three separate return nets or
  one stray pin fail the exact ground-domain requirement.
- Two connector supplies are intentionally independent; separate nets pass
  and a newly shared net fails the reviewed relationship.
- The four-port DB9 return fixture is checked both as a common-net contract
  and as assignment-only. Its split-domain case passes assignment-only while
  failing the common-net requirement; the shared control passes both.

Run native and electrical verification against the exact source intended for
release:

```sh
kicad-team verify --project <board-id> --depth electrical --format text
```

The checks establish schematic net membership, per-pin net assignment, or an
explicitly required unconnected disposition. A specified net tie or bond needs
its own schematic and PCB review; a direct `common_net` rule does not describe
an indirect path.
Review connector pads, planes, and reference points on the PCB, then test
first-article continuity according to the approved pinout before production
acceptance.

[kicad-erc]: https://docs.kicad.org/10.0/en/eeschema/eeschema.html
