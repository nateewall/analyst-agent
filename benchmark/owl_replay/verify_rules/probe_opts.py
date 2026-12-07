import os, sys
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/perf/damping/verify")
import vcases
from analyst_agent.engines.owl.case import OwlCase
from analyst_agent.engines.owl.core import OwlCore
for name in ["demo","widow72_FL","modest_single","torpedo_single","late_claim_62_70","other_inc_single","demo_ns58","demo_CA","torpedo_maxspend","demo_aca12"]:
    core = OwlCore(OwlCase.from_document(vcases.CASES[name]()), "p")
    o = core._options()
    print(name, core.case.objective, {k: o.get(k) for k in ("spendingSlack","previousMAGIs","maxRothConversion","bequest","netSpending","noRothConversions","startRothConversions")}, "spendopts", core._spending_options())
