"""Private end-user checks for an offline uv candidate."""

import contextlib
import hashlib
import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path
from itertools import product
from zipfile import ZipFile

from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import InvalidVersion, Version


FIXTURES = Path(__file__).resolve().parent / "fixtures"
SYSTEMS = {"Linux": "linux", "Darwin": "macos", "Windows": "windows"}
MIXED = {
    "A": "(python_full_version >= '3.13' or sys_platform == 'linux') and os_name == 'nt'",
    "B": "(sys_platform == 'win32' or python_full_version < '3.12') and os_name == 'posix'",
}
SIMPLE = {
    "A": "python_full_version >= '3.13' and os_name == 'nt'",
    "B": "python_full_version < '3.12' and os_name == 'posix'",
}


class Defect(Exception):
    pass


def require(ok, message):
    if not ok:
        raise Defect(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def identities(values):
    result = []
    for item in values:
        name,version = item.split("==",1)
        result.append((canonicalize_name(name), Version(version)))
    return sorted(result)


def target_names(target):
    return [f"{dist.metadata['Name']}=={dist.version}"
            for dist in importlib.metadata.distributions(path=[str(target)])]


def expected(family, system, minor, patch=0, *, replacement=False, refreshed=False,
             changed_scope=False, shared_edit=False, swapped=False):
    if family == "independent-version-forks":
        release = (minor, patch)
        older_backend = ((system == "Windows" and release < (13, 2))
                         or (system == "Darwin" and release >= (13, 2)))
        csv_cutoff = (13, 3) if refreshed else (13, 2)
        older_csv = system == "Linux" or (system == "Windows" and release < csv_cutoff)
        return {"ledger-ui==1.0.0", "ledger-codec==1.1.0",
                "ledger-backend==" + ("2.0.0" if older_backend else "2.1.0"),
                "ledger-csv==" + ("1.2.0" if older_csv else "1.3.0")}
    if family == "healthy":
        return {"steady-core==2.0.0", "steady-io==1.0.0"}
    if family in {"A", "boundary"}:
        selected = {"probe-base==" + ("1.1.0" if replacement else "1.0.0")}
        threshold = (13, 2) if family == "boundary" else (13, 0)
        if (system == "Windows" and (minor, patch) >= threshold) or (changed_scope and system == "Darwin"):
            selected.add("probe-wheel==1.0.0")
        return selected
    selected = {"ledger-ui==1.0.0", "ledger-csv==" + ("1.3.0" if replacement else "1.2.0")}
    if system == "Darwin":
        selected.add("ledger-codec==1.1.0")
    removed_parent = shared_edit and system == "Darwin" and (minor, patch) == (11, 2)
    if system in ({"Linux"} if changed_scope else {"Linux", "Darwin"}) and minor < 12 and not removed_parent:
        selected.update({"ledger-backend==" + ("2.1.0" if refreshed or swapped else "2.0.0"), "ledger-codec==1.1.0"})
    if family in {"fork", "fork-swapped"} and system == "Darwin" and minor >= 12:
        selected.update({"ledger-backend==" + ("2.0.0" if swapped else "2.1.0"), "ledger-codec==1.1.0"})
    return selected


class ProductCase:
    def __init__(self, root, family, binary, consumer, evidence, account):
        self.root = root
        self.family = family
        self.binary = str(binary)
        self.consumer = str(consumer)
        self.evidence = evidence
        self.evidence.mkdir(parents=True)
        self.account = account
        self.sequence = 0
        self.lock = root / "uv.lock"
        self.project = root / "pyproject.toml"
        self.python = sys.executable
        self.expected_project = digest(self.project)
        self.expected_wheels = {p.name: digest(p) for p in (FIXTURES / family / "wheelhouse").glob("*.whl")}

    def check_inputs(self):
        require(self.project.is_file() and not self.project.is_symlink() and digest(self.project) == self.expected_project,
                "the customer command changed its input project")
        wheels = {p.name: digest(p) for p in (self.root / "wheelhouse").glob("*") if p.is_file() and not p.is_symlink()}
        require(wheels == self.expected_wheels, "the customer command changed the offline package repository")

    def change(self, old, new):
        data = self.project.read_text(encoding="utf-8")
        if data.count(old) != 1:
            raise RuntimeError("Organizer fixture change anchor mismatch")
        updated = data.replace(old, new)
        self.project.write_text(updated, encoding="utf-8")
        self.expected_project = digest(self.project)
        with (self.evidence / "project-changes.jsonl").open("a", encoding="utf-8") as output:
            output.write(json.dumps({"before": data, "after": updated, "starting_lock_sha256": digest(self.lock)}) + "\n")

    def run(self, argv, label, *, deployment=None, journal=None, cache=None, project_environment=None):
        self.sequence += 1
        stem = self.evidence / f"{self.sequence:02d}-{label}"
        cwd = deployment or self.root
        work = cwd / "work" if deployment else cwd
        env = {key: value for key, value in os.environ.items() if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "LANG", "LC_ALL"}}
        env.update(HOME=str(work / "home"), TEMP=str(work / "tmp"), TMP=str(work / "tmp"),
                   TMPDIR=str(work / "tmp"), UV_CACHE_DIR=str(cache or work / "cache"), UV_OFFLINE="1",
                   UV_PYTHON_DOWNLOADS="never", UV_NO_CONFIG="1", UV_NO_PROGRESS="1", NO_COLOR="1",
                   PIP_NO_INDEX="1", PYTHONDONTWRITEBYTECODE="1")
        kwargs = {}
        if project_environment is not None:
            env["UV_PROJECT_ENVIRONMENT"] = str(project_environment)
        if self.account is not None:
            kwargs.update(user=self.account.pw_uid, group=self.account.pw_gid, extra_groups=[], umask=0o077)
        before = digest(self.lock)
        try:
            proc = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=75, **kwargs)
        except subprocess.TimeoutExpired as exc:
            stem.with_suffix(".stderr").write_bytes(exc.stderr or b"")
            raise RuntimeError(f"{label} exceeded the local 75-second observation limit") from exc
        record = {"args": argv, "cwd": str(cwd), "exit": proc.returncode, "lock_sha256_before": before,
                  "lock_sha256": digest(self.lock)}
        if journal:
            record.update(stdout=proc.stdout[:1024*1024].decode(errors="replace"),
                          stderr=proc.stderr[:1024*1024].decode(errors="replace"))
            with journal.open("a", encoding="utf-8") as output:
                output.write(json.dumps(record) + "\n")
        else:
            stem.with_suffix(".stdout").write_bytes(proc.stdout[:1024*1024])
            stem.with_suffix(".stderr").write_bytes(proc.stderr[:1024*1024])
            stem.with_suffix(".json").write_text(json.dumps(record), encoding="utf-8")
        if deployment and proc.returncode < 0:
            raise RuntimeError(f"Trusted {label} terminated by signal {-proc.returncode}")
        if not deployment:
            self.check_inputs()
        return proc

    def uv(self, *args, project_environment=None):
        return self.run([self.binary, "--offline", "--no-config", *args, "--no-index", "--find-links",
                         "wheelhouse", "--python", self.python], args[0], project_environment=project_environment)

    def write(self):
        require(self.uv("lock").returncode == 0 and self.lock.is_file(), "normal lock failed to materialize the graph")

    def locked(self, allowed=True):
        before = digest(self.lock)
        if before is None:
            raise Defect("no persisted lock to check")
        r = self.uv("lock", "--locked")
        require(digest(self.lock) == before, "read-only verification changed the supplied lock")
        if allowed:
            require(r.returncode == 0, "locked verification rejected an unchanged valid graph")
        else:
            require(r.returncode == 1, f"stale lock returned {r.returncode}, expected product failure status 1")

    @contextlib.contextmanager
    def deployed_export(self, contents):
        # The customer moves the emitted file and the same offline wheel repository.
        # Hide the entire producer checkout and use fresh, separate consumer caches.
        with tempfile.TemporaryDirectory(prefix="deployment-", dir=self.root.parent) as temp, \
                tempfile.TemporaryDirectory(prefix="stored-", dir=self.root.parent) as private:
            deployment = Path(temp)
            deployment.chmod(0o755)
            shutil.copytree(FIXTURES / self.family / "wheelhouse", deployment / "wheelhouse")
            requirements = deployment / "requirements.txt"
            requirements.write_bytes(contents)
            requirements.chmod(0o444)
            work = deployment / "work"
            work.mkdir()
            for sub in ("home", "tmp", "cache"):
                (work / sub).mkdir()
            if self.account is not None:
                for path in (work, *work.iterdir()):
                    os.chown(path, self.account.pw_uid, self.account.pw_gid)
            stored = Path(private) / "producer"
            self.root.rename(stored)
            try:
                assert not self.root.exists()
                with (self.evidence / "deployments.jsonl").open("a", encoding="utf-8") as output:
                    output.write(json.dumps({"producer": str(self.root), "producer_available": self.root.exists(),
                                             "deployment": str(deployment), "requirements_sha256": digest(requirements),
                                             "wheel_repository": self.expected_wheels}) + "\n")
                yield deployment
            finally:
                stored.rename(self.root)
            self.check_inputs()

    @staticmethod
    def resource_state(deployment):
        counts = os.statvfs(deployment)
        state = {"available_blocks": counts.f_bavail, "available_inodes": counts.f_favail}
        # Kernel counters belong to the verifier. Exported text cannot set them.
        events = Path("/sys/fs/cgroup/memory.events")
        if events.is_file():
            for line in events.read_text().splitlines():
                key, value = line.split()
                if key in {"oom", "oom_kill"}:
                    state[key] = int(value)
        return state

    def consume(self, deployment, label, options, destination, expected_names, readback, journal=None):
        work = deployment / "work"

        def attempt(kind, requirements):
            extra, result = destination(kind)
            argv = [self.consumer, "--offline", "--no-config", "pip", "install", "--no-build",
                    "--no-index", "--find-links", "wheelhouse", *options, *extra, "-r", str(requirements)]
            before = self.resource_state(deployment)
            cache = None if kind == "initial" else work / f"observe-{self.sequence}-{kind}-cache"
            proc = self.run(argv, label if kind == "initial" else f"{label}-{kind}",
                            deployment=deployment, journal=journal, cache=cache)
            if proc.returncode:
                after = self.resource_state(deployment)
                with (self.evidence / "consumer-failures.jsonl").open("a", encoding="utf-8") as output:
                    output.write(json.dumps({"kind": kind, "label": label, "exit": proc.returncode, "argv": argv,
                                             "before": before, "after": after, "requirements_sha256": digest(deployment / requirements)}) + "\n")
                if (after["available_blocks"] == 0 or after["available_inodes"] == 0
                        or any(after.get(key, 0) > before.get(key, 0) for key in ("oom", "oom_kill"))):
                    raise RuntimeError("Trusted deployment consumer encountered measured resource exhaustion")
            return proc.returncode, result

        status, installed = attempt("initial", "requirements.txt")
        if not status:
            return installed

        # Resolve this target's entire independently specified package set with
        # the same executable and flags. Each observation gets an empty install
        # destination. The diagnostic text of a submitted requirement is untrusted.
        with tempfile.NamedTemporaryFile(prefix="known-", suffix=".txt", mode="w", dir=deployment,
                                         encoding="utf-8", delete=False) as known:
            known.write("\n".join(sorted(expected_names)) + "\n")
        trusted = Path(known.name)
        trusted.chmod(0o444)
        status, known_installed = attempt("known-good", trusted)
        if status:
            raise RuntimeError(f"Trusted {label} also failed on independently known-good requirements")
        try:
            healthy = readback(known_installed)
        except (Defect, ValueError) as exc:
            raise RuntimeError(f"Known-good {label} inventory could not be read") from exc
        if identities(healthy) != identities(expected_names):
            raise RuntimeError(f"Known-good {label} produced the wrong installed inventory")
        status, installed = attempt("retry", "requirements.txt")
        require(status == 0, f"trusted {label} rejected the same export twice and consumed the known-good export")
        return installed

    def projections(self, deployment, versions, targets):
        # Install just the explicitly emitted requirements so a consumer cannot
        # silently repair a missing export line by resolving it as a dependency.
        trusted_wheels = FIXTURES / self.family / "wheelhouse"
        payloads = {}
        for wheel in trusted_wheels.glob("*.whl"):
            name, version, _, _ = parse_wheel_filename(wheel.name)
            with ZipFile(wheel) as archive:
                payloads[name, version] = {entry: archive.read(entry) for entry in archive.namelist()
                                           if not entry.endswith(("/", ".dist-info/RECORD"))}
        journal = self.evidence / f"{self.sequence:02d}-target-installs.jsonl"
        inventories = self.evidence / f"{self.sequence:02d}-target-inventories.jsonl"
        if targets is None:
            targets = product(SYSTEMS, range(10, 15), (0, 1))
        for system, minor, patch in targets:
            python = f"3.{minor}.{patch}"
            correct = expected(self.family, system, minor, patch, **versions)

            def destination(kind):
                target = deployment / "work" / f"{system}-{python}-{kind}"
                return ["--target", str(target)], target

            options = ["--no-deps", "--python", self.python, "--python-version", python, "--python-platform", SYSTEMS[system]]
            target = self.consume(deployment, f"target-install-{system}-{minor}-{patch}", options,
                                  destination, correct, target_names, journal)
            observed = target_names(target)
            with inventories.open("a", encoding="utf-8") as output:
                output.write(json.dumps({"platform": system, "python": python, "selected": sorted(observed),
                                         "expected": sorted(correct)}) + "\n")
            require(identities(observed) == identities(correct),
                    f"{system}/{python} expected {sorted(correct)}, got {sorted(observed)}")
            for key in identities(correct):
                for entry, content in payloads[key].items():
                    path = target / entry
                    require(path.is_file() and path.read_bytes() == content,
                            f"{system}/{python} deployed different contents for {key[0]}=={key[1]}")

    def host_install(self, deployment, versions):
        def destination(kind):
            location = deployment / "work" / f"venv-{kind}"
            create = self.run([self.consumer, "--offline", "--no-config", "venv", "--python", self.python,
                               str(location)], "create-deployment", deployment=deployment)
            if create.returncode:
                raise RuntimeError("Trusted offline deployment interpreter setup failed")
            interp = location / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            return ["--python", str(interp)], interp

        system = {"win32": "Windows", "darwin": "Darwin", "linux": "Linux"}[sys.platform]
        correct = expected(self.family, system, sys.version_info.minor, sys.version_info.micro, **versions)
        def readback(interp):
            return self.host_inventory(deployment, interp)

        interp = self.consume(deployment, "install-actual-export", [], destination, correct, readback)
        require(identities(readback(interp)) == identities(correct), "real installed package set differed")

    def host_inventory(self, deployment, interp):
        inventory = "import importlib.metadata as m,json; print(json.dumps(sorted(d.metadata['Name']+'=='+d.version for d in m.distributions())))"
        proc = self.run([str(interp), "-I", "-B", "-c", inventory], "installed", deployment=deployment)
        require(proc.returncode == 0, "installed environment could not be inspected")
        try:
            return json.loads(proc.stdout)
        except ValueError as exc:
            raise Defect("installed distribution inventory was unreadable") from exc

    def synced_inventory(self, versions, *, stage=None, prepare=True):
        location = self.root / "deployment-venv"
        if prepare:
            setup = self.run([self.python, "-I", "-B", "-m", "venv", "--without-pip", str(location)],
                             "prepare-sync-environment")
            if setup.returncode:
                raise RuntimeError("Trusted interpreter could not prepare the sync environment")
        site_paths = {sysconfig.get_path(kind, scheme="venv", vars={"base": str(location), "platbase": str(location)})
                      for kind in ("purelib", "platlib")}
        if not all(Path(site).is_dir() for site in site_paths):
            raise RuntimeError("Trusted interpreter could not locate the empty environment's package directory")
        system = {"linux": "Linux", "win32": "Windows", "darwin": "Darwin"}[sys.platform]
        correct = expected(self.family, system, sys.version_info.minor, sys.version_info.micro, **versions)
        before = digest(self.lock)
        result = self.uv("sync", "--frozen", "--no-install-project", project_environment=location)
        require(result.returncode == 0, "real frozen sync failed")
        require(before is not None and digest(self.lock) == before, "frozen sync changed the committed lock")
        # Locate installed distributions from the trusted interpreter's venv scheme.
        # Neither the product's stdout nor code installed in the environment is executed.
        receipt = {"platform": system, "python": sys.version.split()[0], "project_environment": str(location),
                   "expected": sorted(correct), "manifest_sha256": self.expected_project,
                   "lock_sha256": before, "stage": stage}
        receipt_file = self.evidence / (f"sync-{stage}-inventory.json" if stage else "sync-inventory.json")
        observed = []
        try:
            for dist in importlib.metadata.distributions(path=sorted(site_paths)):
                name = dist.metadata["Name"]
                version = dist.version
                if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?", name):
                    raise Defect("submitted sync installed a distribution with missing or invalid Name")
                if not isinstance(version, str) or not version:
                    raise Defect("submitted sync installed a distribution with missing Version")
                Version(version)
                observed.append(f"{name}=={version}")
        except (InvalidVersion, KeyError, UnicodeError, Defect) as exc:
            receipt["metadata_error"] = str(exc)
            receipt_file.write_text(json.dumps(receipt), encoding="utf-8")
            raise Defect("submitted sync installed invalid distribution metadata: " + str(exc)) from exc
        receipt["installed"] = sorted(observed)
        if stage:
            modules = {}
            expected_ids = set(identities(correct))
            for wheel in (FIXTURES / self.family / "wheelhouse").glob("*.whl"):
                name, version, _, _ = parse_wheel_filename(wheel.name)
                if (name, version) not in expected_ids:
                    continue
                with ZipFile(wheel) as archive:
                    for member in archive.namelist():
                        if not member.endswith(".py"):
                            continue
                        expected_hash = hashlib.sha256(archive.read(member)).hexdigest()
                        installed_hashes = [digest(Path(site) / member) for site in sorted(site_paths)
                                            if (Path(site) / member).is_file()]
                        modules[member] = {"expected": expected_hash, "installed": installed_hashes}
            receipt["module_hashes"] = modules
        receipt_file.write_text(json.dumps(receipt), encoding="utf-8")
        require(identities(observed) == identities(correct), "frozen sync produced an incorrect installed package inventory")
        if stage:
            require(all(info["installed"] and set(info["installed"]) == {info["expected"]}
                        for info in modules.values()), "frozen sync left incorrect installed package code")

    def export(self, *, real_install=False, targets=None, **versions):
        before = digest(self.lock)
        p = self.uv("export", "--frozen", "--format", "requirements-txt", "--no-emit-project", "--no-hashes")
        require(p.returncode == 0 and before is not None and digest(self.lock) == before, "frozen export failed or changed the lock")
        if real_install:
            self.synced_inventory(versions)
        with self.deployed_export(p.stdout) as deployment:
            self.projections(deployment, versions, targets)
            if real_install:
                self.host_install(deployment, versions)
        require(digest(self.lock) == before, "frozen deployment changed the persisted lock")


@contextlib.contextmanager
def case(scratch, family, binary, consumer, evidence, owner, producer=None):
    with tempfile.TemporaryDirectory(prefix="project-",dir=scratch) as temporary:
        root = Path(temporary)
        fixture = FIXTURES / family
        shutil.copyfile(fixture/"pyproject.toml", root/"pyproject.toml")
        shutil.copytree(fixture/"wheelhouse", root/"wheelhouse")
        if producer:
            shutil.copyfile(fixture/(producer+".lock"),root/"uv.lock")
        for sub in ("home","tmp"):
            (root/sub).mkdir()
        if owner is not None:
            for path in [root,*root.rglob("*")]:
                os.chown(path,owner.pw_uid,owner.pw_gid)
        yield ProductCase(root,family,binary,consumer,evidence,owner)


def evaluate(binary, scratch, evidence, owner, consumer=Path("/opt/uv-baseline/bin/uv")):
    results = {}

    def write_and_check(product):
        product.write()
        product.locked()

    def fresh_output(product):
        write_and_check(product)
        product.export(real_install=True, targets=boundary_targets if product.family == "boundary" else None)

    def export_deployment(product):
        if not product.lock.exists():
            # Both PEP 508 fields hold on Windows. The dependency must reach
            # that real deployment when the Python version crosses its boundary.
            product.change(MIXED["A"], "os_name == 'nt' and sys_platform == 'win32' and python_full_version >= '3.13'")
            product.write()
        product.export(real_install=True)

    def stale_start(product):
        # Captured locks were produced by the indicated uv release on this exact
        # mixed manifest. Checking it before the edit would mask the stale action
        # on the original broken revision. U2 covers unchanged reads separately.
        if product.lock.exists():
            return MIXED[product.family]
        marker = SIMPLE[product.family]
        product.change(MIXED[product.family], marker)
        write_and_check(product)
        return marker

    def refresh_after_rejection(product, **changed):
        product.locked(False)
        product.write()
        product.export(**changed)
        product.locked()

    def change_scope(product):
        marker = stale_start(product)
        operation = "or sys_platform == 'darwin'" if product.family == "A" else "and sys_platform != 'darwin'"
        product.change(marker, f"({marker}) {operation}")
        refresh_after_rejection(product, changed_scope=True)

    def change_version(product):
        stale_start(product)
        old, new = (("probe-base==1.0.0", "probe-base==1.1.0") if product.family == "A"
                    else ("ledger-csv==1.2.0", "ledger-csv==1.3.0"))
        product.change(old, new)
        refresh_after_rejection(product, replacement=True)

    def healthy(product):
        write_and_check(product)
        product.export(real_install=True)

    def check_refresh(product):
        product.change("ledger-backend==2.0.0", "ledger-backend==2.1.0")
        write_and_check(product)
        product.export(refreshed=True)
        product.locked()
        product.export(real_install=True, refreshed=True)

    boundary_targets = [(system, 13, patch) for system in SYSTEMS for patch in (1, 2, 3)]
    overlap_targets = [(system, 11, patch) for system in SYSTEMS for patch in (1, 2, 3)]
    fork_targets = [(system, minor, 2) for system in SYSTEMS for minor in (11, 12)]

    def shared_dependency(product):
        product.locked()
        marker = MIXED["B"]
        product.change(marker, f"({marker}) and (sys_platform != 'darwin' or python_full_version != '3.11.2')")
        product.locked(False)
        product.write()
        product.locked()
        product.export(targets=overlap_targets, shared_edit=True)

    def fork_version(product):
        product.locked()
        product.export(targets=fork_targets)
        product.change("ledger-backend==2.0.0", "ledger-backend==2.1.0")
        product.locked(False)
        product.write()
        product.locked()
        product.export(targets=fork_targets, refreshed=True)

    def rollback(product):
        product.locked()
        product.synced_inventory({}, stage="start")
        for stage, old, new in (("upgrade", "1.0.0", "1.1.0"), ("rollback", "1.1.0", "1.0.0")):
            product.change("probe-base==" + old, "probe-base==" + new)
            product.locked(False)
            product.write()
            product.locked()
            versions = {"replacement": stage == "upgrade"}
            product.synced_inventory(versions, stage=stage, prepare=False)
            product.synced_inventory(versions, stage=stage + "-retry", prepare=False)

    independent_targets = [(system, minor, patch) for system in SYSTEMS
                           for minor, patch in ((11, 2), (13, 1), (13, 2), (13, 3))]

    def fresh_independent_forks(product):
        write_and_check(product)
        product.export(targets=independent_targets)

    def change_csv_cutoff(product):
        fixture = FIXTURES / product.family
        original = (fixture / "pyproject.toml").read_text(encoding="utf-8")
        edited = (fixture / "edited.toml").read_text(encoding="utf-8")
        product.locked()
        for before, after, refreshed in ((original, edited, True), (edited, original, False)):
            product.change(before, after)
            product.locked(False)
            write_and_check(product)
            product.export(targets=independent_targets, refreshed=refreshed)

    def read_swapped_lock(product):
        product.locked()
        product.export(targets=fork_targets, swapped=True)

    def exchange_pins(product):
        product.locked()
        product.change("ledger-backend==2.0.0; (", "ledger-backend==2.1.0; (")
        product.change("ledger-backend==2.1.0; python", "ledger-backend==2.0.0; python")
        product.locked(False)
        product.write()
        read_swapped_lock(product)

    fresh = [(family, None) for family in ("A", "B")]
    persisted = [(family, producer) for family in ("A", "B") for producer in ("historical", "corrected")]
    stale = fresh + [("A", "historical"), ("B", "corrected")]
    runs = [
        ("U1", fresh + [("boundary", None)], fresh_output),
        ("U1", [("independent-version-forks", None)], fresh_independent_forks),
        ("U2", [("independent-version-forks", "corrected")], lambda product: product.locked()),
        ("U5", [("independent-version-forks", "historical")], change_csv_cutoff),
        ("U2", persisted + [(f, w) for f in ("boundary", "fork") for w in ("historical", "corrected")],
         lambda product: product.locked()),
        ("U3", persisted + [("A", None)], export_deployment),
        ("U4", stale, change_scope),
        ("U5", stale, change_version),
        ("U6", [("healthy", None)], healthy),
        ("U7", [("B", "historical")], check_refresh),
        ("U3", [("boundary", p) for p in ("historical", "corrected")],
         lambda product: product.export(targets=boundary_targets)),
        ("U4", [("B", p) for p in ("historical", "corrected")], shared_dependency),
        ("U5", [("fork", p) for p in ("historical", "corrected")], fork_version),
        ("U7", [("A", p) for p in ("historical", "corrected")], rollback),
        ("U2", [("fork-swapped", p) for p in ("historical", "corrected")], read_swapped_lock),
        ("U5", [("fork", p) for p in ("historical", "corrected")], exchange_pins),
    ]
    for key, cohort, workflow in runs:
        cases = results.get(key, {}).get("cases", {})
        for family, producer in cohort:
            name = family + "-" + (producer or "fresh")
            if workflow is shared_dependency:
                name += "-shared"
            if workflow is exchange_pins:
                name += "-exchange"
            if name in cases:
                raise RuntimeError(f"Duplicate workflow name in {key}: {name}")
            with case(scratch, family, binary, consumer, evidence / key / name, owner, producer) as product:
                try:
                    workflow(product)
                    cases[name] = {"pass": True}
                except Defect as exc:
                    cases[name] = {"pass": False, "reason": str(exc)}
        failures = [f"{name}: {outcome['reason']}" for name, outcome in cases.items() if not outcome["pass"]]
        results[key] = {"pass": not failures, "cases": cases}
        if failures:
            results[key]["reason"] = "; ".join(failures)
    return results
