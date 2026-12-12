# SPDX-License-Identifier: Apache-2.0
"""Where things are: the model skill this one builds on, and the [suite.domain] binding.

The skill carries the method and no layout. Every path comes from `[suite.domain]` in the
workspace's `.agents/skill-bindings.toml`, resolved against that file's directory, never
the working directory, as every skill in the suite does.
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(os.path.dirname(HERE))

PROJECT_SKILL_DIRS = (".agents/skills", ".github/skills", ".cursor/skills", ".claude/skills",
                      ".codex/skills", ".skills")


def _skill_roots():
    roots = [os.path.dirname(SKILL_DIR)]
    roots += [p for p in os.environ.get("AGENT_SKILLS_PATH", "").split(os.pathsep) if p]
    for start in (SKILL_DIR, os.getcwd()):
        d = os.path.abspath(start)
        while True:
            roots += [os.path.join(d, *r.split("/")) for r in PROJECT_SKILL_DIRS]
            if os.path.dirname(d) == d:
                break
            d = os.path.dirname(d)
    home = os.path.expanduser("~")
    roots += [os.path.join(home, *r.split("/")) for r in PROJECT_SKILL_DIRS]
    return roots


def find_skill(name: str, entry: str = "SKILL.md") -> str:
    """The path to `entry` inside the named skill, first found, or ""."""
    for root in _skill_roots():
        p = os.path.join(root, name, *entry.split("/"))
        if os.path.exists(p):
            return p
    return ""


def import_model():
    """Import the model skill's package (boxes, lines, tables, draw.io)."""
    override = os.environ.get("MODEL_SKILL_DIR")
    src = os.path.join(override, "src") if override else ""
    if not src or not os.path.isdir(src):
        cli = find_skill("model", "bin/model.py")
        if not cli:
            raise SystemExit("  ! the model skill is not installed; the domain skill builds on it "
                             "(install it, or set MODEL_SKILL_DIR)")
        src = os.path.join(os.path.dirname(os.path.dirname(cli)), "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    import model  # noqa: F401
    return src


@dataclass
class Level:
    """One level of the capability tree a domain tree mirrors."""
    scope: str
    catalogue: str
    id: str
    name: str
    slug: str = ""
    parent: str = ""
    parent_pattern: str = ""
    page: str = ""


@dataclass
class Realisation:
    """Where a capability says which building blocks realise it, and how strongly."""
    section: str = "ABB Realisation"
    id_column: str = "ABB"
    relation_column: str = "Relationship"
    owned: tuple = ("Primary",)
    consumed: tuple = ("Supporting",)


@dataclass
class BlockCatalogue:
    catalogue: str
    id: str
    name: str
    description: str = ""
    area: str = ""
    realises: str = ""


@dataclass
class DomainConfig:
    root: str
    dir: str
    # Identifiers carry no meaning: a series and a number, DOM-001, held against the capability
    # it realises in the register, assigned once and never reused. A repository that wants
    # identifiers derived from the capability's instead sets idFormat = "DOM-{capability}".
    id_series: str = "DOM"
    id_digits: int = 3
    id_format: str = ""
    register: str = ""
    diagram: str = "domain.drawio"
    context_diagram: str = "context.drawio"
    levels: list = field(default_factory=list)
    realisation: Realisation = field(default_factory=Realisation)
    blocks: list = field(default_factory=list)
    include_realising: bool = True
    source: str = ""

    def resolve(self, p: str) -> str:
        if not p:
            return ""
        return p if os.path.isabs(p) else os.path.normpath(os.path.join(self.root, p))

    @property
    def derived(self) -> bool:
        return "{capability}" in (self.id_format or "")

    def domain_id(self, capability_id: str) -> str:
        """A derived identifier; only meaningful when idFormat names {capability}."""
        return self.id_format.replace("{capability}", capability_id)

    def numbered(self, n: int) -> str:
        return f"{self.id_series}-{n:0{self.id_digits}d}"

    @property
    def id_re(self) -> str:
        if self.derived:
            return re.escape(self.id_format).replace(re.escape("{capability}"), r"[A-Z]+-[0-9]+")
        return rf"{re.escape(self.id_series)}-[0-9]{{{self.id_digits}}}"


class BindingError(SystemExit):
    pass


def _tuple(v, default):
    if v is None:
        return default
    if isinstance(v, str):
        return (v,)
    return tuple(str(x) for x in v)


def from_raw(raw: dict, root: str, source: str = "") -> DomainConfig:
    """A DomainConfig from a [suite.domain] table, paths anchored at `root`."""
    if not raw.get("dir"):
        raise BindingError("  ! [suite.domain] dir is required: where domain documents live")
    levels = []
    for lv in raw.get("levels") or []:
        missing = [k for k in ("scope", "catalogue", "id", "name") if not lv.get(k)]
        if missing:
            raise BindingError(f"  ! [[suite.domain.levels]] entry lacks {', '.join(missing)}")
        levels.append(Level(scope=lv["scope"], catalogue=lv["catalogue"], id=lv["id"],
                            name=lv["name"], slug=lv.get("slug", ""),
                            parent=lv.get("parent", ""),
                            parent_pattern=lv.get("parentPattern", ""),
                            page=lv.get("page", "")))
    if not levels:
        raise BindingError("  ! [suite.domain] needs one [[suite.domain.levels]] entry per "
                           "level of the capability tree, top level first")
    r = raw.get("realisation") or {}
    real = Realisation(section=r.get("section", "ABB Realisation"),
                       id_column=r.get("idColumn", "ABB"),
                       relation_column=r.get("relationColumn", "Relationship"),
                       owned=_tuple(r.get("owned"), ("Primary",)),
                       consumed=_tuple(r.get("consumed"), ("Supporting",)))
    blocks = [BlockCatalogue(catalogue=b["catalogue"], id=b["id"], name=b["name"],
                             description=b.get("description", ""), area=b.get("area", ""),
                             realises=b.get("realises", ""))
              for b in raw.get("buildingBlocks") or []]
    # inputs.toml's default is a derived id, DOM-{capability}. An explicit empty
    # idFormat keeps the numbered series (idSeries, idDigits) and requires a register.
    if "idFormat" in raw:
        id_format = str(raw.get("idFormat") or "")
    else:
        id_format = "DOM-{capability}"
    dcfg = DomainConfig(root=root, dir=raw["dir"], id_series=raw.get("idSeries", "DOM"),
                        id_digits=int(raw.get("idDigits", 3)), id_format=id_format,
                        register=raw.get("register", ""), diagram=raw.get("diagram", "domain.drawio"),
                        context_diagram=raw.get("contextDiagram", "context.drawio"),
                        levels=levels, realisation=real, blocks=blocks,
                        include_realising=bool(raw.get("includeRealisingBlocks", True)),
                        source=source)
    if dcfg.id_format and not dcfg.derived:
        raise BindingError("  ! [suite.domain] idFormat must contain {capability}; leave it empty for "
                           "numbered identifiers (idSeries, idDigits)")
    if not dcfg.derived and not dcfg.register:
        raise BindingError("  ! [suite.domain] register is required: numbered domain identifiers "
                           "are held against their capabilities there")
    return dcfg


def load(near: str | None = None, path: str | None = None):
    """(model Config, DomainConfig) for the workspace nearest `near`."""
    import_model()
    from model import config as config_mod
    cfg = config_mod.load(path, near=near or os.getcwd())
    if not cfg.path:
        raise BindingError("  ! no .agents/skill-bindings.toml found; the domain skill needs "
                           "[suite.domain] bound (see the skill's inputs.toml)")
    raw = (cfg.suite or {}).get("domain")
    if not raw:
        raise BindingError(f"  ! {cfg.path} has no [suite.domain] section; the domain skill "
                           "needs at least `dir` and one [[suite.domain.levels]] entry")
    root = os.path.dirname(os.path.abspath(cfg.path))
    return cfg, from_raw(raw, root, cfg.path)
