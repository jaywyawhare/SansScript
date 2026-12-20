"""SansScript AST node definitions."""

from dataclasses import dataclass, field
from typing import List, Optional, Any


@dataclass
class Node:
    line: int = 0
    file: str = ''     # import path as written; '' for the main program
    module: str = ''   # name the file is imported as; '' for the main program


# ── Expressions ──

@dataclass
class IntLit(Node):
    value: int = 0

@dataclass
class DecLit(Node):
    value: float = 0.0
    text: str = ''      # the digits as written, ASCII: what the compilers store

@dataclass
class StrLit(Node):
    value: str = ''

@dataclass
class BoolLit(Node):
    value: bool = True

@dataclass
class Ident(Node):
    name: str = ''
    resolved: bool = False   # set once the checker has given a global its stored name

@dataclass
class ModuleRef(Ident):
    """<module> स्य <name>: a top-level name of an imported file."""
    alias: str = ''

@dataclass
class BinOp(Node):
    op: str = ''
    left: Any = None
    right: Any = None

@dataclass
class UnaryOp(Node):
    op: str = ''
    operand: Any = None

@dataclass
class CallExpr(Node):
    func: Any = None
    args: List[Any] = field(default_factory=list)
    karakas: List[str] = field(default_factory=list)  # per-argument @kāraka label, '' if none

@dataclass
class IndexExpr(Node):
    obj: Any = None
    index: Any = None

@dataclass
class PropExpr(Node):
    """Genitive property access: obj स्य prop"""
    obj: Any = None
    prop: str = ''
    args: Optional[List[Any]] = None  # if prop is called like a method

@dataclass
class ListExpr(Node):
    elements: List[Any] = field(default_factory=list)

@dataclass
class MapExpr(Node):
    """{<key>: <value>, ...}"""
    keys: List[Any] = field(default_factory=list)
    values: List[Any] = field(default_factory=list)


# ── Statements ──

@dataclass
class DeclStmt(Node):
    """मान <name> <expr> भवतु ।  or  नित्य <name> <expr> भवतु ।"""
    name: str = ''
    value: Any = None
    const: bool = False

@dataclass
class AssignStmt(Node):
    """<name> ← <expr> ।"""
    target: Any = None  # Ident or IndexExpr
    value: Any = None

@dataclass
class PrintStmt(Node):
    """<expr> मुद्र्यताम् ।  or  <expr> इति मुद्र्यताम् ।"""
    value: Any = None

@dataclass
class ExitStmt(Node):
    """<expr> निर्गम्यताम् ।"""
    value: Any = None

@dataclass
class ReturnStmt(Node):
    """<expr> प्रतिददातु ।"""
    value: Any = None

@dataclass
class BreakStmt(Node):
    pass

@dataclass
class ContinueStmt(Node):
    pass

@dataclass
class ExprStmt(Node):
    """Expression used as statement (e.g. function calls)."""
    expr: Any = None

@dataclass
class AppendStmt(Node):
    """<list> <val> योजयतु ।"""
    lst: Any = None
    value: Any = None

@dataclass
class RemoveStmt(Node):
    """<map or list> <key or index> अपनयतु ।"""
    target: Any = None
    key: Any = None

@dataclass
class ImportStmt(Node):
    """"<path>" आनीयताम् ।  — replaced by the file's statements before checking"""
    path: str = ''

@dataclass
class Block(Node):
    stmts: List[Any] = field(default_factory=list)

@dataclass
class IfStmt(Node):
    """यदि <cond> तर्हि ॥ ... इति ।  [अथवा यदि ... | अन्यथा ...]"""
    condition: Any = None
    body: Block = None
    elif_clauses: List[Any] = field(default_factory=list)  # list of (cond, block)
    else_body: Optional[Block] = None

@dataclass
class WhileStmt(Node):
    """यावत् <cond> ॥ ... इति ।"""
    condition: Any = None
    body: Block = None

@dataclass
class ForEachStmt(Node):
    """प्रत्येकम् <iterable> ए <var> ॥ ... इति ।"""
    iterable: Any = None
    var_name: str = ''
    body: Block = None

@dataclass
class TryStmt(Node):
    """प्रयत्नः ॥ ... इति । [विफले <var> ॥ ... इति ।] [सर्वथा ॥ ... इति ।]"""
    body: Block = None
    var_name: str = ''
    handler: Block | None = None
    finally_body: Block | None = None

@dataclass
class TestBlock(Node):
    """परीक्षा "<name>" ॥ ... इति ।  — run only by the test runner"""
    name: str = ''
    body: Block = None

@dataclass
class Param(Node):
    """Function parameter with optional vibhakti and kāraka annotation."""
    name: str = ''       # full word: "सूचीः"
    stem: str = ''       # stripped: "सूची"
    vibhakti: str = ''   # "प्रथमा" (detected from suffix)
    karaka: str = ''     # "कर्तृ" (from @annotation)

    @property
    def binding(self) -> str:
        """Name the body sees: the stem when a kāraka is declared, else the word as written."""
        return self.stem if self.karaka else self.name


@dataclass
class FuncDef(Node):
    """क्रिया <name> (<params>) ॥ ... इति ।"""
    name: str = ''
    params: List[Param] = field(default_factory=list)
    body: Block = None

@dataclass
class SplitStmt(Node):
    """<str> <delim> विभज्यताम् ।  — evaluates to list"""
    string: Any = None
    delimiter: Any = None

@dataclass
class FileReadExpr(Node):
    """<path> सञ्चिका पठ्यताम्"""
    path: Any = None

@dataclass
class Program(Node):
    stmts: List[Any] = field(default_factory=list)
    pragmas: List[str] = field(default_factory=list)
