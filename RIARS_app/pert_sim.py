"""PERT + Monte Carlo schedule simulation for RIARS (open-source alternative to Crystal Ball)."""
import numpy as np
rng = np.random.default_rng(42)
# id: (name, optimistic, most likely, pessimistic days, predecessors)
acts = {
 "A": ("Requirements & scope", 3, 5, 7, []),
 "B": ("Planning docs (charter, RACI, risk)", 2, 3, 5, ["A"]),
 "C": ("UI design", 2, 3, 5, ["A"]),
 "D": ("Database design (ERD, dictionary)", 2, 3, 4, ["A"]),
 "E": ("Test design", 1, 2, 4, ["A"]),
 "F": ("Ingredient & supplier records", 3, 5, 8, ["C", "D"]),
 "G": ("Stock transactions", 4, 6, 10, ["F"]),
 "H": ("Restocking, reports, CSV", 3, 5, 8, ["G"]),
 "I": ("Backup, restore, packaging", 2, 4, 7, ["G"]),
 "J": ("System & user testing, fixes", 4, 5, 8, ["H", "I", "E"]),
 "K": ("Documentation & demo", 2, 3, 5, ["J", "B"]),
}
order = list(acts)
def pert(a, m, b): return (a + 4*m + b)/6, ((b - a)/6)**2
def finish(dur):
    ef = {}
    for k in order:
        es = max((ef[p] for p in acts[k][4]), default=0)
        ef[k] = es + dur[k]
    return ef
mean = {k: pert(*acts[k][1:4])[0] for k in order}
var = {k: pert(*acts[k][1:4])[1] for k in order}
ef = finish(mean); T = ef["K"]
# critical path by backtracking
cp=["K"]
while acts[cp[-1]][4]:
    cp.append(max(acts[cp[-1]][4], key=lambda p: ef[p]))
cp=cp[::-1]
sd = sum(var[k] for k in cp) ** .5
print("PERT expected duration (working days):", round(T,2), "SD:", round(sd,2))
print("Critical path:", "-".join(cp))
for k in order: print(k, acts[k][0], "TE=%.2f var=%.2f EF=%.2f" % (mean[k], var[k], ef[k]))
# Monte Carlo with Beta-PERT
N = 10000
samples = {}
for k in order:
    a, m, b = acts[k][1:4]
    al = 1 + 4*(m-a)/(b-a); be = 1 + 4*(b-m)/(b-a)
    samples[k] = a + rng.beta(al, be, N)*(b-a)
efs = {}
for k in order:
    es = np.max([efs[p] for p in acts[k][4]], axis=0) if acts[k][4] else np.zeros(N)
    efs[k] = es + samples[k]
tot = efs["K"]
print("MC mean %.2f  P50 %.2f  P80 %.2f  P90 %.2f  P95 %.2f" % (tot.mean(), *np.percentile(tot,[50,80,90,95])))
print("P(<=35 days, 7 weeks) = %.1f%%" % (100*(tot<=35).mean()))
print("P(<=40 days, 8 weeks) = %.1f%%" % (100*(tot<=40).mean()))
# criticality index
crit = {k:0 for k in order}
for i in range(N):
    node="K"; crit[node]+=1
    while acts[node][4]:
        node=max(acts[node][4], key=lambda p: efs[p][i]); crit[node]+=1
print("Criticality %:", {k: round(100*v/N) for k,v in crit.items()})
