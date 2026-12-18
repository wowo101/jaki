"""Invariants over the repo's real provision.toml files, not fixtures.

These catch a manifest that parses and deploys and still cannot work. The
executable-bit one is not hypothetical: `qmd-guard.sh`, `owui-bringup.sh` and
`pull-image-resumable.sh` were all mode 644 in the repo and were deployed for
months by `install -Dm755`, which adds the bit. A symlink cannot — it inherits the
target's mode — so moving those three to the symlink strategy shipped three shims
that PATH would not run, and `~/.local/bin/qmd` was the recall substrate's guard.
"""
import os
import subprocess
import unittest
from pathlib import Path

from engine.provisioner.manifest import load_manifest

ROOT = Path(__file__).resolve().parents[3]


def _manifests():
    for pt in sorted(ROOT.glob("engine/*/*/provision.toml")):
        yield pt.parent, load_manifest(pt.parent)


class TestRepoManifests(unittest.TestCase):
    def test_every_manifest_parses(self):
        found = list(_manifests())
        self.assertTrue(found, "no provision.toml found — the glob is wrong")

    @unittest.skipUnless((ROOT / "engine" / "plugins" / "drafting-diff").is_dir(),
                         "the plugin is not in this tree (the jaki export carries no plugins)")
    def test_drafting_diff_declares_its_agent_rule(self):
        """Without it, doctor stops asking each vault for the rule against agents committing."""
        m = load_manifest(ROOT / "engine" / "plugins" / "drafting-diff")
        self.assertTrue(m.agent_rule)

    def test_every_deployed_executable_has_its_exec_bit(self):
        """A symlink inherits the target's mode, so the repo's bit is the deploy's."""
        bad = []
        for d, m in _manifests():
            sources = [e.source for e in m.bin]
            if m.kind == "verb" and m.exec_name:
                sources.append(m.exec_name)
            for rel in sources:
                f = d / rel
                if f.is_file() and not os.access(f, os.X_OK):
                    bad.append(str(f.relative_to(ROOT)))
        self.assertEqual(bad, [], f"not executable in the repo, so not runnable once symlinked: {bad}")

    def test_every_declared_source_exists(self):
        missing = []
        for d, m in _manifests():
            rels = [e.source for e in m.bin] + list(m.units) + [e.source for e in m.files]
            if m.kind == "verb" and m.exec_name:
                rels.append(m.exec_name)
            if m.kind == "plugin":
                # Built outputs are absent before a build. With no build, they are the source.
                rels = [] if m.build else list(m.outputs)
            missing += [str((d / r).relative_to(ROOT)) for r in rels if not (d / r).is_file()]
        self.assertEqual(missing, [], f"declared but not in the repo: {missing}")

    def test_unbuilt_plugin_outputs_are_not_gitignored(self):
        # A no-build plugin ships its committed outputs; an ignored one would exist here
        # and be missing on every other machine after a pull.
        rels = [str((d / r).relative_to(ROOT)) for d, m in _manifests()
                if m.kind == "plugin" and not m.build for r in m.outputs]
        if not rels:
            return
        ignored = subprocess.run(["git", "check-ignore", "--no-index", *rels], cwd=ROOT,
                                 capture_output=True, text=True).stdout.split()
        self.assertEqual(ignored, [], f"no-build plugin outputs ignored by git: {ignored}")

    def test_no_two_artefacts_claim_one_file_destination(self):
        seen = {}
        for d, m in _manifests():
            for e in m.files:
                prior = seen.get(e.dest)
                self.assertIsNone(prior, f"{e.dest} claimed by both {prior} and {d.name}")
                seen[e.dest] = d.name


if __name__ == "__main__":
    unittest.main()
