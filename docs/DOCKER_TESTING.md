# Container lint testing

Build the development image from the tooling checkout.

```sh
docker build -t kicad-tooling-tests .
docker run --rm kicad-tooling-tests
```

The default runs a small synthetic regression slice. Select other tests with
an explicit command.

```sh
docker run --rm kicad-tooling-tests python -I -B -m pytest -p no:cacheprovider \
  -m 'design_lint and power_lint' tests/test_power_path_native_pin_identity.py
```

Tests requiring a separate public template checkout can mount it read-only.
Replace the host path with the absolute path to that checkout.

```sh
docker run --rm --mount type=bind,source=/absolute/path/to/public-template,target=/template,readonly \
  -e KICAD_TEMPLATE_ROOT=/template kicad-tooling-tests \
  python -I -B -m pytest -p no:cacheprovider tests/test_power_paths.py
```

The image provides Python tooling. Native KiCad checks require the pinned
native-tool environment used by hosted acceptance. This image does not establish
native compatibility. The development extra requires network access during build.
Keep proprietary project checkouts outside the build context and do not mount
them for synthetic tests.
