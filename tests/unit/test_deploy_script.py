"""Deployment wrapper tests; fake uv ensures these never call AWS or install tooling."""

import json
import importlib.util
import os
from pathlib import Path
import subprocess

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "deploy.sh"
spec = importlib.util.spec_from_file_location(
    "artifact_manifest", SCRIPT.parent / "scripts/artifact_manifest.py"
)
artifact_manifest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(artifact_manifest)


@pytest.fixture
def deployment(tmp_path):
    artifact = tmp_path / "artifact"
    template = artifact / ".aws-sam/build/template.yaml"
    template.parent.mkdir(parents=True)
    template.write_text(
        "Resources:\n  Function:\n    Type: AWS::Serverless::Function\n    Properties:\n      CodeUri: ../../.build/lambda\n"
    )
    (artifact / ".build/lambda/harvest").mkdir(parents=True)
    (artifact / ".build/lambda/harvest/__init__.py").write_text("# tested artifact\n")
    artifact_manifest.create(artifact)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "uv.json"
    fake_uv = bin_dir / "uv"
    fake_uv.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, pathlib, sys\n"
        "pathlib.Path(os.environ['DEPLOY_TEST_LOG']).write_text(json.dumps({'args': sys.argv[1:], 'cwd': os.getcwd()}))\n"
        "sys.exit(int(os.environ.get('DEPLOY_TEST_EXIT', '0')))\n"
    )
    fake_uv.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "DEPLOY_TEST_LOG": str(log)}
    args = [
        "bash",
        str(SCRIPT),
        "--artifact",
        str(artifact),
        "--stack-name",
        "harvest-staging",
        "--s3-bucket",
        "example-artifacts",
        "--region",
        "ap-northeast-1",
        "--parameter-overrides",
        "EnvironmentName=staging",
    ]
    return artifact, log, env, args


def test_dry_run_does_not_run_uv_or_rebuild(deployment):
    _, log, env, args = deployment
    result = subprocess.run(args, env=env, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    assert not log.exists()
    assert "sam deploy" in result.stdout
    assert "--confirm-changeset" in result.stdout


def test_execute_uses_saved_artifact_with_explicit_region_and_no_rebuild(deployment):
    artifact, log, env, args = deployment
    result = subprocess.run(
        args + ["--execute"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    call = json.loads(log.read_text())
    assert call["args"][:7] == [
        "tool",
        "run",
        "--python",
        "3.14",
        "--from",
        "aws-sam-cli==1.174.1",
        "sam",
    ]
    assert call["args"][7] == "deploy"
    assert str(artifact / ".aws-sam/build/template.yaml") in call["args"]
    assert call["args"][-2:] == ["--parameter-overrides", "EnvironmentName=staging"]
    assert call["cwd"] != str(artifact)
    assert not Path(call["cwd"]).exists()


def test_command_failure_is_propagated_and_temporary_directory_removed(deployment):
    _, log, env, args = deployment
    result = subprocess.run(
        args + ["--execute"],
        env={**env, "DEPLOY_TEST_EXIT": "17"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 17
    assert not Path(json.loads(log.read_text())["cwd"]).exists()


def test_incomplete_artifact_is_rejected_before_any_tool_invocation(deployment):
    artifact, log, env, args = deployment
    (artifact / ".aws-sam/build/template.yaml").unlink()
    result = subprocess.run(
        args + ["--execute"], env=env, capture_output=True, text=True, check=False
    )
    assert result.returncode == 2
    assert not log.exists()


def test_unrestricted_sam_options_cannot_override_the_selected_artifact(deployment):
    _, log, env, args = deployment
    result = subprocess.run(
        args + ["--execute", "--template-file", "other.yaml"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert not log.exists()


@pytest.mark.parametrize(
    "changed", [".build/lambda/harvest/__init__.py", ".aws-sam/build/template.yaml"]
)
def test_changed_or_mixed_artifact_is_rejected_before_sam(deployment, changed):
    artifact, log, env, args = deployment
    with (artifact / changed).open("a") as stream:
        stream.write("# changed after successful build\n")
    result = subprocess.run(
        args + ["--execute"], env=env, capture_output=True, text=True, check=False
    )
    assert result.returncode == 2
    assert "differs from its manifest" in result.stderr
    assert not log.exists()


def test_pre_manifest_artifact_requires_rebuild(deployment):
    artifact, log, env, args = deployment
    (artifact / ".build/lambda-manifest.json").unlink()
    result = subprocess.run(args, env=env, capture_output=True, text=True, check=False)
    assert result.returncode == 2
    assert "rebuild with make build" in result.stderr
    assert not log.exists()


@pytest.mark.parametrize(
    "parameters",
    [
        [],
        ["EnvironmentName=unknown"],
        ["EnvironmentName=staging", "EnvironmentName=prod"],
        ["ParameterKey=EnvironmentName,ParameterValue=prod"],
    ],
)
def test_environment_must_be_explicit_and_unambiguous(deployment, parameters):
    _, log, env, args = deployment
    supplied = args[:-2] + (["--parameter-overrides", *parameters] if parameters else [])
    result = subprocess.run(
        supplied + ["--execute"], env=env, capture_output=True, text=True, check=False
    )
    assert result.returncode == 2
    assert not log.exists()
