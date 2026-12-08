"""Build and evaluate an editable uv checkout from the separate organizer verifier."""

import argparse
import hashlib
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from behavior import evaluate


HERE = Path(__file__).resolve().parent


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True)+"\n", encoding="utf-8")


def command(args, cwd, env, user, base, timeout):
    with base.with_suffix(".stdout").open("wb") as stdout, base.with_suffix(".stderr").open("wb") as stderr:
        try:
            sub = subprocess.run(args, cwd=cwd, env=env, stdout=stdout, stderr=stderr, timeout=timeout,
                                 user=user.pw_uid, group=user.pw_gid, extra_groups=[], umask=0o022)
            code = sub.returncode
        except subprocess.TimeoutExpired:
            dump(base.with_suffix(".json"), {"args":args,"timed_out":True})
            raise RuntimeError(f"{args[0]} exceeded the local {timeout}-second observation limit")
    dump(base.with_suffix(".json"), {"args":args,"exit":code})
    return code


def verify_inputs():
    data = json.loads((HERE/"fixture-provenance.json").read_text())
    if digest(HERE/"upstream-original.rs") != data["trusted_test_source_sha256"]:
        raise RuntimeError("Original test harness hash mismatch")
    actual = {path.relative_to(HERE).as_posix() for path in (HERE / "fixtures").rglob("*") if path.is_file()}
    if actual != set(data["fixtures"]):
        raise RuntimeError("Private fixture inventory differs from the captured inputs")
    for rel, expected in data["fixtures"].items():
        if digest(HERE/rel) != expected:
            raise RuntimeError("Private fixture hash mismatch at "+rel)
    return data["leaf_names"]


def build(checkout, target, env, builder, evidence):
    code = command(["cargo","build","--locked","--offline","--message-format=json","-p","uv","--bin","uv"],
                   checkout,env,builder,evidence/"build",1800)
    if code:
        stderr = (evidence/"build.stderr").read_text(errors="replace")
        output = (evidence/"build.stdout").read_text(errors="replace")
        if code in {-9, 137} or any(term in (stderr+output).lower() for term in
                                    ("no space left on device", "cannot allocate memory", "signal: 9", "signal: 9 (sigkill)")):
            raise RuntimeError("Cargo build was interrupted by a resource or process failure")
        for line in output.splitlines():
            try:
                record = json.loads(line)
            except ValueError:
                continue
            message = record.get("message", {})
            if record.get("reason") != "compiler-message" or message.get("level") != "error":
                continue
            for span in message.get("spans", []):
                source = (checkout / span["file_name"]).resolve()
                if span.get("is_primary") and source.is_relative_to(checkout) and source.is_file():
                    return None, None, []
        if ("failed to parse manifest" in stderr or "failed to parse lock file" in stderr) and str(checkout) in stderr:
            return None, None, []
        # A declared local dependency or workspace member may have lost its manifest.
        # Check the path reported by Cargo against the restored tree before assigning fault.
        if "No such file or directory" in stderr and "failed to load manifest" in stderr:
            for filename in re.findall(r"failed to read `([^`]+/Cargo\.toml)`", stderr):
                manifest = Path(filename)
                if manifest.is_absolute() and manifest.resolve().is_relative_to(checkout) and not manifest.exists():
                    return None, None, []
        raise RuntimeError("Cargo did not produce a completed build or an attributable source diagnostic; inspect the build log")
    rlib = None
    executable = None
    search_paths = set()
    with (evidence/"build.stdout").open(encoding="utf-8") as log:
        for line in log:
            try:
                record=json.loads(line)
            except ValueError:
                continue
            if record.get("reason") == "build-script-executed":
                search_paths.update(record.get("linked_paths", ()))
            if record.get("reason") != "compiler-artifact":
                continue
            for filename in record["filenames"]:
                if filename.endswith((".rlib", ".rmeta", ".so")):
                    search_paths.add("dependency=" + str(Path(filename).parent))
            if record["target"]["name"] == "uv_pep508":
                rlib = next((Path(x) for x in record["filenames"] if x.endswith(".rlib")),rlib)
            if record["target"]["name"] == "uv" and record["target"]["kind"] == ["bin"]:
                executable = Path(record["executable"])
    if not rlib or not executable or not all(p.is_file() and p.resolve().is_relative_to(target.resolve()) for p in (rlib,executable)):
        raise RuntimeError("Cargo succeeded without the expected pinned target artifacts")
    return executable, rlib, sorted(search_paths)


def protected(rlib, search_paths, targets, root, evidence, env, builder, runner):
    harness = root/"upstream.rs"
    shutil.copyfile(HERE/"upstream-original.rs", harness)
    harness.chmod(0o444)
    output = root/"compiled"
    output.mkdir()
    os.chown(output,builder.pw_uid,builder.pw_gid)
    binary = output/"original-tests"
    rustc = ["rustc", "--edition=2024", "--error-format=json", "--test", "--crate-name", "organizer_upstream",
             str(harness), "--extern", "uv_pep508=" + str(rlib)]
    for directory in search_paths:
        rustc.extend(["-L", directory])
    rustc.extend(["-o", str(binary)])
    code = command(rustc, root, env, builder, evidence/"compile-protected", 360)
    if code:
        diagnostics = []
        for line in (evidence / "compile-protected.stderr").read_text(errors="replace").splitlines():
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if message.get("level") == "error" and message.get("code"):
                diagnostics.append(message["code"]["code"])
        # The protected source references original public items. An incompatible
        # candidate API is a measurable regression. Broken linkage or tooling is ungraded.
        api_errors = {"E0061", "E0277", "E0308", "E0412", "E0425", "E0432", "E0433", "E0599", "E0603", "E0624"}
        if code == 1 and diagnostics and set(diagnostics) <= api_errors:
            return {leaf:{"pass":False,"executed":False,"reason":"candidate API is incompatible with the original Rust test",
                          "diagnostics":diagnostics} for leaf in targets}
        raise RuntimeError("Protected Rust harness could not be built reliably; inspect compile-protected.stderr")
    fixed = root/"original-tests"
    shutil.copyfile(binary,fixed)
    fixed.chmod(0o555)
    listing = evidence/"list-protected"
    if command([str(fixed),"--list"],root,env,runner,listing,90):
        raise RuntimeError("Protected Rust test inventory could not be read")
    registered = {s.removesuffix(": test") for s in listing.with_suffix(".stdout").read_text().splitlines()
                  if s.endswith(": test")}
    if registered != set(targets):
        raise RuntimeError("Compiled protected test inventory differed from its verified original source")
    judgments={}
    for leaf in targets:
        path=evidence/("upstream-"+leaf.rsplit("::",1)[-1])
        code=command([str(fixed),leaf,"--exact","--test-threads=1"],root,env,runner,path,90)
        text=path.with_suffix(".stdout").read_text(errors="replace")
        passed = ("test "+leaf+" ... ok") in text
        ran = passed or ("test "+leaf+" ... FAILED") in text
        if not ran:
            raise RuntimeError("Protected Rust test did not report a completed named case: " + leaf)
        judgments[leaf]={"pass":code==0 and passed and "1 passed; 0 failed" in text,"executed":ran,"exit":code}
    return judgments


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--checkout",type=Path,required=True)
    cli.add_argument("--evidence",type=Path,required=True)
    cli.add_argument("--target",type=Path,default=Path("/opt/uv-target"))
    cli.add_argument("--invalid-workspace", help="Trusted collection/restore diagnostic")
    options=cli.parse_args()
    check=options.checkout.resolve()
    evidence=options.evidence.resolve()
    evidence.mkdir(mode=0o700,parents=True,exist_ok=True)
    reward=evidence/"reward.txt"
    reward.unlink(missing_ok=True)
    start=time.monotonic()
    try:
        if os.getuid()!=0:raise RuntimeError("separate verifier requires a privileged coordinator")
        builder=pwd.getpwnam("maintainer")
        runner=pwd.getpwnam("uvcase")
        leaves=verify_inputs()
        for cmd in ("cargo","rustc","git"):
            if not shutil.which(cmd):raise RuntimeError("verifier tool missing: "+cmd)
        if not os.access("/opt/uv-baseline/bin/uv", os.X_OK):
            raise RuntimeError("Trusted offline requirements consumer is missing")
        env={k:os.environ[k] for k in ("PATH","RUSTUP_HOME","LANG","LC_ALL") if k in os.environ}
        env.update(HOME=builder.pw_dir,CARGO_HOME=builder.pw_dir+"/.cargo",CARGO_TARGET_DIR=str(options.target),
                   CARGO_NET_OFFLINE="true",CARGO_PROFILE_DEV_DEBUG="0",CARGO_PROFILE_TEST_DEBUG="0",
                   CARGO_INCREMENTAL="0",CARGO_BUILD_JOBS="3",AWS_LC_SYS_USE_SYSTEM="0")
        invalid = options.invalid_workspace
        if not invalid:
            for name in ("Cargo.toml", "Cargo.lock"):
                if not (check / name).is_file():
                    invalid = f"Submitted workspace is missing its root {name}"
                    break
        if invalid:
            binary = None
        else:
            binary,rlib,search_paths=build(check,options.target,env,builder,evidence)
        if binary is None:
            report={"build":False,"upstream":{x:{"pass":False,"executed":False} for x in leaves},
                    "checks":{f"U{x}":{"pass":False,"executed":False,"reason":invalid or "candidate build failed"} for x in range(1,8)}}
        else:
            with tempfile.TemporaryDirectory(prefix="uv-private-") as tmp:
                scratch=Path(tmp)
                scratch.chmod(0o711)
                trusted_bin=scratch/"submitted-uv"
                shutil.copyfile(binary,trusted_bin)
                trusted_bin.chmod(0o555)
                original=protected(rlib,search_paths,leaves,scratch,evidence,env,builder,runner)
                checks=evaluate(trusted_bin,scratch,evidence/"commands",runner)
                report={"build":True,"upstream":original,"checks":checks,"submitted_binary_sha256":digest(trusted_bin)}
        report["passed_checks"]=sum(v["pass"] for v in report["checks"].values())
        report["reward"]=int(report["build"] and report["passed_checks"]==7 and all(x["pass"] for x in report["upstream"].values()))
        report["elapsed_seconds"]=round(time.monotonic()-start,3)
        dump(evidence/"checks.json",report)
        ready=evidence/"reward.ready"
        ready.write_text(str(report["reward"])+"\n")
        os.replace(ready,reward)
        print(json.dumps({"build":report["build"],"passed_checks":report["passed_checks"],"reward":report["reward"]}))
        return 0
    except (OSError,RuntimeError,ValueError,KeyError) as exc:
        dump(evidence/"infrastructure-error.json",{"error":str(exc),"elapsed_seconds":round(time.monotonic()-start,3)})
        print("Verifier infrastructure error: "+str(exc),file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
