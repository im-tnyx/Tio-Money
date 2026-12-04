"""Deterministic isolated fixture workflow. Never deploys or accesses credentials."""
import base64
import lzma
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def render():
    materialize = ""
    for filename in ("attribution_guard.py", "attribution_publisher.py", "native_attribution.py", "fixture133_publisher.py"):
        data = base64.b64encode(lzma.compress((ROOT / filename).read_bytes())).decode()
        script = ("import base64,lzma\nfrom pathlib import Path\n"
                  f"Path({filename!r}).write_bytes(lzma.decompress(base64.b64decode({data!r})))\n")
        assert len(script) < 20000
        materialize += f"      - name: Materialize reviewed {filename}\n        run: |\n          python3 -I -S - <<'PY'\n"
        materialize += "".join("          " + line + "\n" for line in script.splitlines()) + "          PY\n"
    text = """name: Isolated PR 133 attribution
on:
  workflow_dispatch:
    inputs:
      source_run_id:
        required: true
        type: string
      fixture_pr:
        required: true
        type: string
permissions: {}
concurrency:
  group: isolated-attribution-fixture-133
  cancel-in-progress: false
jobs:
"""
    for stage in ("validate", "publish"):
        text += f"""  {stage}:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    if: >-
      github.repository_id == '1462654174' &&
      github.event_name == 'workflow_dispatch' &&
      github.ref == 'refs/tags/attribution-fixture-133-v1' &&
      github.actor_id == '271889561' && github.run_attempt == '1'
"""
        if stage == "publish":
            text += "    needs: validate\n    environment: attribution-fixture-133-v1\n"
        else:
            text += "    outputs:\n      digest: ${{ steps.evaluate.outputs.digest }}\n"
        text += """    permissions:
      actions: read
      contents: read
      checks: read
      pull-requests: read
    steps:
""" + materialize + """      - name: Evaluate isolated fixture
        id: evaluate
        env:
          GH_TOKEN: ${{ github.token }}
          FIXTURE_PR: ${{ inputs.fixture_pr }}
          SOURCE_RUN: ${{ inputs.source_run_id }}
"""
        if stage == "publish":
            text += """          VALIDATION_DIGEST: ${{ needs.validate.outputs.digest }}
          ATTRIBUTION_APP_PEM: ${{ secrets.ATTRIBUTION_APP_PEM }}
"""
        text += f"        run: python3 -S fixture133_publisher.py {stage}\n"
    return text


if __name__ == "__main__":
    print(render(), end="")
