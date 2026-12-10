# Synthetic PCB access probe snapshot

`snapshot.json` is a tooling-owned typed snapshot used by the mocked PCB access
fixture-lane test. It exercises front/back exposure, DNP and netless neighbors,
an unavailable target surface, circular and oval aperture controls, an exact
rectangular fit, a rectangular narrow-axis fault, and unsupported drilled-pad
fit. It uses the same complete endpoint inventory as the native lane and
snapshot schema 17. The test fills source hash, project version, image, probe
hash, and request hash from the temporary public-template checkout at runtime.
This is not a native KiCad export or a product-board fixture.
