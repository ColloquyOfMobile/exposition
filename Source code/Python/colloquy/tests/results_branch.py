# -*- coding: utf-8 -*-
# Source code/Python/colloquy/tests/results_branch.py

"""A test run's files, added to git on a branch of their own and pushed.

A recording is written under `local/test results/` - git-ignored working
state, wiped by nobody and seen by nobody else. When a run is worth
keeping, its page's `add the last run to git` press puts its files on
`test-results`, under `<test>/<file>`, and pushes the branch.

**Why a branch of its own, written with plumbing.** The same three
reasons as `installation_sol2/shared.py`, whose arrangement this copies:
a commit on the running branch is new code to the laptop
(`Repository.needs_restart`) and it would restart itself per press; the
tree would be dirty between write and commit; and an unpushed commit on
the running branch would stop its `--ff-only` pull for good. So the files
are written without a checkout: `hash-object` -> `mktree` (a tree per
folder, the branch's existing files kept) -> `commit-tree` ->
`update-ref` -> `push`. The working tree, the index and the branch the
laptop runs never move. `git fetch origin test-results` then `git show
origin/test-results:<test>/<file>` (or `git checkout test-results` in a
second worktree) reads it anywhere.

**Any machine may add**: a run is whoever made it. A push refused
because origin moved on is fetched and the files laid on origin's tip
again - they are new files, never a merge of the same one.

**Nothing here raises.** Every failure is a sentence for the page.
"""
from threading import Lock, Thread

from colloquy.repository.git import FETCH_TIMEOUT, Git, GitError

BRANCH = "test-results"
LOCAL_REF = "refs/heads/" + BRANCH
REMOTE_REF = "refs/remotes/origin/" + BRANCH

MACHINE_IDENTITY = ("-c", "user.name=Colloquy laptop", "-c", "user.email=colloquy-laptop@localhost")


class ResultsBranch:
    """Adds files to `test-results` and pushes it, off the request thread."""

    def __init__(self, git=None):
        self._git = git if git is not None else Git()
        self._lock = Lock()
        self._worker = None
        self._report = None

    @property
    def report(self):
        """What the last add said, or None."""
        return self._report

    @property
    def is_busy(self):
        return self._worker is not None and self._worker.is_alive()

    def add(self, files, summary):
        """Start adding `files` ({path in the branch: text}); returns the
        page's sentence at once. The outcome is `report` afterwards."""
        with self._lock:
            if self.is_busy:
                return "refused: still adding the previous run - wait for it"
            self._report = f"adding {summary} to {BRANCH}..."
            self._worker = Thread(
                target=lambda: self._finish(self.publish(files, summary)),
                name="test results to git",
                daemon=True,
            )
            self._worker.start()
        return self._report

    def _finish(self, report):
        self._report = report

    def read(self, path):
        """The text of `path` on the branch here and on origin's, as
        (local or None, origin's or None). Never raises: a file nobody
        has added yet, or no git at all, is None."""
        found = []
        for ref in (LOCAL_REF, REMOTE_REF):
            try:
                found.append(self._git.run("show", f"{ref}:{path}"))
            except Exception:  # noqa: BLE001 - a render reads this
                found.append(None)
        return tuple(found)

    # --- the worker's half (synchronous) --------------------------------

    def _tip(self, ref):
        try:
            return self._git.run("rev-parse", "--verify", "--quiet", ref + "^{commit}")
        except GitError:
            return None

    def _identity(self):
        try:
            if self._git.run("config", "user.email"):
                return ()
        except GitError:
            pass
        return MACHINE_IDENTITY

    def _entries(self, tree):
        """{name: (mode, kind, sha)} of one tree, {} for none."""
        if tree is None:
            return {}
        try:
            listing = self._git.run("ls-tree", tree)
        except GitError:
            return {}
        found = {}
        for line in listing.splitlines():
            meta, _, name = line.partition("\t")
            mode, kind, sha = meta.split()
            found[name] = (mode, kind, sha)
        return found

    def _tree(self, base, files):
        """The tree `base` (a tree id or None) with `files` laid in, as
        ({relative path: blob id}), folders made as needed."""
        entries = self._entries(base)
        here = {path: blob for path, blob in files.items() if "/" not in path}
        below = {}
        for path, blob in files.items():
            if "/" in path:
                folder, rest = path.split("/", 1)
                below.setdefault(folder, {})[rest] = blob
        for name, blob in here.items():
            entries[name] = ("100644", "blob", blob)
        for folder, inside in below.items():
            old = entries.get(folder)
            old_tree = old[2] if old is not None and old[1] == "tree" else None
            entries[folder] = ("040000", "tree", self._tree(old_tree, inside))
        listing = "".join(
            f"{mode} {kind} {sha}\t{name}\n" for name, (mode, kind, sha) in sorted(entries.items())
        )
        return self._git.run("mktree", input=listing)

    def _commit(self, parent, files, summary):
        blobs = {
            path: self._git.run("hash-object", "-w", "--stdin", input=text)
            for path, text in files.items()
        }
        base = self._git.run("rev-parse", parent + "^{tree}") if parent else None
        tree = self._tree(base, blobs)
        if base == tree:
            return parent
        args = (*self._identity(), "commit-tree", tree, "-m", f"Test results: {summary}")
        if parent is not None:
            args += ("-p", parent)
        return self._git.run(*args)

    def publish(self, files, summary, retry=True):
        """Commit the files on top of the branch and push. The sentence."""
        try:
            local, remote = self._tip(LOCAL_REF), self._tip(REMOTE_REF)
            parent = local
            if local is None:
                parent = remote
            elif remote is not None and local != remote:
                try:
                    self._git.run("merge-base", "--is-ancestor", remote, local)
                except GitError:
                    # Origin moved on: lay the files on its tip instead.
                    parent = remote
            commit = self._commit(parent, files, summary)
            if commit != local:
                self._git.run("update-ref", LOCAL_REF, commit)
            if commit == remote:
                return f"nothing new - origin/{BRANCH} already has {summary}"
        except GitError as error:
            return f"not added: {error}"
        try:
            self._git.run(
                "push", "--quiet", "origin", f"{LOCAL_REF}:refs/heads/{BRANCH}",
                timeout=FETCH_TIMEOUT,
            )
        except GitError as error:
            text = str(error)
            if retry and ("rejected" in text or "fetch first" in text or "non-fast-forward" in text):
                try:
                    self._git.run("fetch", "--quiet", "origin", BRANCH, timeout=FETCH_TIMEOUT)
                except GitError as fetch_error:
                    return f"committed on {BRANCH} here, not pushed: {fetch_error}"
                return self.publish(files, summary, retry=False)
            return f"committed on {BRANCH} here, not pushed: {text}"
        return f"added and pushed to {BRANCH}: {summary}"
