"""Read-only checks for the A4.1 Snowflake job. Requires PyYAML."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import yaml

env = os.environ
required = ["assert_valid_orders", "assert_sales_totals"]
models = ["stg_customers", "stg_orders", "dim_customer", "fct_order",
          "mart_revenue_by_region", "region_vs_target"]
warnings = ["warn_negative_amount", "warn_unknown_customer"]

# Four source tests, three staging tests, thirteen on the dimension, fact and mart.
# The list is independent of files changed on a PR. Extra passing tests are welcome.
yaml_tests = [
    "check_raw_customer_id", "check_raw_customer_unique", "check_raw_order_id", "check_raw_order_unique",
    "not_null_stg_orders_order_id", "unique_stg_orders_order_id", "check_order_status",
    "not_null_dim_customer_customer_id", "unique_dim_customer_customer_id",
    "not_null_fct_order_order_id", "unique_fct_order_order_id", "not_null_fct_order_customer_id",
    "check_fact_customer", "not_null_fct_order_region", "not_null_fct_order_order_amount",
    "non_negative_fct_order_order_amount", "not_null_mart_revenue_by_region_region",
    "unique_mart_revenue_by_region_region", "not_null_mart_revenue_by_region_total_revenue",
    "non_negative_mart_revenue_by_region_total_revenue",
]



def require(ok, message):
    if not ok:
        raise SystemExit("STOP: " + message)


def snow(*args, show=False):
    # Keep diagnostics on stderr. A non-zero result stops even with PASS in stdout.
    p = subprocess.run(["snow", *args], stdout=subprocess.PIPE, text=True)
    if show:
        print(p.stdout, flush=True)
    if p.returncode:
        raise SystemExit(p.returncode)
    return p.stdout


def result(*args):
    rows = json.loads(snow("sql", "-x", "--format", "JSON", *args))
    require(isinstance(rows, list) and all(isinstance(r, dict) for r in rows),
            "Expected JSON rows from Snowflake CLI")
    return [{k.upper(): v for k, v in row.items()} for row in rows]


def kpi(path, token):
    rows = result("-f", path)
    require(len(rows) == 1 and list(rows[0].values()) == [token], "No " + token)
    print(token)


class DocumentLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep=deep)
        if len(result) != len(node.value):
            raise yaml.YAMLError("Repeated key")
        return result


def read_document(path):
    source = Path(path)
    require(source.is_file(), "Missing " + path)
    text = source.read_text(encoding="utf-8-sig")
    require(text.strip() and "___" not in text, "Empty or unfinished " + path)
    return text


def load_document(path):
    try:
        data = yaml.load(read_document(path), Loader=DocumentLoader)
    except yaml.YAMLError:
        raise SystemExit("STOP: Invalid YAML or repeated key in " + path)
    require(isinstance(data, dict) and data.get("version") == 2, "Expected version 2 in " + path)
    return data


def entry(data, section, name, path):
    rows = data.get(section)
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows),
            "Expected a list in " + path + " / " + section)
    matches = [row for row in rows if row.get("name") == name]
    require(len(matches) == 1, "Expected one " + name + " in " + path)
    return matches[0]


def check_text(value, field):
    require(isinstance(value, str) and any(c.isalpha() for c in value) and
            not re.search(r"___|\b(?:TODO|TBD|FIXME)\b", value, re.I),
            "Missing or unfinished text in " + field)
    return value


def documentation():
    path = "models/exposures.yml"
    exposure = entry(load_document(path), "exposures", "sales_region_report", path)
    require(exposure.get("type") == "dashboard", "Check exposure type in " + path)
    check_text(exposure.get("description"), path + " / description")
    owner = exposure.get("owner")
    require(isinstance(owner, dict), "Missing owner in " + path)
    name = check_text(owner.get("name"), path + " / owner.name")
    require(" ".join(name.lower().split()) == "sales operations", "Check dashboard owner in " + path)
    refs = exposure.get("depends_on")
    require(isinstance(refs, list) and all(isinstance(ref, str) for ref in refs)
            and any(re.fullmatch(r"""\s*ref\s*\(\s*(['"])mart_revenue_by_region\1\s*\)\s*""", ref)
                    for ref in refs), "Check dashboard dependency in " + path)

    path = "models/marts/marts.yml"
    fact = entry(load_document(path), "models", "fct_order", path)
    desc = check_text(fact.get("description"), path + " / fct_order")
    own, calls = re.subn(r"""{{\s*doc\s*\(\s*(['"])sales_business_rules\1\s*\)\s*}}""", "", desc)
    require(calls == 1, "Check the shared docs reference in " + path)
    check_text(own, path + " / fct_order")
    region = entry(fact, "columns", "region", path)
    check_text(region.get("description"), path + " / fct_order.region")

    path = "docs/sales_business_rules.md"
    blocks = re.findall(r"{%\s*docs\s+sales_business_rules\s*%}(.*?){%\s*enddocs\s*%}",
                        read_document(path), flags=re.S)
    require(len(blocks) == 1, "Expected one shared docs block in " + path)
    check_text(blocks[0], path)

    if refunds:
        path = "models/marts/net.yml"
        model = entry(load_document(path), "models", "mart_net_by_region", path)
        check_text(model.get("description"), path + " / mart_net_by_region")
        column = entry(model, "columns", "net", path)
        check_text(column.get("description"), path + " / mart_net_by_region.net")


def files():
    documentation()
    for path in [Path("models/sources.yml"), Path("models/staging/staging.yml"),
                 Path("models/marts/marts.yml"), Path("tests/generic/non_negative.sql"),
                 Path("seeds/region_targets.csv"), Path("macros/pct_of_target.sql"),
                 *(Path("tests", t + ".sql") for t in required)]:
        require(path.is_file() and path.read_text().strip(), "Missing or empty " + str(path))


def route():
    expected = {"SIGNED_IN_USER": user, "ACTIVE_ROLE": role, "ACTIVE_SCHEMA": schema,
                "ACTIVE_DATABASE": "TRAINING_DB", "ACTIVE_WAREHOUSE": "TRAINING_WH"}
    expected["ACCOUNT_KEY"] = env["SNOWFLAKE_ACCOUNT"].upper()
    require(re.fullmatch(r"[A-Z0-9_]+-[A-Z0-9_-]+", expected["ACCOUNT_KEY"]), "Check account identifier")
    require(env["SNOWFLAKE_ROLE"] == role and env["SNOWFLAKE_SCHEMA"] == schema
            and env["SNOWFLAKE_WAREHOUSE"] == "TRAINING_WH"
            and env["SNOWFLAKE_DATABASE"] == "TRAINING_DB"
            and env["DBT_OBJECT"] == obj, "Check job routing")
    files()
    rows = result("-q", "SELECT CURRENT_USER() AS SIGNED_IN_USER, CURRENT_ROLE() AS ACTIVE_ROLE, "
                  "CURRENT_SCHEMA() AS ACTIVE_SCHEMA, CURRENT_DATABASE() AS ACTIVE_DATABASE, "
                  "CURRENT_WAREHOUSE() AS ACTIVE_WAREHOUSE, "
                  "UPPER(CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME()) AS ACCOUNT_KEY")
    require(rows == [expected], "Unexpected Snowflake identity or session context")
    print("Session verified:", user, role, schema, "TRAINING_DB TRAINING_WH")


def clean(text):
    return re.sub(r"\x1b\[[0-9;]*m", "", text).replace("\r", "")


def verify(text, build=False):
    text = clean(text)
    lines = [line.split("Done.", 1)[1].strip() for line in text.splitlines() if "Done." in line]
    require(len(lines) == 1, "Missing or duplicate dbt summary")
    fields = {}
    for pair in lines[0].split():
        require(re.fullmatch(r"[A-Z_-]+=[0-9]+", pair), "Unexpected summary field")
        key, value = pair.split("=")
        require(key not in fields, "Duplicate summary field")
        fields[key] = int(value)
    require({"PASS", "WARN", "ERROR", "SKIP", "TOTAL"} <= fields.keys()
            and fields.keys() <= {"PASS", "WARN", "ERROR", "SKIP", "TOTAL", "NO-OP", "REUSED"},
            "Incomplete or unknown dbt summary")
    require(not (fields["ERROR"] or fields["SKIP"] or fields.get("REUSED", 0)),
            "Failed, skipped or reused nodes")
    require(fields["TOTAL"] == fields["PASS"] + fields["WARN"] + fields.get("NO-OP", 0),
            "Inconsistent totals")
    observed = re.findall(r"\b(\d+) of (\d+) PASS (\S+)", text)
    # dbt may pad a short name with dots, with or without a preceding space.
    tests = [name.rstrip(".") for _, _, name in observed]
    for name in (required + yaml_tests if build else required):
        require(tests.count(name) == 1, "Expected exactly one PASS for " + name)
    if build:
        warn_names = [name.rstrip(".") for name in
                      re.findall(r"\b\d+ of \d+ WARN (?:1 )?(\S+)", text)]
        require(fields["WARN"] == 2 and sorted(warn_names) == warnings,
                "Expected only the two known RAW warnings")
        for model in models:
            pattern = (r"\b\d+ of \d+ OK created (?:sql )?\w+ model (?:TRAINING_DB\.)?" +
                       re.escape(schema + "." + model) + r"(?=\s|\.{2}|$)")
            require(len(re.findall(pattern, text, re.I)) == 1, "Expected one Build result for " + model)
        seed = (r"\b\d+ of \d+ OK loaded seed file (?:TRAINING_DB\.)?" +
                re.escape(schema + ".region_targets") + r"(?=\s|\.{2}|$)")
        require(len(re.findall(seed, text, re.I)) == 1, "Expected one load of region_targets")
        require(len(tests) == len(set(tests)) and fields["PASS"] == len(models) + 1 + len(tests),
                "Inconsistent successful nodes for models, seed and tests")
        print("Build verified:", len(models), "models, region_targets,", len(tests),
              "passing tests and two named RAW warnings")
    else:
        n = len(required)
        require(fields["PASS"] == fields["TOTAL"] == n and len(observed) == n
                and all(int(total) == n for _, total, _ in observed)
                and sorted(int(i) for i, _, _ in observed) == list(range(1, n + 1)),
                "Expected a clean set of required test results")
        print(f"Release gate verified: {n}/{n} named PASS")


def gate():
    route()
    verify((Path(env["RUNNER_TEMP"]) / "a4-build.log").read_text(), build=True)
    command = ["dbt", "execute", "-x", obj]
    listed = clean(snow(*command, "list", "--resource-type", "test", "--select",
                        *required, "--target", target, "--output", "name", show=True)).splitlines()
    for test in required:
        require(listed.count(test) == 1, "Missing, disabled or repeated test " + test)
    verify(snow(*command, "test", "--select", *required, "--target", target,
                "--warn-error", show=True))
    kpi("ci/assert_kpi.sql", "KPI PASS")
    if refunds:
        kpi("ci/assert_net.sql", "NET KPI PASS")


if __name__ == "__main__":
    target = "ci"
    pid = env["PARTICIPANT_ID"]
    require(re.fullmatch(r"P22", pid), "Unknown ID")
    schema = "CI_" + pid
    role, user = "TRAINING_CI_ROLE_" + pid, "TRAINING_CI_USER_" + pid
    obj = "TRAINING_DB." + schema + ".SALES_ANALYTICS_CI"
    branch = env["GITHUB_HEAD_REF"]
    require(branch in ("feature/sales-" + pid.lower(), "feature/refunds-" + pid.lower()),
            "Unexpected branch")
    refunds = branch.startswith("feature/refunds-")
    additions = ["models/intermediate/finance.yml", "models/marts/net.yml",
                 "models/intermediate/int_payments.sql", "models/intermediate/int_refunds.sql",
                 "models/marts/mart_net_by_region.sql", "tests/assert_refund_report.sql"]
    if refunds or any(Path(path).exists() for path in additions):
        require(refunds, "Refund work belongs on the second branch")
        for path in additions:
            require(Path(path).is_file() and Path(path).read_text().strip(), "Missing " + path)
        required.append("assert_refund_report")
        yaml_tests += ["not_null_int_payments_order_id", "unique_int_payments_order_id",
                       "not_null_int_refunds_order_id", "unique_int_refunds_order_id"]
        models += ["int_payments", "int_refunds", "mart_net_by_region"]
    {"route": route, "gate": gate}[sys.argv[1]]()
