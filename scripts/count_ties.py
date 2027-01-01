"""For every project that is cut under the default rules: does keeping it make the plan any worse?"""

from trade_off.plan import Plan
from trade_off.requests import SavedReader
from trade_off.service import RulesIn, TradeOff

if __name__ == "__main__":
    service, rules = TradeOff(Plan.load(), SavedReader()), RulesIn()
    cut = [c["id"] for c in service.result(rules)["changed"] if c["status"] == "cut"]
    swaps = [s for p in cut if (s := service.what_would_it_take(rules, p)["swap"])]
    print(f"{len(cut)} projects cut, {len(swaps)} could be swapped back in, {sum(s['tie'] for s in swaps)} of those are ties")
