"""Digest-pinned KiCad 10 images shared by exact native fixture lanes."""

KICAD_10_NATIVE_TOOLCHAINS = (
    (
        "10.0.0",
        (
            "ghcr.io/kicad/kicad:10.0.0@sha256:"
            "9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3"
        ),
    ),
    (
        "10.0.5",
        (
            "ghcr.io/kicad/kicad:10.0.5@sha256:"
            "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c"
        ),
    ),
)

# KiCad 10.0.9 is isolated to D356A layer-span coverage because earlier
# pinned releases omit blind/buried via spans from IPC-D-356 exports.
KICAD_10_0_9_IPCD356A_TOOLCHAIN = (
    "10.0.9",
    "kicad/kicad:10.0.9@sha256:95b9db852c7025111dcbe2cd774e2a102522fad71d74c0257807368513180793",
)
