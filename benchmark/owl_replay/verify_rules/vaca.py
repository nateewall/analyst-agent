"""Does the replay accept an ACA case (demo_aca12: pre-65 years with an ACA premium)?"""
from vsetup import VSetup, rparams
s = VSetup("demo_aca12")
try:
    R = rparams(s, "optimized"); print("demo_aca12: accepted")
except AssertionError as e:
    print("demo_aca12: refused:", e)
p = s.opt_solved.plan
print("ages at start", int(p.year_n[0]) - int(str(s.core.case.case["basic_info"]["date_of_birth"][0])[:4]), "slcsp", p.slcsp_annual)
