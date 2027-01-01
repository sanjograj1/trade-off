# Design decisions

**An optimizer, not a language model, makes the plan.** It can prove that no plan under the same rules is more than 0.2% better. The model only translates sentences, and people see the translation before it applies.

**Minimize harm from the current plan.** Building a plan from nothing would need a value for every project. Starting from the approved plan needs only a view of what matters more.

**Locked projects count.** Protecting something uses up money, so the app tells you when the protected list alone is over budget.

**Changes stay close to the last plan.** Many plans are equally good. Without a small penalty for change, asking about one project would shuffle dozens of others.

**Accuracy is measured against total harm.** In the first version, keeping an extra project seemed to make the best plan better, which is impossible. The solver's stopping rule was relative to a number without its constant part. A test now checks this on 15 projects.

**Small projects are always kept.** There are 328 under $5 million, worth about 1% together. Leaving them in would add noise and save little.
