"""Static catalog builder for the marketplace's GitHub Pages site (spec docs/specs/site/pages-catalog)."""

REPO_SLUG = "hack0xield/claude-sdd-marketplace"
GITHUB = f"https://github.com/{REPO_SLUG}"
# Spec 5.2 and D-4: the marketplace is named by its HTTPS URL.
SOURCE_URL = f"{GITHUB}.git"
BRANCH = "main"

TYPES = ("plugin", "skill", "agent", "command", "hook", "bin")
COMPONENT_TYPES = TYPES[1:]
TYPE_LABEL = {"plugin": "Plugin", "skill": "Skill", "agent": "Agent", "command": "Command", "hook": "Hook", "bin": "Bin"}
TYPE_PLURAL = {
    "plugin": "Plugins",
    "skill": "Skills",
    "agent": "Agents",
    "command": "Commands",
    "hook": "Hooks",
    "bin": "Bin commands",
}


class BuildError(Exception):
    """A source problem that stops the build (AC-32). The message names the file and the problem."""

    def __init__(self, path: str, problem: str) -> None:
        super().__init__(f"{path}: {problem}")
        self.path = path
        self.problem = problem


def blob_url(path: str) -> str:
    return f"{GITHUB}/blob/{BRANCH}/{path}"


def tree_url(path: str) -> str:
    return f"{GITHUB}/tree/{BRANCH}/{path}"
