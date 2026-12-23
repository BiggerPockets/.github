import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "biggiepockets-review.yml"
STEP = "Report review metrics to Datadog LLM Obs"
EXPRESSION = re.compile(r"\$\{\{.*?\}\}", re.DOTALL)

FAKE_CURL = """#!/bin/sh
while [ $# -gt 0 ]; do
  case $1 in
    -o) shift; : > "$1" ;;
    -d|--data-binary)
      shift
      case $1 in
        @*) cp "${1#@}" "$CURL_BODY" ;;
        *) printf '%s' "$1" > "$CURL_BODY" ;;
      esac ;;
  esac
  shift
done
printf 202
"""


def telemetry_script():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    for job in workflow["jobs"].values():
        for step in job.get("steps") or []:
            if step.get("name") == STEP:
                return EXPRESSION.sub("EXPR", step["run"])
    raise AssertionError(f"no step named {STEP!r} in {WORKFLOW.name}")


@unittest.skipUnless(sys.platform == "linux", "the 128 KB cap on one argument is Linux's")
class ReviewTelemetryStep(unittest.TestCase):
    def test_prompt_templates_too_large_for_one_argument_reach_datadog(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        work = pathlib.Path(tmp.name)
        fakes = work / "bin"
        fakes.mkdir()
        curl = fakes / "curl"
        curl.write_text(FAKE_CURL)
        curl.chmod(0o755)
        script = work / "step.sh"
        script.write_text(telemetry_script())
        body = work / "body.json"
        first_pass_template = "first pass rule\n" * 6500
        arm_template = "synthesis rule\n" * 6500

        result = subprocess.run(
            ["bash", "-e", str(script)],
            env={
                "PATH": f"{fakes}:{os.environ['PATH']}",
                "RUNNER_TEMP": str(work),
                "GITHUB_REPOSITORY": "org/repo",
                "PR": "1",
                "DD_API_KEY": "key",
                "CURL_BODY": str(body),
                "FIRST_PASS_PROMPT_TEMPLATE": first_pass_template,
                "ARM_PROMPT_TEMPLATE": arm_template,
            },
            cwd=work,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        spans = json.loads(body.read_text())["data"]["attributes"]["spans"]
        templates = {span["name"]: span["meta"]["input"]["prompt"]["template"]
                     for span in spans if "prompt" in span["meta"]["input"]}
        self.assertEqual(templates, {"pi.first_pass": first_pass_template,
                                     "pi.synthesize": arm_template})


if __name__ == "__main__":
    unittest.main()
