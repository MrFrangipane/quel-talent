"""Finds `{{ team.nmae }}` before the template is saved: Jinja only knows the top-level names of a template,
and a misspelled field would otherwise fail when the campaign is prepared."""

from collections.abc import Collection
from difflib import get_close_matches

from jinja2 import nodes

# These filters give back (some of) the same items.
_SAME_ITEMS = {"list", "rejectattr", "reverse", "selectattr", "sort", "unique"}


def unknown_fields(template: nodes.Template, allowed: Collection[str]) -> list[str]:
    """Problems of the fields a template reads. `allowed` holds dotted names (`team.name`); an item of a list
    has the fields listed under the list's name (`teams.name` for `{% for t in teams %}{{ t.name }}`).
    What cannot be followed for sure (`{% set %}`, macros…) is left to the rendering."""
    fields: dict[str, set[str]] = {}
    for name in allowed:
        parent, _, field = name.rpartition(".")
        if parent:
            fields.setdefault(parent, set()).add(field)
    paths = _Paths(template)

    problems = []
    for node in template.find_all((nodes.Getattr, nodes.Getitem)):
        field = _field(node)
        known = fields.get(paths.of(node.node) or "")
        if field is None or not known or field in known:
            continue
        close = get_close_matches(field, known, n=1)
        hint = f", vouliez-vous écrire « {close[0]} » ?" if close else ""
        problems.append((node.lineno, f"ligne {node.lineno} : champ inconnu « {field} »{hint}"))
    return [problem for _, problem in sorted(problems)]


def _field(node: nodes.Getattr | nodes.Getitem) -> str | None:
    """`name` for `x.name` and `x["name"]`, None for `x[0]`."""
    if isinstance(node, nodes.Getattr):
        return node.attr
    is_name = isinstance(node.arg, nodes.Const) and isinstance(node.arg.value, str)
    return node.arg.value if is_name else None


class _Paths:
    """Which variable an expression reads: `teams.details` for `t.details` in a loop on `teams`."""

    def __init__(self, template: nodes.Template):
        self._loops: dict[str, list[nodes.Expr]] = {}
        loop_targets = set()
        for loop in template.find_all(nodes.For):
            if isinstance(loop.target, nodes.Name):
                loop_targets.add(id(loop.target))
                self._loops.setdefault(loop.target.name, []).append(loop.iter)
        self._unclear = {
            name.name
            for name in template.find_all(nodes.Name)
            if name.ctx != "load" and id(name) not in loop_targets
        }

    def of(self, node: nodes.Node, seen: frozenset[str] = frozenset()) -> str | None:
        if isinstance(node, nodes.Filter) and node.name in _SAME_ITEMS and node.node is not None:
            return self.of(node.node, seen)
        if isinstance(node, (nodes.Getattr, nodes.Getitem)):
            parent, field = self.of(node.node, seen), _field(node)
            if parent is None or field is None:
                return parent
            return f"{parent}.{field}"
        if not isinstance(node, nodes.Name) or node.name in self._unclear or node.name in seen:
            return None
        loops = self._loops.get(node.name)
        if loops is None:
            return node.name
        paths = {self.of(iterated, seen | {node.name}) for iterated in loops}
        return paths.pop() if len(paths) == 1 else None
