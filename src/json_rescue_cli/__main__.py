import argparse, ast, json, re
from pathlib import Path

def rescue(text):
    changes=[]; candidate=text.strip()
    fence=re.fullmatch(r"```(?:json)?\s*(.*?)\s*```",candidate,re.S|re.I)
    if fence: candidate=fence.group(1); changes.append("removed Markdown code fence")
    fixed=re.sub(r",\s*([}\]])",r"\1",candidate)
    if fixed!=candidate: changes.append("removed trailing comma"); candidate=fixed
    fixed=re.sub(r"([{,]\s*)([A-Za-z_][\w-]*)(\s*:)",r'\1"\2"\3',candidate)
    if fixed!=candidate: changes.append("quoted unquoted object key"); candidate=fixed
    try: value=json.loads(candidate)
    except json.JSONDecodeError:
        try: value=ast.literal_eval(candidate); candidate=json.dumps(value,ensure_ascii=False); changes.append("converted Python literals or quotes")
        except (ValueError,SyntaxError) as e: raise ValueError(f"Unable to repair JSON conservatively: {e}") from e
    return value,changes


def rescue_lines(lines):
    records, changes, failures = [], [], []
    for number, line in enumerate(lines, 1):
        try:
            # Parse valid JSON first: repair patterns can also occur inside strings.
            try:
                json.loads(line, parse_float=str, parse_int=str, parse_constant=reject_constant)
            except json.JSONDecodeError:
                value, repairs = rescue(line)
            else:
                records.append(line.rstrip("\r\n") + "\n")
                continue
            records.append(json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n")
            changes.extend(f"Line {number}: {change}" for change in repairs)
        except (ValueError, TypeError, RecursionError):
            failures.append(str(number))
    if failures:
        label = "line" if len(failures) == 1 else "lines"
        raise ValueError(f"Unable to repair JSON on {label} {', '.join(failures)}")
    return "".join(records), changes


def reject_constant(token):
    raise ValueError(f"{token} is not valid JSON")


def main(argv=None):
    p=argparse.ArgumentParser(description="Conservatively repair common malformed JSON"); p.add_argument("file"); p.add_argument("--output","-o"); p.add_argument("--audit")
    p.add_argument("--jsonl", action="store_true", help="repair each line as an independent JSON record")
    a = p.parse_args(argv)
    if a.jsonl:
        with Path(a.file).open(encoding="utf-8") as lines:
            try:
                output, changes = rescue_lines(lines)
            except ValueError as error:
                p.error(str(error))
    else:
        value, changes = rescue(Path(a.file).read_text())
        output = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if a.output:
        Path(a.output).write_text(output, encoding="utf-8" if a.jsonl else None)
    else:
        print(output, end="" if a.jsonl else "\n")
    audit="# JSON Rescue Audit\n\n"+("\n".join(f"- {x}" for x in changes) or "- Input was already valid JSON")+"\n"
    if a.audit: Path(a.audit).write_text(audit)

if __name__ == "__main__": main()
