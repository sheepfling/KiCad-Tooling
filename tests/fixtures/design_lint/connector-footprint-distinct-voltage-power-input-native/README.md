# Unanchored distinct-voltage connector power-input fixtures

These tooling-owned synthetic schematics exercise
`connector.footprint_distinct_voltage_power_input_unanchored`. The two fitted
connector symbols have distinct native symbol IDs but share the same exact
value, footprint, complete two-pin inventory, and native function/type data.
Their `BIAS_IN` pins are `power_in` contacts.

The fault assigns those contacts to `+3V3` and `5V`. Their explicit positive
nominal voltage labels differ, and the second passive contact is split between
`PORT_A` and `PORT_B`, leaving no common-net anchor. The control assigns both
power inputs to `+3V3` and both passive contacts to `PORT_A`. These fixtures
validate a low-context review prompt only; separate inputs may be intentional,
and the rule never requires the rails to be joined.

SHA-256 source digests:

- `fault.kicad_sch`: `a9cbddba5b443c6672eccf39805fb14bdbc2b6dba7a68c65fd408dda9109f761`
- `control.kicad_sch`: `66aeea0edc0be7aca2a01d222d6655f3f1de050ceb2fb601a678989dfae61910`
