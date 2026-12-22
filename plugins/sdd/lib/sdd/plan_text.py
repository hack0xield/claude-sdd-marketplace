"""How a plan's commands are read; sdd-check-spec and sdd-verify-plan share these."""

import re

PROJECT = re.compile(r"Project: `?([A-Za-z][\w-]*)")
SECTION = re.compile(r"^## \d+\. (.+)$")
STEP = re.compile(r"^### (\d+(?:\.\d+)+) ")
CHECK = re.compile(r"^- Check: `([^`]+)`")
VERIFICATION = re.compile(r"^- (AC-\d+) [—–-] (.*)$")
LEADING_COMMAND = re.compile(r"^`([^`]+)`")
