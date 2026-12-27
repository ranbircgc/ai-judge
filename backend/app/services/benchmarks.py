"""Small original local objective probes. Not a standardized leaderboard."""
from decimal import Decimal, InvalidOperation
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class Probe:
    id: str
    name: str
    category: str
    question: str
    expected: str
    kind: str = "numeric"

PROBES = (
    Probe("arithmetic-1","Arithmetic","Mathematics","What is 17 × 19? Reply with only the integer, no explanation.","323"),
    Probe("percentage-1","Percentage change","Mathematics","A price of 250 increases by 20%, then the new price falls by 20%. What is the final price? Reply with only the number.","240"),
    Probe("logic-1","Logical deduction","Logic","All Daxes are Mips. No Mips are Zons. Can a Dax be a Zon? Reply only YES or NO.","NO","text"),
    Probe("logic-2","Counterexample","Logic","All squares are rectangles. Some rectangles are blue. Does it logically follow that some squares are blue? Reply only YES or NO.","NO","text"),
    Probe("code-1","Python semantics","Programming","In Python 3, what is the result of len(set([1, 2, 1, 3]))? Reply only with the integer.","3"),
    Probe("code-2","Indexing","Programming","In Python, what does [3, 8, 5, 2][-2] evaluate to? Reply only with the integer.","5"),
    Probe("science-1","Unit conversion","Science","Convert 2.5 kilometres into metres. Reply only with the number, no units.","2500"),
    Probe("logic-3","Boolean expression","Logic","Evaluate (True and False) or True. Reply only TRUE or FALSE.","TRUE","text"),
)
BY_ID = {p.id:p for p in PROBES}

def public_catalog():
    return [{"id":p.id,"name":p.name,"category":p.category,"question":p.question,"kind":p.kind} for p in PROBES]

def strict_match(answer, probe):
    if not isinstance(answer,str) or not answer.strip():
        return {"status":"unscored","reason":"No answer"}
    value=answer.strip()
    if len(value)>128:
        return {"status":"fail","reason":"Expected a single exact answer"}
    if probe.kind=="numeric":
        if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,4})?",value):
            return {"status":"fail","reason":"Expected a single numeric answer"}
        try:
            # Decimal treats input as data; no evaluation of model-generated code.
            n=Decimal(value)
            passed=n.is_finite() and n==Decimal(probe.expected)
        except InvalidOperation:
            passed=False
    else:
        passed=value.casefold()==probe.expected.casefold()
    return {"status":"pass" if passed else "fail","reason":"Exact target match" if passed else "Answer did not exactly match the target"}
