from vsetup import Case
for name in ("demo_CA", "torpedo_maxspend", "demo_aca12"):
    try:
        c = Case(name)
        print(name, "ok need", round(c.need, 1), "objective", c.core.case.objective, "state", c.P["base"].has_state,
              "spending opts", c.core._spending_options())
    except Exception as e:
        print(name, "FAILS:", type(e).__name__, str(e)[:200])
