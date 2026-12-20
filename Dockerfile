# syntax=docker/dockerfile:1
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SETUPTOOLS_SCM_PRETEND_VERSION_FOR_KICAD_TEAM_TOOLING=0.5.3.dev0

COPY pyproject.toml README.md LICENSE ./
COPY kicad_tooling/ ./kicad_tooling/
COPY tests/ ./tests/
COPY scripts/ ./scripts/
COPY docs/ ./docs/
# BuildKit retains downloads across source changes without adding them to the image.
RUN --mount=type=cache,target=/root/.cache/pip \
    python -I -m pip install '.[dev]'

# A focused synthetic lint slice runs by default. Override CMD for other selectors.
CMD ["python", "-I", "-B", "-m", "pytest", "-p", "no:cacheprovider", "-q", "tests/test_capacitance_values.py", "tests/test_crystal_load_evidence.py", "tests/test_power_path_native_pin_identity.py", "tests/test_diode_native_pin_roles.py"]
