"""Every name that one of the integration's files imports from another is there. Most of them need Home Assistant to run, and one
that can't be imported would only be noticed there."""

import ast
import unittest
from pathlib import Path

PACKAGE = Path(__file__).parent.parent / "custom_components" / "switcher_home_trial"


def names(tree):
    """What a file defines or imports at its top level"""
    found = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            found.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            found |= {(a.asname or a.name).split(".")[0] for a in node.names}
        else:
            found |= {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    return found


class Names(unittest.TestCase):
    def test_what_is_imported_exists(self):
        trees = {path.stem: ast.parse(path.read_text(encoding="utf-8")) for path in PACKAGE.glob("*.py")}
        there = {module: names(tree) for module, tree in trees.items()}
        there["__init__"] |= set(trees)   # "from . import days"
        checked, missing = 0, []
        for module, tree in trees.items():
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.level == 1:
                    checked += len(node.names)
                    missing += [f"{module}.py: {node.module or '.'}.{a.name}" for a in node.names if a.name not in there.get(node.module or "__init__", ())]
        self.assertGreater(checked, 50)
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
